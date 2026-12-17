import { adminLogin, isDemoMode, loginStudent, registerStudent } from '../lib/api.js';
import { createI18n } from '../lib/i18n.js';
import { setLoggedInUser, showToast, state } from '../lib/store.js';

let authTab = 'login'; // login | register | admin

export function renderLoginView(container, { onOpenSettings }) {
  const { tr } = createI18n(() => state.lang);
  const demo = isDemoMode();

  container.innerHTML = `
    <section class="auth-wrap">
      <div class="auth-hero">
        <span class="pill ${demo ? 'pill-warn' : 'pill-ok'}">
          ${demo
            ? tr('⚡ 目前為免設定體驗版（可直接試用全部功能）', '⚡ Instant Demo Mode (Try Everything Now)')
            : tr('☁️ 已連線至 Google 試算表雲端題庫', '☁️ Connected to Google Sheets Cloud')}
        </span>
        <h1>${tr('歡迎回來，開始背單字！', 'Welcome to Vocab Master')}</h1>
        <p>${tr('0 延遲 3D 翻卡 · 拼字與克漏字挑戰 · 60 秒 AI 口說即時評分', 'Zero-lag 3D flashcards · Spelling & Cloze · 60s Live Speaking')}</p>
      </div>

      <div class="card">
        <div class="auth-tabs" role="tablist">
          <button type="button" class="seg-btn ${authTab === 'login' ? 'active' : ''}" data-atab="login">${tr('學生登入', 'Sign In')}</button>
          <button type="button" class="seg-btn ${authTab === 'register' ? 'active' : ''}" data-atab="register">${tr('首次註冊', 'Register')}</button>
          <button type="button" class="seg-btn ${authTab === 'admin' ? 'active' : ''}" data-atab="admin">${tr('維護者', 'Admin')}</button>
        </div>

        ${authTab === 'admin' ? `
          <form id="auth-form" class="field" style="gap:14px;">
            <div class="field">
              <label class="field-label" for="admin-pw">${tr('維護者管理密碼', 'Admin Password')}</label>
              <input id="admin-pw" type="password" class="input" autocomplete="current-password"
                placeholder="${demo ? tr('示範模式留空直接進入即可', 'Leave blank in Demo mode') : tr('請輸入管理密碼', 'Enter admin password')}" />
            </div>
            <button type="submit" class="btn btn-primary btn-lg btn-block" id="auth-submit">
              ${tr('🔧 進入維護者後台', '🔧 Enter Admin Console')}
            </button>
          </form>
        ` : `
          <form id="auth-form" class="field" style="gap:14px;">
            <div class="field">
              <label class="field-label" for="nick-in">${tr('你的暱稱（中英文皆可，最多 20 字）', 'Nickname (up to 20 chars)')}</label>
              <input id="nick-in" type="text" class="input" maxlength="20" required
                placeholder="${tr('例如：Amy 或 王小明', 'e.g. Amy or Kevin')}" value="${demo ? 'Demo 學生' : ''}" />
            </div>
            <div class="field">
              <label class="field-label" for="pin-in">${tr('4 位數字個人 PIN 碼', '4-Digit Personal PIN')}</label>
              <input id="pin-in" type="password" inputmode="numeric" pattern="\\d{4}" maxlength="4" required
                class="input mono" placeholder="••••" value="${demo ? '1234' : ''}" />
            </div>
            <label class="check-row">
              <input id="remember-in" type="checkbox" checked />
              <span>${tr('在此裝置記住我（下次免輸入自動登入）', 'Remember me on this device')}</span>
            </label>
            <button type="submit" class="btn btn-primary btn-lg btn-block" id="auth-submit">
              ${authTab === 'register' ? tr('✨ 建立帳號並開始學習', '✨ Create Account & Start') : tr('🚀 登入並載入進度', '🚀 Sign In & Sync')}
            </button>
          </form>
        `}

        <div class="divider"></div>
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
          <span style="font-size:12.5px; color:var(--muted);">
            ${demo ? tr('想連接你自己的 Google 試算表？', 'Want to connect your own Google Sheet?') : tr('切換雲端試算表連線？', 'Manage cloud sheet connection?')}
          </span>
          <button type="button" class="btn btn-sm" id="btn-open-cloud">${tr('☁️ 雲端綁定設定', '☁️ Cloud Setup')}</button>
        </div>
      </div>
    </section>
  `;

  container.querySelectorAll('[data-atab]').forEach((b) => {
    b.addEventListener('click', () => {
      authTab = b.getAttribute('data-atab');
      renderLoginView(container, { onOpenSettings });
    });
  });

  container.querySelector('#btn-open-cloud')?.addEventListener('click', () => onOpenSettings?.());

  const form = container.querySelector('#auth-form');
  form?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = container.querySelector('#auth-submit');
    btn.disabled = true;
    const origText = btn.textContent;
    btn.textContent = tr('驗證中…', 'Signing in…');

    try {
      if (authTab === 'admin') {
        const pw = container.querySelector('#admin-pw').value;
        const res = await adminLogin(pw);
        if (!res.ok) {
          showToast(res.error || tr('密碼錯誤', 'Wrong password'), 'bad');
        } else {
          setLoggedInUser(null, { isAdminOnly: true, adminToken: res.adminToken });
          showToast(tr('已解鎖維護者管理模式', 'Admin console unlocked'), 'ok');
        }
      } else {
        const nick = container.querySelector('#nick-in').value.trim();
        const pin = container.querySelector('#pin-in').value.trim();
        const remember = container.querySelector('#remember-in').checked;
        if (!/^\d{4}$/.test(pin)) {
          showToast(tr('PIN 碼必須是 4 位數字', 'PIN must be 4 digits'), 'bad');
          return;
        }
        const res = authTab === 'register'
          ? await registerStudent(nick, pin)
          : await loginStudent(nick, pin);
        if (!res.ok) {
          showToast(res.error || tr('登入失敗，請檢查暱稱與 PIN', 'Sign in failed'), 'bad');
        } else {
          setLoggedInUser(res.user, { remember });
          if (res.code === 'bound') {
            showToast(tr('已為你的既有帳號綁定新 PIN！', 'PIN bound to your existing progress!'), 'ok');
          } else if (res.code === 'created') {
            showToast(tr(`歡迎加入，${res.user.nickname}！`, `Welcome, ${res.user.nickname}!`), 'ok');
          } else {
            showToast(tr(`歡迎回來，${res.user.nickname}！`, `Welcome back, ${res.user.nickname}!`), 'ok');
          }
        }
      }
    } catch (err) {
      showToast(tr('連線失敗：', 'Network error: ') + err.message, 'bad');
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = origText; }
    }
  });
}
