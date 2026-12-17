/**
 * 我愛背單字 — Plan B 零成本雲端後端（Google Apps Script Web App）
 * -------------------------------------------------------------------
 * 直接綁定在原本的 Google 試算表上（擴充功能 → Apps Script），
 * 100% 免費（$0/月）、免信用卡、免 Service Account、與原本 Streamlit 試算表結構完全相容！
 *
 * 支援的分頁（與原版完全一致）：
 *   - 國中部 / 高中部 / TOEIC（10 欄：id, word, phonetic, part_of_speech, definition,
 *     advanced_sentence, basic_sentence, collocations, unit_tag, srs_stage）
 *   - 國中部_文章 / 高中部_文章 / TOEIC_文章（3 欄：id, title, text）
 *   - 使用者進度（6 欄：nickname, progress_json, srs_國中部, srs_高中部, srs_TOEIC, pin_hash）
 *
 * 選用安全性設定（專案設定 → 指令碼屬性 Script Properties）：
 *   - ADMIN_PASSWORD : 老師管理員密碼（若未設定則所有人皆可解鎖管理功能）
 *   - APP_PASSWORD   : 全站存取密碼（選填，留空代表不需額外密碼）
 *   - TOKEN_SECRET   : 簽章密鑰（選填，首次執行會自動產生並保存）
 */

var LEVELS = ['國中部', '高中部', 'TOEIC'];
var VOCAB_HEADERS = [
  'id', 'word', 'phonetic', 'part_of_speech', 'definition',
  'advanced_sentence', 'basic_sentence', 'collocations', 'unit_tag', 'srs_stage'
];
var USER_SHEET_NAME = '使用者進度';
var USER_HEADERS = ['nickname', 'progress_json', 'srs_國中部', 'srs_高中部', 'srs_TOEIC', 'pin_hash'];
var ADMIN_SENTINEL = '__ADMIN__';
var CACHE_TTL_SEC = 300; // 單字庫快取 5 分鐘
var CHUNK_SIZE = 85000;  // Apps Script CacheService 單鍵上限 100KB，分段安全值

// -------------------------------------------------------------------
// HTTP 進入點（GET 健康檢查 / POST API 指令）
// 前端使用 Content-Type: text/plain;charset=utf-8 送 JSON，可避開 CORS preflight
// -------------------------------------------------------------------
function doGet(e) {
  var params = (e && e.parameter) ? e.parameter : {};
  if (params.action === 'ping' || !params.action) {
    return jsonResponse(handlePing());
  }
  return jsonResponse({ ok: false, error: 'Use POST for API calls.' });
}

function doPost(e) {
  try {
    var raw = (e && e.postData && e.postData.contents) ? e.postData.contents : '{}';
    var body = JSON.parse(raw);
    var action = String(body.action || '').trim();
    var result = dispatchAction(action, body);
    return jsonResponse(result);
  } catch (err) {
    return jsonResponse({ ok: false, error: String(err && err.message ? err.message : err) });
  }
}

function jsonResponse(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

// -------------------------------------------------------------------
// 屬性設定與安全工具
// -------------------------------------------------------------------
function getProps() {
  return PropertiesService.getScriptProperties();
}

function getAppPassword() {
  return String(getProps().getProperty('APP_PASSWORD') || '').trim();
}

function getAdminPassword() {
  return String(getProps().getProperty('ADMIN_PASSWORD') || '').trim();
}

function getTokenSecret() {
  var props = getProps();
  var sec = props.getProperty('TOKEN_SECRET');
  if (!sec) {
    sec = Utilities.getUuid() + '-' + Utilities.getUuid();
    props.setProperty('TOKEN_SECRET', sec);
  }
  return sec;
}

function timingSafeEqual(a, b) {
  var sa = String(a || '');
  var sb = String(b || '');
  if (sa.length !== sb.length) return false;
  var diff = 0;
  for (var i = 0; i < sa.length; i++) {
    diff |= sa.charCodeAt(i) ^ sb.charCodeAt(i);
  }
  return diff === 0;
}

function checkAppPassword(body) {
  var reqPw = getAppPassword();
  if (!reqPw) return true;
  return timingSafeEqual(String(body.appPassword || ''), reqPw);
}

// -------------------------------------------------------------------
// 純 JS SHA-256 + PBKDF2-HMAC-SHA256（與 Python hashlib.pbkdf2_hmac 100% 位元相容！）
// -------------------------------------------------------------------
var SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
]);

