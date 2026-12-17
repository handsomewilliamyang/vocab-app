/**
 * 全域設定與常數（與原版 Google Sheets 欄位 100% 相容）
 *
 * 【老師綁定自己 Google 試算表的方法】
 * 部署完 gas/Code.gs 後，把拿到的 Web App 網址貼進下方 DEFAULT_GAS_API_URL，
 * push 到 GitHub 後，所有學生打開網址就會自動直連你的試算表（完全不用手動設定）。
 * （留空時會自動啟用內建示範題庫，方便立即體驗；也可在登入頁點「⚙️ 雲端設定」貼上網址測試）
 */
export const DEFAULT_GAS_API_URL = 'https://script.google.com/macros/s/AKfycbzR2vj4MxUg1x08-Rl1zXOUqXuzT-njr8rn1Bjbhp7-tyesYkmDTYqIAxUBfMhmzBGB/exec';

export const LEVELS = ['國中部', '高中部', 'TOEIC'];
export const STUDENT_MENUS = ['背誦單字', '我是拼字王', '口說王'];
export const ADMIN_MENUS = ['背誦單字', '我是拼字王', '口說王', '新增單字', '字彙管理', '文章管理', '學生管理'];

export const FLASH_ORDERS = ['不熟的優先', '隨機', '依編號順序'];
export const GAME_MODES = [
  '標準模式 (中文提示 + 發音)',
  '進階挑戰模式 (聽英文解釋拼單字)',
  '專家模式 (文意選填／克漏字)',
];
export const SPEAK_MODES = ['單字跟讀', '例句跟讀', '自由練習'];
export const SPEAK_ACCENTS = [
  { key: 'US 美式', lang: 'en-US', zh: 'US 美式', en: 'US' },
  { key: 'GB 英式', lang: 'en-GB', zh: 'GB 英式', en: 'UK' },
  { key: 'AU 澳洲', lang: 'en-AU', zh: 'AU 澳洲', en: 'AU' },
];

export const ALL_SEM = '全部單字';
export const ALL_UNIT = '全部單元';
export const MAX_LISTEN_SEC = 60;

export const SEM_ORDER = [
  '國一上', '國一下', '國二上', '國二下', '國三上', '國三下',
  '高一上', '高一下', '高二上', '高二下', '高三上', '高三下',
  '旅館篇', '旅遊篇', '交通篇', '公司篇', '醫療篇',
];

export const SEM_BY_LEVEL = {
  '國中部': SEM_ORDER.slice(0, 6),
  '高中部': SEM_ORDER.slice(6, 12),
  'TOEIC': SEM_ORDER.slice(12),
};

export const LEVEL_TYPES = {
  '國中部': ['藝術', '歷史', '財經', '醫療', '科學', '生活'],
  '高中部': ['藝術', '歷史', '財經', '醫療', '科學', '生活'],
  'TOEIC': ['購物', '公司', '旅遊', '文化', '財經', '退貨', '訂票', '退票', '改期'],
};

function cnNum(n) {
  const d = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九'];
  if (n < 10) return d[n];
  const tens = Math.floor(n / 10);
  const ones = n % 10;
  return (tens === 1 ? '' : d[tens]) + '十' + d[ones];
}

export const LESSONS = Array.from({ length: 50 }, (_, i) => `第${cnNum(i + 1)}課`);
export const LESSON_NO = Object.fromEntries(LESSONS.map((name, i) => [name, i + 1]));

export const HEADERS = [
  'id', 'word', 'phonetic', 'part_of_speech', 'definition',
  'advanced_sentence', 'basic_sentence', 'collocations', 'unit_tag', 'srs_stage',
];

export const EDIT_COLS = [
  'word', 'part_of_speech', 'definition',
  'advanced_sentence', 'basic_sentence', 'collocations',
];
