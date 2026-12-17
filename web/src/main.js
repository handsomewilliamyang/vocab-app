import './styles/main.css';
import { renderAdminView, resetAdminCaches } from './components/AdminView.js';
import { renderFlashcardsView } from './components/FlashcardsView.js';
import { renderHeader } from './components/Header.js';
import { renderLoginView } from './components/LoginView.js';
import { renderSpeakingView, teardownSpeaking } from './components/SpeakingView.js';
import { renderSpellingView } from './components/SpellingView.js';
import { adminLogin, changePin, isDemoMode, pingBackend, tokenLogin } from './lib/api.js';
import { createI18n } from './lib/i18n.js';
import {
  getApiUrl,
  getSavedAdminToken,
  getSavedAppPw,
  getSavedToken,
  setApiUrl,
  setSavedAdminToken,
  setSavedAppPw,
  setSavedToken,
} from './lib/storage.js';
import {
  applyTheme,
  emit,
  flushSync,
  logout,
  setLoggedInUser,
  showToast,
  state,
  subscribe,
} from './lib/store.js';
import { esc } from './lib/utils.js';

const appEl = document.getElementById('app');
const toastRoot = document.getElementById('toast-root');
const modalRoot = document.getElementById('modal-root');

let activeViewHost = null;
let prevMenu = '';

// ---------- Toast System ----------
state.toastFn = (msg, kind = 'info') => {
  const el = document.createElement('div');
  el.className = `toast ${kind}`;
  el.textContent = msg;
  toastRoot.appendChild(el);
  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transform = 'translateY(-6px)';
    el.style.transition = 'opacity 0.2s ease, transform 0.2s ease';
    setTimeout(() => el.remove(), 220);
  }, 2800);
};

// ---------- Modals ----------
function closeModal() {
  modalRoot.innerHTML = '';
}

function openCloudSettingsModal() {
  const { tr } = createI18n(() => state.lang);
  const curUrl = getApiUrl();
  const curAppPw = getSavedAppPw();

  modalRoot.innerHTML = `
    <div class="modal-backdrop" id="modal-bg">
      <div class="modal-card" role="dialog" aria-modal="true">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
          <h2 style="margin:0;">☁️ ${tr('雲端試算表連線設定（零成本）', 'Cloud Sheet Setup ($0/mo)')}</h2>
          <button type="button" class="btn btn-sm btn-ghost" id="m-close">✕</button>
        </div>
        <p style="font-size:13.5px; color:var(--muted); margin:0 0 14px; line-height:1.6;">
          ${tr(
            '將專案內的 <code>gas/Code.gs</code> 貼到你原本的 Google 試算表「擴充功能 → Apps Script」並部署為網頁應用程式，再把網址貼在下方即可直連！留空則使用內建示範題庫。',
            'Deploy <code>gas/Code.gs</code> inside your Google Sheet (Extensions → Apps Script → Web App) and paste the URL below. Leave blank for Demo Mode.'
          )}
        </p>

        <form id="cloud-form" class="field" style="gap:12px;">
          <div class="field">
            <label class="field-label" for="m-gas-url">Google Apps Script Web App URL</label>
            <input id="m-gas-url" type="url" class="input mono" style="font-size:12.5px;"
              placeholder="https://script.google.com/macros/s/.../exec" value="${esc(curUrl)}" />
          </div>
          <div class="field">
            <label class="field-label" for="m-app-pw">${tr('全站密碼（若有設定 APP_PASSWORD 才需填）', 'App Password (optional)')}</label>
            <input id="m-app-pw" type="password" class="input" value="${esc(curAppPw)}" placeholder="${tr('未設定可留空', 'Optional')}" />
          </div>
          <div id="m-test-res" style="font-size:13px;"></div>
          <div class="action-grid-2">
            <button type="button" class="btn" id="m-test">🔌 ${tr('測試連線', 'Test')}</button>
            <button type="submit" class="btn btn-primary">💾 ${tr('儲存並套用', 'Save & Apply')}</button>
          </div>
          ${curUrl ? `
            <button type="button" class="btn btn-sm btn-block" id="m-copy-share">🔗 ${tr('複製「自動綁定連結」給學生（學生免設定直接用）', 'Copy Student Auto-Connect Link')}</button>
          ` : ''}
        </form>
      </div>
    </div>
  `;

  modalRoot.querySelector('#m-close')?.addEventListener('click', closeModal);
  modalRoot.querySelector('#modal-bg')?.addEventListener('click', (e) => {
    if (e.target.id === 'modal-bg') closeModal();
  });

  modalRoot.querySelector('#m-test')?.addEventListener('click', async () => {
    const u = modalRoot.querySelector('#m-gas-url').value.trim();
    const out = modalRoot.querySelector('#m-test-res');
    out.textContent = tr('測試中…', 'Testing…');
    try {
      const res = await pingBackend(u);
      if (res.ok) {
        out.style.color = 'var(--ok)';
        out.textContent = `✓ ${tr('連線成功！試算表：', 'Connected! Sheet: ')}${res.sheetName || ''}`;
      } else {
        out.style.color = 'var(--bad)';
        out.textContent = `✕ ${res.error || 'Error'}`;
      }
    } catch (err) {
      out.style.color = 'var(--bad)';
      out.textContent = `✕ ${tr('連線失敗：', 'Failed: ')}${err.message}`;
    }
  });

  modalRoot.querySelector('#m-copy-share')?.addEventListener('click', () => {
    const u = new URL(window.location.href);
    u.searchParams.set('api', curUrl);
    navigator.clipboard?.writeText(u.toString());
    showToast(tr('已複製學生專屬自動連線網址！', 'Student auto-connect link copied!'), 'ok');
  });

  modalRoot.querySelector('#cloud-form')?.addEventListener('submit', (e) => {
    e.preventDefault();
    const nextUrl = modalRoot.querySelector('#m-gas-url').value.trim();
    const nextPw = modalRoot.querySelector('#m-app-pw').value.trim();
    setApiUrl(nextUrl);
    setSavedAppPw(nextPw);
    closeModal();
    logout();
    resetAdminCaches();
    state.vocabByLevel = {};
    state.passagesByLevel = {};
    showToast(nextUrl ? tr('已套用雲端試算表連線！請登入帳號', 'Cloud sheet connected! Please sign in.') : tr('已切換回示範模式', 'Switched to Demo Mode'), 'ok');
    emit();
  });
}

