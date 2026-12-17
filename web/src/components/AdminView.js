import { ALL_SEM, ALL_UNIT, EDIT_COLS, HEADERS, LESSONS, LEVELS, LEVEL_TYPES, SEM_BY_LEVEL } from '../config.js';
import {
  deletePassages,
  deleteStudents,
  deleteVocabRows,
  importVocab,
  listStudents,
  renameStudent,
  resetStudentPin,
  savePassages,
  updateVocabRows,
} from '../lib/api.js';
import { createI18n } from '../lib/i18n.js';
import { emit, ensureLevelPassages, ensureLevelVocab, showToast, state } from '../lib/store.js';
import {
  aiArticlePrompt,
  aiVocabPrompt,
  esc,
  filterByScope,
  formatLastPos,
  getHierarchy,
  parseCsvRecords,
  parsePassagesInput,
  parsePipeLine,
  parseStage,
  srsKey,
  toCsvBlob,
  triggerDownload,
} from '../lib/utils.js';

let addTab = 'pipe';
let pendingPreview = null;
let manageFilter = { sem: ALL_SEM, unit: ALL_UNIT, q: '', page: 1 };
let studentCache = null;

export function resetAdminCaches() {
  studentCache = null;
  pendingPreview = null;
}

export function renderAdminView(container) {
  if (!state.isAdmin) {
    container.innerHTML = `<div class="card empty-state">🔒 此功能僅限維護者使用，請點右上角 ⚙️ 解鎖維護者權限。</div>`;
    return;
  }
  if (state.menu === '新增單字') renderAddWords(container);
  else if (state.menu === '字彙管理') renderVocabManager(container);
  else if (state.menu === '文章管理') renderPassageManager(container);
  else if (state.menu === '學生管理') renderStudentManager(container);
}

