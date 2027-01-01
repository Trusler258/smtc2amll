import { LyricPlayer } from "@applemusic-like-lyrics/core";
import "@applemusic-like-lyrics/core/style.css";
import "./style.css";
import { createVisual } from "./visual.js";
import { t, setLang, applyStaticI18n } from "./i18n.js";
import { WAKE_MP4, WAKE_WEBM } from "./wake_media.js";
import { createRomanLaneLayout } from "./roman_layout.js";

const $ = (id) => document.getElementById(id);
const root = $("app");

const player = new LyricPlayer();
player.setAlignPosition(0.5);
// 保留 AMLL 原生弹簧（stiffness 170~220、阻尼 2.2√k）原始的缓动过程，不强行加速；
// 之前 ×3 加速虽然快但动作变硬、失去缓和感，改用「WebUI 动画提前」开关提前起步来补偿。
player.setEnableSpring(true);
player.setEnableBlur(true);
$("playerHost").appendChild(player.getElement());
const romanLayout = createRomanLaneLayout(player);

const ui = {
  albumCoverImg: $("albumCoverImg"),
  vinylLabelImg: $("vinylLabelImg"),
  title: $("title"),
  artist: $("artist"),
  album: $("album"),
  playDot: $("playDot"),
  playerStatus: $("playerStatus"),
  playerIcon: $("playerIcon"),
  playerName: $("playerName"),
  curTime: $("curTime"),
  durTime: $("durTime"),
  fill: $("progressFill"),
  track: $("progressTrack"),
  sourceBadge: $("sourceBadge"),
  offsetBadge: $("offsetBadge"),
  message: $("message"),
  prevBtn: $("prevBtn"),
  nextBtn: $("nextBtn"),
  playBtn: $("playBtn"),
  toast: $("toast"),
  toastText: $("toastText"),
  toastBar: $("toastBar"),
  toastAction: $("toastAction"),
  holdExit: $("holdExit"),
  pickBtn: $("pickLyricBtn"),
  pickModal: $("pickModal"),
  pickList: $("pickList"),
  pickSub: $("pickSub"),
  pickClose: $("pickClose"),
  pickAuto: $("pickAuto"),
  pickImport: $("pickImport"),
  pickImportFile: $("pickImportFile"),
  pickHint: $("pickHint"),
  kugouBtn: $("kugouQueueBtn"),
  kugouPanel: $("kugouQueuePanel"),
  kgQueueHead: $("kgQueueHead"),
  kgQueueClose: $("kgQueueClose"),
  kgQueueSearch: $("kgQueueSearch"),
  kgQueueList: $("kgQueueList"),
  kgQueueSub: $("kgQueueSub"),
  amllBtn: $("amllSettingsBtn"),
  amllModal: $("amllModal"),
  amllClose: $("amllClose"),
  amllReset: $("amllReset"),
  settingsTabs: [...document.querySelectorAll(".settings-tab")],
  settingsPanes: [...document.querySelectorAll(".settings-pane")],
  cfgInputs: [...document.querySelectorAll(".cfg-offset-input")],
  cfgConsoleMode: $("cfgConsoleMode"),
  cfgHint: $("cfgHint"),
  setWebUiEnabled: $("setWebUiEnabled"),
  setSpring: $("setSpring"),
  setBlur: $("setBlur"),
  setScale: $("setScale"),
  setHidePassed: $("setHidePassed"),
  setFadeWidth: $("setFadeWidth"),
  setAlignPos: $("setAlignPos"),
  setFontSize: $("setFontSize"),
  setLineWidth: $("setLineWidth"),
  setBgBlur: $("setBgBlur"),
  setShowTrans: $("setShowTrans"),
  setShowRoman: $("setShowRoman"),
  setFillTrans: $("setFillTrans"),
  setAutoHide: $("setAutoHide"),
  setKeepAwake: $("setKeepAwake"),
  wakeHint: $("wakeHint"),
  setImmersive: $("setImmersive"),
  setLang: $("setLang"),
  setImmersiveKey: $("setImmersiveKey"),
  setToast: $("setToast"),
  setLyricFont: $("setLyricFont"),
  btnScanFonts: $("btnScanFonts"),
  fontHint: $("fontHint"),
  setImmTopbar: $("setImmTopbar"),
  setImmMeta: $("setImmMeta"),
  setImmProgress: $("setImmProgress"),
  setImmTransport: $("setImmTransport"),
  setImmCard: $("setImmCard"),
  setImmLyrics: $("setImmLyrics"),
  setHotkeys: $("setHotkeys"),
  setHotkeyToggle: $("setHotkeyToggle"),
  setHotkeyPrev: $("setHotkeyPrev"),
  setHotkeyNext: $("setHotkeyNext"),
  setCard3d: $("setCard3d"),
  setVinylSlide: $("setVinylSlide"),
  setBeat: $("setBeat"),
  setFlashGain: $("setFlashGain"),
  setSpectrum: $("setSpectrum"),
  setLyricLead: $("setLyricLead"),
  setBgFlow: $("setBgFlow"),
  setBgAurora: $("setBgAurora"),
  setBgSpeed: $("setBgSpeed"),
  setPaletteAnim: $("setPaletteAnim"),
  setSway: $("setSway"),
  setSwayAmp: $("setSwayAmp"),
  setVinylSpin: $("setVinylSpin"),
  setGlare: $("setGlare"),
  setAura: $("setAura"),
  setSwapAnim: $("setSwapAnim"),
  setLowPerf: $("setLowPerf"),
  setCompatMode: $("setCompatMode"),
  setPerfGuard: $("setPerfGuard"),
  fpsValue: $("fpsValue"),
  perfHint: $("perfHint"),
  confirmWebUi: $("confirmWebUi"),
  confirmWebUiCancel: $("confirmWebUiCancel"),
  confirmWebUiOk: $("confirmWebUiOk"),
  settingsExport: $("settingsExport"),
  settingsImport: $("settingsImport"),
  settingsImportFile: $("settingsImportFile"),
  settingsBackupHint: $("settingsBackupHint"),
  confirmReset: $("confirmReset"),
  confirmResetCancel: $("confirmResetCancel"),
  confirmResetOk: $("confirmResetOk"),
  bpmHint: $("bpmHint"),
  valFlashGain: $("valFlashGain"),
  valFadeWidth: $("valFadeWidth"),
  valAlignPos: $("valAlignPos"),
  valFontSize: $("valFontSize"),
  valLineWidth: $("valLineWidth"),
  valBgBlur: $("valBgBlur"),
  valLyricLead: $("valLyricLead"),
  valBgSpeed: $("valBgSpeed"),
  valSwayAmp: $("valSwayAmp"),
};

const visual = createVisual(() => doControl("toggle"));

const SETTINGS_KEY = "smtc2amll.settings.v1";
const LEGACY_SETTINGS_KEY = "smtc.amll.settings.v1";
const SETTINGS_APP = "smtc2amll";
const LEGACY_SETTINGS_APPS = new Set(["smtc-lyrics-webui"]);
const SETTINGS_VERSION = 2;
const DEFAULT_AMLL_SETTINGS = {
  // 歌词与排版
  lyricFont: "",
  fadeWidth: 0.4,
  alignPos: 0.5,
  fontSize: 0.8,
  lineWidth: 0.88,
  showTrans: true,
  showRoman: true,
  fillTrans: true,
  hidePassed: false,
  // 歌词动效
  spring: true,
  blur: true,
  scale: true,
  lyricLead: 0,
  // 背景与光效
  bgFlow: true,
  bgAurora: true,
  bgSpeed: 1,
  paletteAnim: true,
  bgBlur: 90,
  beatPulse: false,
  flashGain: 2,
  // 唱片与频谱
  card3d: true,
  cardSway: true,
  swayAmp: 1,
  vinylSlide: true,
  vinylSpin: true,
  glare: true,
  cardAura: true,
  swapAnim: true,
  spectrum: true,
  // 界面与沉浸
  lang: "zh",
  autoHide: true,
  toast: true,
  keepAwake: false,
  immersive: false,
  immTopbar: false,
  immMeta: false,
  immProgress: false,
  immTransport: false,
  immCard: true,
  immLyrics: true,
  hotkeys: true,
  hotkeyToggle: "SPACE",
  hotkeyPrev: "ARROWLEFT",
  hotkeyNext: "ARROWRIGHT",
  immersiveKey: "F",
  // 性能与兼容
  lowPerf: false,
  compatMode: false,
  perfGuard: true,
};
const NUM_SETTING_RANGES = {
  fadeWidth: [0, 1],
  alignPos: [0.25, 0.75],
  fontSize: [0.8, 1.4],
  lineWidth: [0.62, 1],
  bgBlur: [20, 160],
  flashGain: [0, 2],
  bgSpeed: [0.25, 2],
  swayAmp: [0, 1.5],
  lyricLead: [0, 240],
};
let amllSettings = { ...DEFAULT_AMLL_SETTINGS };

// ===== 快捷键 / 字体工具 =====
const HOTKEY_FIELDS = ["hotkeyToggle", "hotkeyPrev", "hotkeyNext", "immersiveKey"];
const KEY_LABELS = {
  SPACE: "空格",
  ARROWLEFT: "←",
  ARROWRIGHT: "→",
  ARROWUP: "↑",
  ARROWDOWN: "↓",
};

function normalizeHotkey(value, fallback = "") {
  const raw = String(value == null ? "" : value).trim();
  if (!raw) return fallback;
  if (raw === " " || raw === "Spacebar" || raw === "空格") return "SPACE";
  const up = raw.toUpperCase();
  if (up === "SPACE" || up === "ARROWLEFT" || up === "ARROWRIGHT" || up === "ARROWUP" || up === "ARROWDOWN") {
    return up;
  }
  if (up === "←") return "ARROWLEFT";
  if (up === "→") return "ARROWRIGHT";
  if (up === "↑") return "ARROWUP";
  if (up === "↓") return "ARROWDOWN";
  if (raw.length === 1 && /[a-z0-9]/i.test(raw)) return raw.toUpperCase();
  return fallback;
}

function keyLabel(token) {
  const up = normalizeHotkey(token, "");
  const label = KEY_LABELS[up];
  return label ? t(label) : up || t("未设置");
}

function eventKeyToken(evt) {
  const code = String((evt && evt.code) || "");
  const key = String((evt && evt.key) || "");
  if (code === "Space" || key === " ") return "SPACE";
  if (key === "ArrowLeft") return "ARROWLEFT";
  if (key === "ArrowRight") return "ARROWRIGHT";
  if (key === "ArrowUp") return "ARROWUP";
  if (key === "ArrowDown") return "ARROWDOWN";
  if (key.length === 1 && /[a-z0-9]/i.test(key)) return key.toUpperCase();
  return "";
}

function captureHotkey(evt) {
  if (!evt || evt.ctrlKey || evt.altKey || evt.metaKey) return "";
  return eventKeyToken(evt);
}

function cleanFontName(value) {
  return String(value == null ? "" : value)
    .replace(/["'\\<>;{}\r\n\t]/g, "")
    .trim()
    .slice(0, 80);
}

// 清洗/补全任意来源的设置对象（localStorage 或导入的 JSON），返回合法副本与识别到的项数
function sanitizeAmllSettings(raw) {
  const out = { ...DEFAULT_AMLL_SETTINGS };
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return { out, count: 0 };
  const src =
    raw.settings && typeof raw.settings === "object" && !Array.isArray(raw.settings)
      ? raw.settings
      : raw;
  let count = 0;
  for (const k of Object.keys(DEFAULT_AMLL_SETTINGS)) {
    if (!(k in src)) continue;
    const def = DEFAULT_AMLL_SETTINGS[k];
    const v = src[k];
    if (typeof def === "boolean") {
      if (typeof v === "boolean") {
        out[k] = v;
        count++;
      }
    } else if (typeof def === "number") {
      const n = Number(v);
      if (Number.isFinite(n)) {
        const [lo, hi] = NUM_SETTING_RANGES[k] || [-Infinity, Infinity];
        out[k] = Math.max(lo, Math.min(hi, n));
        count++;
      }
    } else if (typeof def === "string") {
      if (typeof v === "string") {
        out[k] = v;
        count++;
      }
    }
  }
  // 兼容旧版 subLines「显示翻译 / 音译」单开关：旧配置拆成翻译、音译两个独立开关
  if (typeof src.subLines === "boolean") {
    if (!("showTrans" in src)) out.showTrans = src.subLines;
    if (!("showRoman" in src)) out.showRoman = src.subLines;
  }
  // 兼容旧版 lyricLeadOn 开关：旧配置没有 lyricLead 时换算成 0 / 100ms
  if (!("lyricLead" in src) && typeof src.lyricLeadOn === "boolean") {
    out.lyricLead = src.lyricLeadOn ? 100 : 0;
    count++;
  }
  out.lyricFont = cleanFontName(out.lyricFont);
  out.lang = out.lang === "en" ? "en" : "zh";
  for (const k of HOTKEY_FIELDS) {
    out[k] = normalizeHotkey(out[k], DEFAULT_AMLL_SETTINGS[k]);
  }
  return { out, count };
}

// 「WebUI 动画提前」滑块：网页 AMLL 播放器时间比控制台提前的毫秒数（0~240），
// 只影响网页播放器，控制台与歌词时间轴本身不变。
function lyricLeadMs() {
  const v = Number(amllSettings.lyricLead);
  return Number.isFinite(v) ? Math.max(0, Math.min(240, v)) : 0;
}

// 兼容模式包含低性能模式全部限制；低性能模式本身只削减高开销特效并减轻歌词动画
function isLowPerf() {
  return !!(amllSettings.lowPerf || amllSettings.compatMode);
}

function isCompat() {
  return !!amllSettings.compatMode;
}

function loadAmllSettings() {
  try {
    const rawText = localStorage.getItem(SETTINGS_KEY) || localStorage.getItem(LEGACY_SETTINGS_KEY);
    const raw = JSON.parse(rawText || "null");
    if (!raw || typeof raw !== "object") return;
    amllSettings = sanitizeAmllSettings(raw).out;
    // 旧项目名的设置键自动迁移到 smtc2amll.settings.v1，保留现有设置
    if (!localStorage.getItem(SETTINGS_KEY)) saveAmllSettings();
    try {
      localStorage.removeItem(LEGACY_SETTINGS_KEY);
    } catch {
      /* ignore */
    }
  } catch {
    /* ignore */
  }
}

function saveAmllSettings() {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(amllSettings));
  } catch {
    /* ignore */
  }
}

// ===== 歌词字体 =====
function ensureFontOption(name) {
  const sel = ui.setLyricFont;
  if (!sel || !name) return;
  const exists = Array.from(sel.options).some((opt) => opt.value === name);
  if (exists) return;
  const opt = document.createElement("option");
  opt.value = name;
  opt.textContent = name;
  const localGroup = $("setLyricFontLocal");
  if (localGroup) {
    localGroup.hidden = false;
    localGroup.style.display = "";
    localGroup.appendChild(opt);
  } else {
    sel.appendChild(opt);
  }
}

function updateFontHint(extra) {
  if (!ui.fontHint) return;
  const name = cleanFontName(amllSettings.lyricFont);
  const base = name ? t("当前歌词字体：{name}（需本机已安装，缺字会回退系统字体）", { name }) : t("当前使用系统默认字体");
  ui.fontHint.textContent = extra ? `${extra} · ${base}` : base;
}

async function scanLocalFonts() {
  if (!ui.fontHint) return;
  if (typeof window.queryLocalFonts !== "function") {
    updateFontHint(t("当前浏览器不支持读取本机字体列表，可从下拉列表选择常见中英文字体"));
    return;
  }
  ui.fontHint.textContent = t("正在读取本机字体（如弹出权限请选择允许）…");
  try {
    const fonts = await window.queryLocalFonts();
    const names = Array.from(
      new Set((fonts || []).map((f) => String((f && f.family) || "").trim()).filter(Boolean)),
    ).sort((a, b) => a.localeCompare(b));
    const localGroup = $("setLyricFontLocal");
    if (localGroup) {
      localGroup.innerHTML = "";
      const limit = 500;
      for (const name of names.slice(0, limit)) {
        const opt = document.createElement("option");
        opt.value = name;
        opt.textContent = name;
        localGroup.appendChild(opt);
      }
      localGroup.hidden = names.length === 0;
      localGroup.style.display = names.length === 0 ? "none" : "";
    }
    ensureFontOption(amllSettings.lyricFont);
    if (ui.setLyricFont) ui.setLyricFont.value = cleanFontName(amllSettings.lyricFont);
    const extra =
      names.length > 500
        ? t("已发现 {n} 个本机字体（下拉仅列出前 500 个）", { n: names.length })
        : t("已发现 {n} 个本机字体", { n: names.length });
    updateFontHint(extra);
  } catch (err) {
    const msg =
      err && err.name === "NotAllowedError"
        ? t("读取本机字体被拒绝（可在地址栏权限里允许 local-fonts 后重试）")
        : t("读取本机字体失败：{msg}", { msg: (err && err.message) || t("未知错误") });
    updateFontHint(msg);
  }
}

