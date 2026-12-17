import { ALL_SEM, ALL_UNIT, FLASH_ORDERS } from '../config.js';
import { createI18n } from '../lib/i18n.js';
import { playChime, speakText } from '../lib/speech.js';
import { emit, getStage, recordProgress, setStage, showToast, state } from '../lib/store.js';
import {
  buildFlashQueue,
  countByScope,
  esc,
  filterByScope,
  getHierarchy,
  srsKey,
  stageStars,
} from '../lib/utils.js';

export function renderFlashcardsView(container) {
  const { tr, lbl, dispSem, dispUnit, isEn } = createI18n(() => state.lang);
  const allItems = state.vocabByLevel[state.level] || [];

  if (state.loadingVocab && !allItems.length) {
    container.innerHTML = `<div class="card empty-state">${tr('載入單字庫中…', 'Loading vocabulary…')}</div>`;
    return;
  }
  if (!allItems.length) {
    container.innerHTML = `<div class="card empty-state">${tr('這個級別還沒有單字，請維護者到「新增單字」匯入。', 'No words in this level yet.')}</div>`;
    return;
  }

  const fc = state.flash;
  const { sems, unitsBySem } = getHierarchy(allItems);
  const { semCounts, unitCounts } = countByScope(allItems);
  const semOpts = [ALL_SEM, ...sems];
  if (!semOpts.includes(fc.sem)) { fc.sem = ALL_SEM; fc.unit = ALL_UNIT; }
  const unitOpts = fc.sem === ALL_SEM ? [ALL_UNIT] : [ALL_UNIT, ...(unitsBySem[fc.sem] || [])];
  if (!unitOpts.includes(fc.unit)) fc.unit = ALL_UNIT;

  const scoped = filterByScope(allItems, fc.sem, fc.unit);
  const sig = `${state.level}|${fc.sem}|${fc.unit}|${fc.order}|${scoped.length}`;
  if (fc.sig !== sig) {
    fc.sig = sig;
    fc.seed = Math.floor(Math.random() * 900000) + 100000;
    fc.queue = buildFlashQueue(scoped, fc.order, fc.seed, (w, p) => getStage(state.level, w, p));
    fc.idx = 0;
    fc.flipped = !fc.hideAnswer;
  }

  const queue = fc.queue;
  const total = queue.length;
  const curIdx = total ? ((fc.idx % total) + total) % total : 0;
  const row = queue[curIdx];

  const uniqueMap = new Map();
  for (const r of queue) {
    uniqueMap.set(srsKey(r.word, r.part_of_speech), getStage(state.level, r.word, r.part_of_speech));
  }
  const mastered = [...uniqueMap.values()].filter((s) => s >= 4).length;
  const uniqueTotal = Math.max(1, uniqueMap.size);
  const pct = Math.round((mastered / uniqueTotal) * 100);

  const stage = row ? getStage(state.level, row.word, row.part_of_speech) : 0;
  const posDisp = row ? String(row.part_of_speech || '').trim().replace(/\.$/, '') : '';
  const showBack = !fc.hideAnswer || fc.flipped;

  container.innerHTML = `
    <div class="controls-grid">
      <div class="field">
        <label class="field-label" for="fc-sem">${tr('學期 / 篇章', 'Term / Topic')}</label>
        <select id="fc-sem" class="select">
          ${semOpts.map((s) => {
            const cnt = s === ALL_SEM ? allItems.length : (semCounts[s] || 0);
            return `<option value="${esc(s)}" ${s === fc.sem ? 'selected' : ''}>${esc(dispSem(s))} (${cnt})</option>`;
          }).join('')}
        </select>
      </div>
      <div class="field">
        <label class="field-label" for="fc-unit">${tr('單元 / 課次', 'Unit / Lesson')}</label>
        <select id="fc-unit" class="select" ${fc.sem === ALL_SEM ? 'disabled' : ''}>
          ${unitOpts.map((u) => {
            const cnt = u === ALL_UNIT ? (fc.sem === ALL_SEM ? allItems.length : (semCounts[fc.sem] || 0)) : (unitCounts[`${fc.sem}|${u}`] || 0);
            return `<option value="${esc(u)}" ${u === fc.unit ? 'selected' : ''}>${esc(dispUnit(u))} (${cnt})</option>`;
          }).join('')}
        </select>
      </div>
      <div class="field">
        <label class="field-label" for="fc-order">${tr('排列方式', 'Order')}</label>
        <select id="fc-order" class="select">
          ${FLASH_ORDERS.map((o) => `<option value="${esc(o)}" ${o === fc.order ? 'selected' : ''}>${esc(lbl(o))}</option>`).join('')}
        </select>
      </div>
      <div class="field" style="justify-content:flex-end;">
        <label class="check-row" style="min-height:42px;">
          <input id="fc-hide" type="checkbox" ${fc.hideAnswer ? 'checked' : ''} />
          <span>${tr('先藏答案（3D 翻卡）', 'Hide answer (3D flip)')}</span>
        </label>
      </div>
    </div>

    ${!row ? `<div class="card empty-state">${tr('這個範圍沒有單字。', 'No words in this scope.')}</div>` : `
      <div class="prog-wrap">
        <div class="prog-head">
          <span>${esc(state.user?.nickname || '')} · ${tr(`已熟練 (4★+) ${mastered} / ${uniqueTotal}`, `Mastered (4★+): ${mastered} / ${uniqueTotal}`)}</span>
          <span class="mono">${pct}%</span>
        </div>
        <div class="prog-track"><div class="prog-fill" style="width:${pct}%"></div></div>
      </div>

      <div class="fc-stage" id="fc-stage">
        <div class="fc-swipe-hint left" id="swipe-left">↺ ${tr('再練', 'Again')}</div>
        <div class="fc-swipe-hint right" id="swipe-right">✓ ${tr('記住了', 'Got it')}</div>

        <div class="fc-card-3d ${showBack ? 'is-flipped' : ''}" id="fc-card">
          <!-- Front Face -->
          <div class="fc-face fc-face-front">
            <div class="fc-meta">
              <span>No.${String(curIdx + 1).padStart(2, '0')} / ${String(total).padStart(2, '0')} ${row._retry ? `<span class="pill pill-warn">${tr('重背', 'Review')}</span>` : ''} ${row.unit_tag ? `· ${esc(row.unit_tag)}` : ''}</span>
              <span class="fc-stars" title="${tr(`熟練度 ${stage}/5`, `Mastery ${stage}/5`)}">${stageStars(stage)}</span>
            </div>

            <div class="fc-hero">
              <div class="fc-word">${esc(row.word)}${posDisp ? `<span class="fc-pos">${esc(posDisp)}.</span>` : ''}</div>
              ${row.phonetic ? `<div class="fc-phonetic">${esc(row.phonetic)}</div>` : ''}
              <div class="fc-audio-row">
                <button type="button" class="btn btn-sm" data-say="${esc(row.word)}" data-rate="0.92">🔊 ${tr('美式發音', 'Speak')}</button>
                <button type="button" class="btn btn-sm" data-say="${esc(row.word)}" data-rate="0.65">🐢 ${tr('慢速', 'Slow')}</button>
              </div>
            </div>

            <div class="fc-tap-tip">${tr('點擊卡片或按空白鍵翻面 · 手機可左右滑動判定', 'Tap card or press Space to flip · Swipe left/right on mobile')}</div>
          </div>

          <!-- Back Face -->
          <div class="fc-face fc-face-back">
            <div class="fc-meta">
              <span>No.${String(curIdx + 1).padStart(2, '0')} / ${String(total).padStart(2, '0')} · <b>${esc(row.word)}</b> ${posDisp ? `<span style="color:var(--acc)">${esc(posDisp)}.</span>` : ''}</span>
              <span class="fc-stars">${stageStars(stage)}</span>
            </div>

            <div class="fc-details">
              ${isEn() && row.advanced_sentence ? `
                <div class="fc-def-main">${esc(row.advanced_sentence)}</div>
                ${row.definition ? `<div class="fc-line"><span class="fc-tag">ZH</span><span>${esc(row.definition)}</span></div>` : ''}
              ` : `
                <div class="fc-def-main">${esc(row.definition || tr('(尚無釋義)', '(No definition)'))}</div>
                ${row.advanced_sentence ? `<div class="fc-line"><span class="fc-tag">${tr('英釋', 'Def.')}</span><span>${esc(row.advanced_sentence)}</span></div>` : ''}
              `}
              ${row.basic_sentence ? `
                <div class="fc-line">
                  <span class="fc-tag">${tr('例句', 'Ex.')}</span>
                  <span>${esc(row.basic_sentence)}</span>
                  <button type="button" class="btn btn-sm btn-ghost" style="min-height:28px;padding:0 7px;" data-say="${esc(row.basic_sentence)}" data-rate="0.9">🔊</button>
                </div>
              ` : ''}
              ${row.collocations ? `
                <div class="fc-line"><span class="fc-tag">${tr('搭配', 'Colloc.')}</span><span>${esc(row.collocations)}</span></div>
              ` : ''}
            </div>

            <div class="fc-audio-row" style="margin-top:14px;">
              <button type="button" class="btn btn-sm" data-say="${esc(row.word)}" data-rate="0.92">🔊 ${tr('單字發音', 'Word')}</button>
              ${row.basic_sentence ? `<button type="button" class="btn btn-sm" data-say="${esc(row.basic_sentence)}" data-rate="0.9">🎧 ${tr('聽例句', 'Sentence')}</button>` : ''}
            </div>
          </div>
        </div>
      </div>

      <div class="action-grid-2" style="margin-bottom:10px;">
        <button type="button" class="btn btn-lg btn-bad" id="fc-forget">↺ ${tr('還沒熟，待會再背', 'Practice Again')}</button>
        <button type="button" class="btn btn-lg btn-ok" id="fc-know">✓ ${tr('記住了 (+1 ★)', 'Got It (+1 ★)')}</button>
      </div>
      <div class="action-grid-2">
        <button type="button" class="btn" id="fc-prev">‹ ${tr('上一張', 'Previous')}</button>
        <button type="button" class="btn" id="fc-next">${tr('下一張', 'Next')} ›</button>
      </div>

      <div class="footer-bar">
        <span>${tr('快捷鍵：', 'Shortcuts: ')}<span class="kbd">Space</span> ${tr('翻面', 'Flip')} · <span class="kbd">R</span> ${tr('發音', 'Speak')} · <span class="kbd">1</span> ${tr('再練', 'Again')} · <span class="kbd">2</span> ${tr('記住了', 'Know')} · <span class="kbd">←/→</span> ${tr('換卡', 'Nav')}</span>
      </div>
    `}
  `;

  // Filters
  container.querySelector('#fc-sem')?.addEventListener('change', (e) => {
    fc.sem = e.target.value; fc.unit = ALL_UNIT; fc.sig = ''; emit();
  });
  container.querySelector('#fc-unit')?.addEventListener('change', (e) => {
    fc.unit = e.target.value; fc.sig = ''; emit();
  });
  container.querySelector('#fc-order')?.addEventListener('change', (e) => {
    fc.order = e.target.value; fc.sig = ''; emit();
  });
  container.querySelector('#fc-hide')?.addEventListener('change', (e) => {
    fc.hideAnswer = e.target.checked;
    fc.flipped = !fc.hideAnswer;
    emit();
  });

  if (!row) return;

  // Audio buttons (stopPropagation so they don't flip the card)
  container.querySelectorAll('[data-say]').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      speakText(btn.getAttribute('data-say'), { rate: parseFloat(btn.getAttribute('data-rate')) || 0.92 });
    });
  });

  const move = (step) => {
    fc.idx = ((fc.idx + step) % total + total) % total;
    fc.flipped = !fc.hideAnswer;
    recordProgress('f', { lv: state.level, s: fc.sem, u: fc.unit, i: fc.idx });
    emit();
  };

  const mark = (know) => {
    const nextStage = know ? Math.min(stage + 1, 5) : 0;
    setStage(state.level, row.word, row.part_of_speech, nextStage);
    playChime(know ? 'good' : 'tap');
    if (!know && queue.length > 1 && queue.length < scoped.length * 2) {
      const insertAt = Math.min(curIdx + 4, queue.length);
      queue.splice(insertAt, 0, { ...row, _retry: true });
      showToast(tr('已排入 4 張後再次複習', 'Scheduled for review in 4 cards'));
    }
    move(1);
  };

  container.querySelector('#fc-forget')?.addEventListener('click', () => mark(false));
  container.querySelector('#fc-know')?.addEventListener('click', () => mark(true));
  container.querySelector('#fc-prev')?.addEventListener('click', () => move(-1));
  container.querySelector('#fc-next')?.addEventListener('click', () => move(1));

  // 3D Flip + Touch/Pointer Swipe Gesture
  const card = container.querySelector('#fc-card');
  const hintL = container.querySelector('#swipe-left');
  const hintR = container.querySelector('#swipe-right');
  let startX = 0, startY = 0, dx = 0, dragging = false, moved = false;

  card?.addEventListener('pointerdown', (e) => {
    if (e.target.closest('button')) return;
    startX = e.clientX; startY = e.clientY; dx = 0; dragging = true; moved = false;
    card.classList.add('is-dragging');
  });
  card?.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    const cx = e.clientX - startX;
    const cy = e.clientY - startY;
    if (!moved && Math.abs(cy) > Math.abs(cx) && Math.abs(cy) > 12) {
      dragging = false; card.classList.remove('is-dragging'); return;
    }
    if (Math.abs(cx) > 10) moved = true;
    dx = cx;
    const baseRot = showBack ? 180 : 0;
    card.style.transform = `translateX(${dx}px) rotate(${dx * 0.04}deg) rotateY(${baseRot}deg)`;
    const prog = Math.min(1, Math.abs(dx) / 90);
    if (dx > 20) { hintR.style.opacity = String(prog); hintL.style.opacity = '0'; }
    else if (dx < -20) { hintL.style.opacity = String(prog); hintR.style.opacity = '0'; }
    else { hintL.style.opacity = '0'; hintR.style.opacity = '0'; }
  });
  const endDrag = () => {
    if (!dragging) return;
    dragging = false;
    card.classList.remove('is-dragging');
    card.style.transform = '';
    hintL.style.opacity = '0';
    hintR.style.opacity = '0';
    if (dx > 90) { mark(true); return; }
    if (dx < -90) { mark(false); return; }
    if (!moved && fc.hideAnswer) {
      fc.flipped = !fc.flipped;
      card.classList.toggle('is-flipped', fc.flipped);
    }
  };
  card?.addEventListener('pointerup', endDrag);
  card?.addEventListener('pointercancel', endDrag);

  // Expose keyboard hooks for main.js
  container.__kb = {
    flip: () => { if (fc.hideAnswer) { fc.flipped = !fc.flipped; card?.classList.toggle('is-flipped', fc.flipped); } },
    speak: () => speakText(row.word, { rate: 0.92 }),
    forget: () => mark(false),
    know: () => mark(true),
    prev: () => move(-1),
    next: () => move(1),
  };
}
