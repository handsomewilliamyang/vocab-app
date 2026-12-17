import { DEMO_PASSAGES, DEMO_VOCAB } from '../data/demoData.js';
import { LEVELS } from '../config.js';
import {
  clearVocabCache,
  getApiUrl,
  getSavedAppPw,
  loadDemoProfile,
  loadVocabCache,
  saveDemoProfile,
  saveVocabCache,
  unpackMaybeCompressed,
} from './storage.js';
import { srsKey } from './utils.js';

// In-memory demo storage for full interactive testing without a cloud backend
const demoVocabState = {
  '國中部': DEMO_VOCAB['國中部'].map((x) => ({ ...x })),
  '高中部': DEMO_VOCAB['高中部'].map((x) => ({ ...x })),
  'TOEIC': DEMO_VOCAB['TOEIC'].map((x) => ({ ...x })),
};
const demoPassagesState = {
  '國中部': DEMO_PASSAGES['國中部'].map((x) => ({ ...x })),
  '高中部': DEMO_PASSAGES['高中部'].map((x) => ({ ...x })),
  'TOEIC': DEMO_PASSAGES['TOEIC'].map((x) => ({ ...x })),
};

export function isDemoMode() {
  return !getApiUrl();
}

async function postGas(action, payload = {}, opts = {}) {
  const url = getApiUrl();
  if (!url) throw new Error('尚未設定 Google Apps Script 網址');
  const body = JSON.stringify({
    action,
    appPassword: getSavedAppPw() || payload.appPassword || '',
    ...payload,
  });
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'text/plain;charset=utf-8' },
    body,
    redirect: 'follow',
    keepalive: Boolean(opts.keepalive),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = await res.json();
  return data;
}

async function hydrateUserPayload(user) {
  if (!user) return null;
  const prog = await unpackMaybeCompressed(user.prog);
  const srs = {};
  for (const lv of LEVELS) {
    srs[lv] = await unpackMaybeCompressed(user.srs && user.srs[lv]);
  }
  return { ...user, prog, srs };
}

