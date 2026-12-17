import { MAX_LISTEN_SEC } from '../config.js';

const SR = typeof window !== 'undefined'
  ? (window.SpeechRecognition || window.webkitSpeechRecognition || null)
  : null;

let audioCtx = null;

export function isSpeechRecognitionSupported() {
  return Boolean(SR);
}

export function playChime(kind = 'good') {
  try {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    if (!audioCtx) audioCtx = new AC();
    if (audioCtx.state === 'suspended') audioCtx.resume();
    const now = audioCtx.currentTime;
    const notes = kind === 'good' ? [523.25, 659.25, 783.99] : kind === 'tap' ? [620] : [330, 260];
    notes.forEach((freq, idx) => {
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, now + idx * 0.075);
      gain.gain.setValueAtTime(0.001, now + idx * 0.075);
      gain.gain.exponentialRampToValueAtTime(0.07, now + idx * 0.075 + 0.012);
      gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.075 + 0.095);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(now + idx * 0.075);
      osc.stop(now + idx * 0.075 + 0.11);
    });
  } catch {}
}

export function pickVoice(lang = 'en-US') {
  try {
    const voices = window.speechSynthesis?.getVoices?.() || [];
    if (!voices.length) return null;
    const want = String(lang).toLowerCase();
    const prefix = want.split('-')[0];
    const exact = voices.filter((v) => (v.lang || '').toLowerCase() === want);
    const pool = exact.length ? exact : voices.filter((v) => (v.lang || '').toLowerCase().startsWith(prefix));
    if (!pool.length) return null;
    const score = (v) => {
      const n = (v.name || '').toLowerCase();
      let s = 0;
      if (n.includes('natural') || n.includes('neural')) s += 5;
      if (n.includes('google')) s += 4;
      if (/samantha|daniel|karen|aria|jenny/.test(n)) s += 3;
      if (v.localService) s += 1;
      return s;
    };
    return pool.slice().sort((a, b) => score(b) - score(a))[0];
  } catch {
    return null;
  }
}

export function stopSpeaking() {
  try { window.speechSynthesis?.cancel(); } catch {}
}

export function speakText(text, { lang = 'en-US', rate = 0.92, onStart, onEnd, onError } = {}) {
  const clean = String(text || '').trim();
  if (!clean || !window.speechSynthesis) {
    onError?.('TTS unavailable');
    return;
  }
  stopSpeaking();
  const u = new SpeechSynthesisUtterance(clean);
  u.lang = lang;
  u.rate = rate;
  const v = pickVoice(lang);
  if (v) u.voice = v;
  let settled = false;
  const finish = (cb) => {
    if (settled) return;
    settled = true;
    clearTimeout(guard);
    cb?.();
  };
  u.onstart = () => onStart?.();
  u.onend = () => finish(onEnd);
  u.onerror = () => finish(() => onError?.('speech_error'));
  const estMs = Math.max(4500, Math.min(28000, clean.length * 145 / Math.max(0.5, rate)));
  const guard = setTimeout(() => finish(onEnd), estMs);
  setTimeout(() => {
    try { window.speechSynthesis.speak(u); } catch { finish(onError); }
  }, 45);
}

// ---------- Pronunciation Evaluation Engine ----------
const CONTRACTIONS = {
  "i'm": 'i am', "you're": 'you are', "he's": 'he is', "she's": 'she is', "it's": 'it is',
  "we're": 'we are', "they're": 'they are', "isn't": 'is not', "aren't": 'are not',
  "wasn't": 'was not', "weren't": 'were not', "don't": 'do not', "doesn't": 'does not',
  "didn't": 'did not', "won't": 'will not', "wouldn't": 'would not', "can't": 'can not',
  "cannot": 'can not', "couldn't": 'could not', "shouldn't": 'should not',
  "haven't": 'have not', "hasn't": 'has not', "hadn't": 'had not',
  "i've": 'i have', "you've": 'you have', "we've": 'we have', "they've": 'they have',
  "i'll": 'i will', "you'll": 'you will', "he'll": 'he will', "she'll": 'she will',
  "we'll": 'we will', "they'll": 'they will', "let's": 'let us', "that's": 'that is',
  "there's": 'there is', "what's": 'what is', "who's": 'who is',
};

