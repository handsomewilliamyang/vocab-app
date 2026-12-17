import { ALL_SEM, ALL_UNIT, GAME_MODES, LEVEL_TYPES } from '../config.js';
import { createI18n } from '../lib/i18n.js';
import { playChime, speakText } from '../lib/speech.js';
import { emit, ensureLevelPassages, getStage, recordProgress, setStage, state } from '../lib/store.js';
import {
  countByScope,
  esc,
  filterByScope,
  getHierarchy,
  hintText,
  makeRng,
  maskWord,
  normAnswer,
  seededShuffle,
  spellingDiffHtml,
} from '../lib/utils.js';

const LETTERS = Array.from({ length: 26 }, (_, i) => String.fromCharCode(65 + i));
const BLANK_RE = /\[\[(.+?)\]\]/g;

function renderExpertCloze(container, allItems) {
  const { tr, lbl, isEn } = createI18n(() => state.lang);
  const kind = state.level === '高中部' ? '文意選填' : '克漏字';
  const passages = state.passagesByLevel[state.level];

  if (!passages) {
    container.innerHTML = `<div class="card empty-state">${tr('載入文章題庫中…', 'Loading passages…')}</div>`;
    ensureLevelPassages(state.level);
    return;
  }
  if (!passages.length) {
    container.innerHTML = `<div class="card empty-state">${tr('這個級別還沒有文章，請維護者到「文章管理」新增一篇。', 'No passages yet. Ask your teacher to add one.')}</div>`;
    return;
  }

  const ex = state.expert;
  const orderTypes = LEVEL_TYPES[state.level] || [];
  const cats = [...new Set(passages.map((p) => p.title || '（無標題）'))].sort((a, b) => {
    const ia = orderTypes.indexOf(a), ib = orderTypes.indexOf(b);
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
  });
  const catOpts = ['全部', ...cats];
  if (!catOpts.includes(ex.category)) ex.category = '全部';
  const view = ex.category === '全部' ? passages : passages.filter((p) => (p.title || '（無標題）') === ex.category);
  if (ex.passageIdx >= view.length) ex.passageIdx = 0;

  const p = view[ex.passageIdx];
  const parts = p.text.split(/\[\[(.+?)\]\]/);
  const inner = [];
  for (let i = 1; i < parts.length; i += 2) inner.push(parts[i]);
  const answers = inner.map((s) => s.split('|')[0].trim());
  const customs = inner.map((s) => s.split('|').slice(1).map((o) => o.trim()).filter(Boolean));

  // Build distractor pools from vocab
  const poolAll = [];
  const poolByPos = {};
  const posOf = {};
  for (const it of allItems) {
    const w = String(it.word || '').trim();
    if (w && !w.includes(' ') && w.length > 2 && !posOf[w.toLowerCase()]) {
      const ps = String(it.part_of_speech || '').trim().toLowerCase();
      posOf[w.toLowerCase()] = ps;
      poolAll.push(w);
      (poolByPos[ps] ||= []).push(w);
    }
  }

  const pickDistractors = (rng, answer, k, exclude = []) => {
    const a = answer.toLowerCase();
    const exSet = new Set([...exclude.map((x) => x.toLowerCase()), a]);
    const same = (poolByPos[posOf[a] || ''] || []).filter((w) => !exSet.has(w.toLowerCase()));
    const cand = (same.length >= k ? same : poolAll.filter((w) => !exSet.has(w.toLowerCase()))).slice();
    const picked = [];
    while (picked.length < k && cand.length) {
      const idx = Math.floor(rng() * cand.length);
      picked.push(cand.splice(idx, 1)[0]);
    }
    return picked;
  };

  const pid = `${state.level}-${p.id}`;
  let bank = [];
  let optsOf = [];
  if (kind === '文意選填') {
    const rng = makeRng(`${pid}-bank-${ex.nonce}`);
    const seen = new Set();
    const uniq = [];
    for (const a of answers) {
      if (!seen.has(a.toLowerCase())) { seen.add(a.toLowerCase()); uniq.push(a); }
    }
    const maxExtra = Math.max(0, Math.min(2, LETTERS.length - uniq.length));
    const extra = [];
    for (const a of seededShuffle(uniq, `${pid}-e-${ex.nonce}`)) {
      if (extra.length >= maxExtra) break;
      extra.push(...pickDistractors(rng, a, 1, [...uniq, ...extra]));
    }
    bank = [...uniq, ...extra].sort((a, b) => a.toLowerCase().localeCompare(b.toLowerCase())).slice(0, LETTERS.length);
    optsOf = answers.map(() => LETTERS.slice(0, bank.length));
  } else {
    optsOf = answers.map((a, i) => {
      const rng = makeRng(`${pid}-${i}-${ex.nonce}`);
      const base = customs[i].length
        ? [...new Set([a, ...customs[i]])].slice(0, 4)
        : [a, ...pickDistractors(rng, a, 3)];
      return seededShuffle(base, `${pid}-sh-${i}-${ex.nonce}`);
    });
  }

  const runSig = `${kind}|${pid}|${ex.nonce}`;
  const graded = ex.graded && ex.graded.sig === runSig ? ex.graded : null;
  const picks = graded ? graded.picks : answers.map((_, i) => ex.picks[i] || '');

  const given = answers.map((_, i) => {
    const pk = picks[i] || '';
    if (kind === '文意選填') {
      const idx = LETTERS.indexOf(pk);
      return idx >= 0 && idx < bank.length ? bank[idx] : '';
    }
    return pk;
  });
  const right = answers.map((a, i) => normAnswer(given[i]) === normAnswer(a));

  let bodyHtml = '';
  for (let i = 0; i < parts.length; i++) {
    if (i % 2 === 0) {
      bodyHtml += esc(parts[i]).replace(/\n/g, '<br>');
    } else {
      const k = Math.floor(i / 2);
      const num = isEn() ? `(${k + 1})` : `（${k + 1}）`;
      if (!graded) {
        bodyHtml += `<span class="ex-blank">${num} ____</span>`;
      } else if (right[k]) {
        const pre = kind === '文意選填' ? `${picks[k]} ` : '';
        bodyHtml += `<span class="ex-ok">${num} ${esc(pre + answers[k])} ✓</span>`;
      } else {
        let ansPre = '';
        if (kind === '文意選填') {
          const ai = bank.findIndex((w) => normAnswer(w) === normAnswer(answers[k]));
          if (ai >= 0) ansPre = `${LETTERS[ai]} `;
        }
        const you = (kind === '文意選填' ? picks[k] : given[k]) || tr('未作答', 'Blank');
        bodyHtml += `<span class="ex-bad">${num} <s>${esc(you)}</s> → <b>${esc(ansPre + answers[k])}</b></span>`;
      }
    }
  }

  container.innerHTML = `
    <div class="controls-grid">
      <div class="field">
        <label class="field-label" for="ex-cat">${tr('文章類型', 'Category')}</label>
        <select id="ex-cat" class="select">
          ${catOpts.map((c) => `<option value="${esc(c)}" ${c === ex.category ? 'selected' : ''}>${esc(c === '全部' ? tr('全部', 'All') : c)}</option>`).join('')}
        </select>
      </div>
      <div class="field">
        <label class="field-label" for="ex-pick">${tr('選擇文章', 'Passage')}</label>
        <select id="ex-pick" class="select">
          ${view.map((item, i) => {
            const cnt = (item.text.match(BLANK_RE) || []).length;
            const prev = item.text.replace(BLANK_RE, '＿＿').replace(/\s+/g, ' ').slice(0, 24);
            return `<option value="${i}" ${i === ex.passageIdx ? 'selected' : ''}>${esc(item.title || tr('無標題', 'Untitled'))}｜${esc(prev)}… (${cnt})</option>`;
          }).join('')}
        </select>
      </div>
    </div>

    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:12px;">
        <span class="pill pill-acc">${esc(lbl(state.level))} · ${kind === '文意選填' ? tr('文意選填', 'Word Bank') : tr('克漏字 4 選 1', '4-Choice Cloze')}</span>
        <span style="font-size:13px; color:var(--muted);">${tr(`共 ${answers.length} 格`, `${answers.length} blanks`)}</span>
      </div>

      ${kind === '文意選填' ? `
        <div class="word-bank">
          ${bank.map((w, i) => `<div><b style="color:var(--acc);">${LETTERS[i]}.</b> ${esc(w)}</div>`).join('')}
        </div>
      ` : ''}

      <div class="passage-body">${bodyHtml}</div>

      <form id="ex-form">
        <div class="controls-grid">
          ${answers.map((_, i) => `
            <div class="field">
              <label class="field-label" for="ex-q-${i}">${isEn() ? `(${i + 1})` : `（${i + 1}）`}</label>
              <select id="ex-q-${i}" class="select" data-ex-i="${i}">
                <option value="">${tr('（選擇）', '(Select)')}</option>
                ${optsOf[i].map((o) => `<option value="${esc(o)}" ${picks[i] === o ? 'selected' : ''}>${esc(o)}</option>`).join('')}
              </select>
            </div>
          `).join('')}
        </div>
        <button type="submit" class="btn btn-primary btn-lg btn-block">${tr('✓ 送出批改', '✓ Grade Answers')}</button>
      </form>

      ${graded ? `
        <div class="feedback-banner ${right.every(Boolean) ? 'ok' : 'bad'}" style="margin-top:16px;">
          <b>${tr(`答對 ${right.filter(Boolean).length} / ${answers.length} 格（對錯已直接標示在上方文章中）`, `Score: ${right.filter(Boolean).length} / ${answers.length} correct`)}</b>
        </div>
        <button type="button" class="btn btn-block" id="ex-retry" style="margin-top:10px;">
          ↺ ${tr('再做一次（重新洗牌選項）', 'Try Again (Shuffle Choices)')}
        </button>
      ` : ''}
    </div>
  `;

  container.querySelector('#ex-cat')?.addEventListener('change', (e) => {
    ex.category = e.target.value; ex.passageIdx = 0; ex.graded = null; ex.picks = []; emit();
  });
  container.querySelector('#ex-pick')?.addEventListener('change', (e) => {
    ex.passageIdx = Number(e.target.value) || 0; ex.graded = null; ex.picks = []; emit();
  });
  container.querySelectorAll('[data-ex-i]').forEach((sel) => {
    sel.addEventListener('change', (e) => {
      ex.picks[Number(e.target.getAttribute('data-ex-i'))] = e.target.value;
    });
  });
  container.querySelector('#ex-form')?.addEventListener('submit', (e) => {
    e.preventDefault();
    const submitted = answers.map((_, i) => container.querySelector(`#ex-q-${i}`)?.value || '');
    ex.picks = submitted;
    ex.graded = { sig: runSig, picks: submitted };
    const correctCnt = answers.filter((a, i) => {
      const g = kind === '文意選填' ? (bank[LETTERS.indexOf(submitted[i])] || '') : submitted[i];
      return normAnswer(g) === normAnswer(a);
    }).length;
    playChime(correctCnt === answers.length ? 'good' : 'tap');
    recordProgress('e', { lv: state.level, t: ex.category, p: p.id, n: ex.nonce });
    emit();
  });
  container.querySelector('#ex-retry')?.addEventListener('click', () => {
    ex.graded = null; ex.picks = []; ex.nonce++; emit();
  });
}

