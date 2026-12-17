import { ALL_SEM, ALL_UNIT, LESSON_NO, LEVEL_TYPES, SEM_ORDER } from '../config.js';

export function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function srsKey(word, pos = '') {
  return `${String(word || '').trim().toLowerCase()}|${String(pos || '').trim().toLowerCase()}`;
}

export function parseStage(v) {
  const n = parseInt(v, 10);
  if (isNaN(n)) return 0;
  return Math.max(0, Math.min(5, n));
}

export function stageStars(stage) {
  const n = parseStage(stage);
  return '★'.repeat(n) + '☆'.repeat(5 - n);
}

export function normAnswer(s) {
  return String(s || '').trim().toLowerCase().replace(/\s+/g, ' ');
}

/** 輕量可重現亂數產生器（Mulberry32），用於可還原的洗牌與克漏字出題 */
export function makeRng(seedInput) {
  let h = 2166136261 >>> 0;
  const str = String(seedInput);
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  let a = h >>> 0;
  return function rand() {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function seededShuffle(arr, seed) {
  const out = arr.slice();
  const rng = makeRng(seed);
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    const tmp = out[i];
    out[i] = out[j];
    out[j] = tmp;
  }
  return out;
}

export function splitUnitTag(tag) {
  const s = String(tag || '').trim();
  if (!s) return { sem: '', unit: '' };
  if (s.includes(' > ')) {
    const idx = s.indexOf(' > ');
    return { sem: s.slice(0, idx).trim(), unit: s.slice(idx + 3).trim() };
  }
  return { sem: s, unit: '' };
}

export function parseLessonNumber(unitStr) {
  const s = String(unitStr || '').trim();
  if (LESSON_NO[s]) return LESSON_NO[s];
  const m = s.match(/(\d+)/);
  if (m) return parseInt(m[1], 10);
  return 9999;
}

export function semSortKey(sem) {
  const idx = SEM_ORDER.indexOf(sem);
  return idx >= 0 ? idx : 999;
}

export function getHierarchy(items) {
  const map = new Map();
  for (const it of items) {
    const { sem, unit } = splitUnitTag(it.unit_tag);
    if (!sem) continue;
    if (!map.has(sem)) map.set(sem, new Set());
    if (unit) map.get(sem).add(unit);
  }
  const sems = Array.from(map.keys()).sort((a, b) => {
    const d = semSortKey(a) - semSortKey(b);
    return d !== 0 ? d : a.localeCompare(b, 'zh-Hant');
  });
  const unitsBySem = {};
  for (const s of sems) {
    unitsBySem[s] = Array.from(map.get(s)).sort((a, b) => {
      const d = parseLessonNumber(a) - parseLessonNumber(b);
      return d !== 0 ? d : a.localeCompare(b, 'zh-Hant');
    });
  }
  return { sems, unitsBySem };
}

export function filterByScope(items, sem, unit) {
  if (!sem || sem === ALL_SEM) return items;
  return items.filter((it) => {
    const parsed = splitUnitTag(it.unit_tag);
    if (parsed.sem !== sem) return false;
    if (!unit || unit === ALL_UNIT) return true;
    return parsed.unit === unit;
  });
}

export function countByScope(items) {
  const semCounts = {};
  const unitCounts = {};
  for (const it of items) {
    const { sem, unit } = splitUnitTag(it.unit_tag);
    if (sem) {
      semCounts[sem] = (semCounts[sem] || 0) + 1;
      if (unit) {
        const k = `${sem}|${unit}`;
        unitCounts[k] = (unitCounts[k] || 0) + 1;
      }
    }
  }
  return { semCounts, unitCounts };
}

export function buildFlashQueue(items, orderMode, seed, getStage) {
  const list = items.map((it) => ({ ...it, _stage: getStage(it.word, it.part_of_speech) }));
  if (orderMode === '依編號順序') return list;
  const shuffled = seededShuffle(list, seed);
  if (orderMode === '不熟的優先') {
    shuffled.sort((a, b) => a._stage - b._stage);
  }
  return shuffled;
}

export function hintText(word) {
  return String(word || '').trim().split(/\s+/).map((p) => {
    if (p.length <= 2) return '_'.repeat(p.length);
    return `${p[0]}${'_'.repeat(p.length - 2)}${p[p.length - 1]}`;
  }).join('   ');
}

function escapeRegExp(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

export function wordVariantPattern(token) {
  const t = String(token || '').trim();
  const low = t.toLowerCase();
  const cands = [escapeRegExp(t)];
  if (low.length >= 3) {
    if (low.endsWith('y') && !'aeiou'.includes(low[low.length - 2])) {
      cands.push(escapeRegExp(t.slice(0, -1)) + 'i(?:es|ed|er|est)');
    } else if (low.endsWith('e')) {
      cands.push(escapeRegExp(t.slice(0, -1)) + '(?:ing|ed|es|er|est|s)');
    }
    cands.push(escapeRegExp(t) + '(?:s|es|ed|ing|er|est)');
  }
  return `(?:${cands.join('|')})`;
}

export function maskWord(text, word, repl = '______') {
  const s = String(text || '');
  const parts = (String(word || '').match(/[A-Za-z]+(?:'[A-Za-z]+)?/g) || []).filter((p) => p.length >= 2);
  if (!parts.length) return s;
  const re = new RegExp(`\\b${parts.map(wordVariantPattern).join('\\s+')}\\b`, 'gi');
  return s.replace(re, repl);
}

export function highlightWordHtml(sentence, word) {
  const sent = String(sentence || '').trim();
  const parts = (String(word || '').match(/[A-Za-z]+(?:'[A-Za-z]+)?/g) || []).filter((p) => p.length >= 2);
  if (!sent || !parts.length) return esc(sent);
  const re = new RegExp(`\\b${parts.map(wordVariantPattern).join('\\s+')}\\b`, 'gi');
  let out = '';
  let last = 0;
  let m;
  while ((m = re.exec(sent)) !== null) {
    out += esc(sent.slice(last, m.index));
    out += `<span class="spk-kw">${esc(m[0])}</span>`;
    last = m.index + m[0].length;
  }
  out += esc(sent.slice(last));
  return out;
}

/** 逐字拼寫差異對照（相容原版 spelling_diff_html） */
export function spellingDiffHtml(userAns, targetWord) {
  const a = String(userAns || '').trim();
  const b = String(targetWord || '').trim();
  if (!a) return '';
  const al = a.toLowerCase();
  const bl = b.toLowerCase();
  const m = al.length, n = bl.length;
  const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
  for (let i = 1; i <= m; i++) {
    for (let j = 1; j <= n; j++) {
      dp[i][j] = al[i - 1] === bl[j - 1] ? dp[i - 1][j - 1] + 1 : Math.max(dp[i - 1][j], dp[i][j - 1]);
    }
  }
  const youOut = [];
  const ansOut = [];
  let i = m, j = n;
  while (i > 0 || j > 0) {
    if (i > 0 && j > 0 && al[i - 1] === bl[j - 1]) {
      youOut.push(`<span class="diff-ok">${esc(a[i - 1])}</span>`);
      ansOut.push(`<span class="diff-ok">${esc(b[j - 1])}</span>`);
      i--; j--;
    } else if (j > 0 && (i === 0 || dp[i][j - 1] >= dp[i - 1][j])) {
      ansOut.push(`<span class="diff-miss">${esc(b[j - 1])}</span>`);
      j--;
    } else {
      youOut.push(`<span class="diff-err">${esc(a[i - 1])}</span>`);
      i--;
    }
  }
  youOut.reverse();
  ansOut.reverse();
  return `<div class="spell-diff">
    <div class="spell-diff-row"><span class="spell-diff-lbl">你的拼法</span><code>${youOut.join('')}</code></div>
    <div class="spell-diff-row"><span class="spell-diff-lbl">正確拼法</span><code>${ansOut.join('')}</code></div>
  </div>`;
}

export function cleanSpeakTarget(rawText, isSentence = false) {
  let s = String(rawText || '').trim();
  if (!s) return { text: '', variants: [] };
  s = s.replace(/[（(][^）)]*[\u4e00-\u9fff][^）)]*[）)]/g, '').trim();
  if (isSentence && /[A-Za-z]/.test(s)) {
    const idx = s.search(/[\u4e00-\u9fff]/);
    if (idx > 0) {
      const eng = s.slice(0, idx).replace(/[ \t\r\n—–\-：:|]+$/, '').trim();
      if (/[A-Za-z]/.test(eng)) s = eng;
    }
  }
  if (!isSentence && s.includes('/')) {
    const variants = s.split('/').map((p) => p.trim()).filter(Boolean);
    if (variants.length) return { text: variants[0], variants };
  }
  return { text: s, variants: s ? [s] : [] };
}

/** 解析貼上的單字清單（單字 | 詞性 | 中文 | 英釋 | 例句 | 搭配詞） */
export function parsePipeLine(line, unitTag = '') {
  const cleaned = String(line || '').trim().replace(/^\d+[\.\)、\s]+/, '');
  if (!cleaned) return null;
  const parts = cleaned.split('|').map((p) => p.trim());
  while (parts.length < 6) parts.push('');
  const [word, pos, definition, advanced_sentence, basic_sentence, collocations] = parts;
  if (!word) return null;
  return {
    word,
    phonetic: '',
    part_of_speech: pos || (word.includes(' ') ? 'phr.' : 'n.'),
    definition,
    advanced_sentence,
    basic_sentence,
    collocations,
    unit_tag: unitTag,
  };
}

/** 簡易 RFC4180 CSV 解析器（支援引號含逗號與換行、UTF-8 BOM） */
export function parseCsvRecords(rawCsv, fallbackUnitTag = '') {
  const text = String(rawCsv || '').replace(/^\ufeff/, '').trim();
  if (!text) return [];
  const rows = [];
  let row = [];
  let cur = '';
  let inQ = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQ) {
      if (ch === '"') {
        if (text[i + 1] === '"') { cur += '"'; i++; }
        else inQ = false;
      } else {
        cur += ch;
      }
    } else if (ch === '"') {
      inQ = true;
    } else if (ch === ',') {
      row.push(cur); cur = '';
    } else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && text[i + 1] === '\n') i++;
      row.push(cur); cur = '';
      if (row.some((c) => c.trim())) rows.push(row);
      row = [];
    } else {
      cur += ch;
    }
  }
  row.push(cur);
  if (row.some((c) => c.trim())) rows.push(row);
  if (rows.length < 2) return [];

  const headers = rows[0].map((h) => String(h || '').trim().toLowerCase());
  const out = [];
  for (let r = 1; r < rows.length; r++) {
    const rec = {};
    headers.forEach((h, idx) => { rec[h] = String(rows[r][idx] || '').trim(); });
    const word = rec.word || rec['單字'] || '';
    if (!word) continue;
    const pos = rec.part_of_speech || rec.pos || rec['詞性'] || (word.includes(' ') ? 'phr.' : 'n.');
    out.push({
      word,
      phonetic: rec.phonetic || '',
      part_of_speech: pos,
      definition: rec.definition || rec['中文釋義'] || '',
      advanced_sentence: rec.advanced_sentence || rec['英文釋義'] || '',
      basic_sentence: rec.basic_sentence || rec['例句'] || '',
      collocations: rec.collocations || rec['搭配詞'] || '',
      unit_tag: rec.unit_tag || rec['單元'] || rec['課次'] || fallbackUnitTag,
    });
  }
  return out;
}

export function toCsvBlob(headers, rows) {
  const escCell = (v) => {
    const s = String(v == null ? '' : v);
    if (/[",\n\r]/.test(s)) return `"${s.replace(/"/g, '""')}"`;
    return s;
  };
  const lines = [headers.map(escCell).join(',')];
  for (const r of rows) lines.push(r.map(escCell).join(','));
  return new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8;' });
}

export function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => {
    URL.revokeObjectURL(url);
    a.remove();
  }, 300);
}

export function aiVocabPrompt(level) {
  return `請幫我整理英文單字，對象是台灣的「${level}」學生。我會在最後貼上單字清單，請每個單字輸出一行，格式固定為（用 | 分隔；不要加編號、不要加表格、不要加程式碼區塊、不要加任何說明文字）：
單字 | 詞性 | 中文釋義 | 英文釋義 | 例句 | 搭配詞

格式範例：
torture | n. | 酷刑；折磨 | The act of causing great pain to someone as punishment, or something very unpleasant. | Waiting for the exam results was torture. | under torture / torture chamber
torture | v. | 折磨；使痛苦 | To cause someone great pain or suffering. | The noise tortured me all night. | be tortured by / torture oneself

規則：
1. 中文用繁體中文（台灣用語），釋義簡短。
2. 詞性用縮寫：n. v. adj. adv. prep. conj. pron. phr.；一個單字有多個常見詞性時，每個詞性各寫一行。
3. 英文釋義用簡單英文寫一句話，不要在釋義裡直接使用該單字。
4. 例句要自然、日常、母語者真的會說，難度適合「${level}」學生。
5. 搭配詞給 2～3 個母語者真實常用的，用 / 分隔。
6. 不確定的欄位請留空，但必須保留 | 分隔符，確保每行都剛好有 6 個欄位。

單字清單：
（把單字貼在這裡）`;
}

export function aiArticlePrompt(level, wordsText, nBlank, nChars) {
  const types = LEVEL_TYPES[level] || LEVEL_TYPES['國中部'];
  const n = types.length;
  const tlist = types.join('、');
  const fmt = `輸出格式：每篇文章的第一行單獨寫該篇的類型，用【】包起來（例如：【${types[0]}】），第二行開始才是文章；篇與篇之間空一行。不要編號、不要粗體、不要其他說明、不要程式碼區塊，也不要在文章後面附答案。`;
  if (level === '高中部') {
    return `請幫我寫 ${n} 篇英文短文，給台灣「高中部」程度的學生做「文意選填」練習。${n} 篇的類型依序為：${tlist}，每種類型各一篇。\n\n要求：\n1. 每篇長度約 ${nChars} 字，內容自然、通順，主題符合該類型。\n2. 每篇從下方單字清單中選 ${nBlank} 個放進文章，被選中的單字用兩層中括號包起來，例如：I [[decided]] to visit her.\n3. ${fmt}\n\n單字清單（單字 | 詞性 | 中文意思）：\n${wordsText}`;
  }
  const nVocab = Math.max(1, Math.round(nBlank * 0.6));
  const nGram = Math.max(1, nBlank - nVocab);
  return `請幫我寫 ${n} 篇英文短文，給台灣「${level}」程度的學生做「克漏字」練習（每格四選一）。${n} 篇的類型依序為：${tlist}，每種類型各一篇。\n\n要求：\n1. 每篇長度約 ${nChars} 字，內容自然通順。\n2. 每篇共 ${nVocab + nGram} 格：(A) 單字題 ${nVocab} 個寫成 [[單字]]；(B) 文法／時態題 ${nGram} 個寫成 [[正確答案|錯誤1|錯誤2|錯誤3]]。\n3. ${fmt}\n\n單字清單（單字 | 詞性 | 中文意思）：\n${wordsText}`;
}

export function parsePassagesInput(rawText, fallbackType, allowedTypes) {
  const text = String(rawText || '').trim();
  if (!text) return [];
  const headRe = /^[ \t]*[#*>\-\s]*【([^】]+)】.*$/gm;
  const matches = [...text.matchAll(headRe)];
  if (!matches.length) {
    return [{ title: fallbackType, text }];
  }
  const out = [];
  for (let i = 0; i < matches.length; i++) {
    const ty = matches[i][1].trim();
    const start = matches[i].index + matches[i][0].length;
    const end = i + 1 < matches.length ? matches[i + 1].index : text.length;
    const body = text.slice(start, end).trim();
    if (body && (!allowedTypes.length || allowedTypes.includes(ty))) {
      out.push({ title: ty, text: body });
    }
  }
  return out.length ? out : [{ title: fallbackType, text }];
}

export function formatLastPos(prog) {
  if (!prog || typeof prog !== 'object') return '尚未開始';
  const m = prog.m || '';
  const lv = prog.l || '';
  if (m === '背誦單字' && prog.f) {
    const f = prog.f;
    const sc = (f.s || ALL_SEM) + (f.s && f.s !== ALL_SEM && f.u && f.u !== ALL_UNIT ? ` > ${f.u}` : '');
    return `${f.lv || lv} · ${sc}（第 ${(Number(f.i) || 0) + 1} 張）`;
  }
  if (m === '我是拼字王' && prog.g) {
    const g = prog.g;
    if (g.m === 2 && prog.e) return `${prog.e.lv || lv} · 專家模式（${prog.e.t || '全部'}）`;
    const sc = (g.s || ALL_SEM) + (g.s && g.s !== ALL_SEM && g.u && g.u !== ALL_UNIT ? ` > ${g.u}` : '');
    return `${g.lv || lv} · ${sc}（${g.fin ? '已完賽' : `第 ${(Number(g.i) || 0) + 1} 題`}）`;
  }
  if ((m === '口說王' || m === '我愛念英文') && prog.s) {
    const s = prog.s;
    return `${s.lv || lv} · 口說王（第 ${(Number(s.i) || 0) + 1} 題）`;
  }
  return [lv, m].filter(Boolean).join(' · ') || '尚未開始';
}