function utf8ToBytes(str) {
  var out = [];
  for (var i = 0; i < str.length; i++) {
    var c = str.charCodeAt(i);
    if (c < 0x80) {
      out.push(c);
    } else if (c < 0x800) {
      out.push(0xc0 | (c >> 6), 0x80 | (c & 0x3f));
    } else if ((c & 0xfc00) === 0xd800 && i + 1 < str.length && (str.charCodeAt(i + 1) & 0xfc00) === 0xdc00) {
      c = 0x10000 + (((c & 0x3ff) << 10) | (str.charCodeAt(++i) & 0x3ff));
      out.push(0xf0 | (c >> 18), 0x80 | ((c >> 12) & 0x3f), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
    } else {
      out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
    }
  }
  return new Uint8Array(out);
}

function sha256Compress(H, blockBytes, offset, W) {
  for (var i = 0; i < 16; i++) {
    var j = offset + (i << 2);
    W[i] = ((blockBytes[j] << 24) | (blockBytes[j + 1] << 16) | (blockBytes[j + 2] << 8) | blockBytes[j + 3]) >>> 0;
  }
  for (var i = 16; i < 64; i++) {
    var s0 = ((W[i - 15] >>> 7) | (W[i - 15] << 25)) ^ ((W[i - 15] >>> 18) | (W[i - 15] << 14)) ^ (W[i - 15] >>> 3);
    var s1 = ((W[i - 2] >>> 17) | (W[i - 2] << 15)) ^ ((W[i - 2] >>> 19) | (W[i - 2] << 13)) ^ (W[i - 2] >>> 10);
    W[i] = (W[i - 16] + s0 + W[i - 7] + s1) >>> 0;
  }
  var a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
  for (var i = 0; i < 64; i++) {
    var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
    var ch = (e & f) ^ ((~e) & g);
    var t1 = (h + S1 + ch + SHA256_K[i] + W[i]) >>> 0;
    var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
    var maj = (a & b) ^ (a & c) ^ (b & c);
    var t2 = (S0 + maj) >>> 0;
    h = g; g = f; f = e; e = (d + t1) >>> 0;
    d = c; c = b; b = a; a = (t1 + t2) >>> 0;
  }
  H[0] = (H[0] + a) >>> 0; H[1] = (H[1] + b) >>> 0; H[2] = (H[2] + c) >>> 0; H[3] = (H[3] + d) >>> 0;
  H[4] = (H[4] + e) >>> 0; H[5] = (H[5] + f) >>> 0; H[6] = (H[6] + g) >>> 0; H[7] = (H[7] + h) >>> 0;
}

function sha256Bytes(msgBytes) {
  var len = msgBytes.length;
  var totalLen = ((len + 9 + 63) & ~63);
  var buf = new Uint8Array(totalLen);
  buf.set(msgBytes, 0);
  buf[len] = 0x80;
  var bitLenHi = Math.floor(len / 0x20000000);
  var bitLenLo = (len << 3) >>> 0;
  buf[totalLen - 8] = (bitLenHi >>> 24) & 0xff;
  buf[totalLen - 7] = (bitLenHi >>> 16) & 0xff;
  buf[totalLen - 6] = (bitLenHi >>> 8) & 0xff;
  buf[totalLen - 5] = bitLenHi & 0xff;
  buf[totalLen - 4] = (bitLenLo >>> 24) & 0xff;
  buf[totalLen - 3] = (bitLenLo >>> 16) & 0xff;
  buf[totalLen - 2] = (bitLenLo >>> 8) & 0xff;
  buf[totalLen - 1] = bitLenLo & 0xff;

  var H = new Uint32Array([
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
  ]);
  var W = new Uint32Array(64);
  for (var off = 0; off < totalLen; off += 64) {
    sha256Compress(H, buf, off, W);
  }
  var out = new Uint8Array(32);
  for (var i = 0; i < 8; i++) {
    out[i * 4] = (H[i] >>> 24) & 0xff;
    out[i * 4 + 1] = (H[i] >>> 16) & 0xff;
    out[i * 4 + 2] = (H[i] >>> 8) & 0xff;
    out[i * 4 + 3] = H[i] & 0xff;
  }
  return out;
}

function pbkdf2Sha256Hex(passwordStr, saltStr, iterations) {
  var pwd = utf8ToBytes(String(passwordStr));
  var salt = utf8ToBytes(String(saltStr));
  if (pwd.length > 64) pwd = sha256Bytes(pwd);

  var ipad = new Uint8Array(64);
  var opad = new Uint8Array(64);
  for (var i = 0; i < 64; i++) {
    var k = i < pwd.length ? pwd[i] : 0;
    ipad[i] = k ^ 0x36;
    opad[i] = k ^ 0x5c;
  }

  var W = new Uint32Array(64);
  var K = SHA256_K;
  function compressWords(H) {
    for (var j = 16; j < 64; j++) {
      var x = W[j - 15], y = W[j - 2];
      var s0 = ((x >>> 7) | (x << 25)) ^ ((x >>> 18) | (x << 14)) ^ (x >>> 3);
      var s1 = ((y >>> 17) | (y << 15)) ^ ((y >>> 19) | (y << 13)) ^ (y >>> 10);
      W[j] = (W[j - 16] + s0 + W[j - 7] + s1) | 0;
    }
    var a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
    for (var j = 0; j < 64; j++) {
      var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
      var ch = (e & f) ^ ((~e) & g);
      var t1 = (h + S1 + ch + K[j] + W[j]) | 0;
      var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
      var maj = (a & b) ^ (a & c) ^ (b & c);
      h = g; g = f; f = e; e = (d + t1) | 0;
      d = c; c = b; b = a; a = (t1 + S0 + maj) | 0;
    }
    H[0] = (H[0] + a) | 0; H[1] = (H[1] + b) | 0; H[2] = (H[2] + c) | 0; H[3] = (H[3] + d) | 0;
    H[4] = (H[4] + e) | 0; H[5] = (H[5] + f) | 0; H[6] = (H[6] + g) | 0; H[7] = (H[7] + h) | 0;
  }

  var initI = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
  var initO = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
  sha256Compress(initI, ipad, 0, W);
  sha256Compress(initO, opad, 0, W);

  // First block: HMAC(pwd, salt || INT(1))
  var firstMsg = new Uint8Array(64 + salt.length + 4);
  firstMsg.set(ipad, 0);
  firstMsg.set(salt, 64);
  firstMsg[64 + salt.length + 3] = 1;
  var inner1 = sha256Bytes(firstMsg);
  var outer1 = new Uint8Array(96);
  outer1.set(opad, 0);
  outer1.set(inner1, 64);
  var uBytes = sha256Bytes(outer1);

  var U = new Uint32Array(8);
  var T = new Uint32Array(8);
  for (var i = 0; i < 8; i++) {
    U[i] = ((uBytes[i * 4] << 24) | (uBytes[i * 4 + 1] << 16) | (uBytes[i * 4 + 2] << 8) | uBytes[i * 4 + 3]) >>> 0;
    T[i] = U[i];
  }

  var H = new Uint32Array(8);
  var i0 = initI[0], i1 = initI[1], i2 = initI[2], i3 = initI[3], i4 = initI[4], i5 = initI[5], i6 = initI[6], i7 = initI[7];
  var o0 = initO[0], o1 = initO[1], o2 = initO[2], o3 = initO[3], o4 = initO[4], o5 = initO[5], o6 = initO[6], o7 = initO[7];

  for (var iter = 1; iter < iterations; iter++) {
    H[0] = i0; H[1] = i1; H[2] = i2; H[3] = i3; H[4] = i4; H[5] = i5; H[6] = i6; H[7] = i7;
    W[0] = U[0]; W[1] = U[1]; W[2] = U[2]; W[3] = U[3]; W[4] = U[4]; W[5] = U[5]; W[6] = U[6]; W[7] = U[7];
    W[8] = 0x80000000; W[9] = 0; W[10] = 0; W[11] = 0; W[12] = 0; W[13] = 0; W[14] = 0; W[15] = 0x300;
    compressWords(H);

    W[0] = H[0]; W[1] = H[1]; W[2] = H[2]; W[3] = H[3]; W[4] = H[4]; W[5] = H[5]; W[6] = H[6]; W[7] = H[7];
    W[8] = 0x80000000; W[9] = 0; W[10] = 0; W[11] = 0; W[12] = 0; W[13] = 0; W[14] = 0; W[15] = 0x300;
    H[0] = o0; H[1] = o1; H[2] = o2; H[3] = o3; H[4] = o4; H[5] = o5; H[6] = o6; H[7] = o7;
    compressWords(H);

    U[0] = H[0]; U[1] = H[1]; U[2] = H[2]; U[3] = H[3]; U[4] = H[4]; U[5] = H[5]; U[6] = H[6]; U[7] = H[7];
    T[0] ^= H[0]; T[1] ^= H[1]; T[2] ^= H[2]; T[3] ^= H[3]; T[4] ^= H[4]; T[5] ^= H[5]; T[6] ^= H[6]; T[7] ^= H[7];
  }

  var hex = '';
  for (var i = 0; i < 8; i++) {
    hex += ('00000000' + (T[i] >>> 0).toString(16)).slice(-8);
  }
  return hex;
}

function hmacHex(secret, message) {
  var sig = Utilities.computeHmacSha256Signature(String(message), String(secret), Utilities.Charset.UTF_8);
  return sig.map(function (b) {
    return ('0' + ((b + 256) % 256).toString(16)).slice(-2);
  }).join('');
}

function hashPin(pin) {
  var salt = Utilities.getUuid().replace(/-/g, '').slice(0, 16);
  var dig = pbkdf2Sha256Hex(String(pin), salt, 100000);
  return salt + '$' + dig;
}

function verifyPin(pin, storedHash) {
  var s = String(storedHash || '');
  var idx = s.indexOf('$');
  if (idx <= 0) return false;
  var salt = s.slice(0, idx);
  var expected = s.slice(idx + 1);
  var dig = pbkdf2Sha256Hex(String(pin), salt, 100000);
  return timingSafeEqual(dig, expected);
}

function makeUserToken(nickname, pinHash) {
  var nb = Utilities.base64EncodeWebSafe(Utilities.newBlob(String(nickname)).getBytes()).replace(/=+$/, '');
  var sig = hmacHex(getTokenSecret(), String(nickname).toLowerCase() + '|' + String(pinHash)).slice(0, 28);
  return nb + '.' + sig;
}

function parseUserToken(tok) {
  var s = String(tok || '').trim();
  var idx = s.indexOf('.');
  if (idx <= 0) return null;
  try {
    var nb = s.slice(0, idx);
    var sig = s.slice(idx + 1);
    var pad = nb + '===='.slice(0, (4 - (nb.length % 4)) % 4);
    var nick = Utilities.newBlob(Utilities.base64DecodeWebSafe(pad)).getDataAsString('UTF-8');
    return { nick: nick, sig: sig };
  } catch (e) {
    return null;
  }
}

function verifyUserToken(tok, canonNick, pinHash) {
  var parsed = parseUserToken(tok);
  if (!parsed || !canonNick || !pinHash) return false;
  if (parsed.nick.toLowerCase() !== String(canonNick).toLowerCase()) return false;
  var expected = hmacHex(getTokenSecret(), String(canonNick).toLowerCase() + '|' + String(pinHash)).slice(0, 28);
  return timingSafeEqual(parsed.sig, expected);
}

function makeAdminToken() {
  var apw = getAdminPassword();
  var ts = String(Date.now());
  var sig = hmacHex(getTokenSecret(), 'ADMIN|' + apw + '|' + ts).slice(0, 32);
  return ts + '.' + sig;
}

function verifyAdminToken(tok) {
  var apw = getAdminPassword();
  if (!apw) return true; // 若老師未設管理密碼則開放
  var s = String(tok || '').trim();
  var idx = s.indexOf('.');
  if (idx <= 0) return false;
  var ts = s.slice(0, idx);
  var sig = s.slice(idx + 1);
  // 有效期限 30 天
  var age = Date.now() - Number(ts);
  if (isNaN(age) || age < 0 || age > 30 * 86400 * 1000) return false;
  var expected = hmacHex(getTokenSecret(), 'ADMIN|' + apw + '|' + ts).slice(0, 32);
  return timingSafeEqual(sig, expected);
}

// -------------------------------------------------------------------
// 試算表與分段快取輔助
// -------------------------------------------------------------------
function getSS() {
  return SpreadsheetApp.getActiveSpreadsheet();
}

function getOrCreateSheet(name, headers) {
  var ss = getSS();
  var sh = ss.getSheetByName(name);
  if (!sh) {
    sh = ss.insertSheet(name);
    if (headers && headers.length) {
      sh.getRange(1, 1, 1, headers.length).setValues([headers]);
    }
  }
  return sh;
}

function cacheGetJson(key) {
  try {
    var cache = CacheService.getScriptCache();
    var meta = cache.get(key + ':meta');
    if (!meta) return null;
    var n = Number(meta);
    if (!n || n <= 0) return null;
    var keys = [];
    for (var i = 0; i < n; i++) keys.push(key + ':' + i);
    var parts = cache.getAll(keys);
    var full = '';
    for (var i = 0; i < n; i++) {
      if (parts[keys[i]] == null) return null;
      full += parts[keys[i]];
    }
    return JSON.parse(full);
  } catch (e) {
    return null;
  }
}

function cachePutJson(key, obj) {
  try {
    var raw = JSON.stringify(obj);
    var cache = CacheService.getScriptCache();
    var n = Math.ceil(raw.length / CHUNK_SIZE);
    if (n > 25) return; // 過大就不快取
    var map = {};
    map[key + ':meta'] = String(n);
    for (var i = 0; i < n; i++) {
      map[key + ':' + i] = raw.slice(i * CHUNK_SIZE, (i + 1) * CHUNK_SIZE);
    }
    cache.putAll(map, CACHE_TTL_SEC);
  } catch (e) {}
}

function cacheClear(key) {
  try {
    var cache = CacheService.getScriptCache();
    var meta = cache.get(key + ':meta');
    var n = Number(meta) || 0;
    var keys = [key + ':meta'];
    for (var i = 0; i < n; i++) keys.push(key + ':' + i);
    cache.removeAll(keys);
  } catch (e) {}
}

// -------------------------------------------------------------------
// 主路由器
// -------------------------------------------------------------------
function dispatchAction(action, body) {
  if (action === 'ping') return handlePing();
  if (!checkAppPassword(body)) {
    return { ok: false, code: 'app_password_required', error: '全站密碼錯誤或尚未輸入。' };
  }
  switch (action) {
    case 'login': return handleLogin(body);
    case 'register': return handleRegister(body);
    case 'tokenLogin': return handleTokenLogin(body);
    case 'adminLogin': return handleAdminLogin(body);
    case 'getVocab': return handleGetVocab(body);
    case 'saveProfile': return handleSaveProfile(body);
    case 'changePin': return handleChangePin(body);
    case 'getPassages': return handleGetPassages(body);
    // Admin actions
    case 'importVocab': return handleImportVocab(body);
    case 'updateVocabRows': return handleUpdateVocabRows(body);
    case 'deleteVocabRows': return handleDeleteVocabRows(body);
    case 'savePassages': return handleSavePassages(body);
    case 'deletePassages': return handleDeletePassages(body);
    case 'listStudents': return handleListStudents(body);
    case 'deleteStudents': return handleDeleteStudents(body);
    case 'renameStudent': return handleRenameStudent(body);
    case 'resetStudentPin': return handleResetStudentPin(body);
    default:
      return { ok: false, error: 'Unknown action: ' + action };
  }
}

function handlePing() {
  return {
    ok: true,
    version: '2.0-planB',
    sheetName: getSS().getName(),
    hasAppPassword: Boolean(getAppPassword()),
    hasAdminPassword: Boolean(getAdminPassword())
  };
}

// -------------------------------------------------------------------
// 使用者進度分頁讀寫
// -------------------------------------------------------------------
function ensureUserSheet() {
  var sh = getOrCreateSheet(USER_SHEET_NAME, USER_HEADERS);
  var vals = sh.getDataRange().getDisplayValues();
  if (!vals.length || !vals[0].length) {
    sh.getRange(1, 1, 1, USER_HEADERS.length).setValues([USER_HEADERS]);
    return { sh: sh, vals: [USER_HEADERS] };
  }
  if (vals[0].length < USER_HEADERS.length) {
    sh.getRange(1, USER_HEADERS.length).setValue('pin_hash');
    while (vals[0].length < USER_HEADERS.length - 1) vals[0].push('');
    vals[0].push('pin_hash');
  }
  return { sh: sh, vals: vals };
}

function findUserRow(vals, nick) {
  var low = String(nick || '').trim().toLowerCase();
  for (var i = 1; i < vals.length; i++) {
    if (vals[i] && String(vals[i][0] || '').trim().toLowerCase() === low) {
      return { rn: i + 1, row: vals[i] };
    }
  }
  return { rn: 0, row: null };
}

function parseCellJsonOrRaw(text) {
  var s = String(text || '').trim();
  if (!s) return {};
  if (s.indexOf('z:') === 0) return s; // 保留壓縮字串交由瀏覽器原生 DecompressionStream 解壓
  try {
    var o = JSON.parse(s);
    return (o && typeof o === 'object') ? o : {};
  } catch (e) {
    return {};
  }
}

function parseUserRow(r) {
  var canon = String(r[0] || '').trim();
  var prog = parseCellJsonOrRaw(r[1]);
  var srs = {};
  for (var i = 0; i < LEVELS.length; i++) {
    srs[LEVELS[i]] = parseCellJsonOrRaw(r[2 + i]);
  }
  var pinHash = String(r[2 + LEVELS.length] || '').trim();
  return { nickname: canon, prog: prog, srs: srs, pinHash: pinHash };
}

function cleanNickInput(raw) {
  return String(raw || '').trim().replace(/\s+/g, ' ');
}

function isValidPin(pin) {
  return /^\d{4}$/.test(String(pin || '').trim());
}

function handleLogin(body) {
  var nick = cleanNickInput(body.nickname);
  var pin = String(body.pin || '').trim();
  if (!nick || nick === ADMIN_SENTINEL || nick.length > 20 || !isValidPin(pin)) {
    return { ok: false, code: 'bad_input', error: '暱稱（1~20字）或 4 碼數字 PIN 格式不正確。' };
  }
  var u = ensureUserSheet();
  var found = findUserRow(u.vals, nick);
  if (!found.rn) {
    return { ok: false, code: 'not_found', error: '找不到此暱稱，請先切換到「首次使用」建立帳號。' };
  }
  var parsed = parseUserRow(found.row);
  var code = 'ok';
  if (!parsed.pinHash) {
    var newHash = hashPin(pin);
    u.sh.getRange(found.rn, 6).setValue(newHash);
    parsed.pinHash = newHash;
    code = 'bound';
  } else if (!verifyPin(pin, parsed.pinHash)) {
    return { ok: false, code: 'wrong_pin', error: '4 碼數字 PIN 不正確。' };
  }
  var token = makeUserToken(parsed.nickname, parsed.pinHash);
  return {
    ok: true,
    code: code,
    user: {
      nickname: parsed.nickname,
      prog: parsed.prog,
      srs: parsed.srs,
      token: token
    }
  };
}

function handleRegister(body) {
  var nick = cleanNickInput(body.nickname);
  var pin = String(body.pin || '').trim();
  if (!nick || nick === ADMIN_SENTINEL || nick.length > 20 || !isValidPin(pin)) {
    return { ok: false, code: 'bad_input', error: '暱稱（1~20字）或 4 碼數字 PIN 格式不正確。' };
  }
  var lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    var u = ensureUserSheet();
    var found = findUserRow(u.vals, nick);
    if (found.rn) {
      return { ok: false, code: 'exists', error: '這個暱稱已被使用，請改用登入或換一個暱稱。' };
    }
    var ph = hashPin(pin);
    var row = [nick, '{}', '{}', '{}', '{}', ph];
    u.sh.appendRow(row);
    var token = makeUserToken(nick, ph);
    return {
      ok: true,
      code: 'created',
      user: {
        nickname: nick,
        prog: {},
        srs: { '國中部': {}, '高中部': {}, 'TOEIC': {} },
        token: token
      }
    };
  } finally {
    lock.releaseLock();
  }
}

