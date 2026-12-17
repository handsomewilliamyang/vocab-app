import { ALL_SEM, ALL_UNIT, LEVELS } from '../config.js';
import { fetchPassages, fetchVocab, isDemoMode, saveUserProfile } from './api.js';
import { loadInitialPrefs, saveEyePref, saveLangPref, setSavedAdminToken, setSavedToken } from './storage.js';
import { parseStage, srsKey } from './utils.js';

const prefs = loadInitialPrefs();

export const state = {
  // UI Preferences
  eyeCare: prefs.eye,
  lang: prefs.lang,
  // Auth
  authReady: false,
  user: null,          // { nickname, token, isAdminOnly }
  isAdmin: false,
  adminToken: '',
  // Progress & SRS
  prog: {},
  srs: { '國中部': {}, '高中部': {}, 'TOEIC': {} },
  syncState: 'idle',   // idle | pending | syncing | saved | error
  dirtyCount: 0,
  // Navigation
  menu: '背誦單字',
  level: '國中部',
  // Data cache per level
  vocabByLevel: {},    // { '國中部': [...] }
  loadingVocab: false,
  passagesByLevel: {}, // { '國中部': [...] }
  // Sub-view UI states
  flash: { sem: ALL_SEM, unit: ALL_UNIT, order: '不熟的優先', hideAnswer: true, flipped: false, idx: 0, seed: Date.now(), queue: [], sig: '' },
  spell: { modeIdx: 0, sem: ALL_SEM, unit: ALL_UNIT, idx: 0, seed: Date.now(), queue: [], wrong: [], finished: false, isRetry: false, feedback: null, sig: '' },
  expert: { category: '全部', passageIdx: 0, nonce: 0, graded: null, picks: [] },
  speak: { mode: '單字跟讀', sem: ALL_SEM, unit: ALL_UNIT, order: '不熟的優先', accent: 'en-US', hideDef: false, idx: 0, seed: Date.now(), queue: [], sig: '', customText: '' },
  // Toast queue
  toastFn: null,
};

const listeners = new Set();
export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
export function emit() {
  for (const fn of listeners) fn(state);
}

export function applyTheme() {
  document.documentElement.setAttribute('data-theme', state.eyeCare ? 'eye' : 'dark');
  document.documentElement.setAttribute('lang', state.lang === 'en' ? 'en' : 'zh-Hant');
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute('content', state.eyeCare ? '#1A1916' : '#070B14');
}

export function toggleEyeCare() {
  state.eyeCare = !state.eyeCare;
  saveEyePref(state.eyeCare);
  applyTheme();
  emit();
}

export function toggleLang() {
  state.lang = state.lang === 'en' ? 'zh' : 'en';
  saveLangPref(state.lang);
  applyTheme();
  emit();
}

export function getStage(level, word, pos) {
  const map = state.srs[level] || {};
  return parseStage(map[srsKey(word, pos)]);
}

let syncTimer = null;

export function setStage(level, word, pos, newStage) {
  const stg = parseStage(newStage);
  if (!state.srs[level]) state.srs[level] = {};
  const k = srsKey(word, pos);
  if (stg > 0) state.srs[level][k] = stg;
  else delete state.srs[level][k];
  markDirty();
}

export function recordProgress(sectionKey, payload) {
  state.prog[sectionKey] = payload;
  state.prog.m = state.menu;
  state.prog.l = state.level;
  markDirty(false);
}

export function markDirty(immediate = false) {
  if (!state.user || state.user.isAdminOnly) return;
  state.dirtyCount++;
  state.syncState = 'pending';
  if (syncTimer) clearTimeout(syncTimer);
  if (immediate || state.dirtyCount >= 4) {
    flushSync();
  } else {
    syncTimer = setTimeout(() => flushSync(), 2200);
  }
}

export async function flushSync(opts = {}) {
  if (syncTimer) { clearTimeout(syncTimer); syncTimer = null; }
  if (!state.user || state.user.isAdminOnly) return true;
  if (state.dirtyCount === 0 && !opts.force) return true;
  state.syncState = 'syncing';
  emit();
  try {
    const res = await saveUserProfile({
      token: state.user.token,
      nickname: state.user.nickname,
      prog: state.prog,
      srs: state.srs,
    }, opts);
    if (res && res.ok) {
      state.dirtyCount = 0;
      state.syncState = 'saved';
      emit();
      return true;
    }
    state.syncState = 'error';
    emit();
    return false;
  } catch {
    state.syncState = 'error';
    emit();
    return false;
  }
}