function tokenize(text) {
  const s = String(text || '')
    .toLowerCase()
    .replace(/[\u2018\u2019\u02bc]/g, "'")
    .replace(/[-–—]/g, ' ')
    .replace(/[^a-z0-9'\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  if (!s) return [];
  const raw = s.split(' ');
  const out = [];
  for (const w of raw) {
    const t = w.replace(/^'+|'+$/g, '');
    if (!t) continue;
    if (CONTRACTIONS[t]) out.push(...CONTRACTIONS[t].split(' '));
    else out.push(t.replace(/'/g, ''));
  }
  return out;
}

function lev(a, b) {
  if (a === b) return 0;
  const m = a.length, n = b.length;
  if (!m) return n;
  if (!n) return m;
  let prev = Array.from({ length: n + 1 }, (_, j) => j);
  for (let i = 1; i <= m; i++) {
    const cur = [i];
    for (let j = 1; j <= n; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
    }
    prev = cur;
  }
  return prev[n];
}

function wordSim(a, b) {
  if (!a && !b) return 1;
  if (!a || !b) return 0;
  if (a === b) return 1;
  return Math.max(0, 1 - lev(a, b) / Math.max(a.length, b.length));
}

function evaluateOne(targetText, spokenText, confidence) {
  const exp = tokenize(targetText);
  const got = tokenize(spokenText);
  if (!exp.length) return { score: 0, chips: [], spoken: spokenText, okCount: 0, total: 0 };

  const m = exp.length, n = got.length;
  const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
  const bt = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));

  for (let i = 1; i <= m; i++) { dp[i][0] = i; bt[i][0] = 1; }
  for (let j = 1; j <= n; j++) { dp[0][j] = j * 0.55; bt[0][j] = 2; }
  for (let i = 1; i <= m; i++) {
    for (let j = 1; j <= n; j++) {
      const sim = wordSim(exp[i - 1], got[j - 1]);
      const subCost = sim >= 0.999 ? 0 : (sim >= 0.65 ? (1 - sim) * 0.85 : 1.05);
      const d = dp[i - 1][j - 1] + subCost;
      const u = dp[i - 1][j] + 1;
      const l = dp[i][j - 1] + 0.55;
      if (d <= u && d <= l) { dp[i][j] = d; bt[i][j] = 0; }
      else if (u <= l) { dp[i][j] = u; bt[i][j] = 1; }
      else { dp[i][j] = l; bt[i][j] = 2; }
    }
  }

  const chips = [];
  let i = m, j = n;
  while (i > 0 || j > 0) {
    const move = i > 0 && j > 0 ? bt[i][j] : (i > 0 ? 1 : 2);
    if (move === 0) {
      const sim = wordSim(exp[i - 1], got[j - 1]);
      const st = sim >= 0.999 ? 'ok' : (sim >= 0.68 ? 'close' : 'miss');
      chips.unshift({ word: exp[i - 1], heard: got[j - 1], state: st, sim });
      i--; j--;
    } else if (move === 1) {
      chips.unshift({ word: exp[i - 1], heard: '', state: 'miss', sim: 0 });
      i--;
    } else {
      j--;
    }
  }

  let simSum = 0;
  let okCount = 0;
  for (const c of chips) {
    simSum += c.state === 'ok' ? 1 : (c.state === 'close' ? c.sim * 0.9 : c.sim * 0.35);
    if (c.state === 'ok') okCount++;
  }
  const base = (simSum / exp.length) * 100;
  const extraPenalty = Math.max(0, got.length - exp.length - Math.ceil(exp.length * 0.25)) * 4;
  const conf = Number(confidence) || 0;
  const confAdj = conf > 0 ? (conf >= 0.88 ? 2 : (conf < 0.55 ? -4 : 0)) : 0;
  let score = Math.round(Math.max(0, Math.min(100, base - extraPenalty + confAdj)));
  if (okCount === exp.length && got.length === exp.length) {
    score = conf > 0 ? Math.max(96, Math.min(100, Math.round(95 + conf * 5))) : 100;
  }
  return { score, chips, spoken: spokenText, okCount, total: exp.length };
}

export function evaluateBest(variants, candidates) {
  let best = null;
  for (const v of variants) {
    for (const c of candidates) {
      if (!c.transcript) continue;
      const r = evaluateOne(v, c.transcript, c.confidence);
      if (!best || r.score > best.score) best = r;
    }
  }
  return best;
}

// ---------- 60-Second Continuous Speaking Session Controller + Mic Equalizer ----------
export function createSpeakingSession({
  lang = 'en-US',
  variants = [],
  maxSec = MAX_LISTEN_SEC,
  onTick,
  onInterim,
  onLevel,
  onResult,
  onError,
  onStop,
}) {
  let active = true;
  let finished = false;
  let rec = null;
  let listenTimer = null;
  let tickTimer = null;
  let restartTimer = null;
  let endAt = Date.now() + maxSec * 1000;

  const accumFinalSegs = [];
  const burstTexts = [];
  let curBurstSegs = [];
  let curInterim = '';

  // Optional Web Audio mic waveform meter
  let micStream = null;
  let analyser = null;
  let rafId = null;

  async function startMicMeter() {
    if (!onLevel || !navigator.mediaDevices?.getUserMedia) return;
    try {
      micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!active || finished) { stopMicMeter(); return; }
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!audioCtx) audioCtx = new AC();
      if (audioCtx.state === 'suspended') audioCtx.resume();
      const src = audioCtx.createMediaStreamSource(micStream);
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 64;
      src.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);
      const pump = () => {
        if (!active || finished) return;
        analyser.getByteFrequencyData(data);
        const bars = [];
        for (let b = 0; b < 12; b++) {
          const val = data[b + 1] || 0;
          bars.push(Math.max(0.12, Math.min(1, val / 190)));
        }
        onLevel(bars);
        rafId = requestAnimationFrame(pump);
      };
      pump();
    } catch {
      // Fall back quietly if getUserMedia is unavailable while SR runs
    }
  }

  function stopMicMeter() {
    if (rafId) { cancelAnimationFrame(rafId); rafId = null; }
    if (micStream) {
      micStream.getTracks().forEach((t) => { try { t.stop(); } catch {} });
      micStream = null;
    }
    analyser = null;
  }

  function clearTimers() {
    if (listenTimer) { clearTimeout(listenTimer); listenTimer = null; }
    if (tickTimer) { clearInterval(tickTimer); tickTimer = null; }
    if (restartTimer) { clearTimeout(restartTimer); restartTimer = null; }
  }

  function getRemainSec() {
    return Math.max(0, Math.ceil((endAt - Date.now()) / 1000));
  }

  function segsToText(segs) {
    return segs.map((alts) => alts[0].transcript).join(' ').trim();
  }

  function buildLiveText() {
    return [segsToText(accumFinalSegs), segsToText(curBurstSegs), curInterim].filter(Boolean).join(' ').trim();
  }

  function commitCurrentBurst() {
    const hasFinal = curBurstSegs.length > 0;
    if (hasFinal) accumFinalSegs.push(...curBurstSegs);
    if (curInterim) accumFinalSegs.push([{ transcript: curInterim, confidence: 0.85 }]);
    if (hasFinal || curInterim) {
      const bText = [hasFinal ? segsToText(curBurstSegs) : '', curInterim].filter(Boolean).join(' ').trim();
      const bConf = hasFinal
        ? curBurstSegs.reduce((acc, a) => acc + (a[0].confidence || 0), 0) / curBurstSegs.length
        : 0.85;
      if (bText) burstTexts.push({ transcript: bText, confidence: bConf });
    }
    curBurstSegs = [];
    curInterim = '';
  }

  function abort() {
    active = false;
    finished = true;
    clearTimers();
    stopMicMeter();
    if (rec) {
      const r = rec;
      rec = null;
      try { r.onstart = r.onresult = r.onerror = r.onend = null; r.abort(); } catch {}
    }
  }

  function finishNow() {
    if (finished) return;
    finished = true;
    active = false;
    clearTimers();
    stopMicMeter();
    if (rec) {
      const r = rec;
      rec = null;
      try { r.onstart = r.onresult = r.onerror = r.onend = null; r.stop(); } catch {}
    }
    commitCurrentBurst();

    const candidates = [];
    const seen = new Set();
    const addCand = (tx, cf) => {
      const clean = String(tx || '').trim();
      if (!clean || seen.has(clean.toLowerCase())) return;
      seen.add(clean.toLowerCase());
      candidates.push({ transcript: clean, confidence: cf || 0 });
    };

    if (accumFinalSegs.length === 1) {
      accumFinalSegs[0].forEach((c) => addCand(c.transcript, c.confidence));
    } else if (accumFinalSegs.length > 1) {
      const top1 = segsToText(accumFinalSegs);
      const avgConf = accumFinalSegs.reduce((acc, a) => acc + (a[0].confidence || 0), 0) / accumFinalSegs.length;
      addCand(top1, avgConf);
      for (let altIdx = 1; altIdx < 4; altIdx++) {
        const altStr = accumFinalSegs.map((a) => (a[altIdx] || a[0]).transcript).join(' ').trim();
        addCand(altStr, avgConf * 0.95);
      }
      for (let si = accumFinalSegs.length - 1; si >= Math.max(0, accumFinalSegs.length - 4); si--) {
        if (accumFinalSegs[si]?.[0]) addCand(accumFinalSegs[si][0].transcript, accumFinalSegs[si][0].confidence);
      }
      if (burstTexts.length > 1) {
        for (let bi = burstTexts.length - 1; bi >= Math.max(0, burstTexts.length - 4); bi--) {
          addCand(burstTexts[bi].transcript, burstTexts[bi].confidence);
        }
      }
    }

    onStop?.();
    if (candidates.length) {
      const res = evaluateBest(variants, candidates);
      if (res) {
        playChime(res.score >= 85 ? 'good' : 'tap');
        onResult?.(res);
      }
    } else {
      onError?.('no-voice');
    }
  }

  function spawnBurst() {
    if (!active || finished) return;
    if (getRemainSec() <= 0) { finishNow(); return; }
    curBurstSegs = [];
    curInterim = '';
    const r = new SR();
    r.lang = lang;
    r.interimResults = true;
    r.continuous = true;
    r.maxAlternatives = 5;

    r.onresult = (ev) => {
      if (!active || finished) return;
      const interimParts = [];
      curBurstSegs = [];
      for (let i = 0; i < ev.results.length; i++) {
        const item = ev.results[i];
        if (item.isFinal) {
          const alts = [];
          for (let a = 0; a < item.length; a++) {
            alts.push({ transcript: (item[a].transcript || '').trim(), confidence: item[a].confidence || 0 });
          }
          if (alts.length) curBurstSegs.push(alts);
        } else {
          interimParts.push((item[0].transcript || '').trim());
        }
      }
      curInterim = interimParts.join(' ').trim();
      onInterim?.(buildLiveText());
    };

    r.onerror = (ev) => {
      if (!active || finished) return;
      const code = ev?.error || '';
      if (code === 'no-speech' || code === 'aborted') return;
      abort();
      onStop?.();
      onError?.(code);
    };

    r.onend = () => {
      if (rec === r) rec = null;
      if (!active || finished) return;
      commitCurrentBurst();
      if (getRemainSec() > 0) {
        restartTimer = setTimeout(spawnBurst, 150);
      } else {
        finishNow();
      }
    };

    rec = r;
    try {
      r.start();
    } catch {
      if (accumFinalSegs.length) { finishNow(); return; }
      abort();
      onStop?.();
      onError?.('start-failed');
    }
  }

  if (!SR) {
    onError?.('unsupported');
    return { finishNow: () => {}, abort: () => {} };
  }

  endAt = Date.now() + maxSec * 1000;
  onTick?.(maxSec, maxSec);
  tickTimer = setInterval(() => {
    const rem = getRemainSec();
    onTick?.(rem, maxSec);
    if (rem <= 0) finishNow();
  }, 400);
  listenTimer = setTimeout(finishNow, maxSec * 1000);
  startMicMeter();
  spawnBurst();

  return { finishNow, abort };
}