function handleTokenLogin(body) {
  var tok = String(body.token || '').trim();
  var parsedTok = parseUserToken(tok);
  if (!parsedTok || !parsedTok.nick || parsedTok.nick === ADMIN_SENTINEL) {
    return { ok: false, code: 'invalid_token' };
  }
  var u = ensureUserSheet();
  var found = findUserRow(u.vals, parsedTok.nick);
  if (!found.rn) return { ok: false, code: 'invalid_token' };
  var parsed = parseUserRow(found.row);
  if (!verifyUserToken(tok, parsed.nickname, parsed.pinHash)) {
    return { ok: false, code: 'invalid_token' };
  }
  return {
    ok: true,
    user: {
      nickname: parsed.nickname,
      prog: parsed.prog,
      srs: parsed.srs,
      token: tok
    }
  };
}

function handleAdminLogin(body) {
  var apw = getAdminPassword();
  if (apw && !timingSafeEqual(String(body.adminPassword || ''), apw)) {
    return { ok: false, code: 'wrong_admin_password', error: '維護者密碼錯誤。' };
  }
  return { ok: true, adminToken: makeAdminToken() };
}

function handleSaveProfile(body) {
  var tok = String(body.token || '').trim();
  var parsedTok = parseUserToken(tok);
  if (!parsedTok) return { ok: false, error: '未登入或憑證無效。' };

  var lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    var u = ensureUserSheet();
    var found = findUserRow(u.vals, parsedTok.nick);
    if (!found.rn) return { ok: false, error: '找不到使用者。' };
    var parsed = parseUserRow(found.row);
    if (!verifyUserToken(tok, parsed.nickname, parsed.pinHash)) {
      return { ok: false, error: '憑證已失效，請重新登入。' };
    }
    var progStr = typeof body.prog === 'string' ? body.prog : JSON.stringify(body.prog || {});
    var srsObj = body.srs || {};
    var rowVals = [parsed.nickname, progStr];
    for (var i = 0; i < LEVELS.length; i++) {
      var lv = LEVELS[i];
      var val = srsObj[lv];
      if (typeof val === 'string') {
        rowVals.push(val);
      } else {
        var clean = {};
        if (val && typeof val === 'object') {
          Object.keys(val).forEach(function (k) {
            var n = parseInt(val[k], 10);
            if (n > 0) clean[k] = Math.min(5, n);
          });
        }
        rowVals.push(JSON.stringify(clean));
      }
    }
    // 只寫 A:E，絕不動到 F 欄 PIN 雜湊
    u.sh.getRange(found.rn, 1, 1, 5).setValues([rowVals]);
    return { ok: true };
  } finally {
    lock.releaseLock();
  }
}