function openAccountModal() {
  const { tr } = createI18n(() => state.lang);
  modalRoot.innerHTML = `
    <div class="modal-backdrop" id="modal-bg">
      <div class="modal-card" role="dialog" aria-modal="true">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
          <h2 style="margin:0;">⚙️ ${tr('帳號與權限設定', 'Account & Settings')}</h2>
          <button type="button" class="btn btn-sm btn-ghost" id="m-close">✕</button>
        </div>

        ${state.user && !state.user.isAdminOnly ? `
          <form id="pin-form" class="field" style="gap:10px; margin-bottom:16px;">
            <div style="font-weight:700;">🔑 ${tr('修改個人 4 碼 PIN', 'Change 4-Digit PIN')}</div>
            <div class="action-grid-2">
              <input id="old-pin" type="password" inputmode="numeric" maxlength="4" pattern="\\d{4}" class="input mono" placeholder="${tr('舊 PIN', 'Old PIN')}" required />
              <input id="new-pin" type="password" inputmode="numeric" maxlength="4" pattern="\\d{4}" class="input mono" placeholder="${tr('新 4 碼 PIN', 'New PIN')}" required />
            </div>
            <button type="submit" class="btn btn-sm btn-primary">${tr('更新 PIN 碼', 'Update PIN')}</button>
          </form>
          <div class="divider"></div>
        ` : ''}

        <div class="field" style="gap:10px; margin-bottom:16px;">
          <div style="font-weight:700;">🔧 ${tr('維護者管理模式', 'Teacher / Admin Mode')}</div>
          ${state.isAdmin ? `
            <p style="font-size:13px; color:var(--ok); margin:0;">✓ ${tr('目前已解鎖維護者權限', 'Admin privileges active')}</p>
            <button type="button" class="btn btn-sm" id="m-lock-admin">${tr('退出維護者模式', 'Exit Admin Mode')}</button>
          ` : `
            <form id="unlock-form" style="display:flex; gap:8px;">
              <input id="m-admin-pw" type="password" class="input" placeholder="${tr('輸入維護者密碼', 'Admin password')}" />
              <button type="submit" class="btn btn-primary">${tr('解鎖', 'Unlock')}</button>
            </form>
          `}
        </div>

        <div class="divider"></div>
        <button type="button" class="btn btn-block" id="m-open-cloud">☁️ ${tr('變更 Google 試算表雲端連線', 'Configure Google Sheet Cloud URL')}</button>
      </div>
    </div>
  `;

  modalRoot.querySelector('#m-close')?.addEventListener('click', closeModal);
  modalRoot.querySelector('#modal-bg')?.addEventListener('click', (e) => {
    if (e.target.id === 'modal-bg') closeModal();
  });
  modalRoot.querySelector('#m-open-cloud')?.addEventListener('click', () => openCloudSettingsModal());

  modalRoot.querySelector('#pin-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const oldPin = modalRoot.querySelector('#old-pin').value.trim();
    const newPin = modalRoot.querySelector('#new-pin').value.trim();
    const res = await changePin({ token: state.user.token, oldPin, newPin });
    if (res.ok) {
      if (res.token) {
        state.user.token = res.token;
        setSavedToken(res.token);
      }
      showToast(tr('PIN 碼已更新！', 'PIN updated!'), 'ok');
      closeModal();
    } else {
      showToast(res.error || tr('修改失敗', 'Failed to update PIN'), 'bad');
    }
  });

  modalRoot.querySelector('#unlock-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const pw = modalRoot.querySelector('#m-admin-pw').value;
    const res = await adminLogin(pw);
    if (res.ok) {
      state.isAdmin = true;
      state.adminToken = res.adminToken;
      setSavedAdminToken(res.adminToken);
      showToast(tr('已解鎖維護者管理頁籤！', 'Admin tabs unlocked!'), 'ok');
      closeModal();
      emit();
    } else {
      showToast(res.error || tr('密碼錯誤', 'Wrong password'), 'bad');
    }
  });

  modalRoot.querySelector('#m-lock-admin')?.addEventListener('click', () => {
    state.isAdmin = false;
    state.adminToken = '';
    setSavedAdminToken('');
    if (!['背誦單字', '我是拼字王', '口說王'].includes(state.menu)) state.menu = '背誦單字';
    closeModal();
    emit();
  });
}

