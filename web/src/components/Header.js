import { ADMIN_MENUS, LEVELS, STUDENT_MENUS } from '../config.js';
import { isDemoMode } from '../lib/api.js';
import { createI18n } from '../lib/i18n.js';
import { flushSync, logout, setLevel, setMenu, showToast, state, toggleEyeCare, toggleLang } from '../lib/store.js';
import { esc } from '../lib/utils.js';

const MENU_ICONS = {
  '背誦單字': '🗂️',
  '我是拼字王': '⌨️',
  '口說王': '🎙️',
  '新增單字': '➕',
  '字彙管理': '📚',
  '文章管理': '📝',
  '學生管理': '👥',
};

export function renderHeader(container, { onOpenSettings, onOpenAccount }) {
  const { tr, lbl } = createI18n(() => state.lang);
  const menus = state.isAdmin ? ADMIN_MENUS : STUDENT_MENUS;
  const demo = isDemoMode();

  const syncLabel = {
    idle: demo ? tr('示範本機', 'Demo') : tr('已同步', 'Synced'),
    pending: tr('待同步…', 'Pending…'),
    syncing: tr('同步中…', 'Syncing…'),
    saved: tr('✓ 已同步', '✓ Synced'),
    error: tr('⚠ 同步失敗', '⚠ Sync Error'),
  }[state.syncState] || '';

  const syncClass = state.syncState === 'error' ? 'pill-warn' : state.syncState === 'saved' ? 'pill-ok' : 'pill';

  container.innerHTML = `
    <header class="topbar">
      <div class="brand">
        <div class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 128 128">
            <path d="M26 32 L64 98 L102 32" fill="none" stroke="currentColor" stroke-width="14" stroke-linecap="round" stroke-linejoin="round" style="color:var(--acc)"/>
            <circle cx="102" cy="28" r="9" style="fill:var(--warn)"/>
          </svg>
        </div>
        <div>
          <h1 class="brand-title">${tr('我愛背單字', 'Vocab Master')}</h1>
          <div class="brand-sub">
            ${state.user ? `<span>${esc(state.user.nickname)}</span>` : ''}
            ${state.isAdmin ? `<span class="pill pill-acc">${tr('維護者', 'Admin')}</span>` : ''}
            ${state.user && !state.user.isAdminOnly ? `<button type="button" class="pill ${syncClass}" data-act="sync" title="${tr('立即同步進度', 'Sync progress now')}">${syncLabel}</button>` : ''}
            ${demo ? `<button type="button" class="pill pill-warn" data-act="settings">${tr('⚡ 示範模式 · 綁定試算表', '⚡ Demo · Connect Sheet')}</button>` : ''}
          </div>
        </div>
      </div>

      <div class="topbar-actions">
        <button type="button" class="btn btn-sm" data-act="eye" aria-label="Toggle Eye Care">
          ${state.eyeCare ? tr('⚡ 標準霓虹', '⚡ Cyber') : tr('🌿 護眼模式', '🌿 Eye Care')}
        </button>
        <button type="button" class="btn btn-sm" data-act="lang" aria-label="Toggle Language">
          ${state.lang === 'en' ? '🌐 中文' : '🌐 EN'}
        </button>
        ${state.user ? `
          <button type="button" class="btn btn-sm" data-act="account" title="${tr('帳號與密碼設定', 'Account & PIN')}">⚙️</button>
          <button type="button" class="btn btn-sm btn-ghost" data-act="logout">${tr('登出', 'Logout')}</button>
        ` : `
          <button type="button" class="btn btn-sm" data-act="settings">${tr('☁️ 雲端設定', '☁️ Cloud')}</button>
        `}
      </div>
    </header>

    ${state.user ? `
      <nav class="nav-row" aria-label="Main navigation">
        <div class="segmented desktop-main-nav" role="tablist">
          ${menus.map((m) => `
            <button type="button" role="tab" aria-selected="${state.menu === m}" class="seg-btn ${state.menu === m ? 'active' : ''}" data-menu="${esc(m)}">
              ${MENU_ICONS[m] || ''} ${esc(lbl(m))}
            </button>
          `).join('')}
        </div>

        <div class="segmented" role="tablist" aria-label="${tr('選擇級別', 'Select Level')}">
          ${LEVELS.map((lv) => `
            <button type="button" role="tab" aria-selected="${state.level === lv}" class="seg-btn ${state.level === lv ? 'active' : ''}" data-level="${esc(lv)}">
              ${esc(lbl(lv))}
            </button>
          `).join('')}
        </div>
      </nav>

      <nav class="bottom-nav" aria-label="Mobile navigation">
        ${(state.isAdmin ? ['背誦單字', '我是拼字王', '口說王', '字彙管理', '學生管理'] : STUDENT_MENUS).map((m) => `
          <button type="button" class="bottom-nav-btn ${state.menu === m ? 'active' : ''}" data-menu="${esc(m)}">
            <span class="ico">${MENU_ICONS[m] || ''}</span>
            <span>${esc(lbl(m))}</span>
          </button>
        `).join('')}
      </nav>
    ` : ''}
  `;

  container.querySelector('[data-act="eye"]')?.addEventListener('click', toggleEyeCare);
  container.querySelector('[data-act="lang"]')?.addEventListener('click', toggleLang);
  container.querySelector('[data-act="settings"]')?.addEventListener('click', () => onOpenSettings?.());
  container.querySelector('[data-act="account"]')?.addEventListener('click', () => onOpenAccount?.());
  container.querySelector('[data-act="logout"]')?.addEventListener('click', () => {
    logout();
    showToast(tr('已登出帳號', 'Signed out'));
  });
  container.querySelector('[data-act="sync"]')?.addEventListener('click', async () => {
    const ok = await flushSync({ force: true });
    showToast(ok ? tr('進度已同步至雲端！', 'Progress synced!') : tr('同步失敗，請稍後再試', 'Sync failed'), ok ? 'ok' : 'bad');
  });

  container.querySelectorAll('[data-menu]').forEach((btn) => {
    btn.addEventListener('click', () => setMenu(btn.getAttribute('data-menu')));
  });
  container.querySelectorAll('[data-level]').forEach((btn) => {
    btn.addEventListener('click', () => setLevel(btn.getAttribute('data-level')));
  });
}