function handleChangePin(body) {
  var tok = String(body.token || '').trim();
  var oldPin = String(body.oldPin || '').trim();
  var newPin = String(body.newPin || '').trim();
  var parsedTok = parseUserToken(tok);
  if (!parsedTok || !isValidPin(oldPin) || !isValidPin(newPin)) {
    return { ok: false, error: '請輸入正確的 4 碼數字 PIN。' };
  }
  var u = ensureUserSheet();
  var found = findUserRow(u.vals, parsedTok.nick);
  if (!found.rn) return { ok: false, error: '找不到使用者。' };
  var parsed = parseUserRow(found.row);
  if (!verifyUserToken(tok, parsed.nickname, parsed.pinHash)) {
    return { ok: false, error: '登入憑證無效。' };
  }
  if (!verifyPin(oldPin, parsed.pinHash)) {
    return { ok: false, error: '目前的 PIN 不正確。' };
  }
  var nextHash = hashPin(newPin);
  u.sh.getRange(found.rn, 6).setValue(nextHash);
  return { ok: true, token: makeUserToken(parsed.nickname, nextHash) };
}

// -------------------------------------------------------------------
// 單字庫讀取（帶 5 分鐘分段快取）
// -------------------------------------------------------------------
function handleGetVocab(body) {
  var level = String(body.level || '國中部');
  if (LEVELS.indexOf(level) < 0) return { ok: false, error: '無效的級別：' + level };

  var cacheKey = 'vocab_v2_' + level;
  if (!body.forceRefresh) {
    var cached = cacheGetJson(cacheKey);
    if (cached) return { ok: true, level: level, items: cached, cached: true };
  }

  var sh = getOrCreateSheet(level, VOCAB_HEADERS);
  var vals = sh.getDataRange().getDisplayValues();
  var items = [];
  if (vals.length > 1) {
    var hdr = vals[0].map(function (h) { return String(h || '').trim().toLowerCase(); });
    var colIdx = {};
    VOCAB_HEADERS.forEach(function (h, i) {
      var foundIdx = hdr.indexOf(h);
      colIdx[h] = foundIdx >= 0 ? foundIdx : i;
    });
    for (var r = 1; r < vals.length; r++) {
      var row = vals[r];
      var w = String(row[colIdx.word] || '').trim();
      if (!w) continue;
      items.push({
        id: String(row[colIdx.id] || r).trim(),
        word: w,
        phonetic: String(row[colIdx.phonetic] || '').trim(),
        part_of_speech: String(row[colIdx.part_of_speech] || '').trim(),
        definition: String(row[colIdx.definition] || '').trim(),
        advanced_sentence: String(row[colIdx.advanced_sentence] || '').trim(),
        basic_sentence: String(row[colIdx.basic_sentence] || '').trim(),
        collocations: String(row[colIdx.collocations] || '').trim(),
        unit_tag: String(row[colIdx.unit_tag] || '').trim(),
        srs_stage: parseInt(row[colIdx.srs_stage], 10) || 0
      });
    }
  }
  cachePutJson(cacheKey, items);
  return { ok: true, level: level, items: items, cached: false };
}

