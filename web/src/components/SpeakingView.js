import { ALL_SEM, ALL_UNIT, FLASH_ORDERS, MAX_LISTEN_SEC, SPEAK_ACCENTS, SPEAK_MODES } from '../config.js';
import { createI18n } from '../lib/i18n.js';
import {
  createSpeakingSession,
  isSpeechRecognitionSupported,
  speakText,
  stopSpeaking,
} from '../lib/speech.js';
import { emit, getStage, recordProgress, setStage, showToast, state } from '../lib/store.js';
import {
  buildFlashQueue,
  cleanSpeakTarget,
  countByScope,
  esc,
  filterByScope,
  getHierarchy,
  highlightWordHtml,
  stageStars,
} from '../lib/utils.js';

let activeSession = null;
let sessionStats = { count: 0, totalScore: 0, streak: 0 };
let lastCardId = '';
let lastResult = null;
let isListening = false;
let remainSec = MAX_LISTEN_SEC;
let liveTranscript = '';

export function teardownSpeaking() {
  if (activeSession) {
    activeSession.abort();
    activeSession = null;
  }
  stopSpeaking();
  isListening = false;
  remainSec = MAX_LISTEN_SEC;
  liveTranscript = '';
}

function gradeMeta(score, tr) {
  if (score >= 95) return { cls: 'high', title: tr('🏆 S 級 · 母語級發音！', '🏆 Grade S · Native-Like!') };
  if (score >= 85) return { cls: 'high', title: tr('🌟 A 級 · 非常標準！', '🌟 Grade A · Excellent!') };
  if (score >= 70) return { cls: 'mid', title: tr('👍 B 級 · 很不錯，再微調一下', '👍 Grade B · Great Job!') };
  if (score >= 50) return { cls: 'mid', title: tr('💪 C 級 · 再聽一次慢慢跟讀', '💪 Grade C · Keep Practicing') };
  return { cls: 'low', title: tr('🎧 D 級 · 先聽慢速示範再念一次', '🎧 Grade D · Try Slow Mode First') };
}