export async function pingBackend(testUrl) {
  const url = (testUrl || getApiUrl()).trim();
  if (!url) return { ok: true, demo: true, sheetName: '示範模式（本機題庫）', hasAdminPassword: false, hasAppPassword: false };
  const res = await fetch(url + (url.includes('?') ? '&' : '?') + 'action=ping', { redirect: 'follow' });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function loginStudent(nickname, pin) {
  if (isDemoMode()) {
    const saved = loadDemoProfile() || {
      nickname: nickname || 'Demo 學生',
      prog: {},
      srs: { '國中部': {}, '高中部': {}, 'TOEIC': {} },
    };
    const user = {
      nickname: nickname || saved.nickname || 'Demo 學生',
      prog: saved.prog || {},
      srs: saved.srs || { '國中部': {}, '高中部': {}, 'TOEIC': {} },
      token: 'demo-token',
    };
    saveDemoProfile(user);
    return { ok: true, code: 'ok', user };
  }
  const res = await postGas('login', { nickname, pin });
  if (res.ok && res.user) res.user = await hydrateUserPayload(res.user);
  return res;
}

export async function registerStudent(nickname, pin) {
  if (isDemoMode()) {
    const user = {
      nickname: nickname || 'Demo 學生',
      prog: {},
      srs: { '國中部': {}, '高中部': {}, 'TOEIC': {} },
      token: 'demo-token',
    };
    saveDemoProfile(user);
    return { ok: true, code: 'created', user };
  }
  const res = await postGas('register', { nickname, pin });
  if (res.ok && res.user) res.user = await hydrateUserPayload(res.user);
  return res;
}

export async function tokenLogin(token) {
  if (!token) return { ok: false };
  if (isDemoMode()) {
    const saved = loadDemoProfile();
    if (!saved) return { ok: false };
    return { ok: true, user: { ...saved, token: 'demo-token' } };
  }
  const res = await postGas('tokenLogin', { token });
  if (res.ok && res.user) res.user = await hydrateUserPayload(res.user);
  return res;
}

export async function adminLogin(adminPassword) {
  if (isDemoMode()) {
    return { ok: true, adminToken: 'demo-admin-token' };
  }
  return await postGas('adminLogin', { adminPassword });
}

export async function fetchVocab(level, { forceRefresh = false, onFresh = null } = {}) {
  if (isDemoMode()) {
    return { ok: true, items: demoVocabState[level] || [], cached: true };
  }
  const local = !forceRefresh ? loadVocabCache(level) : null;
  if (local && local.items.length) {
    // Stale-While-Revalidate：先秒回本機快取，背景自動更新最新試算表資料
    const age = Date.now() - (local.ts || 0);
    if (age > 60_000) {
      postGas('getVocab', { level, forceRefresh: false }).then((fresh) => {
        if (fresh && fresh.ok && Array.isArray(fresh.items)) {
          saveVocabCache(level, fresh.items);
          if (typeof onFresh === 'function') onFresh(fresh.items);
        }
      }).catch(() => {});
    }
    return { ok: true, items: local.items, cached: true };
  }
  const res = await postGas('getVocab', { level, forceRefresh });
  if (res.ok && Array.isArray(res.items)) {
    saveVocabCache(level, res.items);
  }
  return res;
}

export async function saveUserProfile({ token, nickname, prog, srs }, opts = {}) {
  if (isDemoMode()) {
    saveDemoProfile({ nickname, prog, srs, token: 'demo-token' });
    return { ok: true };
  }
  if (!token || !nickname) return { ok: true };
  return await postGas('saveProfile', { token, nickname, prog, srs }, opts);
}

export async function changePin({ token, oldPin, newPin }) {
  if (isDemoMode()) {
    return { ok: true, token: 'demo-token' };
  }
  return await postGas('changePin', { token, oldPin, newPin });
}

export async function fetchPassages(level) {
  if (isDemoMode()) {
    return { ok: true, items: demoPassagesState[level] || [] };
  }
  return await postGas('getPassages', { level });
}

// ---------- Admin APIs ----------
export async function importVocab(adminToken, level, records) {
  if (isDemoMode()) {
    const list = demoVocabState[level] || (demoVocabState[level] = []);
    const map = new Map(list.map((r, i) => [srsKey(r.word, r.part_of_speech), i]));
    let added = 0, updated = 0, skipped = 0;
    let maxId = list.reduce((m, r) => Math.max(m, parseInt(r.id, 10) || 0), 0);
    for (const rec of records) {
      const k = srsKey(rec.word, rec.part_of_speech);
      if (map.has(k)) {
        const cur = list[map.get(k)];
        let ch = false;
        for (const f of ['phonetic', 'definition', 'advanced_sentence', 'basic_sentence', 'collocations', 'unit_tag']) {
          if (rec[f] && !cur[f]) { cur[f] = rec[f]; ch = true; }
        }
        if (ch) updated++; else skipped++;
      } else {
        maxId++;
        list.push({ id: String(maxId), srs_stage: 0, ...rec });
        map.set(k, list.length - 1);
        added++;
      }
    }
    return { ok: true, stats: { added, updated, skipped } };
  }
  const res = await postGas('importVocab', { adminToken, level, records });
  if (res.ok) clearVocabCache(level);
  return res;
}

export async function updateVocabRows(adminToken, level, changes) {
  if (isDemoMode()) {
    const list = demoVocabState[level] || [];
    let applied = 0;
    for (const item of list) {
      if (changes[item.id]) {
        Object.assign(item, changes[item.id]);
        applied++;
      }
    }
    return { ok: true, applied };
  }
  const res = await postGas('updateVocabRows', { adminToken, level, changes });
  if (res.ok) clearVocabCache(level);
  return res;
}

export async function deleteVocabRows(adminToken, level, { ids = [], unitTag = '' }) {
  if (isDemoMode()) {
    const idSet = new Set(ids.map(String));
    const list = demoVocabState[level] || [];
    const before = list.length;
    const kept = list.filter((r) => !idSet.has(String(r.id)) && (!unitTag || r.unit_tag !== unitTag));
    kept.forEach((r, idx) => { r.id = String(idx + 1); });
    demoVocabState[level] = kept;
    return { ok: true, deleted: before - kept.length };
  }
  const res = await postGas('deleteVocabRows', { adminToken, level, ids, unitTag });
  if (res.ok) clearVocabCache(level);
  return res;
}

export async function savePassages(adminToken, level, items) {
  if (isDemoMode()) {
    const list = demoPassagesState[level] || (demoPassagesState[level] = []);
    let maxId = list.reduce((m, r) => Math.max(m, parseInt(r.id, 10) || 0), 0);
    for (const it of items) {
      maxId++;
      list.push({ id: String(maxId), title: it.title, text: it.text });
    }
    return { ok: true, saved: items.length };
  }
  return await postGas('savePassages', { adminToken, level, items });
}

export async function deletePassages(adminToken, level, texts) {
  if (isDemoMode()) {
    const set = new Set(texts);
    const list = demoPassagesState[level] || [];
    const before = list.length;
    demoPassagesState[level] = list.filter((p) => !set.has(p.text));
    return { ok: true, deleted: before - demoPassagesState[level].length };
  }
  return await postGas('deletePassages', { adminToken, level, texts });
}

export async function listStudents(adminToken) {
  if (isDemoMode()) {
    const p = loadDemoProfile() || { nickname: 'Demo 學生', prog: {}, srs: { '國中部': {}, '高中部': {}, 'TOEIC': {} } };
    return {
      ok: true,
      students: [{ nickname: p.nickname, hasPin: true, prog: p.prog || {}, srs: p.srs || {} }],
    };
  }
  const res = await postGas('listStudents', { adminToken });
  if (res.ok && Array.isArray(res.students)) {
    for (const st of res.students) {
      st.prog = await unpackMaybeCompressed(st.prog);
      for (const lv of LEVELS) {
        st.srs[lv] = await unpackMaybeCompressed(st.srs && st.srs[lv]);
      }
    }
  }
  return res;
}

export async function deleteStudents(adminToken, nicknames) {
  if (isDemoMode()) return { ok: true, deleted: nicknames.length };
  return await postGas('deleteStudents', { adminToken, nicknames });
}

export async function renameStudent(adminToken, oldNick, newNick) {
  if (isDemoMode()) {
    const p = loadDemoProfile();
    if (p) { p.nickname = newNick; saveDemoProfile(p); }
    return { ok: true, nickname: newNick };
  }
  return await postGas('renameStudent', { adminToken, oldNick, newNick });
}

export async function resetStudentPin(adminToken, nickname) {
  if (isDemoMode()) return { ok: true };
  return await postGas('resetStudentPin', { adminToken, nickname });
}