// -------------------------------------------------------------------
// 文章讀取（專家模式：克漏字／文意選填）
// -------------------------------------------------------------------
function handleGetPassages(body) {
  var level = String(body.level || '國中部');
  if (LEVELS.indexOf(level) < 0) return { ok: false, error: '無效的級別' };
  var shName = level + '_文章';
  var sh = getOrCreateSheet(shName, ['id', 'title', 'text']);
  var vals = sh.getDataRange().getDisplayValues();
  var out = [];
  var blankRe = /\[\[.+?\]\]/;
  for (var i = 0; i < vals.length; i++) {
    var r = vals[i];
    var hit = '';
    for (var c = 0; c < r.length; c++) {
      if (blankRe.test(String(r[c] || ''))) { hit = String(r[c]); break; }
    }
    if (hit) {
      var idVal = (r[0] && String(r[0]).trim() && String(r[0]) !== hit) ? String(r[0]).trim() : ('r' + (i + 1));
      var titleVal = (r.length > 1 && String(r[1]) !== hit) ? String(r[1]).trim() : '';
      out.push({ id: idVal, title: titleVal, text: hit });
    }
  }
  return { ok: true, level: level, items: out };
}

// -------------------------------------------------------------------
// 維護者 API：單字匯入 / 修改 / 刪除
// -------------------------------------------------------------------
function requireAdmin(body) {
  if (!verifyAdminToken(body.adminToken)) {
    throw new Error('需要維護者權限，請重新輸入管理密碼。');
  }
}