function setRangeFill(input) {
  const min = Number(input.min);
  const max = Number(input.max);
  const pct = max > min ? ((Number(input.value) - min) / (max - min)) * 100 : 0;
  input.style.setProperty("--p", `${pct}%`);
}

function syncSettingsUI() {
  const s = amllSettings;
  const lp = isLowPerf();
  const compat = isCompat();
  ui.setSpring.checked = !!s.spring;
  ui.setBlur.checked = !!s.blur;
  ui.setScale.checked = !!s.scale;
  ui.setHidePassed.checked = !!s.hidePassed;
  ui.setShowTrans.checked = !!s.showTrans;
  ui.setShowRoman.checked = !!s.showRoman;
  ui.setFillTrans.checked = !!s.fillTrans;
  ui.setAutoHide.checked = !!s.autoHide;
  ui.setToast.checked = s.toast !== false;
  if (ui.setKeepAwake) ui.setKeepAwake.checked = !!s.keepAwake;
  ui.setImmersive.checked = !!s.immersive;
  if (ui.setLang) ui.setLang.value = s.lang === "en" ? "en" : "zh";
  ui.setImmTopbar.checked = !!s.immTopbar;
  ui.setImmMeta.checked = !!s.immMeta;
  ui.setImmProgress.checked = !!s.immProgress;
  ui.setImmTransport.checked = !!s.immTransport;
  ui.setImmCard.checked = s.immCard !== false;
  ui.setImmLyrics.checked = s.immLyrics !== false;
  ui.setHotkeys.checked = s.hotkeys !== false;
  ui.setCard3d.checked = s.card3d !== false;
  ui.setVinylSlide.checked = s.vinylSlide !== false;
  ui.setBeat.checked = !!s.beatPulse;
  ui.setSpectrum.checked = !!s.spectrum;
  ui.setBgFlow.checked = !!s.bgFlow;
  ui.setBgAurora.checked = !!s.bgAurora;
  ui.setPaletteAnim.checked = !!s.paletteAnim;
  ui.setSway.checked = !!s.cardSway;
  ui.setVinylSpin.checked = !!s.vinylSpin;
  ui.setGlare.checked = !!s.glare;
  ui.setAura.checked = !!s.cardAura;
  ui.setSwapAnim.checked = !!s.swapAnim;
  ui.setLowPerf.checked = !!s.lowPerf;
  ui.setLowPerf.disabled = compat;
  const lpRow = ui.setLowPerf.closest(".set-row");
  if (lpRow) lpRow.classList.toggle("is-disabled", compat);
  if (ui.setCompatMode) ui.setCompatMode.checked = compat;
  if (ui.setPerfGuard) ui.setPerfGuard.checked = s.perfGuard !== false;
  if (ui.setWebUiEnabled && backendConfig) {
    ui.setWebUiEnabled.checked = backendConfig.webui_enabled !== false;
  }
  const hotkeyInputs = {
    hotkeyToggle: ui.setHotkeyToggle,
    hotkeyPrev: ui.setHotkeyPrev,
    hotkeyNext: ui.setHotkeyNext,
    immersiveKey: ui.setImmersiveKey,
  };
  const hkOff = s.hotkeys === false;
  for (const k of HOTKEY_FIELDS) {
    const inp = hotkeyInputs[k];
    if (!inp) continue;
    if (document.activeElement !== inp) inp.value = keyLabel(s[k]);
    inp.disabled = hkOff;
  }
  if (ui.setLyricFont) {
    const fn = cleanFontName(s.lyricFont);
    ensureFontOption(fn);
    ui.setLyricFont.value = fn;
    updateFontHint();
  }
  const fg = Number.isFinite(Number(s.flashGain)) ? Math.max(0, Math.min(2, Number(s.flashGain))) : 1;
  const bgSpeed = Number.isFinite(Number(s.bgSpeed)) ? Math.max(0.25, Math.min(2, Number(s.bgSpeed))) : 1;
  const swayAmp = Number.isFinite(Number(s.swayAmp)) ? Math.max(0, Math.min(1.5, Number(s.swayAmp))) : 1;
  const lead = lyricLeadMs();
  ui.setFadeWidth.value = String(Math.round(s.fadeWidth * 100));
  ui.setAlignPos.value = String(Math.round(s.alignPos * 100));
  ui.setFontSize.value = String(Math.round(s.fontSize * 100));
  ui.setLineWidth.value = String(Math.round(s.lineWidth * 100));
  ui.setBgBlur.value = String(Math.round(s.bgBlur));
  ui.setFlashGain.value = String(Math.round(fg * 100));
  ui.setLyricLead.value = String(Math.round(lead));
  ui.setBgSpeed.value = String(Math.round(bgSpeed * 100));
  ui.setSwayAmp.value = String(Math.round(swayAmp * 100));
  for (const input of [
    ui.setFadeWidth, ui.setAlignPos, ui.setFontSize, ui.setLineWidth, ui.setBgBlur,
    ui.setFlashGain, ui.setLyricLead, ui.setBgSpeed, ui.setSwayAmp,
  ]) {
    setRangeFill(input);
  }
  ui.valFadeWidth.textContent = Number(s.fadeWidth).toFixed(2);
  ui.valAlignPos.textContent = `${Math.round(s.alignPos * 100)}%`;
  ui.valFontSize.textContent = `${Math.round(s.fontSize * 100)}%`;
  ui.valLineWidth.textContent = `${Math.round(s.lineWidth * 100)}%`;
  ui.valBgBlur.textContent = `${Math.round(s.bgBlur)}px`;
  ui.valFlashGain.textContent = `${Math.round(fg * 100)}%`;
  ui.valLyricLead.textContent = `${Math.round(lead)}ms`;
  ui.valBgSpeed.textContent = `${Math.round(bgSpeed * 100)}%`;
  ui.valSwayAmp.textContent = `${Math.round(swayAmp * 100)}%`;
  // 低性能/兼容模式强制接管所有特效，对应开关/滑块暂时置灰（数值保留，关闭后恢复）
  for (const row of document.querySelectorAll("[data-fx='1']")) {
    row.classList.toggle("is-disabled", lp);
    for (const input of row.querySelectorAll("input")) input.disabled = lp;
  }
  updateWakeHint();
}

const IDLE_HIDE_MS = 5000;
let chromeIdleTimer = 0;

function armChromeIdle() {
  clearTimeout(chromeIdleTimer);
  chromeIdleTimer = 0;
  document.body.classList.remove("ui-idle");
  // 空闲自动隐藏：5 秒无鼠标 / 触摸 / 按键后同时隐藏右上角控件与鼠标指针；
  // 沉浸模式不显示控件，但指针同样在 5 秒不动后隐藏，移动即恢复。
  if (!amllSettings.autoHide) return;
  chromeIdleTimer = setTimeout(() => {
    chromeIdleTimer = 0;
    if (!amllSettings.autoHide) return;
    if (!document.hidden) document.body.classList.add("ui-idle");
  }, IDLE_HIDE_MS);
}

let appliedLang = "";

let lastFullData = null;
let lastBpmFrame = null;

// 切换界面语言时重新计算由 JS 动态写入的状态文案（标题/占位、歌词状态、徽章、偏移、提示等）
function refreshTrackLanguage() {
  const data = lastFullData;
  const waitingTitle = t("等待播放");
  const waitingArtist = t("在 Spotify 等播放器中播放音乐");
  if (!data || !data.title) {
    ui.title.textContent = waitingTitle;
    ui.artist.textContent = waitingArtist;
    ui.album.textContent = "";
    if (data) {
      setMessage(t("等待媒体播放…"));
      ui.sourceBadge.style.display = "none";
    } else if (!clock.loaded) {
      setMessage(t("正在连接播放状态…"));
    }
    applyPlayState();
    return;
  }
  ui.title.textContent = data.title;
  ui.artist.textContent = data.artist || "";
  ui.album.textContent = data.album || "";
  const hasLines = Array.isArray(data.lines) && data.lines.length > 0;
  if (!hasLines) {
    if (data.lyric_status === "miss") setMessage(t("暂无歌词"));
    else if (data.lyric_status === "loading" || data.lyric_gen !== data.gen) setMessage(t("歌词加载中…"));
    else setMessage(t("暂无歌词"));
  } else {
    setMessage("");
  }
  let badge = "";
  if (data.title && !(data.lyric_source && data.lyric_rev && data.lines && data.lines.length)) {
    if (data.lyric_status === "loading") badge = t("歌词加载中");
    else if (data.lyric_status === "miss") badge = t("无歌词");
  }
  ui.sourceBadge.textContent = badge;
  ui.sourceBadge.style.display = badge ? "" : "none";
  fitTrackText();
  applyPlayState();
}

function refreshLanguageUI() {
  syncSettingsUI();
  syncBackendConfigUI();
  updateFontHint();
  updateWakeHint();
  updatePerfGuardUi(performance.now(), true);
  if (lastBpmFrame) updateBpmHint(lastBpmFrame);
  applyOffsetBadge(clock.offsetDelta);
  if (ui.cfgHint && backendConfig) {
    ui.cfgHint.textContent = t("已读取 config.json · 修改后自动保存并实时生效");
  }
  refreshTrackLanguage();
}

// 背景流动层 / 极光按 400px 小纹理渲染，再用 CSS scale 放大到旧版视觉尺寸（140vmax / 96vmax）。
// 预模糊源图只有 160×160，放大后观感一致，但合成层纹理显存从上百 MB 降到约 1MB。
function updateBackdropScale() {
  const vmax = Math.max(window.innerWidth || 1920, window.innerHeight || 1080) / 100;
  const blobScale = (140 * vmax) / 400;
  root.style.setProperty("--bg-blob-scale", blobScale.toFixed(4));
  root.style.setProperty("--bg-aurora-scale", ((96 * vmax) / 400).toFixed(4));
  // 元素级高斯模糊（和旧版一样连 border-radius 边缘一起虚化）：视觉模糊量 bgBlur*0.73，
  // 作用在 400px 小纹理上需要除以缩放倍数，换算成元素本地 px
  const blurPx = Math.max(20, Math.min(160, Number(amllSettings.bgBlur) || 90)) * 0.73;
  root.style.setProperty("--cover-layer-blur", `${(blurPx / blobScale).toFixed(2)}px`);
}

function applyAmllSettings() {
  const s = amllSettings;
  const lp = isLowPerf();
  const compat = isCompat();
  const fxOn = (k) => !lp && !!s[k];
  const lang = s.lang === "en" ? "en" : "zh";
  setLang(lang);
  if (lang !== appliedLang) {
    appliedLang = lang;
    document.documentElement.lang = lang === "en" ? "en" : "zh-CN";
    document.body.classList.toggle("lang-en", lang === "en");
    applyStaticI18n(root, lang);
    refreshLanguageUI();
  }
  try {
    // 低性能：弹簧改为 CSS 过渡滚动（交给合成器，省逐帧 JS 弹簧计算）、关模糊滤镜；
    // 缩放强调 AMLL 官方说明开销微乎其微，保留以维持观感；兼容模式则全部关闭。
    player.setEnableSpring(!lp && !!s.spring);
    player.setEnableBlur(!lp && !!s.blur);
    player.setEnableScale(compat ? false : !!s.scale);
    player.setHidePassedLines(!!s.hidePassed);
    player.setWordFadeWidth(Math.max(0.0001, Number(s.fadeWidth) || 0.5));
    player.setAlignPosition(Math.max(0.1, Math.min(0.9, Number(s.alignPos) || 0.5)));
  } catch {
    /* ignore */
  }
  try {
    // 低性能模式关闭自动跳转推导，减少每帧比较计算（显式 seek 仍由 pendingSeek 传入）
    if (typeof player.setEnableAutoSeekDetection === "function") {
      player.setEnableAutoSeekDetection(!lp);
    }
  } catch {
    /* ignore */
  }
  root.style.setProperty("--amll-font-scale", String(s.fontSize));
  root.style.setProperty("--amll-line-aspect", String(s.lineWidth));
  root.style.setProperty("--bg-blur", `${s.bgBlur}px`);
  // 「背景模糊」沿用旧语义（px）：更新元素级模糊半径（并重烘焙颜色，保持与旧版一致的虚化程度）
  updateBackdropScale();
  scheduleCoverBlurRebuild();
  const lyricFont = cleanFontName(s.lyricFont);
  if (lyricFont) {
    root.style.setProperty(
      "--lyric-font",
      `"${lyricFont}", -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif`,
    );
  } else {
    root.style.removeProperty("--lyric-font");
  }
  const bgSpeed = Number.isFinite(Number(s.bgSpeed)) ? Math.max(0.25, Math.min(2, Number(s.bgSpeed))) : 1;
  root.style.setProperty("--bg-dur-scale", String(1 / bgSpeed));
  document.body.classList.toggle("hide-trans", !s.showTrans);
  document.body.classList.toggle("hide-roman", !s.showRoman);
  document.body.classList.toggle("immersive-mode", !!s.immersive);
  document.body.classList.toggle("low-perf", lp);
  document.body.classList.toggle("compat-mode", compat);
  document.body.classList.toggle("fx-no-beat", !s.beatPulse || lp);
  document.body.classList.toggle("fx-no-bgflow", !fxOn("bgFlow"));
  document.body.classList.toggle("fx-no-aurora", !fxOn("bgAurora"));
  document.body.classList.toggle("fx-no-sway", compat || s.cardSway === false);
  document.body.classList.toggle("fx-no-glare", !fxOn("glare"));
  document.body.classList.toggle("fx-no-cardaura", !fxOn("cardAura"));
  document.body.classList.toggle("fx-2d-card", !fxOn("card3d"));
  // 低性能保留黑胶滑出的 GPU 过渡（视觉效果好且几乎零开销），兼容模式才直接跳变
  document.body.classList.toggle("fx-no-vinylslide", compat || s.vinylSlide === false);
  // 沉浸模式保留哪些元素
  document.body.classList.toggle("imm-show-topbar", !!s.immTopbar);
  document.body.classList.toggle("imm-show-meta", !!s.immMeta);
  document.body.classList.toggle("imm-show-progress", !!s.immProgress);
  document.body.classList.toggle("imm-show-transport", !!s.immTransport);
  document.body.classList.toggle("imm-show-card", s.immCard !== false);
  document.body.classList.toggle("imm-show-lyrics", s.immLyrics !== false);
  if (s.toast === false) {
    clearTimeout(toastTimer);
    ui.toast.classList.remove("show");
  }
  if (lp) visual.resetSpectrum();
  scheduleCenterShift();
  armChromeIdle();
  syncSpectrumStream();
  syncWakeLock();
  needsPlayerSync = true;
  settleUntil = performance.now() + (lp ? 150 : 900);
  syncSettingsUI();
  romanLayout.schedule(30);
}

// ===== 保持屏幕常亮（Screen Wake Lock API + 静音视频兼容回退） =====
// 首选 Screen Wake Lock API（安全上下文 + 支持的浏览器：桌面 Chrome/Edge、Android、iOS 16.4+ Safari 等）；
// 浏览器没有 Wake Lock 或请求失败时（iPadOS 15 及更早、局域网纯 HTTP 地址等），
// 回退为循环播放极小静音视频（NoSleep 思路），移动端浏览器会因此保持屏幕点亮。
// 注意：视频回退需要一次用户手势（点一下页面/开关）才能起播，这是系统自动播放策略决定的。
let wakeLock = null;
let wakeRequesting = false;
let wakeError = "";
let wakeVideo = null;
let wakeVideoPlaying = false;
let wakeVideoBlocked = false; // play() 被自动播放策略拦截，等待一次用户手势
let wakeGuardTimer = 0;