export function renderSpellingView(container) {
  const { tr, lbl, dispSem, dispUnit, isEn } = createI18n(() => state.lang);
  const allItems = state.vocabByLevel[state.level] || [];

  if (state.loadingVocab && !allItems.length) {
    container.innerHTML = `<div class="card empty-state">${tr('載入單字庫中…', 'Loading vocabulary…')}</div>`;
    return;
  }

  const sp = state.spell;

  container.innerHTML = `
    <div style="margin-bottom:14px;">
      <div class="segmented" role="tablist">
        ${GAME_MODES.map((m, idx) => `
          <button type="button" class="seg-btn ${sp.modeIdx === idx ? 'active' : ''}" data-smode="${idx}">${esc(lbl(m))}</button>
        `).join('')}
      </div>
    </div>
    <div id="spell-body"></div>
  `;

  container.querySelectorAll('[data-smode]').forEach((b) => {
    b.addEventListener('click', () => {
      sp.modeIdx = Number(b.getAttribute('data-smode'));
      sp.sig = '';
      if (sp.modeIdx === 2) ensureLevelPassages(state.level);
      emit();
    });
  });

  const body = container.querySelector('#spell-body');
  if (sp.modeIdx === 2) {
    renderExpertCloze(body, allItems);
    return;
  }

  if (!allItems.length) {
    body.innerHTML = `<div class="card empty-state">${tr('目前沒有足夠的單字可進行拼字挑戰。', 'No words available for spelling.')}</div>`;
    return;
  }

  const isAdv = sp.modeIdx === 1;
  const { sems, unitsBySem } = getHierarchy(allItems);
  const { semCounts, unitCounts } = countByScope(allItems);
  const semOpts = [ALL_SEM, ...sems];
  if (!semOpts.includes(sp.sem)) { sp.sem = ALL_SEM; sp.unit = ALL_UNIT; }
  const unitOpts = sp.sem === ALL_SEM ? [ALL_UNIT] : [ALL_UNIT, ...(unitsBySem[sp.sem] || [])];
  if (!unitOpts.includes(sp.unit)) sp.unit = ALL_UNIT;

  const scopedRaw = filterByScope(allItems, sp.sem, sp.unit);
  const scoped = isAdv ? scopedRaw.filter((it) => String(it.advanced_sentence || '').trim()) : scopedRaw;

  const sig = `${state.level}|${sp.modeIdx}|${sp.sem}|${sp.unit}|${scoped.length}`;
  if (sp.sig !== sig) {
    sp.sig = sig;
    sp.seed = Math.floor(Math.random() * 900000) + 100000;
    // Deduplicate by lowercase word & merge definitions
    const byWord = new Map();
    for (const it of scoped) {
      const wl = it.word.trim().toLowerCase();
      if (!byWord.has(wl)) {
        byWord.set(wl, { ...it, _defs: [], _allRows: [] });
      }
      const entry = byWord.get(wl);
      if (it.definition) entry._defs.push(`${it.part_of_speech} ${it.definition}`.trim());
      entry._allRows.push(it);
    }
    const dedup = [...byWord.values()].map((e) => ({ ...e, definition: e._defs.join('；') }));
    sp.queue = seededShuffle(dedup, sp.seed);
    sp.idx = 0;
    sp.wrong = [];
    sp.finished = false;
    sp.isRetry = false;
    sp.feedback = null;
  }

  const controlsHtml = `
    <div class="controls-grid">
      <div class="field">
        <label class="field-label" for="sp-sem">${tr('學期 / 篇章', 'Term / Topic')}</label>
        <select id="sp-sem" class="select">
          ${semOpts.map((s) => `<option value="${esc(s)}" ${s === sp.sem ? 'selected' : ''}>${esc(dispSem(s))} (${s === ALL_SEM ? allItems.length : (semCounts[s] || 0)})</option>`).join('')}
        </select>
      </div>
      <div class="field">
        <label class="field-label" for="sp-unit">${tr('單元 / 課次', 'Unit / Lesson')}</label>
        <select id="sp-unit" class="select" ${sp.sem === ALL_SEM ? 'disabled' : ''}>
          ${unitOpts.map((u) => `<option value="${esc(u)}" ${u === sp.unit ? 'selected' : ''}>${esc(dispUnit(u))} (${u === ALL_UNIT ? (sp.sem === ALL_SEM ? allItems.length : (semCounts[sp.sem] || 0)) : (unitCounts[`${sp.sem}|${u}`] || 0)})</option>`).join('')}
        </select>
      </div>
    </div>
  `;

  if (!sp.queue.length) {
    body.innerHTML = controlsHtml + `<div class="card empty-state">${isAdv ? tr('此範圍尚無英文釋義單字，請改用標準模式。', 'No words with English definitions in this scope.') : tr('這個範圍沒有單字。', 'No words in this scope.')}</div>`;
    bindScope(body, sp);
    return;
  }

  if (sp.idx >= sp.queue.length) sp.finished = true;

  if (sp.finished) {
    const total = sp.queue.length;
    const okCount = total - sp.wrong.length;
    body.innerHTML = controlsHtml + `
      <div class="card" style="text-align:center;">
        <h2 style="margin:0 0 8px;">🎉 ${tr('測驗圓滿結束！', 'Quiz Complete!')}</h2>
        <div class="stat-val" style="font-size:36px; margin:12px 0;">${okCount} / ${total}</div>
        ${sp.wrong.length ? `
          <div class="panel-inset" style="text-align:left; margin:16px 0;">
            <div style="font-weight:700; margin-bottom:8px; color:var(--bad);">${tr('答錯的單字：', 'Missed Words:')}</div>
            ${sp.wrong.map((w) => `<div style="padding:4px 0;"><code style="color:var(--acc);font-weight:700;">${esc(w.word)}</code>　${esc(w.definition)}</div>`).join('')}
          </div>
          <button type="button" class="btn btn-primary btn-lg btn-block" id="sp-retry-wrong" style="margin-bottom:10px;">
            🔁 ${tr(`只重考答錯的 ${sp.wrong.length} 題`, `Retry ${sp.wrong.length} Missed Words`)}
          </button>
        ` : `<p style="color:var(--ok); font-weight:700;">${tr('太強了！全部拼對！', 'Perfect score!')}</p>`}
        <button type="button" class="btn btn-block" id="sp-restart">${tr('重新挑戰本範圍', 'Restart This Scope')}</button>
      </div>
    `;
    bindScope(body, sp);
    body.querySelector('#sp-retry-wrong')?.addEventListener('click', () => {
      sp.queue = seededShuffle(sp.wrong, Date.now());
      sp.wrong = []; sp.idx = 0; sp.finished = false; sp.isRetry = true; sp.feedback = null;
      emit();
    });
    body.querySelector('#sp-restart')?.addEventListener('click', () => {
      sp.sig = ''; emit();
    });
    return;
  }

  const item = sp.queue[sp.idx];
  const pct = Math.round((sp.idx / sp.queue.length) * 100);
  const promptSpeak = isAdv ? maskWord(item.advanced_sentence, item.word, 'blank') : item.word;

  body.innerHTML = controlsHtml + `
    <div class="card">
      <div class="prog-wrap">
        <div class="prog-head">
          <span>${tr(`第 ${sp.idx + 1} / ${sp.queue.length} 題`, `Question ${sp.idx + 1} / ${sp.queue.length}`)} ${sp.isRetry ? `<span class="pill pill-warn">${tr('錯題重考', 'Retry')}</span>` : ''}</span>
          <span class="mono">${pct}%</span>
        </div>
        <div class="prog-track"><div class="prog-fill" style="width:${pct}%"></div></div>
      </div>

      <div class="spell-prompt">
        ${isAdv ? `
          <div style="font-size:12px; color:var(--muted); margin-bottom:6px;">${tr('聽／讀英文釋義，拼出單字', 'Spell the word from its English definition')}</div>
          <div style="font-size:17px; font-weight:600; color:var(--text);">${esc(maskWord(item.advanced_sentence, item.word))}</div>
        ` : `
          <div style="font-size:12px; color:var(--muted); margin-bottom:6px;">${isEn() ? 'Listen & spell the word' : '聽發音與釋義，拼出正確單字'}</div>
          <div style="font-size:21px; font-weight:700; color:var(--text);">${esc(item.definition || tr('(尚無中文釋義)', '(No hint)'))}</div>
        `}
        <div class="fc-audio-row">
          <button type="button" class="btn btn-sm" id="sp-say">🔊 ${tr('播放發音', 'Play Audio')}</button>
          <button type="button" class="btn btn-sm" id="sp-say-slow">🐢 ${tr('慢速', 'Slow')}</button>
        </div>
      </div>

      <div class="spell-hint">${esc(hintText(item.word))}</div>

      ${sp.feedback ? `
        <div class="feedback-banner ${sp.feedback.ok ? 'ok' : 'bad'}">
          <div style="font-weight:700; font-size:15.5px;">${sp.feedback.msg}</div>
          ${sp.feedback.diffHtml || ''}
        </div>
        <button type="button" class="btn btn-primary btn-lg btn-block" id="sp-next" style="margin-top:14px;">
          ${tr('下一題 › (按 Enter)', 'Next › (Press Enter)')}
        </button>
      ` : `
        <form id="sp-form" class="spell-form">
          <input id="sp-input" type="text" class="input" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" enterkeyhint="go"
            placeholder="${tr('輸入英文拼字…', 'Type your spelling…')}" autofocus />
          <button type="submit" class="btn btn-primary btn-lg">${tr('送出', 'Check')}</button>
        </form>
      `}
    </div>
  `;

  bindScope(body, sp);
  body.querySelector('#sp-say')?.addEventListener('click', () => speakText(promptSpeak, { rate: 0.92 }));
  body.querySelector('#sp-say-slow')?.addEventListener('click', () => speakText(promptSpeak, { rate: 0.65 }));

  const goNext = () => {
    sp.feedback = null;
    sp.idx++;
    if (sp.idx >= sp.queue.length) sp.finished = true;
    recordProgress('g', { lv: state.level, m: sp.modeIdx, s: sp.sem, u: sp.unit, i: sp.idx, fin: sp.finished ? 1 : 0 });
    emit();
  };

  body.querySelector('#sp-next')?.addEventListener('click', goNext);
  if (sp.feedback) {
    body.querySelector('#sp-next')?.focus();
  } else {
    body.querySelector('#sp-input')?.focus();
  }

  body.querySelector('#sp-form')?.addEventListener('submit', (e) => {
    e.preventDefault();
    const userAns = body.querySelector('#sp-input')?.value || '';
    const isCorrect = normAnswer(userAns) === normAnswer(item.word);
    const rows = item._allRows || [item];
    if (isCorrect) {
      playChime('good');
      for (const r of rows) {
        setStage(state.level, r.word, r.part_of_speech, Math.min(getStage(state.level, r.word, r.part_of_speech) + 1, 5));
      }
      sp.feedback = {
        ok: true,
        msg: tr(`✓ 答對了！就是 ${item.word}（熟練度 +1 ★）`, `✓ Correct! It's "${item.word}" (+1 ★)`),
      };
    } else {
      playChime('bad');
      sp.wrong.push(item);
      for (const r of rows) setStage(state.level, r.word, r.part_of_speech, 0);
      sp.feedback = {
        ok: false,
        msg: tr(`✗ 答錯囉！正確答案是：${item.word}`, `✗ Not quite! Correct answer: "${item.word}"`),
        diffHtml: spellingDiffHtml(userAns, item.word),
      };
    }
    emit();
  });
}

function bindScope(body, sp) {
  body.querySelector('#sp-sem')?.addEventListener('change', (e) => {
    sp.sem = e.target.value; sp.unit = ALL_UNIT; sp.sig = ''; emit();
  });
  body.querySelector('#sp-unit')?.addEventListener('change', (e) => {
    sp.unit = e.target.value; sp.sig = ''; emit();
  });
}