function handleImportVocab(body) {
  requireAdmin(body);
  var level = String(body.level || '國中部');
  if (LEVELS.indexOf(level) < 0) return { ok: false, error: '無效的級別' };
  var recs = Array.isArray(body.records) ? body.records : [];
  if (!recs.length) return { ok: false, error: '沒有可匯入的單字。' };

  var lock = LockService.getScriptLock();
  lock.waitLock(15000);
  try {
    var sh = getOrCreateSheet(level, VOCAB_HEADERS);
    var vals = sh.getDataRange().getDisplayValues();
    if (!vals.length) {
      sh.getRange(1, 1, 1, VOCAB_HEADERS.length).setValues([VOCAB_HEADERS]);
      vals = [VOCAB_HEADERS];
    }

    var existingIdx = {};
    var maxId = 0;
    for (var i = 1; i < vals.length; i++) {
      var r = vals[i];
      var idN = parseInt(r[0], 10);
      if (!isNaN(idN) && idN > maxId) maxId = idN;
      var k = String(r[1] || '').trim().toLowerCase() + '|' + String(r[3] || '').trim().toLowerCase();
      if (r[1] && existingIdx[k] == null) existingIdx[k] = i; // index in vals
    }

    var added = 0, updated = 0, skipped = 0;
    var toAppend = [];
    var updatedRows = {};

    recs.forEach(function (rec) {
      var w = String(rec.word || '').trim();
      if (!w) return;
      var pos = String(rec.part_of_speech || '').trim() || (w.indexOf(' ') >= 0 ? 'phr.' : 'n.');
      var k = w.toLowerCase() + '|' + pos.toLowerCase();
      if (existingIdx[k] != null) {
        var idx = existingIdx[k];
        var cur = vals[idx].slice();
        while (cur.length < 10) cur.push('');
        var changed = false;
        var mapCols = [
          [2, rec.phonetic], [4, rec.definition], [5, rec.advanced_sentence],
          [6, rec.basic_sentence], [7, rec.collocations], [8, rec.unit_tag]
        ];
        mapCols.forEach(function (pair) {
          var nv = String(pair[1] || '').trim();
          if (nv && !String(cur[pair[0]] || '').trim()) {
            cur[pair[0]] = nv;
            changed = true;
          }
        });
        if (changed) {
          vals[idx] = cur;
          updatedRows[idx] = cur;
          updated++;
        } else {
          skipped++;
        }
      } else {
        maxId++;
        var newRow = [
          String(maxId), w, String(rec.phonetic || '').trim(), pos,
          String(rec.definition || '').trim(), String(rec.advanced_sentence || '').trim(),
          String(rec.basic_sentence || '').trim(), String(rec.collocations || '').trim(),
          String(rec.unit_tag || '').trim(), '0'
        ];
        toAppend.push(newRow);
        existingIdx[k] = -1; // avoid duplicates within same batch
        added++;
      }
    });

    Object.keys(updatedRows).forEach(function (idxStr) {
      var idx = Number(idxStr);
      sh.getRange(idx + 1, 1, 1, 10).setValues([updatedRows[idx]]);
    });
    if (toAppend.length) {
      var startRow = sh.getLastRow() + 1;
      sh.getRange(startRow, 1, toAppend.length, 10).setValues(toAppend);
    }

    cacheClear('vocab_v2_' + level);
    return { ok: true, stats: { added: added, updated: updated, skipped: skipped } };
  } finally {
    lock.releaseLock();
  }
}