function wakeLockSupported() {
  return typeof navigator !== "undefined" && "wakeLock" in navigator && typeof navigator.wakeLock?.request === "function";
}

function wakeVideoSupported() {
  if (typeof document === "undefined") return false;
  try {
    const v = document.createElement("video");
    return !!(v.canPlayType && v.canPlayType("video/mp4") !== "");
  } catch {
    return false;
  }
}

function ensureWakeVideo() {
  if (wakeVideo) return wakeVideo;
  const v = document.createElement("video");
  v.setAttribute("playsinline", "");
  v.setAttribute("webkit-playsinline", "");
  v.setAttribute("x5-playsinline", "");
  v.muted = true;
  v.defaultMuted = true;
  v.setAttribute("muted", "");
  v.loop = true;
  v.setAttribute("loop", "");
  v.preload = "auto";
  v.setAttribute("aria-hidden", "true");
  v.tabIndex = -1;
  v.disablePictureInPicture = true;
  v.setAttribute("disablepictureinpicture", "");
  // 留在文档流内且保持非零尺寸：iOS 对 display:none / 零尺寸视频不会真正播放
  v.style.cssText = "position:fixed;left:0;bottom:0;width:2px;height:2px;opacity:0.01;pointer-events:none;z-index:-1;";
  for (const [type, src] of [["video/mp4", WAKE_MP4], ["video/webm", WAKE_WEBM]]) {
    const s = document.createElement("source");
    s.type = type;
    s.src = src;
    v.appendChild(s);
  }
  v.addEventListener("play", () => {
    if (v !== wakeVideo) return;
    wakeVideoPlaying = true;
    wakeVideoBlocked = false;
    updateWakeHint();
  });
  v.addEventListener("pause", () => {
    if (v !== wakeVideo) return;
    wakeVideoPlaying = false;
    updateWakeHint();
  });
  document.body.appendChild(v);
  wakeVideo = v;
  return v;
}

function pauseWakeVideo() {
  wakeVideoPlaying = false;
  wakeVideoBlocked = false;
  if (wakeVideo) {
    try {
      wakeVideo.pause();
      wakeVideo.currentTime = 0;
    } catch {
      /* ignore */
    }
  }
}

function armWakeGuard() {
  if (wakeGuardTimer) return;
  // 视频回退模式每隔几秒自检一次：后台回来被系统暂停、被其他应用打断后自动续播
  wakeGuardTimer = window.setInterval(() => {
    if (!amllSettings.keepAwake) return;
    if (document.hidden || wakeRequesting || wakeLock) return;
    if (wakeVideo && wakeVideoPlaying && !wakeVideo.paused && !wakeVideo.ended) return;
    // 只有“没有 Wake Lock 可用”或“已经在用视频回退”时自检续播；
    // 原生 API 可用但请求失败的（如桌面未聚焦）不在这里循环重试
    if (wakeLockSupported() && !wakeVideo) return;
    syncWakeLock();
  }, 8000);
}

function updateWakeHint() {
  if (!ui.wakeHint) return;
  const canNative = wakeLockSupported();
  const canVideo = wakeVideoSupported();
  if (!amllSettings.keepAwake) {
    ui.wakeHint.textContent = canNative || canVideo
      ? t("屏幕常亮未开启（开启后本页面在前台时屏幕不会自动熄灭）")
      : t("屏幕常亮未开启（当前浏览器不支持屏幕常亮）");
    return;
  }
  if (wakeLock) {
    ui.wakeHint.textContent = t("屏幕常亮已生效：页面在前台时保持屏幕常亮");
    return;
  }
  if (wakeVideoPlaying) {
    ui.wakeHint.textContent = t("屏幕常亮已生效（视频兼容模式：用于不支持 Wake Lock 的浏览器，如 iPad / 局域网 HTTP）");
    return;
  }
  if (wakeRequesting) {
    ui.wakeHint.textContent = t("已请求屏幕常亮，等待浏览器授予…");
    return;
  }
  if (wakeVideoBlocked) {
    ui.wakeHint.textContent = t("屏幕常亮待激活：轻触页面任意位置即可生效（视频兼容模式）");
    return;
  }
  if (!canNative && !canVideo) {
    ui.wakeHint.textContent = t("当前环境不支持屏幕常亮：浏览器既没有 Wake Lock API，也无法播放兼容视频（可改用 HTTPS / localhost 访问，或在系统设置里关闭自动锁屏）");
    return;
  }
  if (wakeError) {
    ui.wakeHint.textContent = t("屏幕常亮暂不可用：{msg}（切回前台会自动重试）", { msg: wakeError });
    return;
  }
  ui.wakeHint.textContent = t("屏幕常亮未生效，正在重试…");
}

async function syncWakeLock() {
  const want = !!amllSettings.keepAwake;
  if (!want) {
    wakeError = "";
    wakeVideoBlocked = false;
    pauseWakeVideo();
    if (wakeLock) {
      const lock = wakeLock;
      wakeLock = null;
      try {
        await lock.release();
      } catch {
        /* ignore */
      }
    }
    updateWakeHint();
    return;
  }
  armWakeGuard();
  if (document.hidden) {
    updateWakeHint();
    return;
  }
  if (wakeVideo && wakeVideo.paused) wakeVideoPlaying = false;

  // 1) 原生 Wake Lock
  if (wakeLockSupported()) {
    if (wakeLock) {
      pauseWakeVideo();
      updateWakeHint();
      return;
    }
    if (wakeRequesting) {
      updateWakeHint();
      return;
    }
    wakeRequesting = true;
    updateWakeHint();
    try {
      const lock = await navigator.wakeLock.request("screen");
      wakeRequesting = false;
      // 若请求期间被关闭或切后台，立即释放掉刚拿到的锁
      if (!amllSettings.keepAwake || document.hidden) {
        try {
          await lock.release();
        } catch {
          /* ignore */
        }
        updateWakeHint();
        return;
      }
      wakeLock = lock;
      wakeError = "";
      pauseWakeVideo();
      lock.addEventListener("release", () => {
        if (wakeLock === lock) wakeLock = null;
        updateWakeHint();
        // 系统释放（切后台回来、省电策略等）后自动重取 / 回退
        if (amllSettings.keepAwake && !document.hidden) syncWakeLock();
      });
      updateWakeHint();
      return;
    } catch (err) {
      wakeRequesting = false;
      wakeError = (err && (err.message || err.name)) || t("权限被拒绝");
      // 不直接返回：继续尝试视频回退（部分浏览器暴露了 API 但实际拒绝）
    }
  }

  // 2) 视频回退
  if (wakeVideoSupported()) {
    if (wakeVideoPlaying) {
      updateWakeHint();
      return;
    }
    try {
      const v = ensureWakeVideo();
      await v.play();
      if (!amllSettings.keepAwake || document.hidden) {
        pauseWakeVideo();
        updateWakeHint();
        return;
      }
      wakeVideoPlaying = true;
      wakeVideoBlocked = false;
      wakeError = "";
    } catch (err) {
      wakeVideoPlaying = false;
      // 自动播放被拦截：等一次用户手势（点开关 / 点页面）再起播
      wakeVideoBlocked = true;
    }
  }
  updateWakeHint();
}

// 首次用户手势兜底：设置已保存为开启、但页面是刷新后自动恢复的场景，视频需要一次点击才能起播
function retryWakeOnGesture() {
  if (!amllSettings.keepAwake || document.hidden || wakeRequesting) return;
  if (wakeLock) return;
  if (wakeVideoPlaying && wakeVideo && !wakeVideo.paused) return;
  syncWakeLock();
}
for (const evt of ["pointerdown", "touchend", "click", "keydown"]) {
  window.addEventListener(evt, retryWakeOnGesture, { passive: true, capture: true });
}
window.addEventListener("focus", retryWakeOnGesture);

function updateAmllSetting(key, value) {
  amllSettings[key] = value;
  saveAmllSettings();
  applyAmllSettings();
  if (key === "fillTrans" && value) {
    lastFillKey = "";
    requestTranslationFill(true);
  }
}

// ===== 移动端：沉浸模式下长按屏幕 5 秒退出 =====
// 触摸 / 触控笔按下后原地保持 5 秒；移动超过 20px、提前抬手或浏览器接管滚动都会取消。
const HOLD_EXIT_MS = 5000;
let holdExitTimer = 0;
let holdExitPointer = null;
let holdExitOrigin = null;

function immersiveExitHint() {
  const coarse = typeof window.matchMedia === "function" && window.matchMedia("(pointer: coarse)").matches;
  return coarse ? t("长按屏幕 5 秒退出") : t("按 {key} 退出", { key: keyLabel(amllSettings.immersiveKey || "F") });
}

function cancelHoldExit() {
  if (holdExitTimer) clearTimeout(holdExitTimer);
  holdExitTimer = 0;
  holdExitPointer = null;
  holdExitOrigin = null;
  if (ui.holdExit) ui.holdExit.classList.remove("show");
}

function startHoldExit(evt) {
  if (!amllSettings.immersive || !evt) return;
  if (evt.pointerType === "mouse") return;
  if (evt.isPrimary === false) return;
  if (holdExitTimer) return; // 已有手指在计时，忽略第二根手指
  if (!ui.amllModal.classList.contains("hidden") || !ui.pickModal.classList.contains("hidden") || !ui.kugouPanel.classList.contains("hidden")) return;
  const target = evt.target;
  if (
    target && target.closest &&
    target.closest("button, a, input, textarea, select, label, [role='button'], .modal")
  ) {
    return;
  }
  cancelHoldExit();
  holdExitPointer = evt.pointerId;
  holdExitOrigin = { x: evt.clientX, y: evt.clientY };
  if (ui.holdExit) ui.holdExit.classList.add("show");
  holdExitTimer = setTimeout(() => {
    holdExitTimer = 0;
    holdExitPointer = null;
    holdExitOrigin = null;
    if (ui.holdExit) ui.holdExit.classList.remove("show");
    if (amllSettings.immersive) toggleImmersive(false);
  }, HOLD_EXIT_MS);
}

function moveHoldExit(evt) {
  if (!holdExitTimer || !holdExitOrigin || !evt || evt.pointerId !== holdExitPointer) return;
  const dx = Number(evt.clientX) - holdExitOrigin.x;
  const dy = Number(evt.clientY) - holdExitOrigin.y;
  if (dx * dx + dy * dy > 20 * 20) cancelHoldExit();
}

window.addEventListener("pointerdown", startHoldExit, { passive: true });
window.addEventListener("pointermove", moveHoldExit, { passive: true });
window.addEventListener("pointerup", cancelHoldExit, { passive: true });
window.addEventListener("pointercancel", cancelHoldExit, { passive: true });
window.addEventListener("blur", cancelHoldExit);

function toggleImmersive(force) {
  const next = typeof force === "boolean" ? force : !amllSettings.immersive;
  if (next === amllSettings.immersive) return;
  cancelHoldExit();
  updateAmllSetting("immersive", next);
  if (next) {
    if (!ui.amllModal.classList.contains("hidden")) closeSettings();
    if (!ui.pickModal.classList.contains("hidden")) closePicker();
    toast(t("沉浸模式已开启 · {hint}", { hint: immersiveExitHint() }), 2800);
  } else {
    toast(t("已退出沉浸模式"), 1800);
  }
  armChromeIdle();
}

let lastFillKey = "";

async function requestTranslationFill(force) {
  const key = lyricKey;
  if (!key) return;
  if (!force && lastFillKey === key) return;
  lastFillKey = key;
  try {
    const res = await fetch("/api/fill_translations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
    const r = await res.json();
    if (r.ok && r.added > 0) toast(t("翻译补全 +{n} 条", { n: r.added }));
    else if (force && r.ok) toast(t("没有可补全的译文"));
    else if (force && !r.ok) toast(r.error || t("翻译补全失败"));
  } catch {
    if (force) toast(t("翻译补全失败，请检查连接"));
  }
}

let backendConfig = null;

function syncBackendConfigUI() {
  if (!backendConfig) return;
  const offs = backendConfig.source_offsets || {};
  for (const input of ui.cfgInputs) {
    const site = input.dataset.site;
    if (site === "default") {
      input.value = String(backendConfig.default_offset_ms ?? 100);
    } else if (Object.prototype.hasOwnProperty.call(offs, site)) {
      input.value = String(offs[site]);
    }
  }
  const mode = backendConfig.console_mode === "log" ? "log" : "lyrics";
  const webOn = backendConfig.webui_enabled !== false;
  if (ui.setWebUiEnabled) ui.setWebUiEnabled.checked = webOn;
  if (ui.cfgConsoleMode) {
    for (const btn of ui.cfgConsoleMode.querySelectorAll(".seg-btn")) {
      const on = btn.dataset.mode === mode;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      btn.disabled = !webOn;
    }
  }
}

async function loadBackendConfig() {
  if (!ui.cfgHint) return;
  try {
    const res = await fetch("/api/config");
    const data = await res.json();
    if (!data || !data.ok) throw new Error((data && data.error) || t("读取失败"));
    backendConfig = data;
    syncBackendConfigUI();
    ui.cfgHint.textContent = t("已读取 config.json · 修改后自动保存并实时生效");
  } catch (err) {
    ui.cfgHint.textContent = t("读取 config.json 失败：{msg}", { msg: err && err.message ? err.message : t("连接失败") });
  }
}

async function patchBackendConfig(payload, okHint) {
  try {
    const res = await fetch("/api/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!data || !data.ok) throw new Error((data && data.error) || t("保存失败"));
    backendConfig = data;
    syncBackendConfigUI();
    if (ui.cfgHint && okHint) ui.cfgHint.textContent = okHint;
    return true;
  } catch (err) {
    syncBackendConfigUI();
    const msg = err && err.message ? err.message : t("保存失败");
    if (ui.cfgHint) ui.cfgHint.textContent = t("保存 config.json 失败：{msg}", { msg });
    toast(t("保存失败：{msg}", { msg }), 3000);
    return false;
  }
}

function openSettings() {
  if (!ui.pickModal.classList.contains("hidden")) closePicker();
  ui.amllModal.classList.remove("hidden");
  syncSettingsUI();
  updatePerfGuardUi(performance.now(), true);
  loadBackendConfig();
}

function closeSettings() {
  closeResetConfirm();
  ui.amllModal.classList.add("hidden");
}

/* ── 可拖动弹窗（WebUI 设置 / 选择歌词 / 酷狗歌单） ───────────────── */
function makeDraggable(box, handle) {
  if (!box || !handle || box.dataset.dragReady) return;
  box.dataset.dragReady = "1";
  let sx = 0, sy = 0, ox = 0, oy = 0, active = false, pid = null;
  const apply = () => { box.style.translate = `${ox}px ${oy}px`; };
  handle.addEventListener("pointerdown", (e) => {
    if (e.target.closest && e.target.closest("button, input, a, select")) return;
    active = true; pid = e.pointerId;
    sx = e.clientX; sy = e.clientY;
    ox = Number(box.dataset.dx || 0); oy = Number(box.dataset.dy || 0);
    handle.classList.add("dragging");
    try { handle.setPointerCapture(pid); } catch { /* ignore */ }
    e.preventDefault();
  });
  handle.addEventListener("pointermove", (e) => {
    if (!active || e.pointerId !== pid) return;
    const maxX = Math.max(40, window.innerWidth - 140);
    const maxY = Math.max(40, window.innerHeight - 90);
    ox = Math.max(-maxX, Math.min(maxX, ox + e.clientX - sx));
    oy = Math.max(-maxY, Math.min(maxY, oy + e.clientY - sy));
    sx = e.clientX; sy = e.clientY;
    box.dataset.dx = String(ox); box.dataset.dy = String(oy);
    apply();
  });
  const finish = (e) => {
    if (!active || (e && e.pointerId !== pid)) return;
    active = false;
    handle.classList.remove("dragging");
    try { handle.releasePointerCapture(pid); } catch { /* ignore */ }
  };
  handle.addEventListener("pointerup", finish);
  handle.addEventListener("pointercancel", finish);
}

/* ── 酷狗歌单侧边浮动窗口：读取 / 选歌 ─────────────────────────────── */
let kgQueueData = null;
let kgQueueLoading = false;

function openKugouPanel() {
  if (!ui.kugouPanel) return;
  if (!ui.amllModal.classList.contains("hidden")) closeSettings();
  if (!ui.pickModal.classList.contains("hidden")) closePicker();
  ui.kugouPanel.classList.remove("hidden");
  loadKugouQueue();
}

function closeKugouPanel() {
  if (ui.kugouPanel) ui.kugouPanel.classList.add("hidden");
}

async function loadKugouQueue() {
  if (kgQueueLoading || !ui.kgQueueList) return;
  kgQueueLoading = true;
  ui.kgQueueList.innerHTML = '<div class="kg-queue-empty">加载歌单中…</div>';
  try {
    const res = await fetch("/api/kugou/queue");
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "读取失败");
    kgQueueData = data;
    ui.kgQueueSub.textContent = `${data.name || "我喜欢"} · ${data.total} 首`;
    renderKugouRows();
  } catch (err) {
    kgQueueData = null;
    ui.kgQueueList.innerHTML = "";
    const div = document.createElement("div");
    div.className = "kg-queue-empty";
    div.textContent = "歌单读取失败：" + (err && err.message ? err.message : "");
    ui.kgQueueList.appendChild(div);
  } finally {
    kgQueueLoading = false;
  }
}

function renderKugouRows() {
  if (!kgQueueData || !ui.kgQueueList) return;
  const q = (ui.kgQueueSearch.value || "").trim().toLowerCase();
  const items = kgQueueData.items || [];
  const frag = document.createDocumentFragment();
  let shown = 0;
  const cur = kgQueueData.current_index;
  for (const it of items) {
    const hay = ((it.name || "") + " " + (it.artist || "") + " " + (it.title || "")).toLowerCase();
    if (q && !hay.includes(q)) continue;
    shown++;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "kg-queue-item" + (it.index === cur ? " current" : "");
    btn.title = it.name || it.title || "";
    const num = document.createElement("span");
    num.className = "kg-queue-num";
    num.textContent = String(it.index + 1);
    const text = document.createElement("span");
    text.className = "kg-queue-text";
    const nm = document.createElement("div");
    nm.className = "kg-queue-name";
    nm.textContent = it.title || it.name || "";
    const ar = document.createElement("div");
    ar.className = "kg-queue-artist";
    ar.textContent = it.artist || "";
    text.append(nm, ar);
    const dur = document.createElement("span");
    dur.className = "kg-queue-dur";
    dur.textContent = fmtTime(it.duration_ms || 0);
    btn.append(num, text, dur);
    btn.addEventListener("click", () => playKugouIndex(it.index, it.name || it.title || ""));
    frag.appendChild(btn);
  }
  ui.kgQueueList.innerHTML = "";
  if (!shown) {
    const empty = document.createElement("div");
    empty.className = "kg-queue-empty";
    empty.textContent = q ? "没有匹配的歌曲" : "歌单为空";
    ui.kgQueueList.appendChild(empty);
  } else {
    ui.kgQueueList.appendChild(frag);
  }
}

async function playKugouIndex(index, label) {
  try {
    toast(`正在切到 ${label || "歌曲"}…`, 1600);
    const res = await fetch("/api/kugou/play", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ index }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "切歌失败");
    if (kgQueueData) {
      kgQueueData.current_index = index;
      kgQueueData.playing = true;
      renderKugouRows();
    }
    toast("已切换到 " + (data.title || label || "歌曲"), 2000);
  } catch (err) {
    toast("切歌失败：" + (err && err.message ? err.message : ""), 2600);
  }
}