// =====================================================================
// 1. 新增單字（AI Prompt + 貼上清單 + CSV 匯入 + 預覽寫入）
// =====================================================================
function renderAddWords(container) {
  const { tr } = createI18n(() => state.lang);
  const sems = SEM_BY_LEVEL[state.level] || SEM_BY_LEVEL['國中部'];

  if (pendingPreview) {
    const recs = pendingPreview.records;
    container.innerHTML = `
      <div class="card">
        <h2 style="margin:0 0 6px;">📋 ${tr(`匯入預覽（共 ${recs.length} 筆）`, `Import Preview (${recs.length} words)`)}</h2>
        <p style="font-size:13px; color:var(--muted); margin:0 0 14px;">${tr('目標級別：', 'Target Level: ')}<b>${esc(state.level)}</b> · ${tr('重複的「單字＋詞性」會自動補齊空白欄位，不覆蓋既有內容。', 'Existing words will only have empty fields filled.')}</p>
        <div class="table-wrap" style="max-height:360px; overflow:auto; margin-bottom:14px;">
          <table class="data-table">
            <thead><tr><th>#</th><th>單字</th><th>詞性</th><th>中文釋義</th><th>例句</th><th>單元</th></tr></thead>
            <tbody>
              ${recs.slice(0, 150).map((r, i) => `
                <tr>
                  <td>${i + 1}</td>
                  <td><b>${esc(r.word)}</b></td>
                  <td>${esc(r.part_of_speech)}</td>
                  <td>${esc(r.definition)}</td>
                  <td>${esc(r.basic_sentence)}</td>
                  <td>${esc(r.unit_tag)}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
        <div class="action-grid-2">
          <button type="button" class="btn" id="pv-back">‹ ${tr('返回修改', 'Back')}</button>
          <button type="button" class="btn btn-primary" id="pv-commit">✓ ${tr('確認寫入雲端試算表', 'Confirm & Save to Sheet')}</button>
        </div>
      </div>
    `;
    container.querySelector('#pv-back')?.addEventListener('click', () => { pendingPreview = null; emit(); });
    container.querySelector('#pv-commit')?.addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true; btn.textContent = tr('寫入中…', 'Saving…');
      try {
        const res = await importVocab(state.adminToken, state.level, recs);
        if (!res.ok) throw new Error(res.error || 'Import failed');
        const st = res.stats || {};
        showToast(`寫入完成：新增 ${st.added || 0}、補齊 ${st.updated || 0}、略過 ${st.skipped || 0}`, 'ok');
        pendingPreview = null;
        await ensureLevelVocab(state.level, true);
      } catch (err) {
        showToast(err.message, 'bad');
        btn.disabled = false;
      }
    });
    return;
  }

  const promptStr = aiVocabPrompt(state.level);
  container.innerHTML = `
    <div class="card">
      <div class="controls-grid">
        <div class="field">
          <label class="field-label" for="add-sem">${state.level === 'TOEIC' ? '主題篇章' : '學期'}</label>
          <select id="add-sem" class="select">${sems.map((s) => `<option value="${esc(s)}">${esc(s)}</option>`).join('')}</select>
        </div>
        <div class="field">
          <label class="field-label" for="add-unit">課次</label>
          <select id="add-unit" class="select">${LESSONS.map((l) => `<option value="${esc(l)}">${esc(l)}</option>`).join('')}</select>
        </div>
      </div>

      <div class="segmented" style="margin-bottom:14px;">
        <button type="button" class="seg-btn ${addTab === 'pipe' ? 'active' : ''}" data-addtab="pipe">✏️ 貼上單字清單（單課）</button>
        <button type="button" class="seg-btn ${addTab === 'csv' ? 'active' : ''}" data-addtab="csv">📂 CSV 整批匯入（多課次）</button>
      </div>

      ${addTab === 'pipe' ? `
        <details style="margin-bottom:14px;">
          <summary style="cursor:pointer; font-size:13.5px; font-weight:700; color:var(--acc);">📋 複製 AI 整理單字指令（Prompt）</summary>
          <div class="code-box" style="margin-top:8px;">${esc(promptStr)}</div>
          <button type="button" class="btn btn-sm" id="copy-ai-prompt" style="margin-top:6px;">📋 一鍵複製 Prompt</button>
        </details>
        <div class="field" style="margin-bottom:12px;">
          <label class="field-label" for="pipe-box">貼上單字（每行：單字 | 詞性 | 中文 | 英釋 | 例句 | 搭配詞）</label>
          <textarea id="pipe-box" class="textarea mono" placeholder="source | n. | 來源 | A place where something begins. | Reading is a great source of ideas. | main source"></textarea>
        </div>
        <button type="button" class="btn btn-primary btn-block" id="btn-parse-pipe">🔎 解析並預覽</button>
      ` : `
        <div class="field" style="margin-bottom:10px;">
          <label class="field-label" for="csv-file">上傳 UTF-8 CSV 檔案</label>
          <input id="csv-file" type="file" accept=".csv,text/csv" class="input" />
        </div>
        <div class="field" style="margin-bottom:12px;">
          <label class="field-label" for="csv-box">或直接貼上 CSV 內容（需含標題列）</label>
          <textarea id="csv-box" class="textarea mono" placeholder="word,part_of_speech,definition,advanced_sentence,basic_sentence,collocations,unit_tag"></textarea>
        </div>
        <button type="button" class="btn btn-primary btn-block" id="btn-parse-csv">🔎 解析 CSV 並預覽</button>
      `}
    </div>
  `;

  container.querySelectorAll('[data-addtab]').forEach((b) => {
    b.addEventListener('click', () => { addTab = b.getAttribute('data-addtab'); emit(); });
  });
  container.querySelector('#copy-ai-prompt')?.addEventListener('click', () => {
    navigator.clipboard?.writeText(promptStr);
    showToast('已複製 AI Prompt！', 'ok');
  });

  const getTag = () => `${container.querySelector('#add-sem').value} > ${container.querySelector('#add-unit').value}`;

  container.querySelector('#btn-parse-pipe')?.addEventListener('click', () => {
    const raw = container.querySelector('#pipe-box').value;
    const tag = getTag();
    const recs = raw.split('\n').map((l) => parsePipeLine(l, tag)).filter(Boolean);
    if (!recs.length) { showToast('請先貼上單字清單', 'bad'); return; }
    pendingPreview = { records: recs };
    emit();
  });

  container.querySelector('#csv-file')?.addEventListener('change', async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const text = await f.text();
    container.querySelector('#csv-box').value = text;
    showToast(`已載入檔案：${f.name}`, 'ok');
  });

  container.querySelector('#btn-parse-csv')?.addEventListener('click', () => {
    const raw = container.querySelector('#csv-box').value;
    const recs = parseCsvRecords(raw, getTag());
    if (!recs.length) { showToast('沒有解析到有效的 word 欄位，請確認標題列', 'bad'); return; }
    pendingPreview = { records: recs };
    emit();
  });
}

// =====================================================================
// 2. 字彙管理（即時搜尋、行內編輯、重複偵測、整課刪除、CSV 備份）
// =====================================================================
function renderVocabManager(container) {
  const allItems = state.vocabByLevel[state.level] || [];
  if (!allItems.length) {
    container.innerHTML = `<div class="card empty-state">目前「${esc(state.level)}」尚無單字，請先到「新增單字」匯入。</div>`;
    return;
  }

  const { sems, unitsBySem } = getHierarchy(allItems);
  const semOpts = [ALL_SEM, ...sems];
  if (!semOpts.includes(manageFilter.sem)) { manageFilter.sem = ALL_SEM; manageFilter.unit = ALL_UNIT; }
  const unitOpts = manageFilter.sem === ALL_SEM ? [ALL_UNIT] : [ALL_UNIT, ...(unitsBySem[manageFilter.sem] || [])];
  if (!unitOpts.includes(manageFilter.unit)) manageFilter.unit = ALL_UNIT;

  let filtered = filterByScope(allItems, manageFilter.sem, manageFilter.unit);
  if (manageFilter.q.trim()) {
    const q = manageFilter.q.trim().toLowerCase();
    filtered = filtered.filter((r) =>
      r.word.toLowerCase().includes(q) || (r.definition || '').toLowerCase().includes(q)
    );
  }

  const PAGE = 50;
  const maxPage = Math.max(1, Math.ceil(filtered.length / PAGE));
  manageFilter.page = Math.max(1, Math.min(manageFilter.page, maxPage));
  const slice = filtered.slice((manageFilter.page - 1) * PAGE, manageFilter.page * PAGE);

  // Duplicate check
  const dupGroups = new Map();
  for (const r of allItems) {
    const k = srsKey(r.word, r.part_of_speech);
    (dupGroups.get(k) || dupGroups.set(k, []).get(k)).push(r);
  }
  const dupRows = [...dupGroups.values()].filter((g) => g.length > 1).flat();
  const canDeleteUnit = manageFilter.sem !== ALL_SEM && manageFilter.unit !== ALL_UNIT;
  const unitTag = `${manageFilter.sem} > ${manageFilter.unit}`;

  container.innerHTML = `
    <div class="card">
      <div class="controls-grid">
        <div class="field">
          <label class="field-label">學期 / 篇章</label>
          <select id="vm-sem" class="select">${semOpts.map((s) => `<option value="${esc(s)}" ${s === manageFilter.sem ? 'selected' : ''}>${esc(s)}</option>`).join('')}</select>
        </div>
        <div class="field">
          <label class="field-label">單元 / 課次</label>
          <select id="vm-unit" class="select" ${manageFilter.sem === ALL_SEM ? 'disabled' : ''}>${unitOpts.map((u) => `<option value="${esc(u)}" ${u === manageFilter.unit ? 'selected' : ''}>${esc(u)}</option>`).join('')}</select>
        </div>
        <div class="field">
          <label class="field-label">搜尋單字或釋義</label>
          <input id="vm-q" type="search" class="input" placeholder="即時篩選…" value="${esc(manageFilter.q)}" />
        </div>
      </div>

      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
        <div style="display:flex; align-items:center; gap:8px;">
          <span class="pill">共 ${filtered.length} 筆 · 第 ${manageFilter.page}/${maxPage} 頁</span>
          ${dupRows.length ? `<span class="pill pill-warn">⚠ 發現 ${dupRows.length} 筆重複</span>` : `<span class="pill pill-ok">✓ 無重複</span>`}
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button type="button" class="btn btn-sm" id="vm-refresh">🔄 重新整理</button>
          <button type="button" class="btn btn-sm" id="vm-backup">📥 匯出 CSV 備份</button>
          ${canDeleteUnit ? `<button type="button" class="btn btn-sm btn-bad" id="vm-del-unit">🗑️ 刪除整課</button>` : ''}
        </div>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>刪</th><th>編號</th><th>單字</th><th>詞性</th><th>中文釋義</th><th>英文釋義</th><th>例句</th><th>搭配詞</th>
            </tr>
          </thead>
          <tbody>
            ${slice.map((r) => `
              <tr data-rid="${esc(r.id)}">
                <td><input type="checkbox" class="vm-del-chk" value="${esc(r.id)}" /></td>
                <td class="mono">${esc(r.id)}</td>
                ${EDIT_COLS.map((c) => `<td><input class="cell-edit" data-col="${c}" value="${esc(r[c] || '')}" /></td>`).join('')}
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>

      <div class="action-grid-2" style="margin-top:12px;">
        <button type="button" class="btn btn-primary" id="vm-save">💾 儲存本頁修改</button>
        <button type="button" class="btn btn-bad" id="vm-del-sel">🗑️ 刪除勾選單字</button>
      </div>

      ${maxPage > 1 ? `
        <div style="display:flex; justify-content:center; gap:8px; margin-top:14px;">
          <button type="button" class="btn btn-sm" id="vm-p-prev" ${manageFilter.page <= 1 ? 'disabled' : ''}>‹ 上一頁</button>
          <button type="button" class="btn btn-sm" id="vm-p-next" ${manageFilter.page >= maxPage ? 'disabled' : ''}>下一頁 ›</button>
        </div>
      ` : ''}
    </div>
  `;

  container.querySelector('#vm-sem')?.addEventListener('change', (e) => {
    manageFilter.sem = e.target.value; manageFilter.unit = ALL_UNIT; manageFilter.page = 1; emit();
  });
  container.querySelector('#vm-unit')?.addEventListener('change', (e) => {
    manageFilter.unit = e.target.value; manageFilter.page = 1; emit();
  });
  container.querySelector('#vm-q')?.addEventListener('input', (e) => {
    manageFilter.q = e.target.value; manageFilter.page = 1; emit();
  });
  container.querySelector('#vm-p-prev')?.addEventListener('click', () => { manageFilter.page--; emit(); });
  container.querySelector('#vm-p-next')?.addEventListener('click', () => { manageFilter.page++; emit(); });
  container.querySelector('#vm-refresh')?.addEventListener('click', () => ensureLevelVocab(state.level, true));
  container.querySelector('#vm-backup')?.addEventListener('click', () => {
    const blob = toCsvBlob(HEADERS, allItems.map((r) => HEADERS.map((h) => r[h] ?? '')));
    triggerDownload(blob, `vocab_${state.level}.csv`);
    showToast('已下載 CSV 備份檔', 'ok');
  });

  container.querySelector('#vm-save')?.addEventListener('click', async () => {
    const changes = {};
    const origById = new Map(slice.map((r) => [String(r.id), r]));
    container.querySelectorAll('tr[data-rid]').forEach((tr) => {
      const rid = tr.getAttribute('data-rid');
      const orig = origById.get(rid);
      if (!orig) return;
      const cur = {};
      let diff = false;
      tr.querySelectorAll('input.cell-edit').forEach((inp) => {
        const col = inp.getAttribute('data-col');
        const val = inp.value.trim();
        cur[col] = val;
        if (val !== String(orig[col] || '').trim()) diff = true;
      });
      if (diff) changes[rid] = cur;
    });
    if (!Object.keys(changes).length) { showToast('沒有偵測到任何修改'); return; }
    const res = await updateVocabRows(state.adminToken, state.level, changes);
    if (res.ok) {
      showToast(`已儲存 ${res.applied} 筆修改！`, 'ok');
      await ensureLevelVocab(state.level, true);
    } else showToast(res.error || '儲存失敗', 'bad');
  });

  container.querySelector('#vm-del-sel')?.addEventListener('click', async () => {
    const ids = [...container.querySelectorAll('.vm-del-chk:checked')].map((c) => c.value);
    if (!ids.length) { showToast('請先勾選要刪除的單字'); return; }
    if (!confirm(`確定刪除勾選的 ${ids.length} 筆單字？（編號將自動重排）`)) return;
    const res = await deleteVocabRows(state.adminToken, state.level, { ids });
    if (res.ok) {
      showToast(`已刪除 ${res.deleted} 筆單字`, 'ok');
      await ensureLevelVocab(state.level, true);
    } else showToast(res.error || '刪除失敗', 'bad');
  });

  container.querySelector('#vm-del-unit')?.addEventListener('click', async () => {
    if (!confirm(`確定刪除「${unitTag}」整課全部單字？`)) return;
    const res = await deleteVocabRows(state.adminToken, state.level, { unitTag });
    if (res.ok) {
      showToast(`已刪除整課（${res.deleted} 筆）`, 'ok');
      manageFilter.unit = ALL_UNIT;
      await ensureLevelVocab(state.level, true);
    } else showToast(res.error || '刪除失敗', 'bad');
  });
}

// =====================================================================
// 3. 文章管理（專家模式克漏字／文意選填）
// =====================================================================
function renderPassageManager(container) {
  const passages = state.passagesByLevel[state.level];
  const allItems = state.vocabByLevel[state.level] || [];
  const types = LEVEL_TYPES[state.level] || LEVEL_TYPES['國中部'];

  if (!passages) {
    container.innerHTML = `<div class="card empty-state">載入文章中…</div>`;
    ensureLevelPassages(state.level);
    return;
  }

  const wordsSample = allItems.slice(0, 60).map((w) => `${w.word} | ${w.part_of_speech} | ${w.definition}`).join('\n');
  const promptStr = aiArticlePrompt(state.level, wordsSample, 10, 150);

  container.innerHTML = `
    <div class="card" style="margin-bottom:14px;">
      <h2 style="margin:0 0 8px;">📝 新增專家文章（${esc(state.level)} · 目前 ${passages.length} 篇）</h2>
      <details style="margin-bottom:12px;">
        <summary style="cursor:pointer; font-size:13.5px; font-weight:700; color:var(--acc);">📋 複製 AI 出題指令（Prompt）</summary>
        <div class="code-box" style="margin-top:8px;">${esc(promptStr)}</div>
        <button type="button" class="btn btn-sm" id="copy-art-prompt" style="margin-top:6px;">📋 複製出題 Prompt</button>
      </details>

      <div class="field" style="margin-bottom:10px;">
        <label class="field-label">預設文章類型（單篇無【類型】標頭時使用）</label>
        <select id="pm-type" class="select">${types.map((t) => `<option value="${esc(t)}">${esc(t)}</option>`).join('')}</select>
      </div>
      <div class="field" style="margin-bottom:12px;">
        <label class="field-label">貼上文章（單字題 [[單字]]；文法題 [[答案|錯1|錯2|錯3]]；可多篇帶【類型】）</label>
        <textarea id="pm-text" class="textarea" placeholder="【${types[0]}】\nLast week I [[decided]] to visit a museum..."></textarea>
      </div>
      <button type="button" class="btn btn-primary btn-block" id="pm-save">💾 儲存文章至試算表</button>
    </div>

    <div class="card">
      <h3 style="margin:0 0 10px;">現有文章列表</h3>
      ${!passages.length ? `<div class="empty-state">目前還沒有文章。</div>` : `
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>刪</th><th>類型</th><th>格數</th><th>內容預覽</th></tr></thead>
            <tbody>
              ${passages.map((p, i) => `
                <tr>
                  <td><input type="checkbox" class="pm-del-chk" value="${i}" /></td>
                  <td><b>${esc(p.title || '無標題')}</b></td>
                  <td class="mono">${(p.text.match(/\[\[.+?\]\]/g) || []).length}</td>
                  <td>${esc(p.text.replace(/\[\[.+?\]\]/g, '＿＿').slice(0, 80))}…</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
        <button type="button" class="btn btn-bad btn-block" id="pm-del" style="margin-top:12px;">🗑️ 刪除勾選文章</button>
      `}
    </div>
  `;

  container.querySelector('#copy-art-prompt')?.addEventListener('click', () => {
    navigator.clipboard?.writeText(promptStr);
    showToast('已複製出題 Prompt！', 'ok');
  });
  container.querySelector('#pm-save')?.addEventListener('click', async () => {
    const raw = container.querySelector('#pm-text').value;
    const defType = container.querySelector('#pm-type').value;
    const items = parsePassagesInput(raw, defType, types);
    if (!items.length) { showToast('請先貼上文章內容', 'bad'); return; }
    const res = await savePassages(state.adminToken, state.level, items);
    if (res.ok) {
      showToast(`已儲存 ${res.saved} 篇文章！`, 'ok');
      await ensureLevelPassages(state.level, true);
    } else showToast(res.error || '儲存失敗', 'bad');
  });
  container.querySelector('#pm-del')?.addEventListener('click', async () => {
    const idxs = [...container.querySelectorAll('.pm-del-chk:checked')].map((c) => Number(c.value));
    if (!idxs.length) { showToast('請先勾選要刪除的文章'); return; }
    const texts = idxs.map((i) => passages[i].text);
    const res = await deletePassages(state.adminToken, state.level, texts);
    if (res.ok) {
      showToast(`已刪除 ${res.deleted} 篇文章`, 'ok');
      await ensureLevelPassages(state.level, true);
    } else showToast(res.error || '刪除失敗', 'bad');
  });
}

// =====================================================================
// 4. 學生管理（進度總覽、改名、重設 PIN、刪除、匯出 CSV）
// =====================================================================
function renderStudentManager(container) {
  if (!studentCache) {
    container.innerHTML = `<div class="card empty-state">載入學生進度中…</div>`;
    listStudents(state.adminToken).then((res) => {
      if (res.ok) { studentCache = res.students || []; emit(); }
      else showToast(res.error || '讀取失敗', 'bad');
    });
    return;
  }

  const rows = studentCache.map((st) => {
    const lvText = {};
    let totalM = 0;
    for (const lv of LEVELS) {
      const stages = Object.values(st.srs?.[lv] || {}).map(parseStage).filter((n) => n > 0);
      const m = stages.filter((n) => n >= 4).length;
      totalM += m;
      lvText[lv] = `${m} / ${stages.length}`;
    }
    return { ...st, lvText, totalM, lastPos: formatLastPos(st.prog) };
  });

  const totalMasteredAll = rows.reduce((acc, r) => acc + r.totalM, 0);

  container.innerHTML = `
    <div class="stat-grid">
      <div class="stat-box"><div class="stat-val">${rows.length}</div><div class="stat-lbl">已建立學生人數</div></div>
      <div class="stat-box"><div class="stat-val">${totalMasteredAll}</div><div class="stat-lbl">累計熟練字次 (4★+)</div></div>
    </div>

    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:12px;">
        <h3 style="margin:0;">👥 學生進度總覽</h3>
        <div style="display:flex; gap:8px;">
          <button type="button" class="btn btn-sm" id="st-refresh">🔄 重新整理</button>
          <button type="button" class="btn btn-sm" id="st-export">📥 下載報表 CSV</button>
        </div>
      </div>

      ${!rows.length ? `<div class="empty-state">尚無學生紀錄。</div>` : `
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>刪</th><th>暱稱</th><th>PIN</th><th>國中部</th><th>高中部</th><th>TOEIC</th><th>最後位置</th><th>操作</th></tr></thead>
            <tbody>
              ${rows.map((r) => `
                <tr>
                  <td><input type="checkbox" class="st-del-chk" value="${esc(r.nickname)}" /></td>
                  <td><b>${esc(r.nickname)}</b></td>
                  <td>${r.hasPin ? '🔒 已設' : '🔓 待設'}</td>
                  <td class="mono">${r.lvText['國中部']}</td>
                  <td class="mono">${r.lvText['高中部']}</td>
                  <td class="mono">${r.lvText['TOEIC']}</td>
                  <td>${esc(r.lastPos)}</td>
                  <td style="white-space:nowrap;">
                    <button type="button" class="btn btn-sm" data-rename="${esc(r.nickname)}">改名</button>
                    <button type="button" class="btn btn-sm" data-resetpin="${esc(r.nickname)}">重設PIN</button>
                  </td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
        <button type="button" class="btn btn-bad btn-block" id="st-del-btn" style="margin-top:12px;">🗑️ 刪除勾選學生</button>
      `}
    </div>
  `;

  container.querySelector('#st-refresh')?.addEventListener('click', () => { studentCache = null; emit(); });
  container.querySelector('#st-export')?.addEventListener('click', () => {
    const hdr = ['暱稱', 'PIN狀態', '國中部(熟/背)', '高中部(熟/背)', 'TOEIC(熟/背)', '最後學習位置'];
    const blob = toCsvBlob(hdr, rows.map((r) => [r.nickname, r.hasPin ? '已設定' : '待設定', r.lvText['國中部'], r.lvText['高中部'], r.lvText['TOEIC'], r.lastPos]));
    triggerDownload(blob, 'student_progress_summary.csv');
  });
  container.querySelector('#st-del-btn')?.addEventListener('click', async () => {
    const nicks = [...container.querySelectorAll('.st-del-chk:checked')].map((c) => c.value);
    if (!nicks.length) { showToast('請先勾選學生'); return; }
    if (!confirm(`確定刪除 ${nicks.join('、')} 的進度紀錄？`)) return;
    const res = await deleteStudents(state.adminToken, nicks);
    if (res.ok) { showToast(`已刪除 ${res.deleted} 位紀錄`, 'ok'); studentCache = null; emit(); }
    else showToast(res.error || '刪除失敗', 'bad');
  });
  container.querySelectorAll('[data-rename]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const oldN = btn.getAttribute('data-rename');
      const newN = prompt(`幫「${oldN}」改名為：`, oldN);
      if (!newN || newN.trim() === oldN) return;
      const res = await renameStudent(state.adminToken, oldN, newN.trim());
      if (res.ok) { showToast(`已改名為「${res.nickname}」`, 'ok'); studentCache = null; emit(); }
      else showToast(res.error || '改名失敗', 'bad');
    });
  });
  container.querySelectorAll('[data-resetpin]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const nick = btn.getAttribute('data-resetpin');
      if (!confirm(`確定清除「${nick}」的 4 碼 PIN？（進度完整保留，下次登入輸入新 PIN 即可綁定）`)) return;
      const res = await resetStudentPin(state.adminToken, nick);
      if (res.ok) { showToast(`已清除「${nick}」的 PIN`, 'ok'); studentCache = null; emit(); }
      else showToast(res.error || '重設失敗', 'bad');
    });
  });
}
