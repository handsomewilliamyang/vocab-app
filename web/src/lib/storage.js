import { DEFAULT_GAS_API_URL } from '../config.js';

const KEYS = {
  EYE: 'vm_eye_care_v2',
  LANG: 'vm_ui_lang_v2',
  API_URL: 'vm_gas_api_url_v2',
  APP_PW: 'vm_app_pw_v2',
  TOKEN: 'vm_user_token_v2',
  ADMIN_TOKEN: 'vm_admin_token_v2',
  DEMO_PROFILE: 'vm_demo_profile_v2',
  VOCAB_CACHE_PREFIX: 'vm_vocab_cache_v2_',
};

export function getQueryParam(name) {
  try {
    return new URLSearchParams(window.location.search).get(name) || '';
  } catch {
    return '';
  }
}

export function setQueryParam(name, value) {
  try {
    const u = new URL(window.location.href);
    if (value) u.searchParams.set(name, value);
    else u.searchParams.delete(name);
    window.history.replaceState({}, '', u.toString());
  } catch {}
}

export function loadInitialPrefs() {
  const qpEye = getQueryParam('eye');
  const qpLang = getQueryParam('lang').toLowerCase();
  const qpApi = getQueryParam('api').trim();

  if (qpApi && /^https:\/\/script\.google\.com\//.test(qpApi)) {
    try { localStorage.setItem(KEYS.API_URL, qpApi); } catch {}
  }

  let eye = false;
  if (qpEye === '1') eye = true;
  else if (qpEye === '0') eye = false;
  else {
    try { eye = localStorage.getItem(KEYS.EYE) === '1'; } catch {}
  }

  let lang = 'zh';
  if (qpLang === 'en') lang = 'en';
  else if (qpLang === 'zh') lang = 'zh';
  else {
    try { lang = localStorage.getItem(KEYS.LANG) === 'en' ? 'en' : 'zh'; } catch {}
  }

  return { eye, lang };
}

export function saveEyePref(eye) {
  try { localStorage.setItem(KEYS.EYE, eye ? '1' : '0'); } catch {}
  setQueryParam('eye', eye ? '1' : '');
}

export function saveLangPref(lang) {
  try { localStorage.setItem(KEYS.LANG, lang); } catch {}
  setQueryParam('lang', lang === 'en' ? 'en' : '');
}

export function getApiUrl() {
  try {
    const saved = (localStorage.getItem(KEYS.API_URL) || '').trim();
    if (saved && saved.includes('AKfycbzNmpXWIPTyrWeqDLFrfPKiCVyQfJYZb2pYH7rw4YrpfXq2q_ketkcwZb0w4Qd7AbUn')) {
      localStorage.removeItem(KEYS.API_URL);
    } else if (saved) {
      return saved;
    }
  } catch {}
  return (DEFAULT_GAS_API_URL || '').trim();
}

export function setApiUrl(url) {
  const clean = String(url || '').trim();
  try {
    if (clean) localStorage.setItem(KEYS.API_URL, clean);
    else localStorage.removeItem(KEYS.API_URL);
  } catch {}
}

export function getSavedToken() {
  try { return localStorage.getItem(KEYS.TOKEN) || ''; } catch { return ''; }
}
export function setSavedToken(tok) {
  try {
    if (tok) localStorage.setItem(KEYS.TOKEN, tok);
    else localStorage.removeItem(KEYS.TOKEN);
  } catch {}
}

export function getSavedAdminToken() {
  try { return sessionStorage.getItem(KEYS.ADMIN_TOKEN) || ''; } catch { return ''; }
}
export function setSavedAdminToken(tok) {
  try {
    if (tok) sessionStorage.setItem(KEYS.ADMIN_TOKEN, tok);
    else sessionStorage.removeItem(KEYS.ADMIN_TOKEN);
  } catch {}
}

export function getSavedAppPw() {
  try { return sessionStorage.getItem(KEYS.APP_PW) || ''; } catch { return ''; }
}
export function setSavedAppPw(pw) {
  try {
    if (pw) sessionStorage.setItem(KEYS.APP_PW, pw);
    else sessionStorage.removeItem(KEYS.APP_PW);
  } catch {}
}

export function loadVocabCache(level) {
  try {
    const raw = localStorage.getItem(KEYS.VOCAB_CACHE_PREFIX + level);
    if (!raw) return null;
    const obj = JSON.parse(raw);
    if (obj && Array.isArray(obj.items)) return obj;
  } catch {}
  return null;
}

export function saveVocabCache(level, items) {
  try {
    localStorage.setItem(
      KEYS.VOCAB_CACHE_PREFIX + level,
      JSON.stringify({ ts: Date.now(), items })
    );
  } catch {}
}

export function clearVocabCache(level) {
  try {
    if (level) localStorage.removeItem(KEYS.VOCAB_CACHE_PREFIX + level);
  } catch {}
}

export function loadDemoProfile() {
  try {
    const raw = localStorage.getItem(KEYS.DEMO_PROFILE);
    if (raw) return JSON.parse(raw);
  } catch {}
  return null;
}

export function saveDemoProfile(profile) {
  try { localStorage.setItem(KEYS.DEMO_PROFILE, JSON.stringify(profile)); } catch {}
}

/**
 * 相容原版 Python zlib 壓縮字串（以 "z:" 開頭，urlsafe base64）
 * 使用瀏覽器原生 DecompressionStream('deflate') 解壓，零外部套件！
 */
export async function unpackMaybeCompressed(val) {
  if (!val) return {};
  if (typeof val === 'object') return val;
  const s = String(val).trim();
  if (!s) return {};
  if (s.startsWith('z:')) {
    try {
      const b64 = s.slice(2).replace(/-/g, '+').replace(/_/g, '/');
      const pad = '='.repeat((4 - (b64.length % 4)) % 4);
      const bin = atob(b64 + pad);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      if (typeof DecompressionStream !== 'undefined') {
        const ds = new DecompressionStream('deflate');
        const stream = new Blob([bytes]).stream().pipeThrough(ds);
        const text = await new Response(stream).text();
        const parsed = JSON.parse(text);
        return (parsed && typeof parsed === 'object') ? parsed : {};
      }
    } catch {
      return {};
    }
    return {};
  }
  try {
    const parsed = JSON.parse(s);
    return (parsed && typeof parsed === 'object') ? parsed : {};
  } catch {
    return {};
  }
}