makeDraggable(ui.amllModal.querySelector(".modal-card"), ui.amllModal.querySelector(".modal-head"));
makeDraggable(ui.pickModal.querySelector(".modal-card"), ui.pickModal.querySelector(".modal-head"));
makeDraggable(ui.kugouPanel, ui.kgQueueHead);

let activeLyricKey = "";
let pickPayload = null;
let pickCacheGen = -1;
let pickBusy = false;
let currentPlayer = null;

const PLAYER_ICONS = {
  spotify: `<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm4.6 14.4a.62.62 0 0 1-.86.21c-2.35-1.44-5.3-1.76-8.79-.96a.62.62 0 1 1-.28-1.21c3.8-.87 7.08-.5 9.72 1.11.3.18.39.58.21.85Zm1.23-2.74a.78.78 0 0 1-1.07.26c-2.69-1.65-6.79-2.13-9.97-1.17a.78.78 0 0 1-.45-1.49c3.64-1.1 8.16-.56 11.24 1.33.37.22.49.7.25 1.07Zm.1-2.86C14.7 9.06 9.82 8.9 6.74 9.84a.94.94 0 1 1-.54-1.8c3.54-1.07 8.91-.86 12.43 1.23a.94.94 0 0 1-.7 1.67Z"/></svg>`,
  qq: `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="9.2" stroke="currentColor" stroke-width="1.7"/><path d="M10.4 15.8V8.1l5-1.1v7.1" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><circle cx="8.9" cy="15.9" r="1.7" fill="currentColor"/><circle cx="13.9" cy="14.6" r="1.7" fill="currentColor"/></svg>`,
  netease: `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 3.2a8.8 8.8 0 1 0 8.4 11.4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/><path d="M12.4 7.6c2.7 1.3 4.1 3.4 4.1 6.2 0 1.7-1.1 3.1-2.8 3.1-1.5 0-2.6-1-2.6-2.5 0-1.3.9-2.3 2.4-2.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><circle cx="8.6" cy="17.4" r="1.6" fill="currentColor"/><path d="M8.6 17.4v-5.1l3.8-.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  kugou: `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="3.5" width="17" height="17" rx="4.2" stroke="currentColor" stroke-width="1.7"/><path d="M9 7.4v9.2M13.8 7.4 9 12l4.8 4.6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  apple: `<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M16.6 12.9c0-2.1 1.7-3.1 1.8-3.2-1-1.5-2.5-1.7-3-1.7-1.3-.1-2.5.8-3.1.8-.6 0-1.6-.8-2.7-.7-1.4 0-2.7.8-3.4 2-1.5 2.5-.4 6.2 1 8.2.7 1 1.5 2.1 2.6 2 1 0 1.4-.7 2.7-.7s1.6.7 2.7.7c1.1 0 1.8-1 2.5-2 .8-1.1 1.1-2.2 1.1-2.3-.1 0-2.2-.9-2.2-3.1ZM14.5 5.7c.6-.7 1-1.7.9-2.7-.9 0-1.9.6-2.5 1.3-.5.6-1 1.7-.9 2.6 1 .1 2-.5 2.5-1.2Z"/></svg>`,
  foobar: `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="8.6" stroke="currentColor" stroke-width="1.7"/><circle cx="12" cy="12" r="2.3" fill="currentColor"/><path d="M12 12 17 7" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>`,
  lyricify: `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M4.5 7h10M4.5 11.5h7M4.5 16h8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><circle cx="17.2" cy="15.4" r="2.5" fill="currentColor"/><path d="M19.7 15.4V6.8l-3.4.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  music: `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M9.2 17.6V5.6l10.2-2v11.2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="6.5" cy="17.7" r="2.6" fill="currentColor"/><circle cx="16.7" cy="14.9" r="2.6" fill="currentColor"/></svg>`,
};

function playerIconKey(name) {
  const low = (name || "").toLowerCase();
  if (low.includes("spotify")) return "spotify";
  if (low.includes("qq")) return "qq";
  if (low.includes("网易") || low.includes("netease") || low.includes("cloudmusic")) return "netease";
  if (low.includes("酷狗") || low.includes("kugou")) return "kugou";
  if (low.includes("apple") || low.includes("itunes")) return "apple";
  if (low.includes("foobar")) return "foobar";
  if (low.includes("lyricify")) return "lyricify";
  return "music";
}

function renderPlayer(player) {
  const name = (player || "").trim();
  if (name === currentPlayer) return;
  currentPlayer = name;
  ui.playerName.textContent = name;
  ui.playerIcon.innerHTML = PLAYER_ICONS[playerIconKey(name)] || PLAYER_ICONS.music;
  ui.playerStatus.style.display = name ? "" : "none";
  ui.playerStatus.title = name ? `${clock.playing ? t("正在播放") : t("已暂停")} · ${name}` : "";
  if (ui.kugouBtn) {
    const isKugou = playerIconKey(name) === "kugou";
    ui.kugouBtn.style.display = isKugou ? "" : "none";
    if (!isKugou && ui.kugouPanel && !ui.kugouPanel.classList.contains("hidden")) closeKugouPanel();
  }
}

const clock = {
  gen: -1,
  pos: 0,
  local: performance.now(),
  dur: 0,
  playing: false,
  rate: 1,
  offset: 0,
  offsetDelta: 0,
  loaded: false,
};

let activeLines = [];
let lyricKey = "";
let lastLyricGen = -1;
let pendingSeek = false;
let resumeSnapPending = false;   // 后台标签页恢复/重连后的第一帧：歌词直接落到当前句，不做跨行弹簧滚动
let swapSuppressUntil = 0;       // 此时间戳前不启动换碟动画（后台切歌/休眠恢复补状态时不补播）
let lastLyricSentTime = -1;
let lastLyricGenSent = -1;
let lastPlaying = null;
let lastFrame = performance.now();
let lastTickAt = 0;
let lastCurText = "";
let lastDurText = "";
let lastCurSec = -1;
let lastDurMs = -1;
let lastBarAt = 0;
let lastPct = -1;
let needsPlayerSync = true;
let settleUntil = 0;
let lastTitle = "";
let lastArtist = "";
let toastTimer = 0;
let toastSeq = 0;
let toastActionFn = null;

function hideToast() {
  clearTimeout(toastTimer);
  toastSeq++;
  toastActionFn = null;
  ui.toast.classList.remove("show");
  if (ui.toastAction) {
    ui.toastAction.hidden = true;
    ui.toast.classList.remove("has-action");
  }
}

function toast(text, duration = 2200, opts = {}) {
  if (!opts.force && amllSettings.toast === false) return;
  const dur = Math.max(600, Number(duration) || 2200);
  if (toastActionFn || (ui.toastAction && !ui.toastAction.hidden)) hideToast();
  clearTimeout(toastTimer);
  toastSeq++;
  ui.toastText.textContent = String(text || "");
  if (ui.toastAction) {
    if (opts.actionLabel && typeof opts.onAction === "function") {
      toastActionFn = opts.onAction;
      ui.toastAction.textContent = String(opts.actionLabel);
      ui.toastAction.hidden = false;
      ui.toast.classList.add("has-action");
    } else {
      toastActionFn = null;
      ui.toastAction.hidden = true;
      ui.toast.classList.remove("has-action");
    }
  }
  ui.toast.classList.remove("show");
  // 强制回流以重启动画：右上角滑入，顶部进度条走完后缩回
  void ui.toast.offsetWidth;
  ui.toast.style.setProperty("--toast-dur", `${dur}ms`);
  ui.toast.classList.add("show");
  const seq = toastSeq;
  toastTimer = setTimeout(() => {
    if (seq !== toastSeq) return;
    toastActionFn = null;
    ui.toast.classList.remove("show");
    if (ui.toastAction) ui.toastAction.hidden = true;
  }, dur);
}

if (ui.toastAction) {
  ui.toastAction.addEventListener("click", (evt) => {
    evt.stopPropagation();
    const fn = toastActionFn;
    hideToast();
    if (fn) fn();
  });
}

function fitLine(el, maxPx, minPx) {
  if (!el) return;
  const host = el.closest(".info") || el.parentElement;
  const avail = host ? host.clientWidth : el.clientWidth;
  if (!avail) return;
  el.style.fontSize = maxPx + "px";
  const w = el.scrollWidth;
  if (w > avail) {
    const px = Math.max(minPx, Math.floor((maxPx * avail) / w * 9.6) / 10);
    el.style.fontSize = px + "px";
  }
}

function fitTrackText() {
  const narrow = window.innerWidth <= 900;
  const titleMax = narrow ? 18 : Math.min(27, Math.max(20, window.innerHeight * 0.034));
  const artistMax = narrow ? 12 : 14;
  // 长歌名只在本列内省略截断，不再一路缩到 9px 造成字号与列高剧变
  fitLine(ui.title, titleMax, narrow ? 13 : 14);
  const sub = document.querySelector(".info-sub");
  fitLine(sub, artistMax, narrow ? 10 : 9);
}

function fmtTime(ms) {
  const s = Math.max(0, Math.floor(ms / 1000));
  const m = Math.floor(s / 60);
  return `${m}:${String(s % 60).padStart(2, "0")}`;
}

function hashHue(text) {
  let h = 0;
  for (const ch of text || "") h = (h * 31 + ch.codePointAt(0)) % 360;
  return h;
}

function hslToRgb(h, s, l) {
  h = ((h % 360) + 360) % 360 / 360;
  s /= 100;
  l /= 100;
  const a = s * Math.min(l, 1 - l);
  const f = (n) => {
    const k = (n + h * 12) % 12;
    return Math.round((l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1))) * 255);
  };
  return [f(0), f(8), f(4)];
}

// 主题调色板平滑过渡：切歌/封面取色变化时不再让背景色、极光、进度辉光瞬间跳变，
// 而是把 --h1/--h2/--h3 与 --accent-r/g/b 在 ~1.1s 内缓入缓出地过渡到新颜色。
const palNow = { h1: 224, h2: 268, h3: 204, r: 250, g: 45, b: 72 };
const palFrom = { ...palNow };
const palTo = { ...palNow };
const palAnim = { start: -1, dur: 1100 };
let palInited = false;

function initPaletteState() {
  if (palInited) return;
  palInited = true;
  try {
    const cs = getComputedStyle(document.documentElement);
    const num = (name, fb) => {
      const v = parseFloat(cs.getPropertyValue(name));
      return Number.isFinite(v) ? v : fb;
    };
    palNow.h1 = num("--h1", palNow.h1);
    palNow.h2 = num("--h2", palNow.h2);
    palNow.h3 = num("--h3", palNow.h3);
    palNow.r = num("--accent-r", palNow.r);
    palNow.g = num("--accent-g", palNow.g);
    palNow.b = num("--accent-b", palNow.b);
  } catch {
    /* ignore */
  }
  Object.assign(palFrom, palNow);
  Object.assign(palTo, palNow);
}

function writePalette(v) {
  const r = Math.round(v.r);
  const g = Math.round(v.g);
  const b = Math.round(v.b);
  root.style.setProperty("--h1", v.h1.toFixed(1));
  root.style.setProperty("--h2", v.h2.toFixed(1));
  root.style.setProperty("--h3", v.h3.toFixed(1));
  root.style.setProperty("--accent-r", String(r));
  root.style.setProperty("--accent-g", String(g));
  root.style.setProperty("--accent-b", String(b));
  root.style.setProperty("--accent-glow", `rgba(${r}, ${g}, ${b}, 0.55)`);
}

function hueLerp(a, b, t) {
  const delta = ((b - a + 540) % 360) - 180;
  return (a + delta * t + 360) % 360;
}

function setPalette(target, dur = 1100, instant = false) {
  initPaletteState();
  Object.assign(palFrom, palNow);
  Object.assign(palTo, target);
  if (instant || dur <= 0) {
    Object.assign(palNow, palTo);
    palAnim.start = -1;
    writePalette(palNow);
    return;
  }
  palAnim.dur = dur;
  palAnim.start = performance.now();
}

function updatePalette(now) {
  if (palAnim.start < 0 || !palInited) return;
  // easeInOutQuad：起步收尾都柔和，避免颜色变化“啪”地一下；低性能/关闭色调渐变时直接到位
  const p = isLowPerf() || amllSettings.paletteAnim === false
    ? 1
    : palAnim.dur > 0
      ? Math.min(1, Math.max(0, (now - palAnim.start) / palAnim.dur))
      : 1;
  const k = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
  palNow.h1 = hueLerp(palFrom.h1, palTo.h1, k);
  palNow.h2 = hueLerp(palFrom.h2, palTo.h2, k);
  palNow.h3 = hueLerp(palFrom.h3, palTo.h3, k);
  palNow.r = palFrom.r + (palTo.r - palFrom.r) * k;
  palNow.g = palFrom.g + (palTo.g - palFrom.g) * k;
  palNow.b = palFrom.b + (palTo.b - palFrom.b) * k;
  writePalette(palNow);
  if (p >= 1) palAnim.start = -1;
}