function handleUpdateVocabRows(body) {
  requireAdmin(body);
  var level = String(body.level || '國中部');
  var changes = body.changes || {};
  var sh = getOrCreateSheet(level, VOCAB_HEADERS);
  var vals = sh.getDataRange().getDisplayValues();
  var applied = 0;
  for (var i = 1; i < vals.length; i++) {
    var rid = String(vals[i][0] || '').trim();
    if (changes[rid]) {
      var ch = changes[rid];
      var w = String(ch.word || '').trim();
      if (!w) continue;
      sh.getRange(i + 1, 2, 1, 7).setValues([[
        w,
        String(ch.phonetic != null ? ch.phonetic : (vals[i][2] || '')).trim(),
        String(ch.part_of_speech != null ? ch.part_of_speech : (vals[i][3] || '')).trim(),
        String(ch.definition != null ? ch.definition : (vals[i][4] || '')).trim(),
        String(ch.advanced_sentence != null ? ch.advanced_sentence : (vals[i][5] || '')).trim(),
        String(ch.basic_sentence != null ? ch.basic_sentence : (vals[i][6] || '')).trim(),
        String(ch.collocations != null ? ch.collocations : (vals[i][7] || '')).trim()
      ]]);
      applied++;
    }
  }
  cacheClear('vocab_v2_' + level);
  return { ok: true, applied: applied };
}