export async function ensureLevelVocab(level = state.level, forceRefresh = false) {
  if (!forceRefresh && state.vocabByLevel[level]) {
    return state.vocabByLevel[level];
  }
  state.loadingVocab = true;
  emit();
  try {
    const res = await fetchVocab(level, {
      forceRefresh,
      onFresh: (freshItems) => {
        state.vocabByLevel[level] = freshItems;
        emit();
      },
    });
    if (res && res.ok) {
      state.vocabByLevel[level] = res.items || [];
    }
  } finally {
    state.loadingVocab = false;
    emit();
  }
  return state.vocabByLevel[level] || [];
}

export async function ensureLevelPassages(level = state.level, forceRefresh = false) {
  if (!forceRefresh && state.passagesByLevel[level]) {
    return state.passagesByLevel[level];
  }
  const res = await fetchPassages(level);
  if (res && res.ok) {
    state.passagesByLevel[level] = res.items || [];
    emit();
  }
  return state.passagesByLevel[level] || [];
}

export function setLoggedInUser(user, { remember = true, isAdminOnly = false, adminToken = '' } = {}) {
  state.user = isAdminOnly
    ? { nickname: 'Admin', token: '', isAdminOnly: true }
    : { nickname: user.nickname, token: user.token, isAdminOnly: false };
  state.prog = (!isAdminOnly && user?.prog) ? { ...user.prog } : {};
  state.srs = { '國中部': {}, '高中部': {}, 'TOEIC': {} };
  if (!isAdminOnly && user?.srs) {
    for (const lv of LEVELS) state.srs[lv] = { ...(user.srs[lv] || {}) };
  }
  if (adminToken) {
    state.isAdmin = true;
    state.adminToken = adminToken;
    setSavedAdminToken(adminToken);
  } else if (isDemoMode()) {
    state.isAdmin = true;
    state.adminToken = 'demo-admin-token';
  }
  if (!isAdminOnly) {
    setSavedToken(remember ? user.token : '');
  }
  if (state.prog.l && LEVELS.includes(state.prog.l)) state.level = state.prog.l;
  if (state.prog.m && ['背誦單字', '我是拼字王', '口說王'].includes(state.prog.m)) {
    state.menu = state.prog.m;
  } else if (isAdminOnly) {
    state.menu = '字彙管理';
  }
  state.dirtyCount = 0;
  state.syncState = 'idle';
  emit();
  ensureLevelVocab(state.level);
}

export function logout() {
  if (state.dirtyCount > 0) flushSync({ keepalive: true });
  state.user = null;
  state.isAdmin = false;
  state.adminToken = '';
  state.prog = {};
  state.srs = { '國中部': {}, '高中部': {}, 'TOEIC': {} };
  state.flash.sig = '';
  state.spell.sig = '';
  state.speak.sig = '';
  setSavedToken('');
  setSavedAdminToken('');
  emit();
}

export function setMenu(menu) {
  if (state.menu === menu) return;
  state.menu = menu;
  emit();
  if (menu === '文章管理') ensureLevelPassages(state.level);
}

export function setLevel(level) {
  if (state.level === level) return;
  state.level = level;
  state.flash.sem = ALL_SEM; state.flash.unit = ALL_UNIT; state.flash.sig = ''; state.flash.flipped = false;
  state.spell.sem = ALL_SEM; state.spell.unit = ALL_UNIT; state.spell.sig = '';
  state.speak.sem = ALL_SEM; state.speak.unit = ALL_UNIT; state.speak.sig = '';
  state.expert = { category: '全部', passageIdx: 0, nonce: 0, graded: null, picks: [] };
  emit();
  ensureLevelVocab(level);
  if (state.menu === '文章管理' || (state.menu === '我是拼字王' && state.spell.modeIdx === 2)) {
    ensureLevelPassages(level);
  }
}

export function showToast(msg, kind = 'info') {
  state.toastFn?.(msg, kind);
}