function applyHues(base) {
  const h1 = ((base % 360) + 360) % 360;
  const [r, g, b] = hslToRgb(h1, 78, 56);
  setPalette({
    h1,
    h2: (h1 + 44) % 360,
    h3: (h1 + 340) % 360,
    r, g, b,
  }, isLowPerf() || amllSettings.paletteAnim === false ? 0 : 1100);
}

function applyPalette(title, artist) {
  lastTitle = title || "";
  lastArtist = artist || "";
  applyHues(hashHue(`${title}|${artist}`));
}

function rgbToHsl(r, g, b) {
  r /= 255;
  g /= 255;
  b /= 255;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  let h = 0;
  const l = (max + min) / 2;
  const d = max - min;
  const s = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
  if (d !== 0) {
    if (max === r) h = ((g - b) / d) % 6;
    else if (max === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h *= 60;
    if (h < 0) h += 360;
  }
  return [h, s * 100, l * 100];
}

function clearCoverBlur() {
  lastCoverImg = null;
  root.style.removeProperty("--cover-blur");
}

let lastCoverImg = null;
let coverBlurTimer = 0;

// 颜色与旧版 CSS filter 保持一致：saturate(1.85) brightness(0.72) 在 canvas 里烘焙成
// 160×160 小图（几 KB）；高斯模糊由元素级 CSS filter: blur(var(--cover-layer-blur))
// 在 400px 小纹理上完成（成本很低），这样 border-radius 的不规则边缘也像旧版一样被
// 一起虚化，不会像把模糊烘进图里那样露出锐利的斜向色块边界。
function buildCoverBlurDataUrl(img, bgBlur) {
  try {
    const OUT = 160;
    const iw = img.naturalWidth || img.width || 0;
    const ih = img.naturalHeight || img.height || 0;
    if (!iw || !ih) return "";
    const base = document.createElement("canvas");
    base.width = OUT;
    base.height = OUT;
    const bctx = base.getContext("2d");
    // 按 CSS background-size: cover 的方式居中裁成正方形再绘制（不拉伸变形）
    const side = Math.min(iw, ih);
    const sx = (iw - side) / 2;
    const sy = (ih - side) / 2;
    bctx.drawImage(img, sx, sy, side, side, 0, 0, OUT, OUT);

    const out = document.createElement("canvas");
    out.width = OUT;
    out.height = OUT;
    const octx = out.getContext("2d");
    if (typeof octx.filter === "string") {
      // 只烘焙旧版 CSS filter 的颜色部分（saturate / brightness）；
      // 高斯模糊改由元素级 CSS filter: blur(var(--cover-layer-blur)) 完成（400px 小纹理，成本很低），
      // 这样 border-radius 的不规则边缘也像旧版一样被一起虚化，不会露出锐利的斜向色块边界
      octx.filter = "saturate(1.85) brightness(0.72)";
      octx.drawImage(base, 0, 0);
    } else {
      // 极旧浏览器无 canvas filter：降采样 + 手动 saturate/brightness 近似
      const sm = document.createElement("canvas");
      sm.width = 24;
      sm.height = 24;
      const sctx = sm.getContext("2d", { willReadFrequently: true });
      sctx.drawImage(base, 0, 0, 24, 24);
      const sd = sctx.getImageData(0, 0, 24, 24);
      const d = sd.data;
      for (let i = 0; i < d.length; i += 4) {
        const l = 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2];
        d[i] = Math.max(0, Math.min(255, (l + (d[i] - l) * 1.85) * 0.72));
        d[i + 1] = Math.max(0, Math.min(255, (l + (d[i + 1] - l) * 1.85) * 0.72));
        d[i + 2] = Math.max(0, Math.min(255, (l + (d[i + 2] - l) * 1.85) * 0.72));
      }
      sctx.putImageData(sd, 0, 0);
      octx.imageSmoothingEnabled = true;
      octx.imageSmoothingQuality = "high";
      octx.drawImage(sm, 0, 0, OUT, OUT);
    }
    return out.toDataURL("image/png");
  } catch {
    return "";
  }
}

function rebuildCoverBlurNow() {
  if (!lastCoverImg) return;
  const url = buildCoverBlurDataUrl(lastCoverImg, amllSettings.bgBlur);
  if (url) root.style.setProperty("--cover-blur", `url("${url}")`);
}

function scheduleCoverBlurRebuild() {
  if (!lastCoverImg) return;
  clearTimeout(coverBlurTimer);
  coverBlurTimer = setTimeout(() => {
    coverBlurTimer = 0;
    rebuildCoverBlurNow();
  }, 80);
}

// 封面取色（与优化前完全一致的旧逻辑）：
// 16×16 加权平均色 → h1、h2 = h1+44、h3 = h1+340；强调色按平均色等比提亮到不超过 1.7 倍。
function extractPalette(img) {
  lastCoverImg = img;
  try {
    rebuildCoverBlurNow();
  } catch {
    clearCoverBlur();
  }
  try {
    const c = document.createElement("canvas");
    c.width = 16;
    c.height = 16;
    const ctx = c.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(img, 0, 0, 16, 16);
    const d = ctx.getImageData(0, 0, 16, 16).data;
    let r = 0;
    let g = 0;
    let b = 0;
    let w = 0;
    for (let i = 0; i < d.length; i += 4) {
      const mx = Math.max(d[i], d[i + 1], d[i + 2]);
      const mn = Math.min(d[i], d[i + 1], d[i + 2]);
      const s = mx - mn + 12;
      const k = s * s * (mx > 40 ? 1 : 0.1);
      r += d[i] * k;
      g += d[i + 1] * k;
      b += d[i + 2] * k;
      w += k;
    }
    if (!w) return;
    const v = [r / w, g / w, b / w];
    const f = Math.min(255 / Math.max(v[0], v[1], v[2], 1), 1.7);
    const ar = Math.min(255, v[0] * f);
    const ag = Math.min(255, v[1] * f);
    const ab = Math.min(255, v[2] * f);
    const [h] = rgbToHsl(v[0], v[1], v[2]);
    if (Number.isFinite(h)) {
      const h1 = ((h % 360) + 360) % 360;
      setPalette({
        h1,
        h2: (h1 + 44) % 360,
        h3: (h1 + 340) % 360,
        r: ar, g: ag, b: ab,
      }, isLowPerf() || amllSettings.paletteAnim === false ? 0 : 1100);
    }
  } catch {
    applyPalette(lastTitle, lastArtist);
  }
}

let lastCoverKey = "";

function makeFallbackCover(data) {
  const title = (data && data.title) || "";
  const artist = (data && data.artist) || "";
  const hue = hashHue(`${title}|${artist}`);
  const c = document.createElement("canvas");
  c.width = 360;
  c.height = 360;
  const ctx = c.getContext("2d");
  const bg = ctx.createLinearGradient(0, 0, 360, 360);
  bg.addColorStop(0, `hsl(${hue}, 56%, 22%)`);
  bg.addColorStop(0.5, `hsl(${(hue + 42) % 360}, 62%, 38%)`);
  bg.addColorStop(1, `hsl(${(hue + 190) % 360}, 48%, 18%)`);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 360, 360);
  const glows = [
    [128, 112, 150, `hsla(${(hue + 320) % 360}, 82%, 66%, 0.72)`],
    [252, 232, 170, `hsla(${(hue + 170) % 360}, 78%, 58%, 0.58)`],
    [210, 88, 110, `hsla(${(hue + 58) % 360}, 84%, 62%, 0.42)`],
  ];
  ctx.globalCompositeOperation = "screen";
  for (const [x, y, r, color] of glows) {
    const g = ctx.createRadialGradient(x, y, 4, x, y, r);
    g.addColorStop(0, color);
    g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.globalCompositeOperation = "source-over";
  const ch = (title.trim().slice(0, 1) || "M").toUpperCase();
  ctx.fillStyle = "rgba(255, 255, 255, 0.86)";
  ctx.font = "700 150px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.shadowColor = "rgba(0, 0, 0, 0.35)";
  ctx.shadowBlur = 30;
  ctx.fillText(ch, 180, 190);
  return c.toDataURL("image/png");
}

function setCover(data) {
  const has = data.has_cover && data.cover_ver > 0;
  const key = has ? `cover:${data.cover_ver}` : `fallback:${data.title}|${data.artist}`;
  if (key === lastCoverKey) return;
  lastCoverKey = key;
  const applyImages = (url) => {
    // 换封面期间先撤掉旧的预模糊色场，新封面 onload 后由 extractPalette 重新生成
    clearCoverBlur();
    ui.albumCoverImg.src = url;
    ui.vinylLabelImg.src = url;
  };
  if (has) {
    const url = `/api/cover?v=${data.cover_ver}`;
    ui.albumCoverImg.onload = () => {
      ui.albumCoverImg.onload = null;
      extractPalette(ui.albumCoverImg);
    };
    ui.albumCoverImg.onerror = () => {
      ui.albumCoverImg.onerror = null;
      const fb = makeFallbackCover(data);
      applyImages(fb);
      applyPalette(data.title, data.artist);
    };
    applyImages(url);
  } else {
    const fb = makeFallbackCover(data);
    applyImages(fb);
    applyPalette(data.title, data.artist);
  }
}

function setMessage(text) {
  if (text) {
    ui.message.textContent = text;
    ui.message.classList.remove("hidden");
  } else {
    ui.message.classList.add("hidden");
  }
}

// ===== 无歌词时把左侧唱片 / 控制区缓慢移到画面正中央 =====
// 查找歌词（loading）期间保持左侧原位；确认暂无歌词后才居中，有歌词后再慢慢移回左侧。
let noLyricsLayout = false;
let centerShiftRaf = 0;

function updateCenterShift() {
  const leftCol = document.querySelector(".left-col");
  const pane = document.querySelector(".visual-pane");
  if (!leftCol || !pane) return;
  const pr = pane.getBoundingClientRect();
  if (pr.width < 2 || pr.height < 2) return;
  // visual-pane 本身不参与位移，直接用它和视口的中心差作为位移量（不受 left-col 上层 translate 影响）
  const dx = window.innerWidth / 2 - (pr.left + pr.width / 2);
  const dy = window.innerHeight / 2 - (pr.top + pr.height / 2);
  document.body.style.setProperty("--center-shift-x", `${dx.toFixed(1)}px`);
  document.body.style.setProperty("--center-shift-y", `${dy.toFixed(1)}px`);
}

function scheduleCenterShift() {
  if (!noLyricsLayout) return;
  cancelAnimationFrame(centerShiftRaf);
  centerShiftRaf = requestAnimationFrame(() => {
    centerShiftRaf = requestAnimationFrame(updateCenterShift);
  });
}

function setNoLyricsLayout(on) {
  const next = !!on;
  if (next === noLyricsLayout) {
    if (next) scheduleCenterShift();
    return;
  }
  if (next) updateCenterShift();
  noLyricsLayout = next;
  document.body.classList.toggle("no-lyrics", next);
  if (next) scheduleCenterShift();
}

function lyricLines(raw) {
  activeLines = raw || [];
  return (raw || []).map((ln) => ({
    startTime: Number(ln.startTime),
    endTime: Number(ln.endTime),
    translatedLyric: (ln.translatedLyric || "").trim(),
    romanLyric: (ln.romanLyric || "").trim(),
    isBG: !!ln.isBG,
    isDuet: !!ln.isDuet,
    words: (ln.words || []).map((w) => {
      const item = {
        word: w.word,
        startTime: Number(w.startTime),
        endTime: Number(w.endTime),
      };
      // 日语逐字罗马音：每个字自己的读音（显示在该字上方），有则保留传给 AMLL
      if (w.romanWord) item.romanWord = w.romanWord;
      return item;
    }),
  }));
}

function applyPlayState() {
  const changed = lastPlaying !== clock.playing;
  lastPlaying = clock.playing;
  ui.playBtn.classList.toggle("playing", clock.playing);
  ui.playDot.classList.toggle("active", clock.playing);
  visual.setPlaying(clock.playing);
  if (currentPlayer) {
    const st = clock.playing
      ? (clock.rate !== 1 ? t("播放中 · {rate}x", { rate: clock.rate }) : t("正在播放"))
      : (ui.title.textContent === t("等待播放") ? t("等待播放") : t("已暂停"));
    ui.playerStatus.title = `${st} · ${currentPlayer}`;
  }
  if (changed) {
    needsPlayerSync = true;
    settleUntil = performance.now() + (clock.playing ? 500 : 1300);
    if (clock.playing) player.resume();
    else player.pause();
  }
}

function applyOffsetBadge(delta) {
  const d = Number.isFinite(Number(delta)) ? Math.round(Number(delta)) : 0;
  ui.offsetBadge.textContent = t("偏移 {val}ms", { val: `${d >= 0 ? "+" : ""}${d}` });
  ui.offsetBadge.classList.toggle("lit", d !== 0);
}

function applyFull(data) {
  lastFullData = data;
  const trackChanged = data.gen !== clock.gen;
  const canSwap = clock.loaded && clock.gen >= 0;
  clock.gen = data.gen;
  clock.pos = data.position_ms || 0;
  clock.local = performance.now();
  clock.dur = data.duration_ms || 0;
  clock.playing = !!data.playing;
  clock.rate = data.rate || 1;
  clock.offset = data.offset_ms || 0;
  clock.offsetDelta = Number.isFinite(Number(data.offset_delta_ms))
    ? Number(data.offset_delta_ms)
    : clock.offset;
  clock.loaded = true;
  clearBootWatchdog();

  if (trackChanged) {
    document.title = data.title ? (data.artist ? `${data.title} — ${data.artist}` : data.title) : "smtc2amll";
    ui.title.textContent = data.title || t("等待播放");
    // 有歌名但没歌手（部分播放器 SMTC 不给 artist）：留空，不显示「在 Spotify 等播放器中播放音乐」占位
    ui.artist.textContent = data.artist || (data.title ? "" : t("在 Spotify 等播放器中播放音乐"));
    ui.album.textContent = data.album || "";
    fitTrackText();
    applyPalette(data.title, data.artist);
    // 切歌：频谱图立即归零，不再带着上一首的缓动尾巴；新曲从 0 重新缓动上升
    visual.resetSpectrum();
    // 切歌换碟动画方向：上一首=上飞/从下入，下一首（含自动切歌）=下落/从上入；
    // 首次加载或停止播放（无新歌名）不做换碟动画；
    // 标签页在后台（焦点不在本页）时切歌：跳过换碟动画，清掉可能残留的换碟状态，切回来不补播
    if (document.hidden || performance.now() < swapSuppressUntil) {
      visual.cancelTrackSwap();
    } else if (canSwap && data.title && amllSettings.swapAnim && !isLowPerf()) {
      visual.startTrackSwap(pendingSwapDir || "next");
    }
    pendingSwapDir = null;
    pendingSeek = true;
    pickCacheGen = -1;
    pickPayload = null;
    if (!ui.pickModal.classList.contains("hidden")) closePicker();
  }
  activeLyricKey = data.lyric_active || "";
  renderPlayer(data.player || "");
  if (!ui.pickModal.classList.contains("hidden")) markPickerActive();
  setCover(data);

  const key = data.lyric_rev || "";
  if (key !== lyricKey) {
    lyricKey = key;
    lastLyricGen = data.lyric_gen;
    const lines = lyricLines(data.lines);
    if (data.title && lines.length) {
      const nowLyric = clock.pos + clock.offset + lyricLeadMs();
      player.setLyricLines(lines, nowLyric);
      romanLayout.schedule(0);
      pendingSeek = true;
      setMessage("");
      const missingTrans = lines.some((ln) => !ln.isBG && !ln.translatedLyric);
      if (amllSettings.fillTrans && missingTrans) requestTranslationFill(false);
    } else {
      activeLines = [];
      player.setLyricLines([], 0);
      if (!data.title) setMessage(t("等待媒体播放…"));
      else if (data.lyric_status === "miss") setMessage(t("暂无歌词"));
      else if (data.lyric_status === "loading" || data.lyric_gen !== data.gen)
        setMessage(t("歌词加载中…"));
      else setMessage(t("暂无歌词"));
    }
  }

  // 无歌词布局：只有「已确认没有歌词」才居中；加载中 / 搜索中仍保持左侧
  const hasLyricLines = !!(data.title && Array.isArray(data.lines) && data.lines.length);
  const searchingLyrics =
    !!data.title && !hasLyricLines &&
    (data.lyric_status === "loading" || data.lyric_gen !== data.gen);
  const missingLyrics = !!data.title && !hasLyricLines && !searchingLyrics;
  setNoLyricsLayout(missingLyrics);

  let badge = "";
  if (data.title) {
    if (!(data.lyric_source && data.lyric_rev && data.lines && data.lines.length)) {
      if (data.lyric_status === "loading") badge = t("歌词加载中");
      else if (data.lyric_status === "miss") badge = t("无歌词");
    }
  }
  ui.sourceBadge.textContent = badge;
  ui.sourceBadge.style.display = badge ? "" : "none";
  applyOffsetBadge(clock.offsetDelta);
  applyPlayState();
}

