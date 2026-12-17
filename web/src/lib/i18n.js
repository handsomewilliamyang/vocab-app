import { ALL_SEM, ALL_UNIT, LESSON_NO } from '../config.js';

export const LABEL_EN = {
  '背誦單字': 'Flashcards',
  '我是拼字王': 'Spelling',
  '口說王': 'Speaking',
  '新增單字': 'Add Words',
  '字彙管理': 'Vocab',
  '文章管理': 'Passages',
  '學生管理': 'Students',
  '國中部': 'Junior High',
  '高中部': 'Senior High',
  'TOEIC': 'TOEIC',
  '不熟的優先': 'Needs Review',
  '隨機': 'Random',
  '依編號順序': 'In Order',
  '標準模式 (中文提示 + 發音)': 'Standard (Audio + Hint)',
  '進階挑戰模式 (聽英文解釋拼單字)': 'Advanced (English Def.)',
  '專家模式 (文意選填／克漏字)': 'Expert (Cloze Passage)',
  '單字跟讀': 'Words',
  '例句跟讀': 'Sentences',
  '自由練習': 'Free Practice',
  'US 美式': 'US',
  'GB 英式': 'UK',
  'AU 澳洲': 'AU',
  '全部單字': 'All Words',
  '全部單元': 'All Units',
  '全部': 'All',
  '（選擇）': '(Select)',
};

export const SHORT_LABEL = {
  '我是拼字王': '拼字王',
};

export const SEM_EN = {
  '國一上': 'J1-1', '國一下': 'J1-2', '國二上': 'J2-1', '國二下': 'J2-2', '國三上': 'J3-1', '國三下': 'J3-2',
  '高一上': 'S1-1', '高一下': 'S1-2', '高二上': 'S2-1', '高二下': 'S2-2', '高三上': 'S3-1', '高三下': 'S3-2',
  '旅館篇': 'Hotel', '旅遊篇': 'Travel', '交通篇': 'Transport', '公司篇': 'Office', '醫療篇': 'Medical',
};

export function createI18n(getLang) {
  const isEn = () => getLang() === 'en';
  const tr = (zh, en) => (isEn() ? en : zh);
  const lbl = (v) => (isEn() ? (LABEL_EN[v] || v) : (SHORT_LABEL[v] || v));
  const dispSem = (v) => {
    if (!isEn()) return v;
    if (v === ALL_SEM) return 'All Words';
    return SEM_EN[v] || v;
  };
  const dispUnit = (v) => {
    if (!isEn()) return v;
    if (v === ALL_UNIT) return 'All Units';
    if (LESSON_NO[v]) return `Lesson ${LESSON_NO[v]}`;
    const m = String(v).match(/^第(\d+)課$/);
    if (m) return `Lesson ${m[1]}`;
    return v;
  };
  return { isEn, tr, lbl, dispSem, dispUnit };
}