export function renderSpeakingView(container) {
  const { tr, lbl, dispSem, dispUnit, isEn } = createI18n(() => state.lang);
  const allItems = state.vocabByLevel[state.level] || [];
  const sk = state.speak;

  // Build target card
  let row = null;
  let total = 0;
  let curIdx = 0;
  let targetText = '';
  let targetVariants = [];
  let cardId = '';

  const isFree = sk.mode === '自由練習';
  const isSent = sk.mode === '例句跟讀';

  const { sems, unitsBySem } = getHierarchy(allItems);
  const { semCounts, unitCounts } = countByScope(allItems);
  const semOpts = [ALL_SEM, ...sems];
  if (!semOpts.includes(sk.sem)) { sk.sem = ALL_SEM; sk.unit = ALL_UNIT; }
  const unitOpts = sk.sem === ALL_SEM ? [ALL_UNIT] : [ALL_UNIT, ...(unitsBySem[sk.sem] || [])];
  if (!unitOpts.includes(sk.unit)) sk.unit = ALL_UNIT;

  if (isFree) {
    const cleaned = cleanSpeakTarget(sk.customText || 'Practice makes perfect, and every small step counts.', true);
    targetText = cleaned.text;
    targetVariants = cleaned.variants;
    cardId = `free|${targetText}`;
  } else {
    const scopedRaw = filterByScope(allItems, sk.sem, sk.unit);
    const scoped = isSent ? scopedRaw.filter((it) => String(it.basic_sentence || '').trim()) : scopedRaw;
    const sig = `${state.level}|${sk.mode}|${sk.sem}|${sk.unit}|${sk.order}|${scoped.length}`;
    if (sk.sig !== sig) {
      sk.sig = sig;
      sk.seed = Math.floor(Math.random() * 900000) + 100000;
      sk.queue = buildFlashQueue(scoped, sk.order, sk.seed, (w, p) => getStage(state.level, w, p));
      sk.idx = 0;
    }
    total = sk.queue.length;
    curIdx = total ? ((sk.idx % total) + total) % total : 0;
    row = sk.queue[curIdx] || null;
    if (row) {
      const cleaned = cleanSpeakTarget(isSent ? row.basic_sentence : row.word, isSent);
      targetText = cleaned.text;
      targetVariants = cleaned.variants;
      cardId = `${state.level}|${sk.mode}|${row.id}|${targetText}`;
    }
  }

  // Reset stale result & mic if card changed
  if (cardId !== lastCardId) {
    teardownSpeaking();
    lastResult = null;
    lastCardId = cardId;
  }

  const stage = row ? getStage(state.level, row.word, row.part_of_speech) : 0;
  const posDisp = row ? String(row.part_of_speech || '').trim().replace(/\.$/, '') : '';
  const avgScore = sessionStats.count ? Math.round(sessionStats.totalScore / sessionStats.count) : 0;

  const R = 42;
  const CIRC = 2 * Math.PI * R;
  const dashOffset = CIRC * (1 - remainSec / MAX_LISTEN_SEC);

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:14px;">
      <div class="segmented" role="tablist">
        ${SPEAK_MODES.map((m) => `
          <button type="button" class="seg-btn ${sk.mode === m ? 'active' : ''}" data-spkmode="${esc(m)}">${esc(lbl(m))}</button>
        `).join('')}
      </div>
      <div class="segmented">
        ${SPEAK_ACCENTS.map((ac) => `
          <button type="button" class="seg-btn ${sk.accent === ac.lang ? 'active' : ''}" data-accent="${ac.lang}">${isEn() ? ac.en : ac.zh}</button>
        `).join('')}
      </div>
    </div>

    ${isFree ? `
      <div class="card" style="margin-bottom:14px;">
        <label class="field-label" for="spk-free-in">${tr('輸入任何想練念的英文單字或句子：', 'Type any English word or sentence to practice:')}</label>
        <div style="display:flex; gap:8px; margin-top:6px;">
          <input id="spk-free-in" type="text" class="input" value="${esc(sk.customText || 'Practice makes perfect, and every small step counts.')}" />
          <button type="button" class="btn btn-primary" id="spk-free-apply">${tr('套用', 'Set')}</button>
        </div>
      </div>
    ` : `
      <div class="controls-grid">
        <div class="field">
          <label class="field-label" for="sk-sem">${tr('學期 / 篇章', 'Term / Topic')}</label>
          <select id="sk-sem" class="select">
            ${semOpts.map((s) => `<option value="${esc(s)}" ${s === sk.sem ? 'selected' : ''}>${esc(dispSem(s))} (${s === ALL_SEM ? allItems.length : (semCounts[s] || 0)})</option>`).join('')}
          </select>
        </div>
        <div class="field">
          <label class="field-label" for="sk-unit">${tr('單元 / 課次', 'Unit / Lesson')}</label>
          <select id="sk-unit" class="select" ${sk.sem === ALL_SEM ? 'disabled' : ''}>
            ${unitOpts.map((u) => `<option value="${esc(u)}" ${u === sk.unit ? 'selected' : ''}>${esc(dispUnit(u))} (${u === ALL_UNIT ? (sk.sem === ALL_SEM ? allItems.length : (semCounts[sk.sem] || 0)) : (unitCounts[`${sk.sem}|${u}`] || 0)})</option>`).join('')}
          </select>
        </div>
        <div class="field">
          <label class="field-label" for="sk-order">${tr('出題順序', 'Order')}</label>
          <select id="sk-order" class="select">
            ${FLASH_ORDERS.map((o) => `<option value="${esc(o)}" ${o === sk.order ? 'selected' : ''}>${esc(lbl(o))}</option>`).join('')}
          </select>
        </div>
        <div class="field" style="justify-content:flex-end;">
          <label class="check-row" style="min-height:42px;">
            <input id="sk-hidedef" type="checkbox" ${sk.hideDef ? 'checked' : ''} />
            <span>${tr('隱藏中文釋義', 'Hide translation')}</span>
          </label>
        </div>
      </div>
    `}

    ${!targetText ? `<div class="card empty-state">${tr('這個範圍沒有可練習的題目。', 'No items in this selection.')}</div>` : `
      <div class="card">
        <div class="fc-meta">
          <span>
            ${isFree ? tr('自由跟讀練習', 'Free Speaking Practice') : `No.${String(curIdx + 1).padStart(2, '0')} / ${String(total).padStart(2, '0')} ${row?.unit_tag ? `· ${esc(row.unit_tag)}` : ''}`}
          </span>
          <span style="display:flex; align-items:center; gap:8px;">
            ${sessionStats.count ? `<span class="pill pill-ok">${tr(`已練 ${sessionStats.count} 題 · 均分 ${avgScore}`, `${sessionStats.count} done · Avg ${avgScore}`)}</span>` : ''}
            ${!isFree ? `<span class="fc-stars">${stageStars(stage)}</span>` : ''}
          </span>
        </div>

        <div class="spk-target">
          ${isSent || isFree ? `
            <div class="spk-target-sent">${row ? highlightWordHtml(targetText, row.word) : esc(targetText)}</div>
            ${row && !sk.hideDef ? `<div style="margin-top:8px; font-size:14px; color:var(--muted);"><b>${esc(row.word)}</b> ${posDisp ? esc(posDisp) + '.' : ''} — ${esc(row.definition)}</div>` : ''}
          ` : `
            <div class="fc-word">${esc(row.word)}${posDisp ? `<span class="fc-pos">${esc(posDisp)}.</span>` : ''}</div>
            ${row.phonetic ? `<div class="fc-phonetic">${esc(row.phonetic)}</div>` : ''}
            ${!sk.hideDef && row.definition ? `<div style="margin-top:8px; font-size:16px; color:var(--text-2); font-weight:600;">${esc(row.definition)}</div>` : ''}
          `}
        </div>

        ${!isSpeechRecognitionSupported() ? `
          <div class="feedback-banner bad" style="margin-bottom:12px;">
            ${tr('⚠️ 目前瀏覽器不支援即時語音辨識，建議使用 Chrome、Edge 或 Safari 開啟本頁即可體驗「口說評分」（示範發音仍可收聽）。', '⚠️ Live speech recognition requires Chrome, Edge, or Safari (TTS playback still works).')}
          </div>
        ` : ''}

        <!-- Native 60s Speaking Studio with Ring + Live Equalizer -->
        <div class="spk-studio ${isListening ? 'is-live' : ''}" id="spk-studio">
          <div class="spk-ring-wrap ${isListening ? 'is-live' : ''}">
            <svg class="spk-ring-svg" viewBox="0 0 96 96">
              <circle class="spk-ring-bg" cx="48" cy="48" r="${R}" />
              <circle class="spk-ring-fg" id="spk-ring-fg" cx="48" cy="48" r="${R}" stroke-dasharray="${CIRC.toFixed(1)}" stroke-dashoffset="${dashOffset.toFixed(1)}" />
            </svg>
            <button type="button" class="spk-mic-core ${isListening ? 'is-live' : ''}" id="spk-mic-btn" aria-label="${isListening ? tr('說完了，馬上評分', 'Done — Score Now') : tr('開始錄音', 'Start Recording')}">
              ${isListening ? '⏹️' : '🎙️'}
            </button>
          </div>

          <div class="spk-bars" id="spk-bars" aria-hidden="true">
            ${Array.from({ length: 12 }, () => '<div class="spk-bar"></div>').join('')}
          </div>

          <div style="text-align:center; font-size:14px; font-weight:600;" id="spk-status">
            ${isListening
              ? tr(`🎙️ 正在聆聽中… 剩餘 ${remainSec} 秒（念完點紅色鈕或空白鍵立即評分，滿 1 分鐘自動顯示成績）`, `🎙️ Listening… ${remainSec}s left (tap stop or Space to score early, auto-scores at 60s)`)
              : tr('🎧 點「先聽一次 → 自動跟讀」，或點中央麥克風直接開念（最長 60 秒）', '🎧 Tap Listen & Repeat, or tap the mic to start (up to 60s)')}
          </div>

          <div class="fc-audio-row">
            <button type="button" class="btn btn-primary" id="spk-combo">🎧 ${tr('先聽一次 → 自動跟讀', 'Listen & Repeat')}</button>
            <button type="button" class="btn" id="spk-listen">🔊 ${tr('聽示範', 'Listen')}</button>
            <button type="button" class="btn" id="spk-slow">🐢 ${tr('慢速聽', 'Slow')}</button>
            ${isListening ? `<button type="button" class="btn btn-bad" id="spk-done-early">⏹️ ${tr(`說完了，馬上評分 (${remainSec}s)`, `Done — Score Now (${remainSec}s)`)}</button>` : ''}
          </div>

          ${isListening ? `
            <div class="spk-live-box">
              <div class="spk-live-lbl">${tr('🔴 即時收音辨識中（停頓思考不會中斷，有 1 分鐘可以慢慢念）', '🔴 Live Transcript (pauses won’t cut you off — up to 60s)')}</div>
              <div class="spk-live-txt" id="spk-live-txt">${esc(liveTranscript || tr('正在等你開口念…', 'Waiting for your voice…'))}</div>
            </div>
          ` : ''}
        </div>

        ${lastResult ? renderResultBox(lastResult, tr) : ''}
      </div>

      ${!isFree ? `
        <div class="action-grid-2" style="margin-top:12px;">
          <button type="button" class="btn btn-lg btn-bad" id="sk-again">↺ ${tr('放回再練', 'Practice Again')}</button>
          <button type="button" class="btn btn-lg btn-ok" id="sk-pass">✓ ${tr('念好了，過關 (+1 ★)', 'Passed (+1 ★)')}</button>
        </div>
        <div class="action-grid-2" style="margin-top:10px;">
          <button type="button" class="btn" id="sk-prev">‹ ${tr('上一題', 'Previous')}</button>
          <button type="button" class="btn" id="sk-next">${tr('下一題', 'Next')} ›</button>
        </div>
      ` : ''}

      <div class="footer-bar">
        <span>${tr('快捷鍵：', 'Shortcuts: ')}<span class="kbd">R</span> ${tr('聽示範', 'Listen')} · <span class="kbd">Space</span> ${tr('開麥／說完評分', 'Mic / Score')} · <span class="kbd">←/→</span> ${tr('換題', 'Nav')}</span>
      </div>
    `}
  `;

  // Mode / Accent / Filters
  container.querySelectorAll('[data-spkmode]').forEach((b) => {
    b.addEventListener('click', () => {
      teardownSpeaking();
      sk.mode = b.getAttribute('data-spkmode'); sk.sig = ''; lastResult = null; emit();
    });
  });
  container.querySelectorAll('[data-accent]').forEach((b) => {
    b.addEventListener('click', () => { sk.accent = b.getAttribute('data-accent'); emit(); });
  });
  container.querySelector('#sk-sem')?.addEventListener('change', (e) => {
    teardownSpeaking(); sk.sem = e.target.value; sk.unit = ALL_UNIT; sk.sig = ''; emit();
  });
  container.querySelector('#sk-unit')?.addEventListener('change', (e) => {
    teardownSpeaking(); sk.unit = e.target.value; sk.sig = ''; emit();
  });
  container.querySelector('#sk-order')?.addEventListener('change', (e) => {
    teardownSpeaking(); sk.order = e.target.value; sk.sig = ''; emit();
  });
  container.querySelector('#sk-hidedef')?.addEventListener('change', (e) => {
    sk.hideDef = e.target.checked; emit();
  });
  container.querySelector('#spk-free-apply')?.addEventListener('click', () => {
    sk.customText = container.querySelector('#spk-free-in')?.value.trim() || '';
    emit();
  });

  if (!targetText) return;

  const startRec = () => {
    if (isListening && activeSession) {
      activeSession.finishNow();
      return;
    }
    stopSpeaking();
    lastResult = null;
    isListening = true;
    remainSec = MAX_LISTEN_SEC;
    liveTranscript = '';
    emit();

    activeSession = createSpeakingSession({
      lang: sk.accent,
      variants: targetVariants,
      maxSec: MAX_LISTEN_SEC,
      onTick: (rem, maxS) => {
        remainSec = rem;
        const fg = container.querySelector('#spk-ring-fg');
        if (fg) fg.setAttribute('stroke-dashoffset', (CIRC * (1 - rem / maxS)).toFixed(1));
        const stEl = container.querySelector('#spk-status');
        if (stEl) {
          stEl.textContent = tr(
            `🎙️ 正在聆聽中… 剩餘 ${rem} 秒（念完點紅色鈕或空白鍵立即評分，滿 1 分鐘自動顯示成績）`,
            `🎙️ Listening… ${rem}s left (tap stop or Space to score early, auto-scores at 60s)`
          );
        }
        const earlyBtn = container.querySelector('#spk-done-early');
        if (earlyBtn) earlyBtn.textContent = `⏹️ ${tr(`說完了，馬上評分 (${rem}s)`, `Done — Score Now (${rem}s)`)}`;
      },
      onInterim: (tx) => {
        liveTranscript = tx;
        const el = container.querySelector('#spk-live-txt');
        if (el) el.textContent = tx || tr('正在等你開口念…', 'Waiting for your voice…');
      },
      onLevel: (bars) => {
        const els = container.querySelectorAll('#spk-bars .spk-bar');
        els.forEach((bar, i) => {
          bar.style.height = `${Math.round(5 + (bars[i] || 0.15) * 24)}px`;
        });
      },
      onStop: () => {
        isListening = false;
        activeSession = null;
      },
      onResult: (res) => {
        lastResult = res;
        sessionStats.count++;
        sessionStats.totalScore += res.score;
        sessionStats.streak = res.score >= 80 ? sessionStats.streak + 1 : 0;
        emit();
      },
      onError: (code) => {
        const map = {
          'not-allowed': tr('無法使用麥克風，請在瀏覽器允許麥克風權限。', 'Microphone permission denied.'),
          'service-not-allowed': tr('無法使用麥克風，請在瀏覽器允許麥克風權限。', 'Microphone permission denied.'),
          'audio-capture': tr('找不到麥克風裝置。', 'No microphone found.'),
          'network': tr('語音辨識需要網路連線。', 'Speech recognition requires internet.'),
          'no-voice': tr('這段時間內沒有偵測到聲音，請靠近麥克風再念一次。', 'No voice detected. Please speak aloud.'),
          'unsupported': tr('此瀏覽器不支援語音辨識，請使用 Chrome / Edge / Safari。', 'Unsupported browser. Use Chrome/Edge/Safari.'),
        };
        showToast(map[code] || tr('語音辨識發生錯誤，請再試一次。', 'Speech error. Please try again.'), 'bad');
        emit();
      },
    });
  };

  container.querySelector('#spk-mic-btn')?.addEventListener('click', startRec);
  container.querySelector('#spk-done-early')?.addEventListener('click', startRec);
  container.querySelector('#spk-listen')?.addEventListener('click', () => {
    if (isListening) teardownSpeaking();
    speakText(targetText, { lang: sk.accent, rate: 0.9 });
  });
  container.querySelector('#spk-slow')?.addEventListener('click', () => {
    if (isListening) teardownSpeaking();
    speakText(targetText, { lang: sk.accent, rate: 0.68 });
  });
  container.querySelector('#spk-combo')?.addEventListener('click', () => {
    if (isListening) teardownSpeaking();
    speakText(targetText, {
      lang: sk.accent,
      rate: 0.9,
      onEnd: () => { setTimeout(startRec, 240); },
      onError: () => startRec(),
    });
  });

  // Clickable pronunciation chips
  container.querySelectorAll('[data-chip-word]').forEach((chip) => {
    chip.addEventListener('click', () => {
      speakText(chip.getAttribute('data-chip-word'), { lang: sk.accent, rate: 0.85 });
    });
  });

  const move = (step) => {
    teardownSpeaking();
    sk.idx = ((sk.idx + step) % total + total) % total;
    recordProgress('s', { lv: state.level, i: sk.idx });
    emit();
  };

  if (!isFree && row) {
    container.querySelector('#sk-prev')?.addEventListener('click', () => move(-1));
    container.querySelector('#sk-next')?.addEventListener('click', () => move(1));
    container.querySelector('#sk-again')?.addEventListener('click', () => {
      setStage(state.level, row.word, row.part_of_speech, 0);
      move(1);
    });
    container.querySelector('#sk-pass')?.addEventListener('click', () => {
      setStage(state.level, row.word, row.part_of_speech, Math.min(stage + 1, 5));
      move(1);
    });
  }

  container.__kb = {
    speak: () => speakText(targetText, { lang: sk.accent, rate: 0.9 }),
    flip: () => startRec(),
    prev: () => { if (!isFree && total) move(-1); },
    next: () => { if (!isFree && total) move(1); },
  };
}

function renderResultBox(res, tr) {
  const g = gradeMeta(res.score, tr);
  return `
    <div class="spk-result">
      <div class="spk-score-row">
        <div class="spk-stamp ${g.cls}">
          <div class="spk-stamp-num">${res.score}</div>
          <div class="spk-stamp-unit">${tr('分', 'pts')}</div>
        </div>
        <div>
          <div style="font-size:17px; font-weight:800;">${g.title}</div>
          <div style="font-size:13px; color:var(--muted); margin-top:3px;">
            ${tr(`辨識內容：「${res.spoken}」`, `Heard: "${res.spoken}"`)} · ${res.okCount}/${res.total}
          </div>
        </div>
      </div>
      <div style="font-size:12px; color:var(--muted);">${tr('點擊任意單字可單獨重聽標準發音：', 'Tap any word to hear its pronunciation:')}</div>
      <div class="spk-chips">
        ${res.chips.map((c) => `
          <button type="button" class="spk-chip ${c.state}" data-chip-word="${esc(c.word)}" title="${c.heard ? `Heard: ${esc(c.heard)}` : ''}">
            ${c.state === 'ok' ? '✓ ' : c.state === 'close' ? '≈ ' : '✕ '}${esc(c.word)}
          </button>
        `).join('')}
      </div>
    </div>
  `;
}