function applySync(data) {
  if (!clock.loaded || data.gen !== clock.gen) return;
  const now = performance.now();
  const pos = data.position_ms || 0;
  const nextPlaying = !!data.playing;
  const nextRate = data.rate || 1;
  const playingSame = nextPlaying === clock.playing && Math.abs(nextRate - clock.rate) <= 0.001;
  const expected = clock.pos + (clock.playing ? (now - clock.local) * clock.rate : 0);
  const diff = pos - expected;
  if (Math.abs(diff) > 160 || !playingSame) {
    if (Math.abs(diff) > 160) pendingSeek = true;
    clock.pos = pos;
  } else if (nextPlaying) {
    // 平滑靠近后端校准后的位置（后端每 100ms 最多挪 6ms，这里同步跟进，最多 ±20ms/次）：
    // 限制回退量不超过本段已流逝的时间，保证进度始终单调向前，不会让已唱高亮回缩闪烁
    const elapsed = Math.max(0, now - clock.local) * (clock.playing ? clock.rate : 0);
    const maxBack = Math.min(20, Math.max(0, elapsed - 1));
    const step = Math.max(-maxBack, Math.min(20, diff * 0.45));
    clock.pos = expected + step;
  } else {
    clock.pos = pos;
  }
  clock.local = now;
  clock.dur = data.duration_ms || clock.dur;
  clock.playing = nextPlaying;
  clock.rate = nextRate;
  if (data.lyric_gen !== undefined && data.lyric_gen !== lastLyricGen) pendingSeek = true;
  clock.offset = data.offset_ms || 0;
  clock.offsetDelta = Number.isFinite(Number(data.offset_delta_ms))
    ? Number(data.offset_delta_ms)
    : clock.offset;
  applyPlayState();
  applyOffsetBadge(clock.offsetDelta);
}

async function postControl(action, ms) {
  const body = { action };
  if (ms !== undefined) body.ms = Math.round(ms);
  const res = await fetch("/api/control", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

let controlBusy = false;
let pendingSwapDir = null; // 下一次切歌方向：prev=上飞/从下飞入，next=下落/从上飞入

async function doControl(action) {
  if (controlBusy) return;
  controlBusy = true;
  const isSkip = action === "prev" || action === "next";
  if (isSkip) {
    pendingSwapDir = action;
    // 若播放器没真的切歌，2.5 秒后清掉，避免把方向误留给下一次自动切歌
    setTimeout(() => {
      if (pendingSwapDir === action) pendingSwapDir = null;
    }, 2500);
  }
  try {
    const r = await postControl(action);
    if (!r.ok) {
      if (isSkip && pendingSwapDir === action) pendingSwapDir = null;
      toast(r.error || t("当前播放器不支持该操作"));
    }
  } catch {
    if (isSkip && pendingSwapDir === action) pendingSwapDir = null;
    toast(t("操作失败，请检查连接"));
  }
  setTimeout(() => {
    controlBusy = false;
  }, 180);
}

async function seekTo(ms) {
  if (!clock.dur && !clock.loaded) return;
  let target = Math.max(0, Number(ms) || 0);
  if (clock.dur > 0) target = Math.min(target, Math.max(0, clock.dur - 100));
  try {
    const r = await postControl("seek", target);
    if (r.ok) {
      clock.pos = target;
      clock.local = performance.now();
      pendingSeek = true;
      toast(t("已跳转 {time}", { time: fmtTime(target) }));
    } else {
      toast(r.error || t("当前播放器不支持跳转"));
    }
  } catch {
    toast(t("跳转失败，请检查连接"));
  }
}

const SITE_LABEL = { qq: "QQ音乐", ne: "网易云", kg: "酷狗", kw: "酷我", mg: "咪咕", lr: "LRCLIB" };

function fmtSec(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function markPickerActive() {
  for (const node of ui.pickList.querySelectorAll(".pick-item")) {
    node.classList.toggle("active", node.dataset.key === activeLyricKey);
  }
}

function renderPicker(data) {
  ui.pickSub.textContent = `${data.title || ""}${data.artist ? " — " + data.artist : ""}`;
  ui.pickList.replaceChildren();
  const items = data.items || [];
  if (!items.length) {
    ui.pickList.append(el("div", "pick-empty", t("没有搜到其他歌词版本")));
    return;
  }
  for (const it of items) {
    const btn = el("button", "pick-item");
    btn.type = "button";
    btn.dataset.key = `${it.site}:${it.id}`;
    const src = el("span", `pick-src src-${it.site}`, t(SITE_LABEL[it.site] || it.site));
    const main = el("span", "pick-main");
    main.append(el("span", "pick-name", it.name || t("(无标题)")));
    const meta = [it.artist, it.album].filter(Boolean).join(" · ");
    main.append(el("span", "pick-meta", meta));
    const side = el("span", "pick-side");
    if (it.near) side.append(el("span", "pick-near", t("时长接近")));
    side.append(el("span", "pick-dur", fmtSec(it.duration)));
    btn.append(src, main, side);
    btn.addEventListener("click", () => chooseLyric(it, btn));
    ui.pickList.append(btn);
  }
  markPickerActive();
}

function closePicker() {
  ui.pickModal.classList.add("hidden");
}

async function openPicker() {
  if (!clock.loaded || !ui.title.textContent || ui.title.textContent === t("等待播放")) {
    toast(t("当前没有播放歌曲"));
    return;
  }
  ui.pickModal.classList.remove("hidden");
  if (!ui.amllModal.classList.contains("hidden")) closeSettings();
  ui.pickSub.textContent = `${ui.title.textContent}${ui.artist.textContent ? " — " + ui.artist.textContent : ""}`;
  ui.pickHint.textContent = "";
  if (pickCacheGen === clock.gen && pickPayload) {
    renderPicker(pickPayload);
    return;
  }
  ui.pickAuto.disabled = true;
  ui.pickList.replaceChildren(el("div", "pick-empty", t("正在搜索各平台歌词版本…")));
  try {
    const res = await fetch("/api/candidates");
    const data = await res.json();
    if (!data.ok) {
      ui.pickList.replaceChildren(el("div", "pick-empty", data.error || t("搜索失败")));
      return;
    }
    pickPayload = data;
    pickCacheGen = clock.gen;
    renderPicker(data);
    ui.pickAuto.disabled = false;
  } catch {
    ui.pickList.replaceChildren(el("div", "pick-empty", t("搜索失败，请检查连接")));
  }
}

async function chooseLyric(it, btn) {
  if (pickBusy) return;
  pickBusy = true;
  if (btn) btn.classList.add("loading");
  ui.pickHint.textContent = t("正在加载：{name}", { name: it.name || "" });
  try {
    const res = await fetch("/api/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        site: it.site, id: it.id, name: it.name, artist: it.artist,
        album: it.album, duration: it.duration,
      }),
    });
    const r = await res.json();
    if (r.ok) {
      toast(t("已切换歌词：{name}", { name: `${it.name || ""}${it.artist ? " — " + it.artist : ""}` }));
      closePicker();
      pickCacheGen = -1;
      try {
        const cur = await (await fetch("/api/state")).json();
        if (cur && cur.type === "full") applyFull(cur);
      } catch {
        /* SSE 也会推 */
      }
    } else {
      ui.pickHint.textContent = r.error || t("切换失败");
    }
  } catch {
    ui.pickHint.textContent = t("切换失败，请检查连接");
  } finally {
    if (btn) btn.classList.remove("loading");
    pickBusy = false;
  }
}

async function resetAutoLyric() {
  if (pickBusy) return;
  pickBusy = true;
  ui.pickAuto.disabled = true;
  ui.pickHint.textContent = t("正在恢复自动匹配…");
  try {
    const res = await fetch("/api/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ site: "auto" }),
    });
    const r = await res.json();
    if (r.ok) {
      toast(t("已恢复自动匹配"));
      closePicker();
      pickCacheGen = -1;
      pickPayload = null;
    } else {
      ui.pickHint.textContent = r.error || t("操作失败");
    }
  } catch {
    ui.pickHint.textContent = t("操作失败，请检查连接");
  } finally {
    ui.pickAuto.disabled = false;
    pickBusy = false;
  }
}

async function importLyricFile(file) {
  if (pickBusy || !file) return;
  pickBusy = true;
  ui.pickImport.disabled = true;
  ui.pickHint.textContent = t("正在导入：{name}", { name: file.name });
  try {
    const buf = await file.arrayBuffer();
    let text = new TextDecoder("utf-8").decode(buf);
    if (text.includes("\ufffd")) {
      try {
        text = new TextDecoder("gbk").decode(buf);
      } catch {
        /* keep utf-8 */
      }
    }
    const res = await fetch("/api/import_lyric", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, filename: file.name }),
    });
    const r = await res.json();
    if (r.ok) {
      toast(r.lines ? t("已导入歌词 · {n} 行", { n: r.lines }) : t("已导入歌词"));
      closePicker();
      pickCacheGen = -1;
      pickPayload = null;
      try {
        const cur = await (await fetch("/api/state")).json();
        if (cur && cur.type === "full") applyFull(cur);
      } catch {
        /* SSE 也会推 */
      }
    } else {
      ui.pickHint.textContent = r.error || t("导入失败");
    }
  } catch {
    ui.pickHint.textContent = t("导入失败，请检查文件或连接");
  } finally {
    ui.pickImport.disabled = false;
    pickBusy = false;
  }
}

ui.pickBtn.addEventListener("click", openPicker);
ui.pickClose.addEventListener("click", closePicker);
ui.pickAuto.addEventListener("click", resetAutoLyric);
ui.pickImport.addEventListener("click", () => ui.pickImportFile.click());
ui.pickImportFile.addEventListener("change", () => {
  const file = ui.pickImportFile.files && ui.pickImportFile.files[0];
  ui.pickImportFile.value = "";
  if (file) importLyricFile(file);
});
ui.pickModal.addEventListener("click", (evt) => {
  if (evt.target === ui.pickModal) closePicker();
});

ui.kugouBtn.addEventListener("click", () => {
  if (!ui.kugouPanel.classList.contains("hidden")) closeKugouPanel();
  else openKugouPanel();
});
ui.kgQueueClose.addEventListener("click", closeKugouPanel);
ui.kgQueueSearch.addEventListener("input", renderKugouRows);
ui.amllBtn.addEventListener("click", openSettings);
ui.amllClose.addEventListener("click", closeSettings);
ui.amllModal.addEventListener("click", (evt) => {
  if (evt.target === ui.amllModal) closeSettings();
});
function setSettingsTab(tab) {
  for (const btn of ui.settingsTabs) {
    const on = btn.dataset.tab === tab;
    btn.classList.toggle("active", on);
    btn.setAttribute("aria-selected", on ? "true" : "false");
  }
  for (const pane of ui.settingsPanes) {
    pane.classList.toggle("active", pane.dataset.pane === tab);
  }
}
for (const btn of ui.settingsTabs) {
  btn.addEventListener("click", () => setSettingsTab(btn.dataset.tab));
}
setSettingsTab("lyric");

function openResetConfirm() {
  ui.confirmReset.classList.remove("hidden");
  try {
    ui.confirmResetOk.focus({ preventScroll: true });
  } catch {
    /* ignore */
  }
}
function closeResetConfirm() {
  ui.confirmReset.classList.add("hidden");
}
function resetAllSettings() {
  amllSettings = { ...DEFAULT_AMLL_SETTINGS };
  saveAmllSettings();
  applyAmllSettings();
  lastFillKey = "";
  requestTranslationFill(false);
}
ui.amllReset.addEventListener("click", openResetConfirm);
ui.confirmResetCancel.addEventListener("click", closeResetConfirm);
ui.confirmResetOk.addEventListener("click", () => {
  closeResetConfirm();
  resetAllSettings();
  toast(t("已恢复初始设置"), 2000);
});
ui.confirmReset.addEventListener("click", (evt) => {
  if (evt.target === ui.confirmReset) closeResetConfirm();
});

function exportSettings() {
  const payload = {
    app: SETTINGS_APP,
    version: SETTINGS_VERSION,
    exportedAt: new Date().toISOString(),
    settings: { ...amllSettings },
  };
  try {
    const blob = new Blob([JSON.stringify(payload, null, 2) + "\n"], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "smtc2amll-webui-settings.json";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 3000);
    if (ui.settingsBackupHint) {
      ui.settingsBackupHint.textContent = t("已导出 {n} 项设置 · smtc2amll-webui-settings.json", { n: Object.keys(amllSettings).length });
    }
    toast(t("已导出 JSON 配置"), 2000);
  } catch {
    toast(t("导出失败：浏览器不支持下载"), 2600);
  }
}
ui.settingsExport.addEventListener("click", exportSettings);
ui.settingsImport.addEventListener("click", () => {
  ui.settingsImportFile.value = "";
  ui.settingsImportFile.click();
});
ui.settingsImportFile.addEventListener("change", async () => {
  const file = ui.settingsImportFile.files && ui.settingsImportFile.files[0];
  ui.settingsImportFile.value = "";
  if (!file) return;
  try {
    const text = await file.text();
    let data;
    try {
      data = JSON.parse(text);
    } catch {
      throw new Error(t("不是有效的 JSON 文件"));
    }
    if (
      data &&
      typeof data === "object" &&
      !Array.isArray(data) &&
      data.app &&
      data.app !== SETTINGS_APP &&
      !LEGACY_SETTINGS_APPS.has(data.app)
    ) {
      throw new Error(t("不是 smtc2amll WebUI 的配置文件"));
    }
    const { out, count } = sanitizeAmllSettings(data);
    if (!count) throw new Error(t("文件里没有可识别的设置项"));
    amllSettings = out;
    saveAmllSettings();
    applyAmllSettings();
    lastFillKey = "";
    requestTranslationFill(false);
    if (ui.settingsBackupHint) {
      ui.settingsBackupHint.textContent = t("已导入 {n} 项设置（{file}）", { n: count, file: file.name });
    }
    toast(t("已导入 JSON 配置 · {n} 项", { n: count }), 2200);
  } catch (err) {
    const msg = err && err.message ? err.message : t("导入失败");
    if (ui.settingsBackupHint) ui.settingsBackupHint.textContent = t("导入失败：{msg}", { msg });
    toast(t("导入失败：{msg}", { msg }), 3200);
  }
});