function handleDeleteVocabRows(body) {
  requireAdmin(body);
  var level = String(body.level || '國中部');
  var idSet = {};
  (body.ids || []).forEach(function (id) { idSet[String(id)] = true; });
  var unitTag = String(body.unitTag || '').trim();

  var lock = LockService.getScriptLock();
  lock.waitLock(15000);
  try {
    var sh = getOrCreateSheet(level, VOCAB_HEADERS);
    var vals = sh.getDataRange().getDisplayValues();
    if (vals.length <= 1) return { ok: true, deleted: 0 };

    var kept = [VOCAB_HEADERS];
    var deleted = 0;
    var nextId = 1;
    for (var i = 1; i < vals.length; i++) {
      var r = vals[i].slice(0, 10);
      while (r.length < 10) r.push('');
      var rid = String(r[0] || '').trim();
      var rUnit = String(r[8] || '').trim();
      var shouldDel = Boolean(idSet[rid]) || (unitTag && rUnit === unitTag);
      if (shouldDel) {
        deleted++;
      } else if (String(r[1] || '').trim()) {
        r[0] = String(nextId++);
        kept.push(r);
      }
    }
    sh.clearContents();
    sh.getRange(1, 1, kept.length, 10).setValues(kept);
    cacheClear('vocab_v2_' + level);
    return { ok: true, deleted: deleted };
  } finally {
    lock.releaseLock();
  }
}

// -------------------------------------------------------------------
// 維護者 API：文章管理
// -------------------------------------------------------------------
function handleSavePassages(body) {
  requireAdmin(body);
  var level = String(body.level || '國中部');
  var items = Array.isArray(body.items) ? body.items : [];
  if (!items.length) return { ok: false, error: '沒有文章內容。' };
  var sh = getOrCreateSheet(level + '_文章', ['id', 'title', 'text']);
  var vals = sh.getDataRange().getDisplayValues();
  var maxId = 0;
  for (var i = 1; i < vals.length; i++) {
    var n = parseInt(vals[i][0], 10);
    if (!isNaN(n) && n > maxId) maxId = n;
  }
  var rows = items.map(function (it, idx) {
    return [String(maxId + 1 + idx), String(it.title || '').trim(), String(it.text || '').trim()];
  });
  sh.getRange(sh.getLastRow() + 1, 1, rows.length, 3).setValues(rows);
  return { ok: true, saved: rows.length };
}

function handleDeletePassages(body) {
  requireAdmin(body);
  var level = String(body.level || '國中部');
  var textSet = {};
  (body.texts || []).forEach(function (t) { textSet[String(t)] = true; });
  var sh = getOrCreateSheet(level + '_文章', ['id', 'title', 'text']);
  var vals = sh.getDataRange().getDisplayValues();
  var delRows = [];
  for (var i = 1; i < vals.length; i++) {
    var hit = vals[i].some(function (c) { return Boolean(textSet[String(c)]); });
    if (hit) delRows.push(i + 1);
  }
  for (var k = delRows.length - 1; k >= 0; k--) {
    sh.deleteRow(delRows[k]);
  }
  return { ok: true, deleted: delRows.length };
}

// -------------------------------------------------------------------
// 維護者 API：學生管理
// -------------------------------------------------------------------
function handleListStudents(body) {
  requireAdmin(body);
  var u = ensureUserSheet();
  var students = [];
  for (var i = 1; i < u.vals.length; i++) {
    var r = u.vals[i];
    if (!r || !String(r[0] || '').trim() || String(r[0]).trim() === ADMIN_SENTINEL) continue;
    var p = parseUserRow(r);
    students.push({
      nickname: p.nickname,
      hasPin: Boolean(p.pinHash),
      prog: p.prog,
      srs: p.srs
    });
  }
  return { ok: true, students: students };
}

function handleDeleteStudents(body) {
  requireAdmin(body);
  var set = {};
  (body.nicknames || []).forEach(function (n) { set[String(n).trim().toLowerCase()] = true; });
  var u = ensureUserSheet();
  var delRows = [];
  for (var i = 1; i < u.vals.length; i++) {
    var nm = String(u.vals[i][0] || '').trim().toLowerCase();
    if (nm && set[nm]) delRows.push(i + 1);
  }
  for (var k = delRows.length - 1; k >= 0; k--) {
    u.sh.deleteRow(delRows[k]);
  }
  return { ok: true, deleted: delRows.length };
}

function handleRenameStudent(body) {
  requireAdmin(body);
  var oldNick = cleanNickInput(body.oldNick);
  var newNick = cleanNickInput(body.newNick);
  if (!newNick || newNick === ADMIN_SENTINEL || newNick.length > 20) {
    return { ok: false, error: '新暱稱不可空白，且不可超過 20 字。' };
  }
  var u = ensureUserSheet();
  var foundOld = findUserRow(u.vals, oldNick);
  if (!foundOld.rn) return { ok: false, error: '找不到原本的暱稱。' };
  var foundClash = findUserRow(u.vals, newNick);
  if (foundClash.rn && foundClash.rn !== foundOld.rn) {
    return { ok: false, error: '新暱稱已經存在，請換一個。' };
  }
  u.sh.getRange(foundOld.rn, 1).setValue(newNick);
  return { ok: true, nickname: newNick };
}

function handleResetStudentPin(body) {
  requireAdmin(body);
  var nick = cleanNickInput(body.nickname);
  var u = ensureUserSheet();
  var found = findUserRow(u.vals, nick);
  if (!found.rn) return { ok: false, error: '找不到該學生。' };
  u.sh.getRange(found.rn, 6).setValue('');
  return { ok: true };
}