// ---------- Main Render Loop ----------
function render() {
  if (prevMenu === '口說王' && state.menu !== '口說王') {
    teardownSpeaking();
  }
  prevMenu = state.menu;

  appEl.innerHTML = `<div class="app-shell"><div id="hdr-host"></div><main id="view-host"></main></div>`;
  const hdrHost = appEl.querySelector('#hdr-host');
  const viewHost = appEl.querySelector('#view-host');
  activeViewHost = viewHost;

  renderHeader(hdrHost, {
    onOpenSettings: openCloudSettingsModal,
    onOpenAccount: openAccountModal,
  });

  if (!state.authReady) {
    viewHost.innerHTML = `<div class="card empty-state">載入中…</div>`;
    return;
  }

  if (!state.user) {
    renderLoginView(viewHost, { onOpenSettings: openCloudSettingsModal });
    return;
  }

  if (state.menu === '背誦單字') renderFlashcardsView(viewHost);
  else if (state.menu === '我是拼字王') renderSpellingView(viewHost);
  else if (state.menu === '口說王') renderSpeakingView(viewHost);
  else renderAdminView(viewHost);
}

// ---------- Global Keyboard Shortcuts ----------
document.addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const tag = document.activeElement?.tagName;
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || document.activeElement?.isContentEditable) return;
  const kb = activeViewHost?.__kb;
  if (!kb) return;
  if (e.code === 'Space' && kb.flip) { e.preventDefault(); kb.flip(); }
  else if ((e.key === 'r' || e.key === 'R') && kb.speak) { e.preventDefault(); kb.speak(); }
  else if (e.key === '1' && kb.forget) { e.preventDefault(); kb.forget(); }
  else if (e.key === '2' && kb.know) { e.preventDefault(); kb.know(); }
  else if (e.key === 'ArrowLeft' && kb.prev) { e.preventDefault(); kb.prev(); }
  else if (e.key === 'ArrowRight' && kb.next) { e.preventDefault(); kb.next(); }
});

// Hide mobile bottom nav while typing so virtual keyboard never crowds inputs
document.addEventListener('focusin', (e) => {
  const tag = e.target?.tagName;
  if (tag === 'INPUT' || tag === 'TEXTAREA') document.body.classList.add('kb-open');
});
document.addEventListener('focusout', () => {
  setTimeout(() => {
    const tag = document.activeElement?.tagName;
    if (tag !== 'INPUT' && tag !== 'TEXTAREA') document.body.classList.remove('kb-open');
  }, 120);
});

// Flush pending progress safely before closing tab
window.addEventListener('pagehide', () => {
  if (state.dirtyCount > 0) flushSync({ keepalive: true });
});
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'hidden' && state.dirtyCount > 0) {
    flushSync({ keepalive: true });
  }
});

// Register PWA Service Worker
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('./sw.js').catch(() => {});
  });
}

// ---------- Bootstrap ----------
applyTheme();
subscribe(render);

async function bootstrap() {
  let savedTok = getSavedToken();
  let savedAdmin = getSavedAdminToken();
  if (!isDemoMode()) {
    if (savedTok === 'demo-token') { setSavedToken(''); savedTok = ''; }
    if (savedAdmin === 'demo-admin-token') { setSavedAdminToken(''); savedAdmin = ''; }
  }
  if (savedAdmin) {
    state.isAdmin = true;
    state.adminToken = savedAdmin;
  }
  if (savedTok) {
    try {
      const res = await tokenLogin(savedTok);
      if (res && res.ok && res.user) {
        state.authReady = true;
        setLoggedInUser(res.user, { remember: true, adminToken: savedAdmin });
        return;
      }
    } catch {}
  }
  state.authReady = true;
  emit();
}

bootstrap();