for (const input of ui.cfgInputs) {
  input.addEventListener("keydown", (evt) => {
    if (evt.key === "Enter") {
      evt.preventDefault();
      input.blur();
    }
  });
  input.addEventListener("change", async () => {
    const site = input.dataset.site;
    let val = Number(input.value);
    if (!Number.isFinite(val)) {
      syncBackendConfigUI();
      return;
    }
    val = Math.round(val);
    const lo = Number(input.min);
    const hi = Number(input.max);
    if (Number.isFinite(lo)) val = Math.max(lo, val);
    if (Number.isFinite(hi)) val = Math.min(hi, val);
    input.value = String(val);
    const payload = site === "default" ? { default_offset_ms: val } : { source_offsets: { [site]: val } };
    const labelEl = input.closest(".set-row")?.querySelector(".set-label");
    const label = (labelEl?.firstChild?.textContent || site).trim();
    await patchBackendConfig(payload, t("已保存 {label} 基础偏移 {val}ms 到 config.json", { label, val }));
  });
}
function closeWebUiConfirm() {
  if (ui.confirmWebUi) ui.confirmWebUi.classList.add("hidden");
}
if (ui.confirmWebUiCancel) ui.confirmWebUiCancel.addEventListener("click", closeWebUiConfirm);
if (ui.confirmWebUi) {
  ui.confirmWebUi.addEventListener("click", (evt) => {
    if (evt.target === ui.confirmWebUi) closeWebUiConfirm();
  });
}
if (ui.confirmWebUiOk) {
  ui.confirmWebUiOk.addEventListener("click", async () => {
    closeWebUiConfirm();
    const ok = await patchBackendConfig(
      { webui_enabled: false },
      t("已关闭 WebUI 页面（config.json: webui_enabled=false）"),
    );
    if (ok) {
      toast(t("WebUI 已关闭：刷新或重开网页将只开放 API，终端只显示歌词（可在此页立即改回）"), 6500, { force: true });
    }
  });
}
if (ui.setWebUiEnabled) {
  ui.setWebUiEnabled.addEventListener("change", async () => {
    const want = ui.setWebUiEnabled.checked;
    if (!want) {
      // 先恢复勾选，二次确认后才真正写 config.json
      ui.setWebUiEnabled.checked = true;
      ui.confirmWebUi.classList.remove("hidden");
      return;
    }
    const ok = await patchBackendConfig(
      { webui_enabled: true },
      t("已开启 WebUI 页面（config.json: webui_enabled=true）"),
    );
    if (ok) toast(t("WebUI 页面已开启"), 2000);
    else ui.setWebUiEnabled.checked = backendConfig ? backendConfig.webui_enabled !== false : false;
  });
}
if (ui.cfgConsoleMode) {
  ui.cfgConsoleMode.addEventListener("click", async (evt) => {
    const btn = evt.target.closest(".seg-btn");
    if (!btn || btn.disabled) return;
    const mode = btn.dataset.mode === "log" ? "log" : "lyrics";
    if (backendConfig && backendConfig.console_mode === mode) return;
    const ok = await patchBackendConfig(
      { console_mode: mode },
      t("已保存：控制台显示{mode}（config.json）", { mode: t(mode === "log" ? "日志" : "歌词") }),
    );
    if (ok) toast(t("控制台显示：{mode}", { mode: t(mode === "log" ? "日志" : "歌词") }), 1800);
  });
}
for (const [key, input] of [
  ["spring", ui.setSpring],
  ["blur", ui.setBlur],
  ["scale", ui.setScale],
  ["hidePassed", ui.setHidePassed],
  ["showTrans", ui.setShowTrans],
  ["showRoman", ui.setShowRoman],
  ["fillTrans", ui.setFillTrans],
  ["autoHide", ui.setAutoHide],
  ["toast", ui.setToast],
  ["keepAwake", ui.setKeepAwake],
  ["immersive", ui.setImmersive],
  ["immTopbar", ui.setImmTopbar],
  ["immMeta", ui.setImmMeta],
  ["immProgress", ui.setImmProgress],
  ["immTransport", ui.setImmTransport],
  ["immCard", ui.setImmCard],
  ["immLyrics", ui.setImmLyrics],
  ["hotkeys", ui.setHotkeys],
  ["card3d", ui.setCard3d],
  ["vinylSlide", ui.setVinylSlide],
  ["beatPulse", ui.setBeat],
  ["spectrum", ui.setSpectrum],
  ["bgFlow", ui.setBgFlow],
  ["bgAurora", ui.setBgAurora],
  ["paletteAnim", ui.setPaletteAnim],
  ["cardSway", ui.setSway],
  ["vinylSpin", ui.setVinylSpin],
  ["glare", ui.setGlare],
  ["cardAura", ui.setAura],
  ["swapAnim", ui.setSwapAnim],
  ["lowPerf", ui.setLowPerf],
  ["compatMode", ui.setCompatMode],
  ["perfGuard", ui.setPerfGuard],
]) {
  if (input) {
    input.addEventListener("change", () => {
      if (key === "lowPerf" || key === "compatMode") manualPerfOverrideAt = performance.now();
      updateAmllSetting(key, input.checked);
      if (key === "perfGuard" && input.checked) {
        // 重新开启监测时给出 3 秒预热
        guardActive = false;
      }
    });
  }
}

// 歌词字体选择 / 扫描本机字体
if (ui.setLyricFont) {
  ui.setLyricFont.addEventListener("change", () => {
    updateAmllSetting("lyricFont", cleanFontName(ui.setLyricFont.value));
  });
}
if (ui.btnScanFonts) ui.btnScanFonts.addEventListener("click", scanLocalFonts);
if (ui.setLang) {
  ui.setLang.addEventListener("change", () => {
    updateAmllSetting("lang", ui.setLang.value === "en" ? "en" : "zh");
  });
}

// 快捷键捕获框：点击后按任意字母 / 数字 / 方向键 / 空格重新绑定
const HOTKEY_NAMES = {
  hotkeyToggle: "播放/暂停",
  hotkeyPrev: "上一首",
  hotkeyNext: "下一首",
  immersiveKey: "沉浸模式",
};
for (const [key, input] of [
  ["hotkeyToggle", ui.setHotkeyToggle],
  ["hotkeyPrev", ui.setHotkeyPrev],
  ["hotkeyNext", ui.setHotkeyNext],
  ["immersiveKey", ui.setImmersiveKey],
]) {
  if (!input) continue;
  input.addEventListener("focus", () => {
    try {
      input.select();
    } catch {
      /* ignore */
    }
  });
  input.addEventListener("keydown", (evt) => {
    evt.preventDefault();
    evt.stopPropagation();
    if (evt.key === "Escape") {
      input.blur();
      return;
    }
    const k = captureHotkey(evt);
    if (!k) return;
    updateAmllSetting(key, k);
    input.value = keyLabel(k);
    input.blur();
    toast(t("{name}快捷键已设为 {key}", { name: t(HOTKEY_NAMES[key]), key: keyLabel(k) }), 1800);
  });
}
for (const [key, input, ratio] of [
  ["fadeWidth", ui.setFadeWidth, 100],
  ["alignPos", ui.setAlignPos, 100],
  ["fontSize", ui.setFontSize, 100],
  ["lineWidth", ui.setLineWidth, 100],
  ["bgBlur", ui.setBgBlur, 1],
  ["flashGain", ui.setFlashGain, 100],
  ["lyricLead", ui.setLyricLead, 1],
  ["bgSpeed", ui.setBgSpeed, 100],
  ["swayAmp", ui.setSwayAmp, 100],
]) {
  input.addEventListener("input", () => {
    setRangeFill(input);
    updateAmllSetting(key, Number(input.value) / ratio);
  });
}

player.addEventListener("line-click", (evt) => {
  try {
    const line = evt.line && evt.line.getLine ? evt.line.getLine() : null;
    const t = line ? line.startTime : activeLines[evt.lineIndex]?.startTime;
    if (typeof t === "number" && t >= 0) seekTo(t - clock.offset);
  } catch {
    /* ignore */
  }
});

let lyricIdleTimer = 0;
function scheduleLyricReturn() {
  clearTimeout(lyricIdleTimer);
  lyricIdleTimer = setTimeout(() => {
    lyricIdleTimer = 0;
    try {
      player.resetScroll();
    } catch {
      /* ignore */
    }
  }, 5000);
}
for (const type of ["wheel", "touchstart", "touchmove"]) {
  $("playerHost").addEventListener(type, scheduleLyricReturn, {
    passive: true,
    capture: true,
  });
}

ui.prevBtn.addEventListener("click", () => doControl("prev"));
ui.nextBtn.addEventListener("click", () => doControl("next"));
ui.playBtn.addEventListener("click", () => doControl("toggle"));

ui.track.addEventListener("click", (evt) => {
  if (!clock.dur) return;
  const rect = ui.track.getBoundingClientRect();
  const ratio = Math.max(0, Math.min(1, (evt.clientX - rect.left) / rect.width));
  seekTo(ratio * clock.dur);
});

// 像桌面播放器一样：禁用右键菜单与图片拖拽
window.addEventListener("contextmenu", (evt) => {
  evt.preventDefault();
});
window.addEventListener("dragstart", (evt) => {
  if (evt.target && evt.target.tagName === "IMG") evt.preventDefault();
});

window.addEventListener("keydown", (evt) => {
  if (ui.confirmWebUi && !ui.confirmWebUi.classList.contains("hidden")) {
    if (evt.key === "Escape") {
      evt.preventDefault();
      closeWebUiConfirm();
    }
    return;
  }
  if (!ui.confirmReset.classList.contains("hidden")) {
    if (evt.key === "Escape") {
      evt.preventDefault();
      closeResetConfirm();
    }
    return;
  }
  if (!ui.pickModal.classList.contains("hidden")) {
    if (evt.key === "Escape") closePicker();
    return;
  }
  if (!ui.amllModal.classList.contains("hidden")) {
    if (evt.key === "Escape") closeSettings();
    return;
  }
  if (!ui.kugouPanel.classList.contains("hidden")) {
    if (evt.key === "Escape") closeKugouPanel();
    return;
  }
  const tag = evt.target && evt.target.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  if (evt.key === "Escape" && amllSettings.immersive) {
    evt.preventDefault();
    toggleImmersive(false);
    return;
  }
  if (amllSettings.hotkeys === false) return;
  const token = captureHotkey(evt);
  if (!token) return;
  if (token === normalizeHotkey(amllSettings.immersiveKey, "F")) {
    evt.preventDefault();
    toggleImmersive();
    return;
  }
  if (token === normalizeHotkey(amllSettings.hotkeyPrev, "ARROWLEFT")) {
    evt.preventDefault();
    doControl("prev");
    return;
  }
  if (token === normalizeHotkey(amllSettings.hotkeyNext, "ARROWRIGHT")) {
    evt.preventDefault();
    doControl("next");
    return;
  }
  if (token === normalizeHotkey(amllSettings.hotkeyToggle, "SPACE")) {
    if (token === "SPACE" && tag === "BUTTON") return;
    evt.preventDefault();
    doControl("toggle");
  }
});

let lastBpmShown = -1;
function updateBpmHint(frame) {
  lastBpmFrame = frame || null;
  if (!ui.bpmHint) return;
  if (frame && frame.active && Number(frame.bpm) >= 50) {
    const bpm = Math.round(Number(frame.bpm));
    if (bpm === lastBpmShown) return;
    lastBpmShown = bpm;
    ui.bpmHint.textContent = t("按歌曲 BPM 微微闪动（当前约 {bpm} BPM）", { bpm });
  } else if (lastBpmShown !== 0) {
    lastBpmShown = 0;
    ui.bpmHint.textContent = t("按歌曲 BPM 微微闪动（等待音频分析）");
  }
}

// ===== 实时通道：单条 WebSocket 复用 full / sync / spectrum =====
// 后端只在状态变化 / 新音频帧时主动推送，不再靠 SSE 定时轮询；
// 低性能/兼容模式发一条控制指令让服务器暂停给本连接推频谱帧（零收包、零 JSON 解析）。
// 若环境（如不支持 Upgrade 的反向代理）一直连不上 WS，则自动降级到旧 SSE 接口。
let rtWs = null;
let rtRetryTimer = 0;
let rtRetryDelay = 700;
let rtEverOpened = false;
let rtFallbackSse = false;
let rtWantSpectrum = true;
let rtLegacySpecEs = null;

function desiredSpectrum() {
  return !isLowPerf() && (amllSettings.spectrum !== false || !!amllSettings.beatPulse);
}

function rtSend(obj) {
  if (rtWs && rtWs.readyState === WebSocket.OPEN) {
    try {
      rtWs.send(JSON.stringify(obj));
    } catch {
      /* ignore */
    }
  }
}

function syncSpectrumStream() {
  const want = desiredSpectrum();
  if (rtFallbackSse) {
    if (!want) {
      if (rtLegacySpecEs) {
        try {
          rtLegacySpecEs.close();
        } catch {
          /* ignore */
        }
        rtLegacySpecEs = null;
      }
      return;
    }
    if (rtLegacySpecEs) return;
    rtLegacySpecEs = new EventSource("/api/spectrum");
    rtLegacySpecEs.onmessage = (ev) => {
      if (isLowPerf()) return;
      try {
        const frame = JSON.parse(ev.data);
        visual.setSpectrum(frame);
        updateBpmHint(frame);
      } catch {
        /* ignore */
      }
    };
    return;
  }
  if (rtWantSpectrum !== want) {
    rtWantSpectrum = want;
    rtSend({ type: "spectrum", enabled: want });
  }
}

function handleRealtimeMessage(data) {
  if (!data || typeof data !== "object") return;
  if (data.type === "full") applyFull(data);
  else if (data.type === "sync") applySync(data);
  else if (data.type === "spectrum") {
    if (!desiredSpectrum()) return;
    visual.setSpectrum(data);
    updateBpmHint(data);
  }
}

function startLegacySse() {
  if (rtFallbackSse) return;
  rtFallbackSse = true;
  const es = new EventSource("/api/events");
  es.onmessage = (ev) => {
    try {
      handleRealtimeMessage(JSON.parse(ev.data));
    } catch {
      /* ignore */
    }
  };
  es.onerror = () => {
    if (!clock.loaded) setMessage(t("连接中断，正在重试…"));
  };
  syncSpectrumStream();
}

function scheduleWsReconnect() {
  clearTimeout(rtRetryTimer);
  rtRetryTimer = setTimeout(connectRealtime, rtRetryDelay);
  rtRetryDelay = Math.min(5000, Math.round(rtRetryDelay * 1.7));
}

function connectRealtime() {
  clearTimeout(rtRetryTimer);
  let sock;
  try {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    sock = new WebSocket(`${proto}//${location.host}/api/ws`);
  } catch {
    startLegacySse();
    return;
  }
  rtWs = sock;
  let opened = false;
  sock.onopen = () => {
    if (rtWs !== sock) return;
    opened = true;
    rtEverOpened = true;
    rtRetryDelay = 700;
    // 每次连接/重连后同步当前频谱订阅状态
    rtWantSpectrum = desiredSpectrum();
    rtSend({ type: "spectrum", enabled: rtWantSpectrum });
    // 重连（常发生在后台休眠之后）：不补播换碟动画，歌词直接落到当前句
    swapSuppressUntil = performance.now() + 1500;
    resumeSnapPending = true;
  };
  sock.onmessage = (ev) => {
    let data;
    try {
      data = JSON.parse(ev.data);
    } catch {
      return;
    }
    handleRealtimeMessage(data);
  };
  sock.onerror = () => {
    try {
      sock.close();
    } catch {
      /* ignore */
    }
  };
  sock.onclose = () => {
    if (rtWs === sock) rtWs = null;
    if (!clock.loaded) setMessage(t("连接中断，正在重试…"));
    // 从未连接成功（如代理不支持 Upgrade）→ 自动降级到旧 SSE；连接过则退避重连 WS
    if (!opened && !rtEverOpened) {
      startLegacySse();
      return;
    }
    scheduleWsReconnect();
  };
}

for (const evt of ["pointermove", "pointerdown", "touchstart", "wheel"]) {
  window.addEventListener(evt, armChromeIdle, { passive: true });
}
window.addEventListener("keydown", armChromeIdle);
document.addEventListener("visibilitychange", () => {
  guardActive = false;
  if (document.hidden) {
    clearTimeout(chromeIdleTimer);
    chromeIdleTimer = 0;
  } else {
    armChromeIdle();
    syncWakeLock();
    // 从后台标签页切回：休眠期间可能已切歌/走过进度——
    // 不补播换碟动画（状态可能稍后才补到，留 1.5s 抑制窗口），歌词直接落到当前句不做跨行弹簧滚动
    swapSuppressUntil = performance.now() + 1500;
    resumeSnapPending = true;
    needsPlayerSync = true;
    visual.cancelTrackSwap();
  }
});
window.addEventListener("focus", () => {
  guardWindowFocused = true;
  guardActive = false;
});
window.addEventListener("blur", () => {
  // 打开系统文件对话框、Alt+Tab 切窗、拖窗口都会 blur：期间不做帧率判定，避免误判
  guardWindowFocused = false;
  guardActive = false;
});

window.addEventListener("resize", () => {
  updateBackdropScale();
  fitTrackText();
  scheduleCenterShift();
});

// ===== 性能自动监测：只针对持续低帧 / 持续卡死，短时抖动一律不拦 =====
// - <15 FPS：连续 10 个约 1s 窗口都 <15 才提示开启低性能（带一键开启按钮），提示后冷却 5 分钟
// - <5 FPS 或卡死：连续 5 个约 1s 窗口都 <5 或持续无响应满 5 秒才强制切兼容模式
// - 页面隐藏、窗口失焦（文件选择框 / 切窗 / 拖窗口）不计时，恢复后预热 3 秒
const GUARD_LOW_FPS = 15;
const GUARD_LOW_HOLD = 10;
const GUARD_SEVERE_FPS = 5;
const GUARD_SEVERE_HOLD = 5;
const GUARD_STALL_MS = 5000;
const GUARD_WARMUP_MS = 3000;
const GUARD_PROMPT_COOLDOWN_MS = 5 * 60 * 1000;
const GUARD_MANUAL_COOLDOWN_MS = 60 * 1000;
// 触屏 / 移动设备（iPad、iPhone、Android 平板等）：window focus 事件不可靠，
// 而且多数被当成无人值守的歌词副屏 —— 监测阈值收紧，低帧时直接自动降级，不等待用户点提示按钮。
const IS_MOBILE_TOUCH = (() => {
  try {
    const ua = navigator.userAgent || "";
    if (/iPad|iPhone|iPod|Android/i.test(ua)) return true;
    if (navigator.platform === "MacIntel" && (navigator.maxTouchPoints || 0) > 1) return true;
    return typeof window.matchMedia === "function" && window.matchMedia("(pointer: coarse)").matches;
  } catch {
    return false;
  }
})();
const GUARD_TOUCH_WARMUP_MS = 1200;
const GUARD_TOUCH_STALL_MS = 2500;
const GUARD_TOUCH_SEVERE_HOLD = 3;
const GUARD_TOUCH_LOW_HOLD = 5;
let manualPerfOverrideAt = -1e9;
let guardLastAutoLowAt = -1e9;
let guardActive = false;
let guardWindowFocused = IS_MOBILE_TOUCH ? true : typeof document.hasFocus === "function" ? document.hasFocus() : true;
let guardStartAt = 0;
let guardBucketStart = 0;
let guardBucketFrames = 0;
let guardPrevRafAt = 0;
let guardBuckets = [];
let guardNextPromptAt = 0;
let guardLastAutoAt = -1e9;
let guardLastUiAt = 0;
let guardLastFps = 0;

function resetGuardWindow(now) {
  guardActive = true;
  guardStartAt = now;
  guardBucketStart = now;
  guardBucketFrames = 0;
  guardPrevRafAt = now;
  guardBuckets = [];
}

function updatePerfGuardUi(now, force = false) {
  if (!force) {
    // 设置面板没打开时不写隐藏 DOM，避免每秒触发无谓样式 / 布局计算
    if (ui.amllModal.classList.contains("hidden")) return;
    if (now - guardLastUiAt < 1000) return;
  }
  guardLastUiAt = now;
  if (ui.fpsValue) ui.fpsValue.textContent = t("当前帧率：{fps} FPS", { fps: guardLastFps || "--" });
  if (ui.perfHint) {
    if (amllSettings.perfGuard === false) {
      ui.perfHint.textContent = t("自动监测已关闭。手动开关说明：连续 10 秒低于 15 FPS 提示开启低性能；连续 5 秒低于 5 FPS 或卡死 5 秒强制切兼容模式。");
    } else if (isCompat()) {
      ui.perfHint.textContent = t("兼容模式运行中（自动监测仍会保护但不重复切换）");
    } else {
      ui.perfHint.textContent = t("自动监测中（当前约 {fps} FPS）：连续 10 秒 <15 FPS 提示开启低性能；连续 5 秒 <5 FPS 或卡死 5 秒强制切兼容模式", { fps: guardLastFps || "--" });
    }
  }
}

function forceCompatFromGuard(message) {
  const now = performance.now();
  guardLastAutoAt = now;
  if (!amllSettings.compatMode) updateAmllSetting("compatMode", true);
  resetGuardWindow(now);
  toast(message, 7500, { force: true });
  updatePerfGuardUi(now, true);
}

// 与 tick 共用同一个 rAF 时间戳（不再额外开第二个 rAF 循环）
function guardStep(now) {
  // 触屏设备不依赖 window focus：移动浏览器经常不触发 focus 事件，导致监测永远不激活
  if (document.hidden || (!IS_MOBILE_TOUCH && !guardWindowFocused) || amllSettings.perfGuard === false) {
    guardActive = false;
    return;
  }
  if (!guardActive) {
    resetGuardWindow(now);
    updatePerfGuardUi(now);
    return;
  }
  const warmupMs = IS_MOBILE_TOUCH ? GUARD_TOUCH_WARMUP_MS : GUARD_WARMUP_MS;
  const stallMs = IS_MOBILE_TOUCH ? GUARD_TOUCH_STALL_MS : GUARD_STALL_MS;
  const severeHold = IS_MOBILE_TOUCH ? GUARD_TOUCH_SEVERE_HOLD : GUARD_SEVERE_HOLD;
  const rawGap = now - guardPrevRafAt;
  guardPrevRafAt = now;
  // 持续无响应满阈值（排除切后台/失焦/预热期）：强制兼容模式
  if (rawGap >= stallMs && now - guardStartAt >= warmupMs) {
    if (now - guardLastAutoAt >= GUARD_MANUAL_COOLDOWN_MS && now - manualPerfOverrideAt >= GUARD_MANUAL_COOLDOWN_MS) {
      forceCompatFromGuard(t("页面持续卡死超过 {s} 秒，已自动强制切换到兼容模式", { s: Math.round(rawGap / 1000) }));
    } else {
      resetGuardWindow(now);
    }
    return;
  }
  guardBucketFrames++;
  const bucketDur = now - guardBucketStart;
  if (bucketDur >= 1000) {
    const fps = (guardBucketFrames * 1000) / bucketDur;
    guardLastFps = Math.max(1, Math.round(fps));
    guardBuckets.push(fps);
    const lowHold = IS_MOBILE_TOUCH ? GUARD_TOUCH_LOW_HOLD : GUARD_LOW_HOLD;
    if (guardBuckets.length > lowHold) guardBuckets.shift();
    guardBucketStart = now;
    guardBucketFrames = 0;
    updatePerfGuardUi(now);

    if (now - guardStartAt < warmupMs) return;
    if (now - manualPerfOverrideAt < GUARD_MANUAL_COOLDOWN_MS) return;

    // 1) 持续严重低帧：<5 FPS 连续 5 秒（触屏 3 秒）
    if (guardBuckets.length >= severeHold) {
      const sev = guardBuckets.slice(-severeHold);
      if (sev.every((v) => v < GUARD_SEVERE_FPS)) {
        if (now - guardLastAutoAt >= GUARD_MANUAL_COOLDOWN_MS) {
          forceCompatFromGuard(t("页面已连续约 5 秒低于 5 FPS（当前约 {fps} FPS），已自动强制切换到兼容模式", { fps: guardLastFps }));
        }
        return;
      }
    }

    // 2) 触屏 / 移动设备：持续低帧时直接自动降级（先低性能，仍卡再兼容），不弹提示等用户点击
    if (IS_MOBILE_TOUCH) {
      if (isCompat()) return;
      if (guardBuckets.length >= GUARD_TOUCH_LOW_HOLD) {
        const low = guardBuckets.slice(-GUARD_TOUCH_LOW_HOLD);
        const avg = low.reduce((a, b) => a + b, 0) / low.length;
        if (avg < GUARD_LOW_FPS && low.every((v) => v < GUARD_LOW_FPS)) {
          if (!isLowPerf() && avg >= 9) {
            // 先降一档：低性能模式（观感损失小）；重置窗口重新观察，仍低帧再切兼容
            if (now - guardLastAutoLowAt >= GUARD_MANUAL_COOLDOWN_MS) {
              guardLastAutoLowAt = now;
              amllSettings.lowPerf = true;
              saveAmllSettings();
              applyAmllSettings();
              resetGuardWindow(now);
              toast(
                t("页面持续低帧（均值约 {avg} FPS），已自动开启低性能模式", { avg: Math.round(avg) }),
                5000,
                { force: true },
              );
            }
          } else if (now - guardLastAutoAt >= GUARD_MANUAL_COOLDOWN_MS) {
            // 低于 9 FPS 或低性能模式下仍低帧 → 直接兼容模式
            forceCompatFromGuard(
              t("页面持续低帧（均值约 {avg} FPS），已自动切换到兼容模式", { avg: Math.round(avg) }),
            );
          }
        }
      }
      return;
    }

    // 3) 桌面：持续低帧：<15 FPS 连续 10 秒且当前不在低性能/兼容模式 → 建议开启（带按钮）
    if (!isLowPerf() && guardBuckets.length >= GUARD_LOW_HOLD && now >= guardNextPromptAt) {
      const low = guardBuckets.slice(-GUARD_LOW_HOLD);
      const avg = low.reduce((a, b) => a + b, 0) / low.length;
      if (avg < GUARD_LOW_FPS && low.every((v) => v < GUARD_LOW_FPS)) {
        guardNextPromptAt = now + GUARD_PROMPT_COOLDOWN_MS;
        toast(
          t("页面已持续约 10 秒低于 15 FPS（均值 {avg} FPS），建议开启低性能模式", { avg: Math.round(avg) }),
          10000,
          {
            force: true,
            actionLabel: t("开启低性能"),
            onAction: () => {
              manualPerfOverrideAt = performance.now();
              amllSettings.lowPerf = true;
              saveAmllSettings();
              applyAmllSettings();
              toast(t("已开启低性能模式"), 2200);
            },
          },
        );
      }
    }
  }
}

// 启动看门狗：触屏设备上如果迟迟没有收到首帧状态（初始特效太重把界面和状态更新一起拖死），
// 立即自动切到兼容模式把界面救回来，并确认实时连接确实已发起。
let bootWatchdogTimer = 0;
function clearBootWatchdog() {
  clearTimeout(bootWatchdogTimer);
  bootWatchdogTimer = 0;
}
function armBootWatchdog() {
  clearBootWatchdog();
  bootWatchdogTimer = window.setTimeout(() => {
    bootWatchdogTimer = 0;
    if (clock.loaded) return;
    if (IS_MOBILE_TOUCH && !amllSettings.compatMode) {
      amllSettings.compatMode = true;
      saveAmllSettings();
      applyAmllSettings();
      updatePerfGuardUi(performance.now(), true);
      toast(t("启动时界面负载过重，已自动切换到兼容模式"), 5000, { force: true });
    }
    const wsBad = !rtWs || rtWs.readyState >= 2;
    if (wsBad && !rtFallbackSse) {
      rtRetryDelay = 700;
      connectRealtime();
    }
  }, IS_MOBILE_TOUCH ? 4000 : 12000);
}

function tick(now) {
  requestAnimationFrame(tick);
  // 性能监测需要每个原始 rAF 帧都计数，放在节流判断之前
  guardStep(now);
  const playing = clock.playing;
  const lowPerf = isLowPerf();
  const compat = isCompat();
  // 兼容模式约 15fps（暂停 5fps），低性能模式约 30fps（暂停 8fps）；逐字高亮仍按时间推进
  const minStep = compat ? (playing ? 66 : 200) : lowPerf ? (playing ? 33 : 120) : playing ? 8 : 32;
  if (now - lastTickAt < minStep) return;
  lastTickAt = now;
  updatePalette(now);
  const dt = Math.min(100, Math.max(0, now - lastFrame));
  lastFrame = now;
  let pos = clock.pos;
  if (playing) pos += (now - clock.local) * clock.rate;
  pos = Math.max(0, clock.dur > 0 ? Math.min(pos, clock.dur) : pos);

  if (playing || pendingSeek || needsPlayerSync || now < settleUntil) {
    // WebUI 仅播放器时间额外提前 lyricLeadMs()，让滚动/缩放动画先起步；控制台仍用原始时间
    let lyricTime = pos + clock.offset + lyricLeadMs();
    // 播放中禁止轻微回退（校准抖动等），避免已唱逐字高亮回缩再闪回；
    // 真正的 seek/切歌/换歌词会置 pendingSeek，允许任意跳转。
    if (
      playing &&
      !pendingSeek &&
      lyricTime < lastLyricSentTime &&
      lastLyricSentTime - lyricTime < 80 &&
      clock.gen === lastLyricGenSent
    ) {
      lyricTime = lastLyricSentTime;
    }
    lastLyricSentTime = lyricTime;
    lastLyricGenSent = clock.gen;
    // 后台标签页休眠/重连后第一帧：跳过跨行弹簧滚动，直接落到当前句
    const snapToLine = resumeSnapPending && !document.hidden;
    if (snapToLine) resumeSnapPending = false;
    player.setCurrentTime(lyricTime, pendingSeek || snapToLine);
    if (snapToLine) {
      // AMLL 对 seek 用 SLOW 弹簧（stiffness 90）从旧行慢慢滑过去；临时换成临界阻尼硬弹簧一帧到位，
      // 下一次滚动目标变化时 updateSpringParams 会按正常策略恢复
      try {
        player.setLinePosYSpringParams({ stiffness: 1e6, damping: 2000 });
      } catch {
        /* ignore */
      }
    }
    pendingSeek = false;
    needsPlayerSync = false;
    player.update(dt);
  }

  // 时间文本只在整秒 / 总时长变化时更新，不再每帧格式化字符串
  const posSec = Math.floor(pos / 1000);
  if (posSec !== lastCurSec) {
    lastCurSec = posSec;
    const curText = fmtTime(posSec * 1000);
    if (curText !== lastCurText) {
      lastCurText = curText;
      ui.curTime.textContent = curText;
    }
  }
  if (clock.dur !== lastDurMs) {
    lastDurMs = clock.dur;
    const durText = fmtTime(clock.dur);
    if (durText !== lastDurText) {
      lastDurText = durText;
      ui.durTime.textContent = durText;
    }
  }
  // 进度条宽度约 12.5Hz 更新（配合 CSS width 0.12s linear 过渡仍然平滑），
  // 把每帧触发的宽度布局/绘制降到 1/6；暂停或跳转时立即更新
  const pct = clock.dur > 0 ? Math.max(0, Math.min(100, (pos / clock.dur) * 100)) : 0;
  if (Math.abs(pct - lastPct) > 0.02 && (!playing || now - lastBarAt >= 80)) {
    lastBarAt = now;
    lastPct = pct;
    ui.fill.style.width = `${pct.toFixed(2)}%`;
  }
  visual.update(now, dt / 1000, {
    playing,
    lowPerf,
    compat,
    beatPulse: !lowPerf && amllSettings.beatPulse,
    flashGain: amllSettings.flashGain,
    spectrum: !lowPerf && amllSettings.spectrum,
    card3d: !lowPerf && amllSettings.card3d !== false,
    cardSway: !compat && amllSettings.cardSway,
    swayAmp: amllSettings.swayAmp,
    vinylSpin: !compat && amllSettings.vinylSpin,
    swapAnim: !lowPerf && amllSettings.swapAnim,
  });
}

loadAmllSettings();
try {
  // 手动兜底：?compat=1 强制本次以兼容模式启动（iPad 等弱设备调试用）
  if (new URLSearchParams(location.search).get("compat") === "1") amllSettings.compatMode = true;
} catch {
  /* ignore */
}
updateBackdropScale();
applyAmllSettings();
// AMLL 换歌/建副本/增删行时重新分层读音（只监听子节点变化，避免自身改样式触发循环）
try {
  const romanObserver = new MutationObserver(() => romanLayout.schedule());
  romanObserver.observe(player.getElement(), { childList: true, subtree: true });
} catch {
  /* ignore */
}
window.addEventListener("resize", () => romanLayout.schedule(120), { passive: true });
if (document.fonts && document.fonts.ready) {
  document.fonts.ready.then(() => romanLayout.schedule(60)).catch(() => {});
}
if (amllSettings.immersive) {
  setTimeout(() => toast(t("沉浸模式已开启 · {hint}", { hint: immersiveExitHint() }), 2800), 500);
}
requestAnimationFrame(tick);
connectRealtime();
armBootWatchdog();
