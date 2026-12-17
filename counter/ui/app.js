// SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
// SPDX-License-Identifier: Apache-2.0
"use strict";

const COUNT_TONES = [{ frequency: 880, duration: 0.05 }];
const ALERT_TONES = [{ frequency: 660, duration: 0.14 }, { frequency: 990, duration: 0.3 }];
const TOAST_MS = 2800;
const ZOOM_STEP = 0.1;
const LAYOUT_POLL_MS = 1000;
const FIELD_EDIT_CODES = ["ArrowLeft", "ArrowRight", "Backspace", "Delete", "Home", "End"];
const FIELD_EDIT_LETTERS = ["a", "c", "v", "x", "z", "y"];
const HELP_SCROLL_CODES = ["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", "Space"];
const HELP_SEARCH_DELAY_MS = 150;
const QUICK_START_WAIT_MS = 200;
const RECORD_COMMANDS = ["undo", "redo", "finish", "clear", "pause"];
const LEFT_KINDS = ["field", "other"];
const LINE_FEED = String.fromCharCode(10);
const FIELD_COMMANDS = ["save", "help"];
const PRESS_MODIFIERS = ["ctrl", "alt", "shift"];
const MODIFIER_SIDES = { ctrl: ["ControlLeft", "ControlRight"], alt: ["AltLeft", "AltRight"], shift: ["ShiftLeft", "ShiftRight"] };
const MODIFIER_CODES = {
  ControlLeft: "ctrl",
  ControlRight: "ctrl",
  AltLeft: "alt",
  AltRight: "alt",
  ShiftLeft: "shift",
  ShiftRight: "shift",
  MetaLeft: "meta",
  MetaRight: "meta",
  OSLeft: "meta",
  OSRight: "meta",
};
const NUMPAD_PREFIX = "Num ";
const KEYBOARD_ROWS = [
  { y: 0, keys: [["Escape", 1], [null, 1], ["F1", 1], ["F2", 1], ["F3", 1], ["F4", 1], [null, 0.5], ["F5", 1], ["F6", 1], ["F7", 1], ["F8", 1], [null, 0.5], ["F9", 1], ["F10", 1], ["F11", 1], ["F12", 1]] },
  {
    y: 1.25,
    keys: [["Backquote", 1], ["Digit1", 1], ["Digit2", 1], ["Digit3", 1], ["Digit4", 1], ["Digit5", 1], ["Digit6", 1], ["Digit7", 1], ["Digit8", 1], ["Digit9", 1], ["Digit0", 1], ["Minus", 1], ["Equal", 1], ["IntlYen", 1], ["Backspace", 1]],
  },
  {
    y: 2.25,
    keys: [["Tab", 1.5], ["KeyQ", 1], ["KeyW", 1], ["KeyE", 1], ["KeyR", 1], ["KeyT", 1], ["KeyY", 1], ["KeyU", 1], ["KeyI", 1], ["KeyO", 1], ["KeyP", 1], ["BracketLeft", 1], ["BracketRight", 1], ["Backslash", 1.5]],
  },
  {
    y: 3.25,
    keys: [["CapsLock", 1.75], ["KeyA", 1], ["KeyS", 1], ["KeyD", 1], ["KeyF", 1], ["KeyG", 1], ["KeyH", 1], ["KeyJ", 1], ["KeyK", 1], ["KeyL", 1], ["Semicolon", 1], ["Quote", 1], ["Enter", 2.25]],
  },
  {
    y: 4.25,
    keys: [["ShiftLeft", 1.25], ["IntlBackslash", 1], ["KeyZ", 1], ["KeyX", 1], ["KeyC", 1], ["KeyV", 1], ["KeyB", 1], ["KeyN", 1], ["KeyM", 1], ["Comma", 1], ["Period", 1], ["Slash", 1], ["IntlRo", 1], ["ShiftRight", 1.75]],
  },
  {
    y: 5.25,
    keys: [["ControlLeft", 1.25], ["MetaLeft", 1.25], ["AltLeft", 1.25], ["NonConvert", 1], ["Space", 4.5], ["Convert", 1], ["KanaMode", 1], ["AltRight", 1.25], ["ContextMenu", 1.25], ["ControlRight", 1.25]],
  },
];
const KEYBOARD_EXTRA = [
  ["PrintScreen", 15.5, 0, 1, 1], ["ScrollLock", 16.5, 0, 1, 1], ["Pause", 17.5, 0, 1, 1],
  ["Insert", 15.5, 1.25, 1, 1], ["Home", 16.5, 1.25, 1, 1], ["PageUp", 17.5, 1.25, 1, 1],
  ["Delete", 15.5, 2.25, 1, 1], ["End", 16.5, 2.25, 1, 1], ["PageDown", 17.5, 2.25, 1, 1],
  ["ArrowUp", 16.5, 4.25, 1, 1], ["ArrowLeft", 15.5, 5.25, 1, 1], ["ArrowDown", 16.5, 5.25, 1, 1], ["ArrowRight", 17.5, 5.25, 1, 1],
  ["NumLock", 19, 1.25, 1, 1], ["NumpadDivide", 20, 1.25, 1, 1], ["NumpadMultiply", 21, 1.25, 1, 1], ["NumpadSubtract", 22, 1.25, 1, 1],
  ["Numpad7", 19, 2.25, 1, 1], ["Numpad8", 20, 2.25, 1, 1], ["Numpad9", 21, 2.25, 1, 1], ["NumpadAdd", 22, 2.25, 1, 2],
  ["Numpad4", 19, 3.25, 1, 1], ["Numpad5", 20, 3.25, 1, 1], ["Numpad6", 21, 3.25, 1, 1],
  ["Numpad1", 19, 4.25, 1, 1], ["Numpad2", 20, 4.25, 1, 1], ["Numpad3", 21, 4.25, 1, 1], ["NumpadEnter", 22, 4.25, 1, 2],
  ["Numpad0", 19, 5.25, 2, 1], ["NumpadDecimal", 21, 5.25, 1, 1],
];

const app = {
  ready: false,
  stateSeq: 0,
  strings: null,
  commands: [],
  hands: [],
  rareCodes: [],
  maxDecimals: 6,
  pressMap: {},
  profileState: null,
  state: null,
  soundOn: true,
  paused: false,
  tab: "counting",
  modal: null,
  modalValue: "",
  modalSelected: "",
  modalChecked: false,
  modalCheckFor: null,
  formulaLike: null,
  palette: [],
  fileFormats: [],
  capture: null,
  calc: null,
  share: null,
  sections: [],
  fieldDialog: null,
  help: null,
  helpPage: null,
  quickStartAtStart: false,
  dropdown: null,
  held: new Set(),
  layoutMap: {},
  layoutText: "",
  layoutBusy: false,
  layoutRefreshes: 0,
  layoutErrorLogged: false,
  imeShown: false,
  imeWarnings: 0,
  pending: 0,
  queue: Promise.resolve(),
  tonesPlayed: 0,
  targetAlerts: 0,
  audio: null,
  toastTimer: null,
  currentRow: null,
  columnsKey: "",
  tilesKey: "",
  fieldsKey: "",
  fieldTypes: [],
  fieldLevels: [],
  fieldFills: [],
  fillTypes: {},
  logFile: "",
  zoom: 1,
  zoomLimits: [0.5, 2],
  errorsShown: 0,
  pendingCounts: {},
  savesRunning: new Set(),
  savesEnded: new Set(),
  savingShown: false,
  liveWidths: {},
  selected: null,
  records: [],
  confirmClose: confirmClose,
  update: update,
  saving: saving,
  openDropped: openDropped,
  refreshLayout: refreshLayout,
};

const SAVING_DELAY_MS = 300;

function saving(number, running) {
  // #32: Python says when a save starts and ends. The two signals come from separate threads and can arrive in either order.
  if (running) {
    if (app.savesEnded.has(number)) {
      return;
    }
    app.savesRunning.add(number);
    setTimeout(() => {
      if (app.savesRunning.has(number)) {
        app.savingShown = true;
        renderSaveChip();
      }
    }, SAVING_DELAY_MS);
    return;
  }
  app.savesEnded.add(number);
  app.savesRunning.delete(number);
  if (app.savesRunning.size === 0 && app.savingShown) {
    app.savingShown = false;
    renderSaveChip();
  }
}

function renderSaveChip() {
  if (app.state !== null && app.state !== undefined) {
    renderSaveStatus(app.state);
  }
}

function showPendingCount(columnId) {
  const element = document.querySelector(`.tile[data-column="${columnId}"] .count`);
  if (element === null || !app.state) {
    return;
  }
  const pending = app.pendingCounts[columnId] || 0;
  element.textContent = String((app.state.current.counts[columnId] || 0) + pending);
  element.classList.toggle("pending", pending > 0);
}
window.counterApp = app;

function byId(id) {
  return document.getElementById(id);
}

function str(path, values) {
  let text = path.split(".").reduce((node, key) => node[key], app.strings);
  if (typeof text !== "string") {
    throw new Error(`missing string ${path}`);
  }
  for (const [name, value] of Object.entries(values || {})) {
    text = text.replaceAll(`{${name}}`, value);
  }
  return text;
}

function isTextField(element) {
  return element !== null && element.tagName === "INPUT";
}

function isFormControl(element) {
  return element !== null && (element.tagName === "INPUT" || element.tagName === "SELECT" || element.tagName === "TEXTAREA");
}

function isFunctionKey(e) {
  return /^F\d{1,2}$/.test(e.code);
}

function isImeKey(e) {
  return e.key === "Process" || e.isComposing || e.keyCode === 229;
}

function call(name, ...args) {
  return callSettling(null, name, ...args);
}

function callSettling(settle, name, ...args) {
  // settle runs once the call has its answer, before the page shows it: a pending count is no longer pending (#32).
  app.pending += 1;
  let unsettled = settle;
  const settleOnce = () => {
    if (unsettled !== null) {
      unsettled();
      unsettled = null;
    }
  };
  const done = app.queue
    .then(() => window.pywebview.api[name](...args))
    .then((result) => {
      settleOnce();
      if (result !== null && typeof result === "object" && "current" in result) {
        update(result);
      }
      return result;
    });
  app.queue = done
    .catch((error) => {
      settleOnce();
      reportPageError(error);
    })
    .finally(() => {
      app.pending -= 1;
    });
  return done.catch(() => null);
}

// ---------- errors ----------

function showError(message) {
  app.errorsShown += 1;
  byId("errorBannerText").textContent = message;
  byId("errorBanner").hidden = false;
}

function logToPython(detail, stack) {
  try {
    window.pywebview.api.logError(detail, stack).catch(() => {});
  } catch (ignored) {
    // the page can't reach Python; the message on screen is all that is left
  }
}

function reportPageError(error) {
  const detail = (error && error.message) || String(error);
  const stack = (error && error.stack) || "";
  if (app.strings === null) {
    document.body.textContent = detail;
  } else {
    showError(str("messages.pageError", { detail: detail, log: app.logFile }));
  }
  logToPython(detail, stack);
}

// ---------- sound and visual feedback ----------

function playTones(tones) {
  if (!app.soundOn) {
    return;
  }
  app.tonesPlayed += 1;
  if (app.audio === null) {
    app.audio = new AudioContext();
  }
  let start = app.audio.currentTime;
  for (const tone of tones) {
    const oscillator = app.audio.createOscillator();
    const gain = app.audio.createGain();
    oscillator.type = "sine";
    oscillator.frequency.value = tone.frequency;
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.exponentialRampToValueAtTime(0.25, start + 0.005);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + tone.duration);
    oscillator.connect(gain).connect(app.audio.destination);
    oscillator.start(start);
    oscillator.stop(start + tone.duration + 0.02);
    start += tone.duration;
  }
}

function restartAnimation(element, className) {
  element.classList.remove(className);
  void element.offsetWidth;
  element.classList.add(className);
}

function flashTile(columnId, className) {
  const tile = document.querySelector(`.tile[data-column="${columnId}"]`);
  if (tile === null) {
    return;
  }
  tile.classList.remove("flash", "flash-undo");
  restartAnimation(tile, className);
}

function targetAlert() {
  app.targetAlerts += 1;
  playTones(ALERT_TONES);
  restartAnimation(document.querySelector(".panel.current"), "alert");
}

function toast(message) {
  const element = byId("toast");
  element.textContent = message;
  element.classList.add("show");
  clearTimeout(app.toastTimer);
  app.toastTimer = setTimeout(() => element.classList.remove("show"), TOAST_MS);
}

// ---------- the active profile's keys ----------

function activeAction(id) {
  return app.profileState.active.actions.find((action) => action.id === id);
}

function keyLabels(id) {
  return activeAction(id).keys.map((key) => key.label);
}

function firstKey(id) {
  const labels = keyLabels(id);
  return labels.length > 0 ? labels[0] : "";
}

function keysText(id) {
  const labels = keyLabels(id);
  if (labels.length <= 1) {
    return labels.join("");
  }
  return str("labels.keyAlso", { key: labels[0], others: labels.slice(1).join(str("labels.listSeparator")) });
}

function activeCounting() {
  return app.profileState.active.columns.counting;
}

function renderActiveKeys() {
  for (const column of activeCounting()) {
    const key = document.querySelector(`.tile[data-column="${column.id}"] kbd`);
    const label = firstKey(column.id);
    key.textContent = label === "" ? str("labels.empty") : label;
    key.title = keysText(column.id);
    key.closest(".tile").classList.toggle("no-key", label === "");
  }
  for (const element of document.querySelectorAll("kbd[data-command]")) {
    const label = firstKey(element.dataset.command);
    element.textContent = label;
    element.hidden = label === "";
    element.parentElement.title = keysText(element.dataset.command);
  }
  byId("profileName").textContent = app.profileState.active.name;
  const finishKey = firstKey("finish");
  byId("emptyNote").textContent = finishKey === "" ? str("labels.noRecordsNoKey") : str("labels.noRecords", { key: finishKey });
  renderZoomButton();
  updateMode();
}

function modifierStates(e, modifier) {
  const pressed = { ctrl: e.ctrlKey, alt: e.altKey, shift: e.shiftKey }[modifier];
  if (!pressed) {
    return ["-"];
  }
  const [left, right] = MODIFIER_SIDES[modifier];
  const onLeft = app.held.has(left);
  const onRight = app.held.has(right);
  if (onLeft && !onRight) {
    return ["L"];
  }
  if (onRight && !onLeft) {
    return ["R"];
  }
  return ["L", "R"];
}

function pressAction(e) {
  if (e.metaKey || MODIFIER_CODES[e.code] !== undefined) {
    return null;
  }
  const [ctrl, alt, shift] = PRESS_MODIFIERS.map((modifier) => modifierStates(e, modifier));
  for (const c of ctrl) {
    for (const a of alt) {
      for (const s of shift) {
        const action = app.pressMap[`${e.code}:${c}${a}${s}`];
        if (action !== undefined) {
          return action;
        }
      }
    }
  }
  return null;
}

function trackKey(e) {
  if (MODIFIER_CODES[e.code] !== undefined) {
    if (e.type === "keydown") {
      app.held.add(e.code);
    } else {
      app.held.delete(e.code);
    }
  }
  const pressed = { ctrl: e.ctrlKey, alt: e.altKey, shift: e.shiftKey };
  for (const modifier of PRESS_MODIFIERS) {
    if (!pressed[modifier]) {
      MODIFIER_SIDES[modifier].forEach((code) => app.held.delete(code));
    }
  }
}

// ---------- keyboard layout ----------

async function refreshLayout() {
  if (app.layoutBusy || navigator.keyboard === undefined || typeof navigator.keyboard.getLayoutMap !== "function") {
    return;
  }
  app.layoutBusy = true;
  try {
    const map = await navigator.keyboard.getLayoutMap();
    const entries = Array.from(map.entries()).sort((a, b) => (a[0] < b[0] ? -1 : 1));
    const text = JSON.stringify(entries);
    if (text !== app.layoutText) {
      app.layoutText = text;
      app.layoutMap = Object.fromEntries(entries);
      app.layoutRefreshes += 1;
      await call("setLayout", app.layoutMap);
    }
  } catch (error) {
    if (!app.layoutErrorLogged) {
      app.layoutErrorLogged = true;
      logToPython(`could not read the keyboard layout: ${error}`, (error && error.stack) || "");
    }
  } finally {
    app.layoutBusy = false;
  }
}

function noticeLayout(e) {
  const known = app.layoutMap[e.code];
  if (known === undefined || e.key.length !== 1 || e.shiftKey || e.ctrlKey || e.altKey) {
    return;
  }
  if (e.key.toLowerCase() !== known.toLowerCase()) {
    refreshLayout();
  }
}

function showIme(on) {
  if (app.imeShown === on) {
    return;
  }
  app.imeShown = on;
  byId("imeBanner").hidden = !on;
  if (on) {
    app.imeWarnings += 1;
    nudgeMode();
  }
}

// ---------- counting mode ----------

function currentMode() {
  let mode = "counting";
  if (app.modal !== null || app.capture !== null || app.calc !== null || app.share !== null || app.fieldDialog !== null || app.help !== null || app.dropdown !== null || app.paused || app.tab !== "counting") {
    mode = "paused";
  } else if (isFormControl(document.activeElement)) {
    mode = "typing";
  }
  return mode;
}

function pausedHint() {
  if (app.help !== null) {
    return str("mode.helpHint");
  }
  if (app.dropdown !== null) {
    return str("mode.menuHint");
  }
  if (app.tab !== "counting") {
    return str("mode.keysHint");
  }
  const key = firstKey("pause");
  return key === "" ? str("mode.pausedHintNoKey") : str("mode.pausedHint", { key: key });
}

function updateMode() {
  if (app.profileState === null) {
    return;
  }
  const mode = currentMode();
  const element = byId("mode");
  element.classList.remove("counting", "paused", "typing");
  element.classList.add(mode);
  byId("modeText").textContent = str(`mode.${mode}`);
  byId("modeHint").textContent = mode === "paused" ? pausedHint() : str(`mode.${mode}Hint`);
  byId("pauseLabel").textContent = str(app.paused || app.tab !== "counting" ? "buttons.resume" : "buttons.pause");
}

function togglePause() {
  app.paused = !app.paused;
  showSelection();
  updateMode();
}

function clickPause() {
  if (app.tab !== "counting") {
    app.paused = false;
    showTab("counting");
    return;
  }
  togglePause();
}

function nudgeMode() {
  restartAnimation(byId("mode"), "nudge");
}

// ---------- commands ----------

const COMMAND_RUNNERS = {
  undo: undo,
  redo: redo,
  finish: finishRecord,
  save: save,
  pause: togglePause,
  clear: askClear,
  switchProfile: openDropdown,
  zoomReset: () => setZoom(1),
  help: openHelp,
};

function isCountingColumn(action) {
  return activeCounting().some((column) => column.id === action);
}

function runAction(action) {
  const counting = isCountingColumn(action);
  if (app.tab !== "counting" && (counting || RECORD_COMMANDS.includes(action))) {
    nudgeMode();
    return;
  }
  if (!counting) {
    COMMAND_RUNNERS[action]();
  } else if (app.paused) {
    nudgeMode();
  } else {
    countColumn(action);
  }
}

function countColumn(columnId) {
  // D8.1 (#8): counting is never refused. An empty required field is named when the record is finished.
  flashTile(columnId, "flash");
  playTones(COUNT_TONES);
  // The press shows at once, marked pending, even while a save holds Counter up (#32).
  app.pendingCounts[columnId] = (app.pendingCounts[columnId] || 0) + 1;
  showPendingCount(columnId);
  const settle = () => {
    app.pendingCounts[columnId] -= 1;
  };
  callSettling(settle, "count", columnId).then((state) => {
    showPendingCount(columnId);
    if (state === null) {
      return;
    }
    if (state.targetAlert) {
      targetAlert();
    }
  });
}

function undo() {
  call("undo").then((state) => {
    if (state !== null && state.changed) {
      flashTile(state.changed, "flash-undo");
    }
  });
}

function redo() {
  call("redo").then((state) => {
    if (state !== null && state.changed) {
      flashTile(state.changed, "flash");
      playTones(COUNT_TONES);
      if (state.targetAlert) {
        targetAlert();
      }
    }
  });
}

function finishRecord() {
  call("finishRecord").then((state) => {
    if (state === null) {
      return;
    }
    if (state.requiredMissing) {
      toast(str("messages.requiredFinish", { names: namesText(state.requiredMissing.names) }));
    } else if (state.finished) {
      markLastFinished();
      toast(finishedText(state));
    } else {
      toast(str("messages.nothingToFinish"));
    }
  });
}

async function askClear() {
  await app.queue;
  if (app.state.current.counted === 0) {
    return;
  }
  const choice = await showModal({
    place: "message.clear",
    title: str("messages.clearTitle"),
    body: str("messages.clearBody"),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "clear", label: str("buttons.confirmClear"), className: "danger" },
    ],
    focus: "cancel",
  });
  if (choice === "clear") {
    call("clearCounts");
  }
}

function toastSaved(state) {
  if (state === null) {
    return false;
  }
  if (state.saved) {
    toast(str("messages.saved", { file: state.fileName }));
  } else if (state.saveAsFailed) {
    toast(str("messages.saveAsFailed", { file: state.saveAsFailed.fileName, detail: failureText(state.saveAsFailed) }));
  }
  return Boolean(state.saved);
}

function failureText(failure) {
  return failure.kind === "locked" ? str("messages.fileLocked") : failure.detail;
}

async function save() {
  return toastSaved(await call("save"));
}

async function askFormat(place, title, body, okLabel, fileFormat, csvProtected) {
  const choice = await showModal({
    place: place,
    title: title,
    body: body,
    select: { label: str("labels.fileFormat"), options: app.fileFormats.map((item) => ({ value: item, label: str(`formats.${item}`) })), value: fileFormat },
    check: { label: str("labels.protectCsv"), hint: str("labels.protectCsvHint"), value: csvProtected, showFor: "csv" },
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "ok", label: okLabel, className: "primary" },
    ],
    focus: "ok",
  });
  if (choice !== "ok") {
    return null;
  }
  return { fileFormat: app.modalSelected, csvProtected: app.modalSelected === "csv" && app.modalChecked };
}

async function saveAs() {
  const chosen = await askFormat("message.saveAsFormat", str("messages.saveAsTitle"), str("messages.saveAsBody"), str("buttons.saveAs"), app.state.fileFormat, app.state.csvProtected);
  if (chosen === null) {
    return false;
  }
  return toastSaved(await call("saveAs", chosen.fileFormat, chosen.csvProtected));
}

// A placeholder: it only says that uploading is under construction. It sends nothing and changes nothing.
function uploadToLims() {
  return showMessage("message.uploadToLims", str("messages.uploadToLimsTitle"), str("messages.uploadToLimsBody"));
}

async function saveFirst() {
  return toastSaved(await call("saveAs"));
}

async function askUnsaved() {
  const choice = await showModal({
    place: "message.unsaved",
    title: str("messages.unsavedTitle"),
    body: str("messages.unsavedBody"),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "dontSave", label: str("buttons.dontSave") },
      { id: "save", label: str("buttons.save"), className: "primary" },
    ],
    focus: "save",
  });
  return choice;
}

async function askDamaged() {
  const choice = await showModal({
    place: "message.damaged",
    title: str("messages.damagedTitle"),
    body: str("messages.damagedBody", { file: app.state.fileName }),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "dontSave", label: str("buttons.dontSave") },
      { id: "save", label: str("buttons.saveAs"), className: "primary" },
    ],
    focus: "save",
  });
  return choice;
}

function switchBlockedBody(state) {
  const key = state.switchBlocked === "damaged" ? "messages.switchDamagedBody" : "messages.switchBlockedBody";
  return str(key, { file: state.fileName });
}

async function askSwitchBlocked() {
  const choice = await showModal({
    place: "message.saveBlocked",
    title: str("messages.switchBlockedTitle"),
    body: switchBlockedBody(app.state),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "retry", label: str("buttons.tryAgain"), className: "primary" },
    ],
    focus: "retry",
  });
  return choice;
}

async function ensureSaved() {
  await app.queue;
  if (!app.state.dirty) {
    return "ok";
  }
  if (app.state.fileName !== null) {
    while (!(await save())) {
      if ((await askSwitchBlocked()) !== "retry") {
        return "cancel";
      }
    }
    return "ok";
  }
  const choice = await askUnsaved();
  if (choice === "save") {
    return (await saveFirst()) ? "ok" : "cancel";
  }
  return choice === "dontSave" ? "discard" : "cancel";
}

async function newFile() {
  const ready = await ensureSaved();
  if (ready === "cancel") {
    return;
  }
  const profile = app.profileState.active;
  const chosen = await askFormat("message.newFormat", str("messages.newTitle"), str("messages.newBody"), str("buttons.create"), profile.fileFormat, profile.csvProtected);
  if (chosen === null) {
    return;
  }
  const state = await call("newFile", ready === "discard", chosen.fileFormat, chosen.csvProtected);
  if (state !== null && state.switchBlocked) {
    await showMessage("message.saveBlocked", str("messages.switchBlockedTitle"), switchBlockedBody(state));
  } else if (state !== null && state.saveAsFailed) {
    toastSaved(state);
  } else if (state !== null && state.created) {
    toast(str("messages.created", { file: state.fileName }));
  }
}

async function openDropped(path) {
  const ready = await ensureSaved();
  if (ready === "cancel") {
    return;
  }
  await afterOpen(await call("openDropped", path, ready === "discard"));
}

async function openFile() {
  const ready = await ensureSaved();
  if (ready === "cancel") {
    return;
  }
  await afterOpen(await call("openFile", ready === "discard"));
}

async function afterOpen(state) {
  if (state === null) {
    return;
  }
  if (state.switchBlocked) {
    await showMessage("message.saveBlocked", str("messages.switchBlockedTitle"), switchBlockedBody(state));
    return;
  }
  if (state.outsideChange) {
    await showMessage("message.outsideOnOpen", str("messages.outsideTitle", { file: state.outsideChange.fileName }), str(state.outsideChange.workbook ? "messages.outsideWorkbookBody" : "messages.outsideBody"));
  }
  if (state.formulaLike !== undefined) {
    app.formulaLike = state.formulaLike;
  }
  if (state.openFailed) {
    toast(str("messages.openFailed", { file: state.openFailed.fileName, detail: state.openFailed.detail }));
  } else if (state.metaMissing) {
    await askMetaMissing(state);
  } else if (state.caseMatch) {
    await askCaseMatch(state.caseMatch);
  } else if (state.fileCheck) {
    await showFileCheck(state.fileCheck);
  } else if (state.opened) {
    toast(str("messages.opened", { file: state.fileName }));
    await showColumnsNotice(state.columnsNotice, "open");
    await showFormulaLike();
  }
}

async function askCaseMatch(info) {
  // #5: a header that matches a profile column only when capitals are ignored. Counter asks rather than guess.
  const choice = await showModal({
    place: "message.caseMatch",
    title: str("messages.caseMatchTitle"),
    body: str("messages.caseMatchBody", { file: info.fileName }),
    list: info.columns.map((item) => ({ text: str("messages.caseMatchItem", { found: item.found, profile: item.profile }) })),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "different", label: str("buttons.caseDifferent") },
      { id: "same", label: str("buttons.caseSame"), className: "primary" },
    ],
    focus: "same",
  });
  if (choice === "cancel") {
    call("cancelOpen");
    return;
  }
  await afterOpen(await call("answerCase", choice === "same"));
}

async function showFormulaLike() {
  const info = app.formulaLike;
  app.formulaLike = null;
  if (!info) {
    return;
  }
  await showModal({
    place: "message.formulaLike",
    title: str("messages.formulaLikeTitle", { file: info.fileName }),
    body: str("messages.formulaLikeBody"),
    list: info.warnings.map((item) => ({ text: problemText(item) })),
    wide: true,
    buttons: [{ id: "ok", label: str("buttons.ok"), className: "primary" }],
    focus: "ok",
  });
}

async function askMetaMissing(state) {
  const info = state.metaMissing;
  if (state.locateFailed) {
    const failed = state.locateFailed;
    const text = failed.other ? str("messages.locateOther", { file: failed.fileName, other: failed.other }) : str("messages.locateFailed", { file: failed.fileName, detail: failed.detail });
    await showMessage("message.metaMissing", str("messages.metaMissingTitle", { file: info.fileName }), text);
  }
  const buttons = [{ id: "cancel", label: str("buttons.cancel") }];
  if (!info.workbook) {
    buttons.push({ id: "locate", label: str("buttons.locate") });
  }
  buttons.push({ id: "continue", label: str("buttons.continue"), className: "primary" });
  const choice = await showModal({
    place: "message.metaMissing",
    title: str(info.workbook ? "messages.metaMissingWorkbookTitle" : "messages.metaMissingTitle", { file: info.fileName }),
    body: info.workbook ? str("messages.metaMissingWorkbookBody") : str("messages.metaMissingBody", { meta: info.metaName }),
    wide: true,
    buttons: buttons,
    focus: info.workbook ? "continue" : "locate",
  });
  if (choice === "locate") {
    await afterOpen(await call("locateMeta"));
  } else if (choice === "continue") {
    await afterOpen(await call("continueOpen"));
  } else {
    call("cancelOpen");
  }
}

function namesText(names) {
  return names.join(str("labels.listSeparator"));
}

async function showColumnsNotice(notice, kind) {
  if (!notice) {
    return;
  }
  const lines = [];
  for (const item of notice.renamed || []) {
    lines.push({ text: str("messages.noticeRenamed", { old: item.old, new: item.new }) });
  }
  if (notice.greyed.length > 0) {
    lines.push({ text: str("messages.noticeGreyed", { names: namesText(notice.greyed) }) });
  }
  if (notice.added.length > 0) {
    lines.push({ text: str("messages.noticeAdded", { names: namesText(notice.added) }) });
  }
  if (notice.recalculated.length > 0) {
    const items = notice.recalculated.map((item) => str("messages.noticeRecalculatedItem", { name: item.name, rows: item.rows }));
    lines.push({ text: str("messages.noticeRecalculated", { items: namesText(items) }) });
  }
  const file = notice.fileName === null ? str("app.untitled") : notice.fileName;
  const titles = { open: "messages.columnsNoticeOpenTitle", switch: "messages.columnsNoticeSwitchTitle", recover: "messages.columnsNoticeRecoverTitle" };
  const intros = { open: "messages.columnsNoticeIntro", switch: "messages.columnsNoticeSwitchIntro", recover: "messages.columnsNoticeRecoverIntro" };
  await showModal({
    place: { open: "message.columnsOpen", switch: "message.columnsSwitch", recover: "message.columnsRecover" }[kind],
    title: str(titles[kind], { file: file, profile: app.profileState.active.name }),
    body: str(intros[kind]),
    list: lines,
    plainList: true,
    wide: true,
    buttons: [{ id: "ok", label: str("buttons.ok"), className: "primary" }],
    focus: "ok",
  });
}

function problemWhere(item) {
  if (item.cell) {
    return item.column === "" ? str("labels.problemSheetOnly", { cell: item.cell }) : str("labels.problemSheetCell", { cell: item.cell, column: item.column });
  }
  if (item.row !== 1 && item.column === "") {
    return str("labels.problemRow", { row: item.row });
  }
  const column = item.column === "" ? str("labels.noName") : item.column;
  return str("labels.problemCell", { row: item.row, column: column });
}

function problemText(item) {
  const what = item.kinds.map((kind) => str(`check.${kind}`)).join(", ");
  const line = str("labels.problemLine", { where: problemWhere(item), what: what });
  return item.shown === "" ? line : str("labels.problemShown", { line: line, shown: item.shown });
}

async function showFileCheck(info) {
  const buttons = [{ id: "cancel", label: str("buttons.cancel") }];
  if (info.canClean) {
    buttons.push({ id: "cleanUp", label: str("buttons.cleanUp"), className: "primary" });
  }
  const choice = await showModal({
    place: "message.fileCheck",
    title: str("messages.fileCheckTitle", { file: info.fileName }),
    body: str("messages.fileCheckBody"),
    list: info.problems.map((item) => ({ text: problemText(item), className: item.fixable ? "" : "unfixable" })),
    note: info.canClean ? "" : str("messages.fileCheckCantClean"),
    wide: true,
    buttons: buttons,
    focus: info.canClean ? "cleanUp" : "cancel",
  });
  if (choice === "cleanUp" && (await confirmCleanUp(info)) === "confirm") {
    const state = await call("cleanUpFile");
    if (state !== null && state.switchBlocked) {
      await showMessage("message.saveBlocked", str("messages.switchBlockedTitle"), switchBlockedBody(state));
    } else if (state !== null && state.cleaned) {
      toast(str("messages.cleanedUp", { file: state.fileName }));
      await showColumnsNotice(state.columnsNotice, "open");
      await showFormulaLike();
    } else if (state !== null && state.cleanUpFailed) {
      toast(str("messages.cleanUpFailed", { file: state.cleanUpFailed.fileName, detail: failureText(state.cleanUpFailed) }));
    }
    return;
  }
  call("cancelFileCheck");
}

async function confirmCleanUp(info) {
  const drops = info.drops.map(problemWhere);
  return showModal({
    place: "message.cleanUp",
    title: str("messages.cleanUpTitle", { file: info.fileName }),
    body: drops.length > 0 ? str("messages.cleanUpDrops", { drops: drops.join("; ") }) : str("messages.cleanUpBody"),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "confirm", label: str("buttons.confirmCleanUp"), className: "danger" },
    ],
    focus: "cancel",
  });
}

async function confirmClose(kind) {
  // A close request is never dropped: it replaces any open dialog (showModal answers that one as Cancel).
  if (app.modal !== null) {
    call("logClose", `the close dialog replaced the open dialog "${byId("modalTitle").textContent}"`);
  }
  if (kind === "untitled" || kind === "damaged") {
    const choice = kind === "damaged" ? await askDamaged() : await askUnsaved();
    if (choice === "save" || choice === "dontSave") {
      call("closeWindow", choice);
    }
    return;
  }
  if (kind === "journalLost") {
    await askJournalLost();
    return;
  }
  for (;;) {
    const choice = await showModal({
      place: "message.closeNotSaved",
      title: str("messages.closeNotSavedTitle"),
      body: str("messages.closeNotSavedBody", { file: app.state.fileName }),
      buttons: [
        { id: "cancel", label: str("buttons.cancel") },
        { id: "closeAnyway", label: str("buttons.closeAnyway") },
        { id: "retry", label: str("buttons.tryAgain"), className: "primary" },
      ],
      focus: "retry",
    });
    if (choice === "cancel") {
      return;
    }
    const result = await call("closeWindow", choice);
    if (result === true) {
      return;
    }
  }
}

async function askJournalLost() {
  // S10.20: the journal can't be written, so unsaved counts are only in memory. Closing loses them, so it's never the default.
  for (;;) {
    const error = app.state.saveError;
    const choice = await showModal({
      place: "message.closeJournal",
      title: str("messages.closeJournalTitle"),
      body: str("messages.closeJournalBody", { folder: error !== null && error.folder ? error.folder : "" }),
      buttons: [
        { id: "cancel", label: str("buttons.cancel") },
        { id: "loseCounts", label: str("buttons.closeAndLose"), className: "danger" },
        { id: "save", label: str("buttons.saveAs") },
        { id: "retryJournal", label: str("buttons.tryAgain"), className: "primary" },
      ],
      focus: "retryJournal",
    });
    if (choice === "cancel") {
      return;
    }
    const result = await call("closeWindow", choice);
    if (result === true) {
      return;
    }
    if (result && result.closeKind && result.closeKind !== "journalLost") {
      await confirmClose(result.closeKind);
      return;
    }
  }
}

// ---------- zoom and sound ----------

function renderZoomButton() {
  const percent = Math.round(app.zoom * 100);
  const button = byId("btnZoom");
  const key = firstKey("zoomReset");
  button.hidden = percent === 100;
  button.textContent = str("labels.zoom", { percent: percent });
  button.title = key === "" ? str("labels.zoomHintNoKey", { percent: percent }) : str("labels.zoomHint", { percent: percent, key: key });
}

function setZoom(factor) {
  const [low, high] = app.zoomLimits;
  app.zoom = Math.round(Math.min(high, Math.max(low, factor)) * 100) / 100;
  renderZoomButton();
  call("setZoom", app.zoom);
}

function onWheel(e) {
  if (!e.ctrlKey) {
    return;
  }
  e.preventDefault();
  if (e.deltaY !== 0) {
    setZoom(app.zoom + (e.deltaY < 0 ? ZOOM_STEP : -ZOOM_STEP));
  }
}

function toggleSound() {
  app.soundOn = !app.soundOn;
  updateSound();
  call("setSound", app.soundOn);
}

function updateSound() {
  byId("btnSound").textContent = str(app.soundOn ? "buttons.soundOn" : "buttons.soundOff");
}

// ---------- fields ----------

function fieldValueIn(state, fieldId, level) {
  if (level === "record") {
    return state.current.fields[fieldId];
  }
  return level === "session" ? state.session.values[fieldId] : state.session.fileValues[fieldId];
}

function commitField(field) {
  const value = field.value.trim();
  if (field.dataset.field !== undefined) {
    const shown = fieldValueIn(app.state, field.dataset.field, field.dataset.level);
    if (value === (shown === undefined ? "" : shown)) {
      return;
    }
    const fieldId = field.dataset.field;
    call("setFieldValue", fieldId, value).then((state) => afterField(state, () => call("setFieldValue", fieldId, value)));
  } else if (field.id === "operator") {
    if (value === app.state.session.operator) {
      return;
    }
    call("setOperator", value).then((state) => afterField(state, () => call("setOperator", value)));
  } else if (field.id === "target") {
    if (value === String(app.state.target) && value === String(app.state.current.target)) {
      return;
    }
    call("setTarget", value).then(afterTarget);
  } else if (field.id === "profileTarget") {
    const edited = app.profileState.edited;
    if (value === String(edited.target)) {
      return;
    }
    call("setProfileTarget", edited.id, value).then((state) => {
      if (state !== null && state.profileTargetValid === false) {
        field.value = String(app.profileState.edited.target);
        toast(str("messages.badProfileTarget"));
      }
    });
  }
}

async function afterTarget(state) {
  if (state === null) {
    return;
  }
  if (!state.targetValid) {
    byId("target").value = String(state.target);
    toast(str("messages.badTarget"));
  } else if (state.targetChoice) {
    const choice = await showModal({
      place: "message.targetChoice",
      title: str("messages.targetChoiceTitle", { column: state.current.targetName }),
      body: str("messages.targetChoiceBody", { target: state.targetChoice.target, total: state.current.targetValue, old: state.current.target, column: state.current.targetName }),
      buttons: [
        { id: "cancel", label: str("buttons.cancel") },
        { id: "current", label: str("buttons.targetCurrent") },
        { id: "new", label: str("buttons.targetNew"), className: "primary" },
      ],
      focus: "new",
    });
    if (choice === "cancel") {
      byId("target").value = String(app.state.target);
    } else {
      call("setTarget", state.targetChoice.target, choice).then(afterTarget);
    }
    return;
  }
  if (state.targetKept) {
    // #3 (D8.2): the profile can't be saved, so the target lasts this run. Say so, and how to keep it.
    const kept = state.targetKept;
    toast(str(`messages.targetKept${kept.reason.charAt(0).toUpperCase()}${kept.reason.slice(1)}`, { profile: kept.profile, source: kept.source || "", detail: kept.detail || "" }));
  }
  if (state.targetAlert) {
    targetAlert();
  }
}

function valueProblemText(problem) {
  return str(`messages.${problem.kind}`, { name: problem.name, value: problem.value, choices: namesText(problem.choices || []) });
}

function changeText(changed) {
  const values = { name: changed.name, value: changed.value };
  if (changed.finished) {
    return str("messages.fieldFinished", values);
  }
  if (changed.session) {
    return str(changed.value === "" ? "messages.sessionValueCleared" : "messages.sessionValueSet", values);
  }
  if (changed.file) {
    return str(changed.value === "" ? "messages.fileValueCleared" : "messages.fileValueSet", values);
  }
  return str(changed.value === "" ? "messages.fieldCleared" : "messages.fieldSet", values);
}

async function finishFirst(body) {
  // D8.1 (#2, #8): a change that starts a new session waits for the record boundary. Counter offers to finish the record now; Cancel changes nothing.
  const choice = await showModal({
    place: "message.finishFirst",
    title: str("messages.finishFirstTitle"),
    body: body,
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "finish", label: str("buttons.finishAndChange"), className: "primary" },
    ],
    focus: "finish",
  });
  if (choice !== "finish") {
    return false;
  }
  const state = await call("finishRecord");
  if (state === null) {
    return false;
  }
  if (state.requiredMissing) {
    toast(str("messages.requiredFinish", { names: namesText(state.requiredMissing.names) }));
    return false;
  }
  if (state.finished) {
    markLastFinished();
  }
  return Boolean(state.finished);
}

async function afterField(state, retry) {
  if (state === null) {
    return;
  }
  if (state.fieldProblem) {
    toast(valueProblemText(state.fieldProblem));
  } else if (state.requiredMissing) {
    toast(str("messages.requiredFinish", { names: namesText(state.requiredMissing.names) }));
  } else if (state.sessionBlocked) {
    if (retry && (await finishFirst(str("messages.finishFirstSession", { name: state.sessionBlocked.name })))) {
      await afterField(await retry(), null);
    } else if (!retry) {
      await showMessage("message.finishFirst", str("messages.sessionBlockedTitle"), str("messages.sessionBlockedBody", { name: state.sessionBlocked.name }));
    }
  } else if (state.operatorChanged) {
    const operator = state.operatorChanged.operator;
    toast(operator === "" ? str("messages.operatorCleared") : str("messages.operatorSet", { operator: operator }));
  } else if (state.fieldChanged) {
    if (state.fieldChanged.finished) {
      markLastFinished();
    }
    toast(changeText(state.fieldChanged));
  }
}

function revertField(field) {
  if (field.dataset.field !== undefined) {
    const shown = fieldValueIn(app.state, field.dataset.field, field.dataset.level);
    field.value = shown === undefined ? "" : shown;
  } else if (field.id === "operator") {
    field.value = app.state.session.operator;
  } else if (field.id === "target") {
    field.value = String(app.state.target);
  } else if (field.id === "profileTarget") {
    field.value = String(app.profileState.edited.target);
  }
}

function isFieldEditKey(e) {
  return FIELD_EDIT_CODES.includes(e.code) || FIELD_EDIT_LETTERS.includes(e.key.toLowerCase());
}

// ---------- keyboard ----------

function onModalKey(e) {
  const input = byId("modalInput");
  if (document.activeElement === byId("modalSelect")) {
    if (e.code === "Escape") {
      e.preventDefault();
      closeModal("cancel");
    } else if (e.code === "Enter" || e.code === "NumpadEnter") {
      e.preventDefault();
      closeModal(app.modal.primary);
    } else if (e.code === "Tab") {
      e.preventDefault();
      (byId("modalCheckWrap").hidden ? byId("modalButtons").querySelector("button") : byId("modalCheck")).focus();
    } else if (e.ctrlKey || e.metaKey || isFunctionKey(e)) {
      e.preventDefault();
    }
    return;
  }
  if (document.activeElement === byId("modalCheck")) {
    e.preventDefault();
    if (e.code === "Space") {
      byId("modalCheck").checked = !byId("modalCheck").checked;
    } else if (e.code === "Escape") {
      closeModal("cancel");
    } else if (e.code === "Enter" || e.code === "NumpadEnter") {
      closeModal(app.modal.primary);
    } else if (e.code === "Tab") {
      byId("modalButtons").querySelector("button").focus();
    }
    return;
  }
  if (document.activeElement === input) {
    if (e.code === "Enter" || e.code === "NumpadEnter") {
      e.preventDefault();
      closeModal(app.modal.primary);
    } else if (e.code === "Escape") {
      e.preventDefault();
      closeModal("cancel");
    } else if (e.code === "Tab") {
      e.preventDefault();
      byId("modalButtons").querySelector("button").focus();
    } else if (((e.ctrlKey || e.metaKey) && !isFieldEditKey(e)) || isFunctionKey(e)) {
      e.preventDefault();
    }
    return;
  }
  const buttons = [byId("btnModalHelp"), ...byId("modalButtons").querySelectorAll("button")];
  const index = buttons.indexOf(document.activeElement);
  if (e.code === "Escape") {
    closeModal("cancel");
  } else if (e.code === "Enter" || e.code === "NumpadEnter" || e.code === "Space") {
    if (index === 0) {
      openHelp();
    } else if (index > 0) {
      closeModal(buttons[index].dataset.choice);
    }
  } else if (e.code === "Tab" || e.code === "ArrowLeft" || e.code === "ArrowRight") {
    const step = e.shiftKey || e.code === "ArrowLeft" ? -1 : 1;
    buttons[(index + step + buttons.length) % buttons.length].focus();
  }
  e.preventDefault();
}

function onFieldKey(e) {
  const field = document.activeElement;
  const ctrl = e.ctrlKey || e.metaKey;
  if (field.tagName === "SELECT") {
    // #36: a choice changed from the keyboard (type-ahead, arrows) waits for Enter or for focus to leave, like a text box or an Excel cell; Escape puts the old value back.
    if ((e.code === "Enter" || e.code === "NumpadEnter") && !ctrl) {
      e.preventDefault();
      field.blur();
      return;
    }
    if (e.code === "Escape") {
      e.preventDefault();
      revertField(field);
      field.dataset.keyed = "";
      field.blur();
      return;
    }
    if (ctrl || isFunctionKey(e)) {
      e.preventDefault();
      return;
    }
    field.dataset.keyed = "yes";
    return;
  }
  if ((e.code === "Enter" || e.code === "NumpadEnter") && !ctrl) {
    e.preventDefault();
    field.blur();
    return;
  }
  if (e.code === "Escape") {
    e.preventDefault();
    revertField(field);
    field.blur();
    return;
  }
  const action = pressAction(e);
  if (action !== null && FIELD_COMMANDS.includes(action) && (ctrl || e.altKey || isFunctionKey(e))) {
    e.preventDefault();
    if (!e.repeat) {
      field.blur();
      COMMAND_RUNNERS[action]();
    }
  } else if (ctrl && !isFieldEditKey(e)) {
    e.preventDefault();
  } else if (isFunctionKey(e) && !e.altKey) {
    e.preventDefault();
  }
}

function onKeyDown(e) {
  trackKey(e);
  if (!app.ready) {
    e.preventDefault();
    return;
  }
  // Help sits above every dialog, so it takes the keys first. Its key opens it from anywhere but the key-assigning window, which takes every key as the new key (S9.4).
  if (app.help !== null) {
    onHelpKey(e);
    return;
  }
  if (app.capture === null && isHelpPress(e)) {
    e.preventDefault();
    if (!e.repeat) {
      openHelp();
    }
    return;
  }
  if (app.capture !== null) {
    onCaptureKey(e);
    return;
  }
  if (app.modal !== null) {
    onModalKey(e);
    return;
  }
  if (app.calc !== null) {
    onCalcKey(e);
    return;
  }
  if (app.share !== null) {
    onShareKey(e);
    return;
  }
  if (app.fieldDialog !== null) {
    onFieldDialogKey(e);
    return;
  }
  if (app.dropdown !== null) {
    onDropdownKey(e);
    return;
  }
  if (isFormControl(document.activeElement)) {
    onFieldKey(e);
    return;
  }
  if (MODIFIER_CODES[e.code] !== undefined) {
    return;
  }
  if (isImeKey(e)) {
    e.preventDefault();
    showIme(true);
    return;
  }
  showIme(false);
  noticeLayout(e);
  if (onRecordsKey(e)) {
    return;
  }
  const action = pressAction(e);
  if (action === null) {
    if ((e.ctrlKey || isFunctionKey(e)) && !e.altKey && !e.metaKey) {
      e.preventDefault();
    }
    return;
  }
  e.preventDefault();
  if (e.repeat) {
    return;
  }
  runAction(action);
}

// ---------- modal ----------

function showModal(options) {
  // Only one dialog shows at a time. A new one answers the open one as Cancel, which changes nothing in every Counter dialog, so no caller is left waiting for ever.
  if (app.modal !== null) {
    const replaced = app.modal;
    app.modal = null;
    replaced.resolve("cancel");
  }
  // A message is never hidden behind Help or the Quick start (S9.11): Help closes to show it.
  closeHelp();
  return new Promise((resolve) => {
    byId("modalTitle").textContent = options.title;
    byId("modalBody").textContent = options.body;
    const input = byId("modalInput");
    input.hidden = options.input === undefined;
    input.value = options.input === undefined ? "" : options.input;
    byId("modalSelectWrap").hidden = options.select === undefined;
    if (options.select !== undefined) {
      byId("modalSelectLabel").textContent = options.select.label;
      byId("modalSelect").replaceChildren(...options.select.options.map((item) => makeOption(item.value, item.label)));
      byId("modalSelect").value = options.select.value;
    }
    byId("modalCheckWrap").hidden = true;
    byId("modalCheckHint").hidden = true;
    app.modalCheckFor = options.check === undefined ? null : options.check.showFor;
    if (options.check !== undefined) {
      byId("modalCheckLabel").textContent = options.check.label;
      byId("modalCheckHint").textContent = options.check.hint || "";
      byId("modalCheck").checked = Boolean(options.check.value);
      showModalCheck();
    }
    renderPalette(options.palette);
    byId("modalError").textContent = options.error || "";
    byId("modalError").hidden = !options.error;
    const items = (options.list || []).map((item) => {
      const element = document.createElement("li");
      element.textContent = item.text;
      element.className = item.className || "";
      return element;
    });
    byId("modalList").replaceChildren(...items);
    byId("modalList").hidden = items.length === 0;
    byId("modalList").classList.toggle("plain", Boolean(options.plainList));
    byId("modalNote").textContent = options.note || "";
    byId("modalNote").hidden = !options.note;
    document.querySelector("#modalBackdrop .modal").classList.toggle("wide", Boolean(options.wide));
    const buttons = options.buttons.map((spec) => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = spec.label;
      button.className = spec.className || "";
      button.dataset.choice = spec.id;
      button.addEventListener("click", () => closeModal(spec.id));
      return button;
    });
    byId("modalButtons").replaceChildren(...buttons);
    byId("modalBackdrop").hidden = false;
    app.modal = { resolve: resolve, primary: options.primary || "ok", place: options.place };
    updateMode();
    if (options.focus === "input") {
      input.focus();
      input.select();
    } else {
      byId("modalButtons").querySelector(`[data-choice="${options.focus}"]`).focus();
    }
  });
}

function showModalCheck() {
  const shown = app.modalCheckFor !== null && byId("modalSelect").value === app.modalCheckFor;
  byId("modalCheckWrap").hidden = !shown;
  byId("modalCheckHint").hidden = !shown || byId("modalCheckHint").textContent === "";
}

const HEX_COLOR = /^#[0-9A-Fa-f]{6}$/;

function renderPalette(palette) {
  const box = byId("modalPalette");
  const picker = byId("modalPicker");
  box.hidden = palette === undefined;
  byId("modalPickerWrap").hidden = palette === undefined;
  if (palette === undefined) {
    box.replaceChildren();
    picker.oninput = null;
    byId("modalInput").oninput = null;
    return;
  }
  picker.value = HEX_COLOR.test(palette.value) ? palette.value.toLowerCase() : "#ffffff";
  picker.oninput = () => {
    byId("modalInput").value = picker.value.toUpperCase();
    for (const other of box.children) {
      other.classList.toggle("chosen", other.dataset.color === byId("modalInput").value);
    }
  };
  byId("modalInput").oninput = () => {
    const typed = byId("modalInput").value.trim();
    if (HEX_COLOR.test(typed)) {
      picker.value = typed.toLowerCase();
    }
  };
  const swatches = palette.colors.map((color) => {
    const swatch = document.createElement("button");
    swatch.type = "button";
    swatch.className = "palette-swatch";
    swatch.style.backgroundColor = color;
    swatch.dataset.color = color;
    swatch.title = color;
    swatch.classList.toggle("chosen", color === palette.value);
    swatch.addEventListener("click", () => {
      byId("modalInput").value = color;
      picker.value = color.toLowerCase();
      for (const other of box.children) {
        other.classList.toggle("chosen", other === swatch);
      }
    });
    return swatch;
  });
  box.replaceChildren(...swatches);
}

function closeModal(choice) {
  const modal = app.modal;
  if (modal === null) {
    return;
  }
  app.modal = null;
  app.modalValue = byId("modalInput").value;
  app.modalSelected = byId("modalSelect").value;
  app.modalChecked = byId("modalCheck").checked;
  byId("modalBackdrop").hidden = true;
  document.activeElement.blur();
  updateMode();
  modal.resolve(choice);
}

function showMessage(place, title, body) {
  return showModal({ place: place, title: title, body: body, buttons: [{ id: "ok", label: str("buttons.ok"), className: "primary" }], focus: "ok" });
}

async function askName(options) {
  let value = options.value;
  let error = "";
  for (;;) {
    const choice = await showModal({
      place: options.place,
      title: options.title,
      body: options.body,
      input: value,
      error: error,
      buttons: [
        { id: "cancel", label: str("buttons.cancel") },
        { id: "ok", label: options.ok, className: "primary" },
      ],
      focus: "input",
      primary: "ok",
    });
    if (choice !== "ok") {
      return null;
    }
    value = app.modalValue;
    const state = await options.send(value);
    if (state === null || (!state.nameProblem && !state.columnProblem)) {
      return state;
    }
    error = state.nameProblem ? str(`messages.${state.nameProblem}`) : columnProblemText(state.columnProblem);
  }
}

// ---------- profile switcher ----------

function openDropdown() {
  if (app.dropdown !== null) {
    return;
  }
  document.activeElement.blur();
  const profiles = app.profileState.profiles;
  app.dropdown = { index: Math.max(0, profiles.findIndex((profile) => profile.id === app.profileState.activeId)) };
  renderDropdown();
  byId("profileList").hidden = false;
  updateMode();
}

function closeDropdown() {
  if (app.dropdown === null) {
    return;
  }
  app.dropdown = null;
  byId("profileList").hidden = true;
  updateMode();
}

function profileTitle(profile) {
  return profile.example ? `${profile.name} (${str("labels.exampleTag")})` : profile.name;
}

function renderDropdown() {
  const items = app.profileState.profiles.map((profile, index) => {
    const item = document.createElement("li");
    item.role = "option";
    item.dataset.id = profile.id;
    item.textContent = profileTitle(profile);
    item.classList.toggle("highlighted", index === app.dropdown.index);
    item.classList.toggle("chosen", profile.id === app.profileState.activeId);
    item.setAttribute("aria-selected", String(profile.id === app.profileState.activeId));
    return item;
  });
  byId("profileList").replaceChildren(...items);
}

function onDropdownKey(e) {
  e.preventDefault();
  if (MODIFIER_CODES[e.code] !== undefined || e.repeat) {
    return;
  }
  const profiles = app.profileState.profiles;
  const index = app.dropdown.index;
  if (e.code === "ArrowDown") {
    app.dropdown.index = (index + 1) % profiles.length;
  } else if (e.code === "ArrowUp") {
    app.dropdown.index = (index - 1 + profiles.length) % profiles.length;
  } else if (e.code === "Home" || e.code === "PageUp") {
    app.dropdown.index = 0;
  } else if (e.code === "End" || e.code === "PageDown") {
    app.dropdown.index = profiles.length - 1;
  } else if (e.code === "Enter" || e.code === "NumpadEnter" || e.code === "Space") {
    chooseProfile(profiles[index].id);
    return;
  } else if (e.code === "Escape" || e.code === "Tab" || pressAction(e) === "switchProfile") {
    closeDropdown();
    return;
  }
  renderDropdown();
}

async function chooseProfile(profileId) {
  closeDropdown();
  if (profileId === app.profileState.activeId) {
    return;
  }
  let state = await call("switchProfile", profileId);
  if (state === null) {
    return;
  }
  if (state.switchChoice) {
    const choice = await showModal({
      place: "message.profileChoice",
      title: str("messages.switchChoiceTitle", { name: state.switchChoice.name }),
      body: str("messages.switchChoiceBody", { name: state.switchChoice.name }),
      buttons: [
        { id: "cancel", label: str("buttons.cancel") },
        { id: "useHere", label: str("buttons.useHere") },
        { id: "newFile", label: str("buttons.newFileInstead"), className: "primary" },
      ],
      focus: "newFile",
    });
    if (choice === "cancel") {
      return;
    }
    if (choice === "newFile") {
      const ready = await ensureSaved();
      if (ready === "cancel") {
        return;
      }
      if ((await call("newFile", ready === "discard")) === null) {
        return;
      }
    }
    state = await call("switchProfile", profileId, choice === "useHere" ? "useHere" : null);
    if (state === null) {
      return;
    }
  }
  if (state.switchBlocked) {
    if (await finishFirst(str("messages.finishFirstProfile"))) {
      await chooseProfile(profileId);
    }
  } else if (state.switched) {
    toast(str("messages.profileSwitched", { name: app.profileState.active.name }));
    await showColumnsNotice(state.columnsNotice, "switch");
    if (state.rareKeys.length > 0) {
      await showMessage("message.rareKeys", str("messages.rareKeysTitle"), str("messages.rareKeysBody", { name: app.profileState.active.name, keys: state.rareKeys.join(str("labels.listSeparator")) }));
    }
  }
}

// ---------- tabs ----------

function showTab(name) {
  if (app.capture !== null) {
    closeCapture();
  }
  document.activeElement.blur();
  app.tab = name;
  byId("countingPage").hidden = name !== "counting";
  byId("keysPage").hidden = name !== "keys";
  for (const tab of document.querySelectorAll(".tab")) {
    tab.classList.toggle("selected", tab.dataset.tab === name);
    tab.setAttribute("aria-selected", String(tab.dataset.tab === name));
  }
  updateMode();
}

// ---------- the key editor ----------

function warningText(key) {
  return key.warnings.map((warning) => str("labels.warningLine", { label: key.label, what: str(`warnings.${warning}`) }));
}

function renderEditingHeader() {
  // #19 (D8.4, D8.10): the tab always says which profile it edits, in a header that stays in view, and says so plainly when that isn't the profile in use.
  const edited = app.profileState.edited;
  const active = app.profileState.active;
  byId("editingName").textContent = str("labels.editingProfile", { name: edited.name });
  const other = edited.id !== app.profileState.activeId;
  byId("editingBanner").hidden = !other;
  if (other) {
    byId("editingBannerText").textContent = str("messages.editingOther", { edited: edited.name, active: active.name });
    byId("btnUseEdited").textContent = str("buttons.useEdited", { name: edited.name });
    byId("btnEditActive").textContent = str("buttons.editActive", { name: active.name });
  }
}

function renderEditor() {
  renderEditingHeader();
  const state = app.profileState;
  const edited = state.edited;
  const options = state.profiles.map((profile) => {
    const option = document.createElement("option");
    option.value = profile.id;
    option.textContent = profile.id === state.activeId ? `${profileTitle(profile)} — ${str("labels.inUseTag")}` : profileTitle(profile);
    return option;
  });
  byId("editProfile").replaceChildren(...options);
  byId("editProfile").value = state.editId;
  byId("btnRenameProfile").disabled = edited.example;
  byId("btnDeleteProfile").disabled = edited.example;
  byId("exampleNote").hidden = !edited.example;
  const settingsOwn = sectionOwn(edited, "settings");
  byId("profileHand").value = edited.hand;
  byId("profileHand").disabled = !settingsOwn;
  if (document.activeElement !== byId("profileTarget")) {
    byId("profileTarget").value = String(edited.target);
  }
  byId("profileTarget").disabled = !settingsOwn;
  byId("profileFormat").value = edited.fileFormat;
  byId("profileFormat").disabled = !settingsOwn;
  byId("profileProtect").checked = edited.csvProtected;
  byId("profileProtect").disabled = !settingsOwn;
  byId("profileProtectWrap").hidden = edited.fileFormat !== "csv";
  byId("profileProtectWrap").title = str("labels.protectCsvHint");
  renderKeyboard(edited, state.keyLabels);
  renderKeyRows(edited);
  renderCalcRows(edited);
  renderTargetColumn(edited);
  renderFieldRows(edited);
  renderIssuedNotes(edited);
  for (const id of ["btnAddSum", "btnAddRatio", "btnAddPercent"]) {
    byId(id).disabled = !sectionOwn(edited, "calculated");
  }
  byId("btnAddField").disabled = !sectionOwn(edited, "fields");
}

function keyChip(action, key, index, editable) {
  const chip = document.createElement("span");
  chip.className = key.warnings.length > 0 ? "chip warn" : "chip";
  const kbd = document.createElement("kbd");
  kbd.textContent = key.label;
  chip.appendChild(kbd);
  if (editable) {
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "remove";
    remove.textContent = "×";
    remove.title = str("buttons.removeKey", { label: key.label });
    remove.dataset.op = "remove";
    remove.dataset.action = action.id;
    remove.dataset.index = String(index);
    chip.appendChild(remove);
  }
  return chip;
}

function smallButton(label, op, columnId, disabled, title) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "small";
  button.textContent = label;
  button.dataset.op = op;
  button.dataset.column = columnId;
  button.disabled = disabled;
  if (title) {
    button.title = title;
  }
  return button;
}

function colorButton(column, editable) {
  const button = smallButton(str("buttons.chooseColor"), "color", column.id, !editable);
  button.classList.add("color-button");
  const swatch = document.createElement("span");
  swatch.className = column.color ? "swatch-dot" : "swatch-dot none";
  if (column.color) {
    swatch.style.backgroundColor = column.color;
  }
  button.prepend(swatch);
  button.title = column.color ? str("labels.colorOf", { name: column.name, color: column.color }) : str("labels.noColorOf", { name: column.name });
  return button;
}

function columnButtons(column, index, count, editable, withEdit) {
  const group = document.createElement("div");
  group.className = "column-buttons";
  if (column.level === undefined || column.level === "record") {
    group.append(colorButton(column, editable));
  }
  group.append(
    smallButton(str("buttons.moveUp"), "moveUp", column.id, !editable || index === 0, str("labels.moveUp", { name: column.name })),
    smallButton(str("buttons.moveDown"), "moveDown", column.id, !editable || index === count - 1, str("labels.moveDown", { name: column.name })),
  );
  if (withEdit) {
    group.append(smallButton(str("buttons.editColumn"), "editColumn", column.id, !editable));
  }
  group.append(smallButton(str("buttons.renameColumn"), "renameColumn", column.id, !editable), smallButton(str("buttons.removeColumn"), "removeColumn", column.id, !editable));
  return group;
}

function usedByLine(edited, columnId) {
  const names = edited.dependents[columnId] || [];
  if (names.length === 0) {
    return null;
  }
  const line = document.createElement("div");
  line.className = "used-by";
  line.textContent = str("labels.usedBy", { names: namesText(names) });
  return line;
}

function keyRow(action, editable, columnsEditable) {
  const row = document.createElement("tr");
  row.dataset.action = action.id;
  const name = document.createElement("td");
  name.className = "action-name";
  const title = document.createElement("div");
  title.className = "name-text";
  title.textContent = action.name;
  name.appendChild(title);
  if (action.section === "counting") {
    const edited = app.profileState.edited;
    const index = edited.columns.counting.findIndex((column) => column.id === action.id);
    name.appendChild(columnButtons(edited.columns.counting[index], index, edited.columns.counting.length, columnsEditable, false));
    const used = usedByLine(edited, action.id);
    if (used !== null) {
      name.appendChild(used);
    }
  }
  const keys = document.createElement("td");
  keys.className = "keys";
  const chips = document.createElement("div");
  chips.className = "chips";
  action.keys.forEach((key, index) => chips.appendChild(keyChip(action, key, index, editable)));
  keys.appendChild(chips);
  const lines = action.keys.flatMap(warningText);
  if (action.keys.length === 0) {
    lines.push(str(action.section === "counting" ? "warnings.noKeyCounting" : "warnings.noKeyCommand"));
  }
  for (const line of lines) {
    const note = document.createElement("div");
    note.className = "warn-line";
    note.textContent = `⚠ ${line}`;
    keys.appendChild(note);
  }
  const buttons = document.createElement("td");
  buttons.className = "row-buttons";
  for (const mode of ["replace", "add"]) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = str(mode === "replace" ? "buttons.changeKey" : "buttons.addKey");
    button.dataset.op = mode;
    button.dataset.action = action.id;
    button.disabled = !editable;
    buttons.appendChild(button);
  }
  row.append(name, keys, buttons);
  return row;
}

function renderKeyRows(edited) {
  const rows = [];
  for (const section of ["counting", "commands"]) {
    const head = document.createElement("tr");
    head.className = "group";
    const cell = document.createElement("th");
    cell.colSpan = 3;
    cell.textContent = str(section === "counting" ? "labels.countingKeys" : "labels.commandKeys");
    head.appendChild(cell);
    rows.push(head);
    for (const action of edited.actions.filter((item) => item.section === section)) {
      rows.push(keyRow(action, sectionOwn(edited, "keyMap"), sectionOwn(edited, "counting")));
    }
    if (section === "counting") {
      const row = document.createElement("tr");
      row.className = "add-row";
      const cell = document.createElement("td");
      cell.colSpan = 3;
      const button = document.createElement("button");
      button.type = "button";
      button.id = "btnAddColumn";
      button.textContent = str("buttons.addColumn");
      button.dataset.op = "addColumn";
      button.disabled = !sectionOwn(edited, "counting");
      cell.appendChild(button);
      row.appendChild(cell);
      rows.push(row);
    }
  }
  byId("keyRows").replaceChildren(...rows);
}

function placesText(decimals) {
  return decimals === 1 ? str("labels.decimalPlace") : str("labels.decimalPlaces", { decimals: decimals });
}

function describeColumn(column, columns) {
  const names = Object.fromEntries(columns.counting.concat(columns.calculated).map((item) => [item.id, item.name]));
  if (column.type === "sum") {
    return column.inputs === "all" ? str("labels.sumAll") : str("labels.sumOf", { inputs: namesText(column.inputs.map((id) => names[id])) });
  }
  const values = { numerator: names[column.numerator], denominator: names[column.denominator], places: placesText(column.decimals) };
  return str(column.scale === "percent" ? "labels.ratioPercent" : "labels.ratioPlain", values);
}

function renderCalcRows(edited) {
  const columns = edited.columns;
  const rows = columns.calculated.map((column, index) => {
    const row = document.createElement("tr");
    row.dataset.column = column.id;
    const name = document.createElement("td");
    name.className = "action-name";
    const title = document.createElement("div");
    title.className = "name-text";
    title.textContent = column.name;
    name.append(title, columnButtons(column, index, columns.calculated.length, sectionOwn(edited, "calculated"), true));
    const what = document.createElement("td");
    what.className = "calc-what";
    what.textContent = describeColumn(column, columns);
    const used = usedByLine(edited, column.id);
    if (used !== null) {
      what.appendChild(used);
    }
    const blank = document.createElement("td");
    row.append(name, what, blank);
    return row;
  });
  if (rows.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 3;
    cell.className = "muted";
    cell.textContent = str("labels.noCalculated");
    row.appendChild(cell);
    rows.push(row);
  }
  byId("calcRows").replaceChildren(...rows);
}

function makeOption(value, label) {
  const option = document.createElement("option");
  option.value = value;
  option.textContent = label;
  return option;
}

function renderTargetColumn(edited) {
  const columns = edited.columns;
  const choices = columns.counting.concat(columns.calculated.filter((column) => column.type === "sum"));
  const select = byId("targetColumn");
  select.replaceChildren(...choices.map((column) => makeOption(column.id, column.name)));
  select.value = columns.target;
  select.disabled = !sectionOwn(edited, "calculated");
}

function columnProblemText(problem) {
  return str(`columnProblems.${problem.kind}`, problem);
}

async function afterColumns(state) {
  if (state === null) {
    return null;
  }
  if (state.columnsBlocked) {
    await showMessage("message.columnsBlocked", str("messages.columnsBlockedTitle"), str("messages.columnsBlockedBody"));
    return null;
  }
  if (state.columnProblem) {
    await showMessage("message.calculatedProblem", str("labels.calculatedColumns"), columnProblemText(state.columnProblem));
    return null;
  }
  return state;
}

function editedColumn(columnId) {
  const columns = app.profileState.edited.columns;
  return columns.fields.concat(columns.counting, columns.calculated).find((column) => column.id === columnId);
}

function isEditedField(columnId) {
  return app.profileState.edited.columns.fields.some((field) => field.id === columnId);
}

function describeField(field, fields) {
  const parts = [str(`levelShort.${field.level}`), str(`fieldTypes.${field.type}`), str(`fillShort.${field.fill}`)];
  if (field.type === "choice") {
    parts.push(namesText(field.choices));
  }
  if (field.fill === "countUp") {
    const reset = fields.find((item) => item.id === field.resetOn);
    parts.push(reset === undefined ? str("labels.fieldNoReset") : str("labels.fieldResetOn", { name: reset.name }));
  }
  if (field.required) {
    parts.push(str("labels.fieldRequired"));
  }
  if (field.default !== null && field.default !== undefined) {
    parts.push(str("labels.fieldDefault", { value: String(field.default) }));
  }
  return parts.join(str("labels.fieldParts"));
}

function renderFieldRows(edited) {
  const fields = edited.columns.fields;
  const rows = fields.map((field, index) => {
    const row = document.createElement("tr");
    row.dataset.column = field.id;
    const name = document.createElement("td");
    name.className = "action-name";
    const title = document.createElement("div");
    title.className = "name-text";
    title.textContent = field.name;
    name.append(title, columnButtons(field, index, fields.length, sectionOwn(edited, "fields"), true));
    const what = document.createElement("td");
    what.className = "calc-what";
    what.textContent = describeField(field, fields);
    const used = usedByLine(edited, field.id);
    if (used !== null) {
      what.appendChild(used);
    }
    row.append(name, what, document.createElement("td"));
    return row;
  });
  if (rows.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 3;
    cell.className = "muted";
    cell.textContent = str("labels.noFields");
    row.appendChild(cell);
    rows.push(row);
  }
  byId("fieldRows").replaceChildren(...rows);
}

async function addColumn() {
  const edited = app.profileState.edited;
  const state = await askName({
    place: "message.addColumn",
    title: str("messages.addColumnTitle"),
    body: str("messages.addColumnBody"),
    value: "",
    ok: str("buttons.add"),
    send: (name) => call("addColumn", edited.id, name),
  });
  if ((await afterColumns(state)) !== null && state.columnAdded) {
    toast(str(state.columnAdded.adopted ? "messages.columnAdopted" : "messages.columnAdded", { name: state.columnAdded.name }));
  }
}

function fileSentence(info, fileKey, untitledKey, values) {
  if (!info.inUse) {
    return "";
  }
  if (info.fileName === null) {
    return str(untitledKey, values);
  }
  return str(fileKey, Object.assign({ file: info.fileName, rows: info.rows }, values));
}

function joinSentences(sentences) {
  return sentences.filter((sentence) => sentence !== "").join(" ");
}

async function renameColumn(columnId) {
  const edited = app.profileState.edited;
  const column = editedColumn(columnId);
  let name = "";
  const state = await askName({
    place: isEditedField(columnId) ? "message.renameField" : "message.renameColumn",
    title: str("messages.renameColumnTitle", { name: column.name }),
    body: str("messages.renameColumnBody"),
    value: column.name,
    ok: str("buttons.rename"),
    send: (value) => {
      name = value;
      return call("renameColumn", edited.id, columnId, value, false);
    },
  });
  if ((await afterColumns(state)) === null || !state.confirmRename) {
    return;
  }
  const info = state.confirmRename;
  const inFile = info.level === null || info.level === "record";
  const sentences = [
    str("messages.confirmRenameProfile"),
    inFile ? fileSentence(info, "messages.confirmRenameFile", "messages.confirmRenameUntitled", {}) : "",
    !inFile && info.inUse ? str("messages.confirmRenameMeta") : "",
    inFile ? str("messages.confirmRenameOthers", { old: info.old, new: info.new }) : "",
    info.level === null && info.dependents.length > 0 ? str("messages.confirmRenameUsedBy", { names: namesText(info.dependents) }) : "",
  ];
  const choice = await showModal({
    place: "message.renameColumn",
    title: str("messages.confirmRenameTitle", { old: info.old, new: info.new }),
    body: joinSentences(sentences),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "rename", label: str("buttons.confirmRename"), className: "primary" },
    ],
    focus: "rename",
  });
  if (choice !== "rename") {
    return;
  }
  const done = await afterColumns(await call("renameColumn", edited.id, columnId, name, true));
  if (done !== null && done.columnRenamed) {
    toast(str("messages.columnRenamed", done.columnRenamed));
  }
}

async function removeColumn(columnId) {
  const edited = app.profileState.edited;
  const column = editedColumn(columnId);
  const state = await afterColumns(await call("removeColumn", edited.id, columnId, false));
  if (state === null || !state.confirmRemove) {
    return;
  }
  const info = state.confirmRemove;
  const also = info.removed.filter((name) => name !== column.name);
  const file = info.fileName === null ? str("app.untitled") : info.fileName;
  const sentences = info.level === undefined ? columnRemoveSentences(info, column, also) : [
    str("messages.removeColumnBody", { name: column.name }),
    info.changed.length > 0 ? str("messages.removeFieldChanged", { names: namesText(info.changed) }) : "",
    info.inUse && info.level === "record" ? str("messages.removeFile", { file: file, names: column.name }) : "",
    info.inUse && info.level !== "record" ? str("messages.removeFieldValues") : "",
  ];
  const choice = await showModal({
    place: "message.removeColumn",
    title: str("messages.removeColumnTitle", { name: column.name }),
    body: joinSentences(sentences),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "remove", label: str("buttons.remove"), className: "danger" },
    ],
    focus: "cancel",
  });
  if (choice !== "remove") {
    return;
  }
  const done = await afterColumns(await call("removeColumn", edited.id, columnId, true));
  if (done !== null && done.columnRemoved) {
    toast(str("messages.columnRemoved", { names: namesText(done.columnRemoved.removed) }));
  }
}

function columnRemoveSentences(info, column, also) {
  return [
    str("messages.removeColumnBody", { name: column.name }),
    also.length > 0 ? str("messages.removeAlso", { names: namesText(also) }) : "",
    info.changed.length > 0 ? str("messages.removeChanged", { names: namesText(info.changed) }) : "",
    info.target !== null ? str("messages.removeTarget", { name: info.target }) : "",
    info.inUse ? str(info.removed.length > 1 ? "messages.removeFileMany" : "messages.removeFile", { file: info.fileName === null ? str("app.untitled") : info.fileName, names: namesText(info.removed) }) : "",
    info.inUse && info.changed.length > 0 && info.rows > 0 ? str("messages.removeRecalc", { rows: info.rows }) : "",
  ];
}

async function moveColumn(columnId, step) {
  await afterColumns(await call("moveColumn", app.profileState.edited.id, columnId, step));
}

async function addPercentColumns() {
  const edited = app.profileState.edited;
  const sums = edited.columns.calculated.filter((column) => column.type === "sum");
  if (sums.length === 0) {
    await showMessage("message.percent", str("messages.percentTitle"), str("messages.percentNoSum"));
    return;
  }
  const preferred = sums.some((column) => column.id === edited.columns.target) ? edited.columns.target : sums[0].id;
  const choice = await showModal({
    place: "message.percent",
    title: str("messages.percentTitle"),
    body: str("messages.percentBody"),
    select: { label: str("messages.percentSum"), options: sums.map((column) => ({ value: column.id, label: column.name })), value: preferred },
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "add", label: str("buttons.add"), className: "primary" },
    ],
    focus: "add",
    primary: "add",
  });
  if (choice !== "add") {
    return;
  }
  const state = await afterColumns(await call("addPercentColumns", edited.id, app.modalSelected));
  if (state === null || !state.percentAdded) {
    return;
  }
  const result = state.percentAdded;
  let text = result.added.length > 0 ? str("messages.percentAdded", { count: result.added.length }) : str("messages.percentNone");
  if (result.skipped.length > 0 && result.added.length > 0) {
    text = `${text} ${str("messages.percentSkipped", { names: namesText(result.skipped) })}`;
  }
  toast(text);
}

async function setTargetColumn(columnId) {
  await afterColumns(await call("setTargetColumn", app.profileState.edited.id, columnId));
}

// ---------- the calculated column dialog ----------

function calcInputChoices(columnId) {
  const columns = app.profileState.edited.columns;
  const index = columnId === null ? columns.calculated.length : columns.calculated.findIndex((column) => column.id === columnId);
  return columns.counting.concat(columns.calculated.slice(0, index));
}

function openCalc(columnId, type) {
  document.activeElement.blur();
  const column = columnId === null ? null : editedColumn(columnId);
  const choices = calcInputChoices(columnId);
  const counting = app.profileState.edited.columns.counting;
  const defaults = { name: "", type: type, inputs: "all", numerator: counting[0].id, denominator: choices[choices.length - 1].id, scale: "percent", decimals: 2 };
  app.calc = { columnId: columnId, values: Object.assign(defaults, column || {}) };
  byId("calcTitle").textContent = column === null ? str("messages.calcTitleAdd", { type: str(`types.${type}`) }) : str("messages.calcTitleEdit", { name: column.name });
  fillCalc(choices);
  byId("calcBackdrop").hidden = false;
  updateMode();
  byId("calcName").focus();
}

function fillCalc(choices) {
  const values = app.calc.values;
  byId("calcName").value = values.name;
  byId("calcType").replaceChildren(...["sum", "ratio"].map((type) => makeOption(type, str(`types.${type}`))));
  byId("calcType").value = values.type;
  byId("calcSumAll").checked = values.inputs === "all";
  byId("calcSumChosen").checked = values.inputs !== "all";
  const chosen = values.inputs === "all" ? [] : values.inputs;
  byId("calcInputs").replaceChildren(
    ...choices.map((column) => {
      const label = document.createElement("label");
      label.className = "choice";
      const box = document.createElement("input");
      box.type = "checkbox";
      box.value = column.id;
      box.checked = chosen.includes(column.id);
      label.append(box, document.createTextNode(column.name));
      return label;
    }),
  );
  for (const id of ["calcNumerator", "calcDenominator"]) {
    byId(id).replaceChildren(...choices.map((column) => makeOption(column.id, column.name)));
  }
  byId("calcNumerator").value = values.numerator;
  byId("calcDenominator").value = values.denominator;
  byId("calcScale").replaceChildren(...["percent", "plain"].map((scale) => makeOption(scale, str(`scales.${scale}`))));
  byId("calcScale").value = values.scale;
  const places = Array.from({ length: app.maxDecimals + 1 }, (unused, index) => makeOption(String(index), String(index)));
  byId("calcDecimals").replaceChildren(...places);
  byId("calcDecimals").value = String(values.decimals);
  showCalcError("");
  showCalcType();
}

function showCalcType() {
  const type = byId("calcType").value;
  byId("calcSum").hidden = type !== "sum";
  byId("calcRatio").hidden = type !== "ratio";
  byId("calcInputs").classList.toggle("disabled", !byId("calcSumChosen").checked);
}

function showCalcError(text) {
  byId("calcError").textContent = text;
  byId("calcError").hidden = text === "";
}

function calcDefinition() {
  const type = byId("calcType").value;
  const definition = { name: byId("calcName").value, type: type };
  if (type === "sum") {
    const boxes = Array.from(byId("calcInputs").querySelectorAll("input:checked"));
    definition.inputs = byId("calcSumAll").checked ? "all" : boxes.map((box) => box.value);
  } else {
    definition.numerator = byId("calcNumerator").value;
    definition.denominator = byId("calcDenominator").value;
    definition.scale = byId("calcScale").value;
    definition.decimals = Number(byId("calcDecimals").value);
  }
  return definition;
}

function closeCalc() {
  app.calc = null;
  byId("calcBackdrop").hidden = true;
  document.activeElement.blur();
  updateMode();
}

async function saveCalc() {
  const calc = app.calc;
  if (calc === null) {
    return;
  }
  const definition = calcDefinition();
  const profileId = app.profileState.edited.id;
  const state = await call("saveCalculated", profileId, calc.columnId, definition, false);
  if (state === null || app.calc !== calc) {
    return;
  }
  if (state.columnsBlocked) {
    closeCalc();
    await showMessage("message.columnsBlocked", str("messages.columnsBlockedTitle"), str("messages.columnsBlockedBody"));
    return;
  }
  if (state.columnProblem) {
    showCalcError(columnProblemText(state.columnProblem));
    return;
  }
  let saved = state;
  if (state.confirmCalculated) {
    byId("calcBackdrop").hidden = true;
    const choice = await confirmCalculated(state.confirmCalculated);
    if (choice !== "save") {
      byId("calcBackdrop").hidden = false;
      byId("calcName").focus();
      return;
    }
    saved = await call("saveCalculated", profileId, calc.columnId, definition, true);
  }
  closeCalc();
  saved = await afterColumns(saved);
  if (saved !== null && saved.calculatedSaved) {
    toast(str(saved.calculatedSaved.added ? "messages.calculatedAdded" : "messages.calculatedSaved", { name: saved.calculatedSaved.name }));
  }
}

function confirmCalculated(info) {
  const sentences = [];
  if (info.redefined && info.inUse) {
    sentences.push(info.fileName === null ? str("messages.confirmCalcRecalcUntitled", { rows: info.rows }) : str("messages.confirmCalcRecalc", { file: info.fileName, rows: info.rows }));
  }
  if (info.renamed) {
    sentences.push(str("messages.confirmCalcRenamed", { old: info.old, new: info.new }));
  }
  return showModal({
    place: "message.calculatedChange",
    title: str("messages.confirmCalcTitle", { name: info.old }),
    body: joinSentences(sentences),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "save", label: str("buttons.saveChange"), className: "primary" },
    ],
    focus: "save",
  });
}

function onCalcKey(e) {
  const field = document.activeElement;
  if (e.code === "Escape") {
    e.preventDefault();
    closeCalc();
    return;
  }
  if ((e.code === "Enter" || e.code === "NumpadEnter") && (field === byId("calcName") || field === null || field === document.body)) {
    e.preventDefault();
    saveCalc();
    return;
  }
  if (e.code === "Tab") {
    e.preventDefault();
    const focusable = Array.from(document.querySelectorAll("#calcBackdrop input, #calcBackdrop select, #calcBackdrop button")).filter((element) => !element.disabled && element.offsetParent !== null);
    const index = focusable.indexOf(field);
    const step = e.shiftKey ? -1 : 1;
    focusable[(index + step + focusable.length) % focusable.length].focus();
    return;
  }
  if (((e.ctrlKey || e.metaKey) && !(field === byId("calcName") && isFieldEditKey(e))) || isFunctionKey(e)) {
    e.preventDefault();
  }
}

// ---------- the metadata field dialog ----------

function openFieldDialog(fieldId) {
  document.activeElement.blur();
  const field = fieldId === null ? null : editedColumn(fieldId);
  const defaults = { name: "", type: "text", level: "record", fill: "typed", required: false, default: null, choices: [], resetOn: null };
  app.fieldDialog = { fieldId: fieldId, values: Object.assign(defaults, field || {}) };
  byId("fieldTitle").textContent = field === null ? str("fieldDialog.titleAdd") : str("fieldDialog.titleEdit", { name: field.name });
  fillFieldDialog();
  byId("fieldBackdrop").hidden = false;
  updateMode();
  (field === null ? byId("fieldName") : byId("fieldLevel")).focus();
}

function fillFieldDialog() {
  const values = app.fieldDialog.values;
  byId("fieldNameWrap").hidden = app.fieldDialog.fieldId !== null;
  byId("fieldName").value = values.name;
  byId("fieldLevel").replaceChildren(...app.fieldLevels.map((level) => makeOption(level, str(`fieldLevels.${level}`))));
  byId("fieldLevel").value = values.level;
  byId("fieldType").replaceChildren(...app.fieldTypes.map((type) => makeOption(type, str(`fieldTypes.${type}`))));
  byId("fieldType").value = values.type;
  byId("fieldChoices").value = (values.choices || []).join(LINE_FEED);
  byId("fieldDefault").value = values.default === null || values.default === undefined ? "" : String(values.default);
  byId("fieldRequired").checked = values.required;
  showFieldError("");
  showFieldParts(values.fill, values.resetOn);
}

function showFieldParts(fill, resetOn) {
  const level = byId("fieldLevel").value;
  const fills = level === "record" ? app.fieldFills : app.fieldFills.filter((item) => app.fillTypes[item] === undefined);
  byId("fieldFill").replaceChildren(...fills.map((item) => makeOption(item, str(`fieldFills.${item}`))));
  byId("fieldFill").value = fills.includes(fill) ? fill : fills[0];
  const chosen = byId("fieldFill").value;
  const fixedType = app.fillTypes[chosen];
  if (fixedType !== undefined) {
    byId("fieldType").value = fixedType;
  }
  byId("fieldType").disabled = fixedType !== undefined;
  byId("fieldChoicesWrap").hidden = byId("fieldType").value !== "choice";
  byId("fieldDefaultWrap").hidden = fixedType !== undefined;
  byId("fieldResetWrap").hidden = chosen !== "countUp";
  const others = app.profileState.edited.columns.fields.filter((field) => field.level === "record" && field.id !== app.fieldDialog.fieldId);
  byId("fieldReset").replaceChildren(makeOption("", str("labels.noReset")), ...others.map((field) => makeOption(field.id, field.name)));
  byId("fieldReset").value = others.some((field) => field.id === resetOn) ? resetOn : "";
}

function showFieldError(text) {
  byId("fieldError").textContent = text;
  byId("fieldError").hidden = text === "";
}

function fieldDefinition() {
  const definition = {
    name: byId("fieldName").value,
    type: byId("fieldType").value,
    level: byId("fieldLevel").value,
    fill: byId("fieldFill").value,
    required: byId("fieldRequired").checked,
    default: byId("fieldDefault").value,
  };
  if (definition.type === "choice") {
    definition.choices = byId("fieldChoices").value.split(LINE_FEED);
  }
  if (definition.fill === "countUp") {
    definition.resetOn = byId("fieldReset").value === "" ? null : byId("fieldReset").value;
  }
  return definition;
}

function closeFieldDialog() {
  app.fieldDialog = null;
  byId("fieldBackdrop").hidden = true;
  document.activeElement.blur();
  updateMode();
}

function confirmFieldText(info) {
  const file = info.fileName === null ? str("app.untitled") : info.fileName;
  const values = { name: info.name, file: file, rows: info.rows };
  if (info.oldLevel === "record" && info.newLevel !== "record") {
    return str("messages.confirmFieldFromRecord", values);
  }
  if (info.oldLevel !== "record" && info.newLevel === "record") {
    return str("messages.confirmFieldToRecord", values);
  }
  return str("messages.confirmFieldRecord", values);
}

async function saveFieldDialog() {
  const dialog = app.fieldDialog;
  if (dialog === null) {
    return;
  }
  const definition = fieldDefinition();
  const profileId = app.profileState.edited.id;
  const state = await call("saveField", profileId, dialog.fieldId, definition, false);
  if (state === null || app.fieldDialog !== dialog) {
    return;
  }
  if (state.columnsBlocked) {
    closeFieldDialog();
    await showMessage("message.columnsBlocked", str("messages.columnsBlockedTitle"), str("messages.columnsBlockedBody"));
    return;
  }
  if (state.columnProblem) {
    showFieldError(columnProblemText(state.columnProblem));
    return;
  }
  let saved = state;
  if (state.confirmField) {
    byId("fieldBackdrop").hidden = true;
    const choice = await showModal({
      place: "message.fieldChange",
      title: str("messages.confirmFieldTitle", { name: state.confirmField.name }),
      body: confirmFieldText(state.confirmField),
      buttons: [
        { id: "cancel", label: str("buttons.cancel") },
        { id: "save", label: str("buttons.saveChange"), className: "primary" },
      ],
      focus: "save",
    });
    if (choice !== "save") {
      byId("fieldBackdrop").hidden = false;
      byId("fieldLevel").focus();
      return;
    }
    saved = await call("saveField", profileId, dialog.fieldId, definition, true);
  }
  closeFieldDialog();
  saved = await afterColumns(saved);
  if (saved !== null && saved.fieldSaved) {
    toast(str(saved.fieldSaved.added ? "messages.fieldAdded" : "messages.fieldSaved", { name: saved.fieldSaved.name }));
  }
}

function onFieldDialogKey(e) {
  const field = document.activeElement;
  if (e.code === "Escape") {
    e.preventDefault();
    closeFieldDialog();
    return;
  }
  if ((e.code === "Enter" || e.code === "NumpadEnter") && field !== byId("fieldChoices") && (field === null || field.tagName !== "BUTTON")) {
    e.preventDefault();
    saveFieldDialog();
    return;
  }
  if (e.code === "Tab") {
    e.preventDefault();
    const focusable = Array.from(document.querySelectorAll("#fieldBackdrop input, #fieldBackdrop select, #fieldBackdrop textarea, #fieldBackdrop button")).filter((element) => !element.disabled && element.offsetParent !== null);
    const index = focusable.indexOf(field);
    const step = e.shiftKey ? -1 : 1;
    focusable[(index + step + focusable.length) % focusable.length].focus();
    return;
  }
  const typing = field !== null && (field.tagName === "INPUT" || field.tagName === "TEXTAREA");
  if (((e.ctrlKey || e.metaKey) && !(typing && isFieldEditKey(e))) || isFunctionKey(e)) {
    e.preventDefault();
  }
}

function keyboardKeys() {
  const keys = [];
  for (const row of KEYBOARD_ROWS) {
    let x = 0;
    for (const [code, width] of row.keys) {
      if (code !== null) {
        keys.push([code, x, row.y, width, 1]);
      }
      x += width;
    }
  }
  return keys.concat(KEYBOARD_EXTRA);
}

function buildKeyboard() {
  const keys = keyboardKeys().map(([code, x, y, width, height]) => {
    const key = document.createElement("div");
    key.className = "key";
    key.dataset.code = code;
    key.style.left = `calc(var(--u) * ${x})`;
    key.style.top = `calc(var(--u) * ${y})`;
    key.style.width = `calc(var(--u) * ${width} - 3px)`;
    key.style.height = `calc(var(--u) * ${height} - 3px)`;
    key.classList.toggle("rare", app.rareCodes.includes(code));
    const cap = document.createElement("span");
    cap.className = "cap";
    const uses = document.createElement("span");
    uses.className = "uses";
    key.append(cap, uses);
    return key;
  });
  byId("keyboard").replaceChildren(...keys);
}

function renderKeyboard(edited, labels) {
  for (const key of byId("keyboard").children) {
    const code = key.dataset.code;
    const uses = edited.keyboard[code] || [];
    let label = labels[code] || code;
    if (code.startsWith("Numpad") && label.startsWith(NUMPAD_PREFIX)) {
      label = label.slice(NUMPAD_PREFIX.length);
    }
    key.querySelector(".cap").textContent = label;
    key.querySelector(".uses").textContent = uses.map((use) => `${use.modifiers}${use.short}`).join(" · ");
    key.classList.toggle("count", uses.some((use) => use.section === "counting"));
    key.classList.toggle("command", uses.some((use) => use.section === "commands"));
    key.classList.toggle("warn", uses.some((use) => use.warnings.length > 0));
    const tips = uses.map((use) => str("labels.keyTooltip", { label: use.label, name: use.name }));
    if (app.rareCodes.includes(code)) {
      tips.push(str("labels.legendRare"));
    }
    key.title = tips.join(str("labels.tooltipSeparator"));
  }
}

async function editProfile(profileId) {
  await call("editProfile", profileId);
}

async function copyProfile() {
  const edited = app.profileState.edited;
  const state = await askName({
    place: "message.copyProfile",
    title: str("messages.copyTitle", { name: edited.name }),
    body: str("messages.copyBody"),
    value: str("messages.copyName", { name: edited.name }),
    ok: str("buttons.copy"),
    send: (name) => call("copyProfile", edited.id, name),
  });
  if (state !== null && state.copied) {
    toast(str("messages.copied", { name: state.copied }));
  }
}

async function renameProfile() {
  const edited = app.profileState.edited;
  const state = await askName({
    place: "message.renameProfile",
    title: str("messages.renameTitle", { name: edited.name }),
    body: str("messages.renameBody"),
    value: edited.name,
    ok: str("buttons.rename"),
    send: (name) => call("renameProfile", edited.id, name),
  });
  if (state !== null && state.renamed) {
    toast(str("messages.renamed", { name: state.renamed }));
  }
}

async function deleteProfile() {
  const edited = app.profileState.edited;
  if (edited.id === app.profileState.activeId) {
    await showMessage("message.deleteProfile", str("messages.deleteTitle", { name: edited.name }), str("messages.deleteBlocked", { name: edited.name }));
    return;
  }
  const choice = await showModal({
    place: "message.deleteProfile",
    title: str("messages.deleteTitle", { name: edited.name }),
    body: str("messages.deleteBody"),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "delete", label: str("buttons.confirmDelete"), className: "danger" },
    ],
    focus: "cancel",
  });
  if (choice === "delete") {
    const state = await call("deleteProfile", edited.id);
    if (state !== null && state.deleted) {
      toast(str("messages.deleted", { name: state.deleted }));
    }
  }
}

async function chooseColor(columnId) {
  const edited = app.profileState.edited;
  const column = editedColumn(columnId);
  let value = column.color || "";
  let error = "";
  for (;;) {
    const choice = await showModal({
      place: "message.colour",
      title: str("messages.colorTitle", { name: column.name }),
      body: str("messages.colorBody"),
      palette: { colors: app.palette, value: value },
      input: value,
      error: error,
      buttons: [
        { id: "cancel", label: str("buttons.cancel") },
        { id: "none", label: str("buttons.noColor") },
        { id: "ok", label: str("buttons.useColor"), className: "primary" },
      ],
      focus: "input",
      primary: "ok",
    });
    if (choice !== "ok" && choice !== "none") {
      return;
    }
    value = app.modalValue.trim();
    const color = choice === "none" || value === "" ? null : value;
    const state = await call("setColumnColor", edited.id, columnId, color);
    if (state !== null && state.columnProblem) {
      error = columnProblemText(state.columnProblem);
      continue;
    }
    if (state !== null && state.colorSet) {
      toast(state.colorSet.color ? str("messages.colorSet", { name: state.colorSet.name, color: state.colorSet.color }) : str("messages.colorCleared", { name: state.colorSet.name }));
    }
    return;
  }
}

function onColumnButton(button) {
  const op = button.dataset.op;
  const columnId = button.dataset.column;
  if (op === "color") {
    chooseColor(columnId);
  } else if (op === "addColumn") {
    addColumn();
  } else if (op === "moveUp" || op === "moveDown") {
    moveColumn(columnId, op === "moveUp" ? -1 : 1);
  } else if (op === "renameColumn") {
    renameColumn(columnId);
  } else if (op === "removeColumn") {
    removeColumn(columnId);
  } else if (op === "editColumn" && isEditedField(columnId)) {
    openFieldDialog(columnId);
  } else if (op === "editColumn") {
    const column = editedColumn(columnId);
    openCalc(columnId, column.type);
  } else {
    return false;
  }
  return true;
}

function onKeyRowsClick(e) {
  const button = e.target.closest("button[data-op]");
  if (button === null || onColumnButton(button)) {
    return;
  }
  const edited = app.profileState.edited;
  if (button.dataset.op === "remove") {
    call("removeKey", edited.id, button.dataset.action, Number(button.dataset.index));
  } else {
    openCapture(button.dataset.action, button.dataset.op);
  }
}

// ---------- sharing profiles ----------

function sectionOwn(edited, section) {
  return !edited.example && edited.issued[section] === undefined;
}

function sectionLabel(section) {
  return str(`sections.${section}`);
}

function renderIssuedNotes(edited) {
  for (const note of document.querySelectorAll(".issued-note")) {
    const section = note.dataset.section;
    const issued = edited.issued[section];
    note.hidden = issued === undefined;
    if (issued === undefined) {
      note.replaceChildren();
      continue;
    }
    const text = document.createElement("span");
    text.className = "lock";
    text.textContent = str("share.readOnlyNote", { section: sectionLabel(section), source: issued.source, version: issued.version });
    const button = document.createElement("button");
    button.type = "button";
    button.className = "small";
    button.dataset.section = section;
    button.textContent = str("buttons.makePersonalCopy");
    note.replaceChildren(text, button);
  }
}

async function makePersonalCopy(section) {
  const edited = app.profileState.edited;
  const issued = edited.issued[section];
  if (issued === undefined) {
    return;
  }
  const values = { section: sectionLabel(section), source: issued.source, name: edited.name };
  const choice = await showModal({
    place: "message.personalCopy",
    title: str("messages.personalCopyTitle", values),
    body: str("messages.personalCopyBody", values),
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "copy", label: str("buttons.makePersonalCopy"), className: "primary" },
    ],
    focus: "cancel",
  });
  if (choice !== "copy") {
    return;
  }
  const state = await call("makePersonalCopy", edited.id, section);
  if (state !== null && state.personalCopy) {
    toast(str("messages.personalCopyDone", values));
  }
}

function shareRow(section, checked, detail, disabled, problem) {
  const label = document.createElement("label");
  label.className = "choice";
  const box = document.createElement("input");
  box.type = "checkbox";
  box.value = section;
  box.checked = checked;
  box.disabled = disabled;
  const name = document.createElement("span");
  name.textContent = sectionLabel(section);
  label.append(box, name);
  if (detail !== "") {
    const extra = document.createElement("span");
    extra.className = problem ? "detail problem" : "detail";
    extra.textContent = detail;
    label.append(extra);
  }
  return label;
}

function importDetail(item) {
  if (item.issued === null) {
    return "";
  }
  const values = { source: item.issued.source, version: item.issued.version, have: item.have };
  return str(`share.status.${item.status}`, values);
}

function fileStemOf(fileName) {
  return fileName.replace(/\.counterprofile\.json$/i, "").replace(/\.json$/i, "");
}

function openShare(mode, preview) {
  document.activeElement.blur();
  const state = app.profileState;
  const edited = state.edited;
  app.share = { mode: mode, profileId: edited.id };
  showShareError("");
  if (mode === "export") {
    byId("shareTitle").textContent = str("share.exportTitle", { name: edited.name });
    byId("shareIntro").textContent = str("share.exportIntro");
    const rows = app.sections.map((section) => {
      const issued = edited.issued[section];
      const detail = issued === undefined ? "" : str("share.passedOn", { source: issued.source, version: issued.version });
      return shareRow(section, true, detail, false, false);
    });
    byId("shareSections").replaceChildren(...rows);
    byId("shareIssue").hidden = false;
    byId("shareIssueCheck").checked = false;
    byId("shareIssueCheck").disabled = edited.example;
    byId("shareSource").value = edited.lastSource;
    byId("shareIssueNote").textContent = str(edited.example ? "share.issueExample" : "share.issueNote");
    byId("shareDestination").hidden = true;
    byId("btnShareOk").textContent = str("buttons.exportFile");
  } else {
    const written = preview.written || "?";
    const version = preview.appVersion || "?";
    byId("shareTitle").textContent = str("share.importTitle", { file: preview.fileName });
    byId("shareIntro").textContent = preview.profile === null ? str("share.importIntro", { version: version, written: written }) : str("share.importIntroProfile", { name: preview.profile, version: version, written: written });
    const rows = preview.sections.map((item) => shareRow(item.section, item.status !== "older" && item.status !== "unreadable", importDetail(item), item.status === "older" || item.status === "unreadable", item.status === "older" || item.status === "unreadable"));
    byId("shareSections").replaceChildren(...rows);
    byId("shareIssue").hidden = true;
    byId("shareDestination").hidden = false;
    const editable = state.profiles.filter((profile) => !profile.example);
    byId("shareProfile").replaceChildren(...editable.map((profile) => makeOption(profile.id, profile.name)));
    byId("shareToExisting").disabled = editable.length === 0;
    const intoEdited = !edited.example;
    byId("shareToExisting").checked = intoEdited;
    byId("shareToNew").checked = !intoEdited;
    if (intoEdited) {
      byId("shareProfile").value = edited.id;
    }
    byId("shareName").value = preview.profile === null ? fileStemOf(preview.fileName) : preview.profile;
    byId("shareBaseNote").textContent = str("share.baseNote", { name: edited.name });
    byId("btnShareOk").textContent = str("buttons.importFile");
  }
  showShareParts();
  byId("shareBackdrop").hidden = false;
  updateMode();
  byId("btnShareOk").focus();
}

function showShareParts() {
  byId("shareSourceWrap").hidden = !byId("shareIssueCheck").checked;
  const toNew = byId("shareToNew").checked;
  byId("shareNameWrap").hidden = !toNew;
  byId("shareBaseNote").hidden = !toNew;
  byId("shareProfileWrap").hidden = toNew;
}

function showShareError(text) {
  byId("shareError").textContent = text;
  byId("shareError").hidden = text === "";
}

function chosenSections() {
  return Array.from(byId("shareSections").querySelectorAll("input:checked")).map((box) => box.value);
}

function closeShare() {
  const share = app.share;
  app.share = null;
  byId("shareBackdrop").hidden = true;
  document.activeElement.blur();
  updateMode();
  if (share !== null && share.mode === "import") {
    call("cancelImport");
  }
}

function finishShare() {
  app.share = null;
  byId("shareBackdrop").hidden = true;
  document.activeElement.blur();
  updateMode();
}

async function exportProfile() {
  openShare("export", null);
}

async function importProfile() {
  const state = await call("chooseImport");
  if (state === null) {
    return;
  }
  if (state.importProblem) {
    await showMessage("message.importRefused", str("share.refusedTitle"), importProblemText(state.importProblem));
    return;
  }
  if (state.importPreview) {
    openShare("import", state.importPreview);
  }
}

async function confirmShare() {
  const share = app.share;
  if (share === null) {
    return;
  }
  if (share.mode === "export") {
    await runExport(share);
  } else {
    await runImport(share);
  }
}

function exportLine(item) {
  const values = { section: sectionLabel(item.section), source: item.source, version: item.version };
  return str(`share.exported.${item.status}`, values);
}

async function runExport(share) {
  const state = await call("exportProfile", share.profileId, chosenSections(), byId("shareIssueCheck").checked, byId("shareSource").value);
  if (state === null || app.share !== share) {
    return;
  }
  if (state.exportFailed) {
    showShareError(str("share.exportFailed", { file: state.exportFailed.fileName, detail: state.exportFailed.detail }));
    return;
  }
  if (state.exportProblem) {
    showShareError(str(`exportProblems.${state.exportProblem.kind}`));
    return;
  }
  if (!state.exported) {
    return;
  }
  finishShare();
  await showModal({
    place: "message.exported",
    title: str("share.exportedTitle"),
    body: str("share.exportedBody", { file: state.exported.fileName }),
    list: state.exported.sections.map((item) => ({ text: exportLine(item) })),
    plainList: true,
    buttons: [{ id: "ok", label: str("buttons.ok"), className: "primary" }],
    focus: "ok",
  });
}

function importProblemText(problem) {
  const values = Object.fromEntries(Object.entries(problem).map(([key, value]) => [key, value === null || value === undefined ? "" : value]));
  if (problem.section) {
    values.section = sectionLabel(problem.section);
  }
  if (problem.kind === "column") {
    const where = problem.name ? str("importProblems.where", { section: values.section, name: problem.name }) : "";
    return `${str("importProblems.column", { profile: problem.profile || "" })} ${where}${columnProblemText(problem.problem)}`;
  }
  if (problem.kind === "profileName") {
    return str(`messages.${problem.problem}`);
  }
  if (problem.kind === "keyNotAllowed") {
    values.why = str(`capture.${problem.why}`, { label: problem.key });
  }
  if (problem.kind === "badSetting") {
    values.setting = str(`settingNames.${problem.setting}`);
  }
  return str(`importProblems.${problem.kind}`, values);
}

function changeLines(update) {
  const lines = [];
  for (const name of update.added) {
    lines.push(str("share.change.added", { name: name }));
  }
  for (const name of update.removed) {
    lines.push(str("share.change.removed", { name: name }));
  }
  for (const item of update.renamed) {
    lines.push(str("share.change.renamed", { old: item.old, new: item.new }));
  }
  for (const name of update.redefined) {
    const shown = update.section === "settings" ? str(`settingNames.${name}`) : name;
    lines.push(str("share.change.redefined", { name: shown }));
  }
  if (update.target) {
    lines.push(str("share.change.target", { name: update.target }));
  }
  return lines;
}

function openFileLines(info) {
  const file = info.fileName === null ? str("app.untitled") : info.fileName;
  const lines = [str("share.openFile", { file: file, rows: info.rows, name: info.name })];
  for (const item of info.renamed) {
    lines.push(str("share.change.renamedInFile", { old: item.old, new: item.new, file: file }));
  }
  for (const name of info.removed) {
    lines.push(str("share.change.removedInFile", { name: name, file: file }));
  }
  for (const name of info.added) {
    lines.push(str("share.change.added", { name: name }));
  }
  for (const name of info.redefined) {
    lines.push(str("share.change.recalculated", { name: name }));
  }
  return lines;
}

function askSameColumns(info) {
  return showModal({
    place: "message.importSameColumn",
    title: str("share.sameColumnTitle"),
    body: str("share.sameColumnBody", { name: info.name }),
    list: info.columns.map((item) => ({ text: str("share.sameColumnItem", { id: item.id, file: item.file, profile: item.profile, name: info.name }) })),
    plainList: true,
    wide: true,
    buttons: [
      { id: "different", label: str("buttons.notSameColumn") },
      { id: "same", label: str("buttons.sameColumn"), className: "primary" },
    ],
    focus: "different",
  });
}

function confirmImport(info) {
  const lines = [];
  for (const section of info.replaced) {
    lines.push(str("share.replaces", { section: sectionLabel(section), name: info.name }));
  }
  for (const item of info.replacedIssued) {
    lines.push(str("share.replacesIssued", { section: sectionLabel(item.section), source: item.source, name: info.name }));
  }
  for (const item of info.readOnly || []) {
    lines.push(str("share.becomesReadOnly", { section: sectionLabel(item.section), source: item.source, name: info.name }));
  }
  for (const warning of info.warnings) {
    lines.push(str("share.keyWarning", { key: warning.key, action: warning.action, profile: warning.profile, what: str(`warnings.${warning.warning}`) }));
  }
  if (info.openFile) {
    lines.push(...openFileLines(info.openFile));
  }
  return showModal({
    place: "message.importConfirm",
    title: str("share.confirmTitle", { name: info.name }),
    body: str("share.confirmBody"),
    list: lines.map((line) => ({ text: line })),
    plainList: true,
    wide: true,
    buttons: [
      { id: "cancel", label: str("buttons.cancel") },
      { id: "import", label: str("buttons.importFile"), className: "primary" },
    ],
    focus: "cancel",
  });
}

function importedLines(summary) {
  const lines = [];
  for (const update of summary.updates) {
    lines.push(str("share.updated", { section: sectionLabel(update.section), source: update.source, from: update.from, to: update.to, profiles: namesText(update.profiles) }));
    lines.push(...changeLines(update).map((line) => `– ${line}`));
  }
  for (const section of summary.upToDate) {
    lines.push(str("share.upToDateLine", { section: sectionLabel(section) }));
  }
  for (const item of summary.keyless) {
    lines.push(str("share.keyless", { name: item.name, profile: item.profile }));
  }
  for (const item of summary.restored || []) {
    lines.push(str("share.restored", { name: item.name, profile: item.profile, keys: namesText(item.keys) }));
  }
  for (const item of summary.notRestored || []) {
    lines.push(str("share.notRestored", { name: item.name, profile: item.profile, keys: namesText(item.keys) }));
  }
  for (const item of summary.dropped) {
    lines.push(str("share.dropped", { name: item.name, profile: item.profile, keys: namesText(item.keys) }));
  }
  return lines;
}

async function runImport(share) {
  const toNew = byId("shareToNew").checked;
  const destination = toNew ? { kind: "new", name: byId("shareName").value, baseId: share.profileId } : { kind: "existing", profileId: byId("shareProfile").value };
  const sections = chosenSections();
  let sameColumns = false;
  let state = await call("applyImport", sections, destination, false, false);
  if (state === null || app.share !== share) {
    return;
  }
  if (state.sameColumnQuestion) {
    // #18 (D8.6): an old-style column ID names another column here. Yes takes it as renamed; No refuses the import.
    byId("shareBackdrop").hidden = true;
    const answer = await askSameColumns(state.sameColumnQuestion);
    byId("shareBackdrop").hidden = false;
    if (answer !== "same") {
      showShareError(str("importProblems.notSameColumn", { name: state.sameColumnQuestion.name }));
      return;
    }
    sameColumns = true;
    state = await call("applyImport", sections, destination, false, true);
    if (state === null) {
      return;
    }
  }
  if (state.importProblem) {
    showShareError(importProblemText(state.importProblem));
    return;
  }
  if (state.confirmImport) {
    byId("shareBackdrop").hidden = true;
    const choice = await confirmImport(state.confirmImport);
    if (choice !== "import") {
      byId("shareBackdrop").hidden = false;
      byId("btnShareOk").focus();
      return;
    }
    state = await call("applyImport", sections, destination, true, sameColumns);
    if (state === null) {
      byId("shareBackdrop").hidden = false;
      return;
    }
    if (state.importProblem) {
      byId("shareBackdrop").hidden = false;
      showShareError(importProblemText(state.importProblem));
      return;
    }
  }
  finishShare();
  const summary = state.imported;
  let title = str("share.importedTitle");
  let body = summary.isNew ? str("share.importedNew", { name: summary.name }) : str("share.importedInto", { name: summary.name });
  if (!summary.changed) {
    title = str("share.upToDateTitle");
    body = str("share.upToDateBody", { name: summary.name });
  }
  await showModal({
    place: "message.imported",
    title: title,
    body: body,
    list: importedLines(summary).map((line) => ({ text: line })),
    plainList: true,
    wide: true,
    buttons: [{ id: "ok", label: str("buttons.ok"), className: "primary" }],
    focus: "ok",
  });
}

function onShareKey(e) {
  const field = document.activeElement;
  if (e.code === "Escape") {
    e.preventDefault();
    closeShare();
    return;
  }
  if ((e.code === "Enter" || e.code === "NumpadEnter") && (field === null || field === document.body || isTextField(field))) {
    e.preventDefault();
    confirmShare();
    return;
  }
  if (e.code === "Tab") {
    e.preventDefault();
    const focusable = Array.from(document.querySelectorAll("#shareBackdrop input, #shareBackdrop select, #shareBackdrop button")).filter((element) => !element.disabled && element.offsetParent !== null);
    const index = focusable.indexOf(field);
    const step = e.shiftKey ? -1 : 1;
    focusable[(index + step + focusable.length) % focusable.length].focus();
    return;
  }
  if (((e.ctrlKey || e.metaKey) && !(isTextField(field) && isFieldEditKey(e))) || isFunctionKey(e)) {
    e.preventDefault();
  }
}

// ---------- assigning a key ----------

function editedActionName(actionId) {
  return app.profileState.edited.actions.find((action) => action.id === actionId).name;
}

function openCapture(actionId, mode) {
  document.activeElement.blur();
  app.capture = { action: actionId, mode: mode, profile: app.profileState.edited.id, pressed: null, only: {}, check: null };
  const name = editedActionName(actionId);
  byId("captureTitle").textContent = str(mode === "replace" ? "capture.titleReplace" : "capture.titleAdd", { action: name });
  renderCapture();
  byId("captureBackdrop").hidden = false;
  updateMode();
}

function closeCapture() {
  app.capture = null;
  byId("captureBackdrop").hidden = true;
  updateMode();
}

function captureBinding() {
  const pressed = app.capture.pressed;
  const binding = { code: pressed.code };
  for (const modifier of PRESS_MODIFIERS) {
    if (pressed[modifier] !== undefined) {
      binding[modifier] = app.capture.only[modifier] ? pressed[modifier] : "either";
    }
  }
  return binding;
}

function onCaptureKey(e) {
  e.preventDefault();
  if (e.repeat || isImeKey(e)) {
    return;
  }
  const modifier = MODIFIER_CODES[e.code];
  if (modifier !== undefined && modifier !== "meta") {
    return;
  }
  let pressed = { code: e.code };
  if (modifier === "meta" || e.metaKey) {
    pressed = { code: "MetaLeft" };
  } else {
    for (const name of PRESS_MODIFIERS) {
      const states = modifierStates(e, name);
      if (states[0] !== "-") {
        pressed[name] = states.length > 1 ? "either" : { L: "left", R: "right" }[states[0]];
      }
    }
  }
  app.capture.pressed = pressed;
  app.capture.only = {};
  checkCapture();
}

async function checkCapture() {
  const capture = app.capture;
  const result = await call("checkKey", capture.profile, capture.action, captureBinding(), capture.mode);
  if (app.capture !== capture || result === null || result.check === undefined) {
    return;
  }
  capture.check = result.check;
  renderCapture();
}

function sideLabel(modifier, side) {
  return str(`keyNames.${side}Modifier`, { modifier: str(`keyNames.${modifier}`) });
}

function captureNotes(check, actionName) {
  const notes = [];
  if (check.problem !== null) {
    notes.push({ text: str(`capture.${check.problem}`, { label: check.label }), className: "problem" });
    return notes;
  }
  if (check.alreadyThis) {
    notes.push({ text: str("capture.alreadyThis", { label: check.label, action: actionName }), className: "problem" });
    return notes;
  }
  for (const conflict of check.conflicts) {
    notes.push({ text: str("capture.conflict", { label: conflict.label, name: conflict.name }), className: "conflict" });
  }
  for (const warning of check.warnings) {
    notes.push({ text: str("capture.warning", { label: check.label, what: str(`warnings.${warning}`) }), className: "warning" });
  }
  notes.push({ text: str(app.capture.mode === "replace" ? "capture.replaceNote" : "capture.addNote", { action: actionName }), className: "" });
  return notes;
}

function renderCapture() {
  const capture = app.capture;
  const check = capture.check;
  byId("captureKey").textContent = check === null ? str("capture.waiting") : check.label;
  const sides = [];
  if (capture.pressed !== null) {
    for (const modifier of PRESS_MODIFIERS) {
      const side = capture.pressed[modifier];
      if (side === "left" || side === "right") {
        const label = document.createElement("label");
        const box = document.createElement("input");
        box.type = "checkbox";
        box.checked = Boolean(capture.only[modifier]);
        box.dataset.modifier = modifier;
        box.addEventListener("change", () => {
          capture.only[modifier] = box.checked;
          box.blur();
          checkCapture();
        });
        label.append(box, document.createTextNode(str("capture.onlySide", { key: sideLabel(modifier, side) })));
        sides.push(label);
      }
    }
  }
  byId("captureSides").replaceChildren(...sides);
  const notes = check === null ? [] : captureNotes(check, editedActionName(capture.action));
  byId("captureNotes").replaceChildren(
    ...notes.map((note) => {
      const item = document.createElement("li");
      item.textContent = note.text;
      item.className = note.className;
      return item;
    }),
  );
  byId("btnCaptureAssign").disabled = check === null || check.problem !== null || check.alreadyThis;
}

async function assignCapture() {
  const capture = app.capture;
  if (capture === null || capture.check === null) {
    return;
  }
  const binding = captureBinding();
  closeCapture();
  const state = await call("assignKey", capture.profile, capture.action, binding, capture.mode);
  if (state === null || !state.assigned) {
    return;
  }
  const assigned = state.assigned;
  if (assigned.removedFrom.length > 0) {
    toast(str("messages.assignedMoved", { label: assigned.label, name: assigned.name, others: assigned.removedFrom.join(str("labels.listSeparator")) }));
  } else {
    toast(str("messages.assigned", { label: assigned.label, name: assigned.name }));
  }
}

// ---------- help ----------

function dialogPlace() {
  // The place Help opens at (S9.1): the dialog in front of the user, else the tab. HelpPlaces.json maps each place to its section.
  if (app.modal !== null) {
    return app.modal.place;
  }
  if (app.capture !== null) {
    return "assignKey";
  }
  if (app.calc !== null) {
    return "calculatedColumn";
  }
  if (app.fieldDialog !== null) {
    return "metadataField";
  }
  if (app.share !== null) {
    return app.share.mode === "import" ? "import" : "export";
  }
  if (app.dropdown !== null) {
    return "profileList";
  }
  return tabPlace();
}

function tabPlace() {
  return app.tab === "keys" ? "tab.keys" : "tab.counting";
}

function sectionFor(place) {
  const section = app.helpPage.places[place];
  if (typeof section === "string") {
    return section;
  }
  // Never the top by default (S9.3): an unknown place opens at the tab's section, and the log says so.
  call("logError", `no help section for the place ${place}`, "");
  return app.helpPage.places[tabPlace()];
}

function isHelpPress(e) {
  if (pressAction(e) !== "help") {
    return false;
  }
  const typing = isFormControl(document.activeElement);
  return !typing || e.ctrlKey || e.altKey || isFunctionKey(e);
}

function isDialogElement(element) {
  return element !== null && element.closest(".backdrop") !== null;
}

async function loadHelpPage() {
  if (app.helpPage === null) {
    const page = await call("helpPage");
    if (page === null || page.html === undefined) {
      return false;
    }
    app.helpPage = page;
    app.quickStartAtStart = page.quickStartAtStart;
    buildHelpContents();
    byId("helpQuickText").innerHTML = page.quickStart;
  }
  return true;
}

function buildHelpContents() {
  const quick = document.createElement("li");
  quick.append(contentsButton("quickStart", str("help.quickStart"), 2));
  const entries = app.helpPage.contents.map((entry) => {
    const item = document.createElement("li");
    item.append(contentsButton(entry.id, entry.text, entry.level));
    return item;
  });
  byId("helpContentsList").replaceChildren(quick, ...entries);
}

function contentsButton(section, text, level) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `contents-entry level-${level}`;
  button.dataset.section = section;
  button.textContent = text;
  button.tabIndex = -1;
  return button;
}

async function openHelp(place) {
  if (app.help !== null) {
    return;
  }
  const where = typeof place === "string" ? place : dialogPlace();
  const focus = document.activeElement;
  // Help from a dialog leaves the dialog as it is (S9.5): closing Help gives the focus back to whatever had it there.
  const keep = focus !== null && focus !== document.body && (isTextField(focus) || isDialogElement(focus));
  app.help = { focus: keep ? focus : null, loaded: false, place: where, view: "guide", current: null, hits: 0, hit: -1, query: "", searchTimer: null };
  if (focus !== null) {
    focus.blur();
  }
  byId("helpBody").replaceChildren();
  byId("helpSearch").value = "";
  byId("helpMatches").textContent = "";
  byId("helpQuickNote").hidden = true;
  byId("helpBackdrop").hidden = false;
  updateMode();
  if (!(await loadHelpPage()) || app.help === null) {
    return;
  }
  byId("helpBody").innerHTML = app.helpPage.html;
  if (where === "quickStart") {
    showQuickStart();
  } else {
    showGuideAt(sectionFor(where));
  }
  app.help.loaded = true;
}

function showQuickStart() {
  app.help.view = "quick";
  byId("helpBody").hidden = true;
  byId("helpQuick").hidden = false;
  byId("helpQuickCheck").checked = app.quickStartAtStart;
  byId("helpQuick").scrollTop = 0;
  markContents("quickStart");
  byId("helpQuick").focus();
}

function showGuideAt(section) {
  app.help.view = "guide";
  byId("helpQuick").hidden = true;
  const body = byId("helpBody");
  body.hidden = false;
  const heading = section ? body.querySelector(`[id="${CSS.escape(section)}"]`) : null;
  body.scrollTop = heading === null ? 0 : heading.offsetTop - body.offsetTop;
  markCurrentSection();
  body.focus();
}

function goToSection(section) {
  const fromContents = document.activeElement !== null && document.activeElement.classList.contains("contents-entry");
  if (section === "quickStart") {
    showQuickStart();
  } else {
    showGuideAt(section);
  }
  if (fromContents) {
    contentsEntry(app.help.current).focus();
  }
}

function contentsEntry(section) {
  return byId("helpContentsList").querySelector(`[data-section="${CSS.escape(section)}"]`);
}

function markContents(section) {
  app.help.current = section;
  for (const entry of byId("helpContentsList").querySelectorAll(".contents-entry")) {
    const current = entry.dataset.section === section;
    entry.classList.toggle("current", current);
    entry.tabIndex = current ? 0 : -1;
    if (current) {
      entry.setAttribute("aria-current", "true");
    } else {
      entry.removeAttribute("aria-current");
    }
  }
  const entry = contentsEntry(section);
  if (entry !== null) {
    entry.scrollIntoView({ block: "nearest" });
  }
}

function sectionAtTop() {
  const body = byId("helpBody");
  const top = body.scrollTop + 4;
  let section = null;
  for (const heading of body.querySelectorAll("h2[id], h3[id]")) {
    if (heading.offsetTop - body.offsetTop > top) {
      break;
    }
    section = heading.id;
  }
  return section === null ? app.helpPage.contents[0].id : section;
}

function markCurrentSection() {
  if (app.help === null || app.help.view !== "guide") {
    return;
  }
  markContents(sectionAtTop());
}

function closeHelp() {
  const help = app.help;
  if (help === null) {
    return;
  }
  clearTimeout(help.searchTimer);
  app.help = null;
  byId("helpBackdrop").hidden = true;
  document.activeElement.blur();
  if (help.focus !== null && document.body.contains(help.focus) && !help.focus.closest("[hidden]")) {
    help.focus.focus();
  }
  updateMode();
}

function onHelpSearchInput() {
  if (app.help === null) {
    return;
  }
  clearTimeout(app.help.searchTimer);
  app.help.searchTimer = setTimeout(() => runHelpSearch(byId("helpSearch").value), HELP_SEARCH_DELAY_MS);
}

async function runHelpSearch(query) {
  if (app.help === null || !app.help.loaded) {
    return;
  }
  clearTimeout(app.help.searchTimer);
  const text = query.trim();
  if (text === app.help.query) {
    return;
  }
  app.help.query = text;
  const body = byId("helpBody");
  if (text === "") {
    const top = body.scrollTop;
    body.innerHTML = app.helpPage.html;
    body.scrollTop = top;
    app.help.hits = 0;
    app.help.hit = -1;
    byId("helpMatches").textContent = "";
    return;
  }
  const result = await call("helpSearch", text);
  if (app.help === null || result === null || result.html === undefined || app.help.query !== text) {
    return;
  }
  if (app.help.view !== "guide") {
    showGuideAt(null);
    byId("helpSearch").focus();
  }
  body.innerHTML = result.html;
  app.help.hits = result.matches.length;
  app.help.hit = -1;
  if (app.help.hits === 0) {
    byId("helpMatches").textContent = str("help.noMatches", { query: text });
    return;
  }
  goToMatch(0);
}

function goToMatch(index) {
  const help = app.help;
  if (help === null || help.hits === 0) {
    return;
  }
  const body = byId("helpBody");
  const previous = body.querySelector("mark.hit.current");
  if (previous !== null) {
    previous.classList.remove("current");
  }
  help.hit = (index + help.hits) % help.hits;
  const mark = body.querySelector(`mark.hit[data-hit="${help.hit}"]`);
  mark.classList.add("current");
  body.scrollTop = Math.max(0, mark.offsetTop - body.offsetTop - body.clientHeight / 3);
  markCurrentSection();
  const entry = contentsEntry(help.current);
  byId("helpMatches").textContent = str("help.matchOf", { number: help.hit + 1, count: help.hits, section: entry === null ? "" : entry.textContent });
}

async function nextMatch(step) {
  if (app.help === null) {
    return;
  }
  if (byId("helpSearch").value.trim() !== app.help.query) {
    await runHelpSearch(byId("helpSearch").value);
    return;
  }
  goToMatch(app.help.hit + step);
}

async function toggleQuickStartAtStart() {
  const on = byId("helpQuickCheck").checked;
  app.quickStartAtStart = on;
  const result = await call("setQuickStartAtStart", on);
  if (result === null || result.on === undefined) {
    return;
  }
  app.quickStartAtStart = result.on;
  // D8.2: a choice that can't be saved lasts the run, and Counter says so.
  byId("helpQuickNote").hidden = result.kept;
}

function helpFocusables() {
  const panel = document.querySelector("#helpBackdrop .help-panel");
  return Array.from(panel.querySelectorAll("input, button, a[href], [tabindex]")).filter((element) => element.tabIndex >= 0 && !element.disabled && element.offsetParent !== null);
}

function moveContentsFocus(e) {
  const entries = Array.from(byId("helpContentsList").querySelectorAll(".contents-entry"));
  const index = entries.indexOf(document.activeElement);
  let next = index;
  if (e.code === "ArrowDown") {
    next = Math.min(entries.length - 1, index + 1);
  } else if (e.code === "ArrowUp") {
    next = Math.max(0, index - 1);
  } else if (e.code === "Home") {
    next = 0;
  } else if (e.code === "End") {
    next = entries.length - 1;
  } else {
    return false;
  }
  entries[index].tabIndex = -1;
  entries[next].tabIndex = 0;
  entries[next].focus();
  entries[next].scrollIntoView({ block: "nearest" });
  return true;
}

function onHelpKey(e) {
  const focus = document.activeElement;
  const inSearch = focus === byId("helpSearch");
  const plain = !e.ctrlKey && !e.altKey && !e.metaKey;
  if (e.code === "Escape" || (pressAction(e) === "help" && (!inSearch || e.ctrlKey || e.altKey || isFunctionKey(e)))) {
    e.preventDefault();
    if (!e.repeat) {
      closeHelp();
    }
    return;
  }
  if (e.code === "KeyF" && e.ctrlKey && !e.altKey) {
    e.preventDefault();
    byId("helpSearch").focus();
    byId("helpSearch").select();
    return;
  }
  if (e.code === "F3" || (inSearch && (e.code === "Enter" || e.code === "NumpadEnter"))) {
    e.preventDefault();
    nextMatch(e.shiftKey ? -1 : 1);
    return;
  }
  if (e.code === "Tab" && !e.ctrlKey && !e.altKey) {
    e.preventDefault();
    const focusable = helpFocusables();
    const index = focusable.indexOf(focus);
    const step = e.shiftKey ? -1 : 1;
    focusable[(index + step + focusable.length) % focusable.length].focus();
    return;
  }
  if (focus !== null && focus.classList.contains("contents-entry") && plain && moveContentsFocus(e)) {
    e.preventDefault();
    return;
  }
  if (inSearch && !e.ctrlKey && !e.altKey && !e.metaKey && !isFunctionKey(e)) {
    return;
  }
  if (inSearch && (e.ctrlKey || e.metaKey) && isFieldEditKey(e)) {
    return;
  }
  if (focus !== null && (focus.tagName === "BUTTON" || focus.tagName === "A") && plain && (e.code === "Enter" || e.code === "NumpadEnter" || e.code === "Space")) {
    e.preventDefault();
    if (!e.repeat) {
      focus.click();
    }
    return;
  }
  if (focus === byId("helpQuickCheck") && plain && e.code === "Space") {
    e.preventDefault();
    if (!e.repeat) {
      focus.checked = !focus.checked;
      toggleQuickStartAtStart();
    }
    return;
  }
  if (HELP_SCROLL_CODES.includes(e.code) && plain) {
    return;
  }
  e.preventDefault();
}

function onHelpClick(e) {
  const target = e.target.closest("[data-section]");
  if (target === null) {
    return;
  }
  e.preventDefault();
  goToSection(target.dataset.section);
}

function onHelpButtonClick(e) {
  const target = e.target.closest("[data-help]");
  if (target === null || target.closest("#helpBackdrop") !== null) {
    return;
  }
  e.preventDefault();
  openHelp(target.dataset.help === "here" ? dialogPlace() : target.dataset.help);
}

function dialogsOpen() {
  return app.modal !== null || app.capture !== null || app.calc !== null || app.share !== null || app.fieldDialog !== null || app.help !== null || app.dropdown !== null;
}

async function showQuickStartAtStart() {
  // S9.11: the Quick start never hides a message about data. It waits until every message open at start is answered.
  while (dialogsOpen()) {
    await new Promise((resolve) => setTimeout(resolve, QUICK_START_WAIT_MS));
  }
  await openHelp("quickStart");
}

// ---------- rendering ----------

function columnClasses(column) {
  return {
    greyed: column.kind === "other",
    "id-col": column.kind === "managed" && [str("columns.sessionId"), str("columns.recordId")].includes(column.name),
    left: LEFT_KINDS.includes(column.kind) || (column.kind === "managed" && column.name !== str("columns.target")),
  };
}

function paintCell(cell, column, empty) {
  if (!column.color) {
    return;
  }
  cell.style.backgroundColor = column.color;
  if (!empty) {
    cell.style.color = column.textColor;
  } else {
    cell.style.color = column.textColor === "#FFFFFF" ? "rgba(255, 255, 255, 0.7)" : "rgba(0, 0, 0, 0.42)";
  }
}

function fillCell(cell, column, text) {
  const empty = text === "" && column.kind !== "managed";
  cell.textContent = empty ? str("labels.empty") : text;
  cell.classList.toggle("empty", empty);
  cell.title = empty ? str("labels.emptyCell") : column.kind === "managed" ? text : "";
  paintCell(cell, column, empty);
}

function makeRow(cells, isCurrent) {
  const row = document.createElement("tr");
  if (isCurrent) {
    row.className = "current";
  }
  app.state.columns.forEach((column, index) => {
    const cell = document.createElement("td");
    for (const [name, on] of Object.entries(columnClasses(column))) {
      cell.classList.toggle(name, on);
    }
    fillCell(cell, column, cells[index]);
    row.appendChild(cell);
  });
  return row;
}

const MIN_COLUMN_WIDTH = 24;

function columnKey(column) {
  return column.id || column.name;
}

function applyColumnWidths() {
  // One generated stylesheet, so rows added later take the widths too.
  if (!app.state || !app.state.columns) {
    return;
  }
  const widths = { ...(app.state.columnWidths || {}), ...app.liveWidths };
  const rules = [];
  app.state.columns.forEach((column, index) => {
    const width = columnKey(column) === app.fitting ? null : widths[columnKey(column)];
    if (width) {
      const cells = `#recordsTable th:nth-child(${index + 1}), #recordsTable td:nth-child(${index + 1})`;
      rules.push(`${cells} { width: ${width}px; min-width: ${width}px; max-width: ${width}px; overflow: hidden; text-overflow: ellipsis; }`);
    }
  });
  byId("columnWidths").textContent = rules.join(" ");
}

function startResize(event) {
  const handle = event.target.closest(".col-resize");
  if (handle === null || event.button !== 0) {
    return;
  }
  event.preventDefault();
  event.stopPropagation();
  const key = handle.dataset.key;
  const startX = event.clientX;
  const startWidth = handle.parentElement.getBoundingClientRect().width;
  let width = Math.round(startWidth);
  const move = (moved) => {
    width = Math.max(MIN_COLUMN_WIDTH, Math.round(startWidth + moved.clientX - startX));
    app.liveWidths = { [key]: width };
    applyColumnWidths();
  };
  const stop = () => {
    document.removeEventListener("mousemove", move);
    document.removeEventListener("mouseup", stop);
    call("setColumnWidth", key, width).then(() => {
      app.liveWidths = {};
      applyColumnWidths();
    });
  };
  document.addEventListener("mousemove", move);
  document.addEventListener("mouseup", stop);
}

function fitColumn(event) {
  const handle = event.target.closest(".col-resize");
  if (handle === null) {
    return;
  }
  event.preventDefault();
  const index = Array.from(handle.parentElement.parentElement.children).indexOf(handle.parentElement);
  // Measure the column without its own width, so it fits its contents.
  app.fitting = handle.dataset.key;
  applyColumnWidths();
  const cells = document.querySelectorAll(`#recordsTable th:nth-child(${index + 1}), #recordsTable td:nth-child(${index + 1})`);
  const padding = 22;
  const width = Math.max(MIN_COLUMN_WIDTH, ...Array.from(cells).map((cell) => Math.ceil(cell.scrollWidth) + padding));
  app.fitting = null;
  applyColumnWidths();
  call("setColumnWidth", handle.dataset.key, width);
}

function buildHeader(columns) {
  const cells = columns.map((column) => {
    const cell = document.createElement("th");
    cell.textContent = column.name;
    cell.dataset.kind = column.kind;
    for (const [name, on] of Object.entries(columnClasses(column))) {
      cell.classList.toggle(name, on);
    }
    if (column.kind === "other") {
      cell.title = str("labels.greyedColumn", { name: column.name, profile: app.profileState.active.name });
    } else if (column.kind === "managed") {
      cell.title = column.name;
    }
    if (column.color) {
      cell.style.backgroundColor = column.color;
      cell.style.color = column.textColor;
      cell.classList.add("colored");
    }
    // #13: drag the border to resize, double-click it to fit. Mouse only (D8.5): the handle takes no keyboard focus.
    const handle = document.createElement("span");
    handle.className = "col-resize";
    handle.dataset.key = columnKey(column);
    cell.append(handle);
    return cell;
  });
  byId("headRow").replaceChildren(...cells);
}

function markEdits(rows, edits) {
  for (const [rowIndex, columnIndex, old] of edits) {
    const cell = rows[rowIndex].children[columnIndex];
    const mark = document.createElement("span");
    mark.className = "mark";
    mark.textContent = str("labels.handEditMark");
    cell.classList.add("hand-edited");
    cell.appendChild(mark);
    cell.title = str("labels.handEdited", { old: old === "" ? str("labels.emptyValue") : old });
  }
}

function renderRecords(records) {
  const fragment = document.createDocumentFragment();
  const rows = records.map((record) => makeRow(record, false));
  markEdits(rows, app.state.edits || []);
  fragment.append(...rows);
  app.currentRow = makeRow(app.state.current.cells, true);
  fragment.appendChild(app.currentRow);
  byId("recordRows").replaceChildren(fragment);
  byId("emptyNote").hidden = records.length > 0;
  const wrap = byId("tableWrap");
  wrap.scrollTop = wrap.scrollHeight;
  showSelection();
}

function markLastFinished() {
  const row = app.currentRow.previousElementSibling;
  if (row !== null) {
    restartAnimation(row, "just-finished");
  }
}

function activeFields(level) {
  return app.profileState.active.columns.fields.filter((field) => field.level === level);
}

function fieldBox(field) {
  const box = document.createElement(field.fill === "countUp" || field.fill === "stamped" ? "div" : "label");
  box.className = "field";
  box.classList.toggle("number", field.type === "whole" || field.type === "decimal");
  box.classList.toggle("datetime", field.type === "datetime");
  const name = document.createElement("span");
  name.textContent = field.name;
  if (field.required) {
    const mark = document.createElement("span");
    mark.className = "required";
    mark.textContent = str("labels.requiredMark");
    mark.title = str("labels.requiredTitle");
    name.appendChild(mark);
  }
  let control;
  if (field.fill === "countUp" || field.fill === "stamped") {
    box.classList.add("static");
    control = document.createElement("output");
  } else if (field.type === "choice") {
    control = document.createElement("select");
    control.append(makeOption("", ""), ...field.choices.map((choice) => makeOption(choice, choice)));
    control.addEventListener("change", () => {
      if (control.dataset.keyed === "yes") {
        return;
      }
      commitField(control);
      control.blur();
    });
    control.addEventListener("mousedown", () => {
      control.dataset.keyed = "";
    });
    control.addEventListener("blur", () => {
      control.dataset.keyed = "";
      commitField(control);
    });
  } else {
    control = document.createElement("input");
    control.type = "text";
    control.autocomplete = "off";
    control.spellcheck = false;
    control.addEventListener("blur", () => commitField(control));
  }
  control.id = `field-${field.id}`;
  control.dataset.field = field.id;
  control.dataset.level = field.level;
  box.append(name, control);
  return box;
}

function buildFieldBoxes() {
  const fields = app.profileState.active.columns.fields;
  const key = JSON.stringify(fields);
  if (key === app.fieldsKey) {
    return;
  }
  app.fieldsKey = key;
  byId("recordFields").replaceChildren(...activeFields("record").map(fieldBox));
  byId("sessionFields").replaceChildren(...activeFields("session").map(fieldBox));
  byId("fileFields").replaceChildren(...activeFields("file").map(fieldBox));
  byId("fileLabel").hidden = activeFields("file").length === 0;
  byId("fileFields").hidden = activeFields("file").length === 0;
}

function renderFieldValues(state) {
  for (const control of document.querySelectorAll("[data-field]")) {
    const value = fieldValueIn(state, control.dataset.field, control.dataset.level);
    const text = value === undefined ? "" : value;
    if (control.tagName === "OUTPUT") {
      control.textContent = text;
    } else if (document.activeElement !== control) {
      control.value = text;
    }
    const field = app.profileState.active.columns.fields.find((item) => item.id === control.dataset.field);
    control.closest(".field").classList.toggle("needed", field !== undefined && field.required && text === "");
  }
  if (document.activeElement !== byId("operator")) {
    byId("operator").value = state.session.operator;
  }
}

function finishedText(state) {
  const counter = activeFields("record").find((field) => field.fill === "countUp");
  if (counter === undefined) {
    return str("messages.recordFinished");
  }
  return str("messages.recordFinishedCount", { name: counter.name, value: state.current.fields[counter.id] });
}

function renderCurrent(state) {
  const current = state.current;
  for (const [columnId, count] of Object.entries(current.counts)) {
    const element = document.querySelector(`.tile[data-column="${columnId}"] .count`);
    if (element !== null) {
      const pending = app.pendingCounts[columnId] || 0;
      element.textContent = String(count + pending);
      element.classList.toggle("pending", pending > 0);
    }
  }
  for (const [columnId, value] of Object.entries(current.values)) {
    const element = document.querySelector(`.stat[data-column="${columnId}"] strong`);
    if (element !== null) {
      element.textContent = value === "" ? str("labels.empty") : value;
      element.classList.toggle("empty", value === "");
    }
  }
  byId("timestamp").textContent = current.timestamp;
  renderFieldValues(state);
  if (document.activeElement !== byId("target")) {
    byId("target").value = String(state.target);
  }
  byId("progressBar").style.width = `${Math.min(100, (current.targetValue / current.target) * 100)}%`;
  byId("progressText").textContent = str("labels.targetProgress", { column: current.targetName, value: current.targetValue, target: current.target });
  document.querySelector(".panel.current").classList.toggle("reached", state.targetReached);
  byId("btnUndo").disabled = !state.canUndo;
  byId("btnRedo").disabled = !state.canRedo;
  byId("fileName").textContent = state.fileName === null ? str("app.untitled") : state.fileName;
  const format = state.fileFormat === "csv" && state.csvProtected ? "csvProtected" : state.fileFormat;
  byId("fileFormat").textContent = str(`formatShort.${format}`);
  byId("fileFormat").title = str("labels.formatTitle", { format: str(`formats.${state.fileFormat}`) });
  state.columns.forEach((column, index) => {
    fillCell(app.currentRow.children[index], column, current.cells[index]);
  });
}

// ---------- hand edits ----------

const RECORD_MOVES = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };

function editableColumns() {
  return app.state.columns.map((column, index) => [column, index]).filter((x) => x[0].kind === "counting" || x[0].kind === "field").map((x) => x[1]);
}

function onRecordsKey(e) {
  // #11 (S8.22): while counting is paused, the arrow keys move through the finished records and Enter or F2 corrects the chosen cell. Counting keys never move the selection.
  if (!app.paused || app.tab !== "counting" || e.ctrlKey || e.altKey || e.metaKey || !app.state || app.records.length === 0) {
    return false;
  }
  const columns = editableColumns();
  if (columns.length === 0) {
    return false;
  }
  if (RECORD_MOVES[e.code] !== undefined) {
    e.preventDefault();
    const [down, right] = RECORD_MOVES[e.code];
    if (app.selected === null) {
      app.selected = { row: app.records.length - 1, column: columns[0] };
    } else {
      const row = Math.min(app.records.length - 1, Math.max(0, app.selected.row + down));
      const position = Math.min(columns.length - 1, Math.max(0, columns.indexOf(app.selected.column) + right));
      app.selected = { row: row, column: columns[position] };
    }
    showSelection();
    return true;
  }
  if ((e.code === "Enter" || e.code === "NumpadEnter" || e.code === "F2") && app.selected !== null) {
    e.preventDefault();
    if (!e.repeat) {
      editCell(app.selected.row, app.selected.column);
    }
    return true;
  }
  return false;
}

function showSelection() {
  for (const cell of document.querySelectorAll("#recordRows td.selected")) {
    cell.classList.remove("selected");
  }
  if (app.selected === null || !app.paused) {
    app.selected = null;
    return;
  }
  const row = byId("recordRows").children[app.selected.row];
  const cell = row ? row.children[app.selected.column] : undefined;
  if (cell) {
    cell.classList.add("selected");
    cell.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
}

function onRecordsDoubleClick(e) {
  const cell = e.target.closest("td");
  if (cell === null || app.modal !== null) {
    return;
  }
  const row = cell.parentElement;
  const rowIndex = Array.from(row.parentElement.children).indexOf(row);
  const columnIndex = Array.from(row.children).indexOf(cell);
  const column = app.state.columns[columnIndex];
  if (row.classList.contains("current") || (column.kind !== "counting" && column.kind !== "field")) {
    toast(str("messages.handEditNotHere"));
    return;
  }
  editCell(rowIndex, columnIndex);
}

async function editCell(rowIndex, columnIndex) {
  const column = app.state.columns[columnIndex];
  // The records the page last showed: a state carries them only when they change (#11).
  const record = app.records[rowIndex];
  const recordId = record[app.state.columns.findIndex((item) => item.name === str("columns.recordId"))];
  const old = record[columnIndex];
  const oldText = old === "" ? str("labels.emptyValue") : old;
  let value = old;
  let error = "";
  for (;;) {
    const choice = await showModal({
      place: "message.handEdit",
      title: str("messages.handEditTitle", { column: column.name }),
      body: str("messages.handEditBody", { recordId: recordId, column: column.name, old: oldText }),
      input: value,
      error: error,
      buttons: [
        { id: "cancel", label: str("buttons.cancel") },
        { id: "next", label: str("buttons.next"), className: "primary" },
      ],
      focus: "input",
      primary: "next",
    });
    if (choice !== "next") {
      return;
    }
    value = app.modalValue;
    const state = await call("handEdit", recordId, column.name, value, false);
    if (state === null || state.handEdited === false) {
      return;
    }
    if (state.fieldProblem) {
      error = valueProblemText(state.fieldProblem);
      continue;
    }
    const info = state.confirmHandEdit;
    const confirm = await showModal({
      place: "message.handEdit",
      title: str("messages.handEditConfirmTitle", { column: column.name, old: oldText, new: info.new === "" ? str("labels.emptyValue") : info.new }),
      body: str("messages.handEditConfirmBody"),
      buttons: [
        { id: "cancel", label: str("buttons.cancel") },
        { id: "record", label: str("buttons.recordCorrection"), className: "primary" },
      ],
      focus: "record",
    });
    if (confirm !== "record") {
      return;
    }
    const done = await call("handEdit", recordId, column.name, value, true);
    if (done !== null && done.handEdited) {
      toast(str("messages.handEdited", { column: column.name, old: oldText, new: done.handEdited.new === "" ? str("labels.emptyValue") : done.handEdited.new }));
    }
    return;
  }
}

function renderSaveBanner(state) {
  const error = state.saveError;
  const banner = byId("saveBanner");
  const wasOutside = app.outsideConflict;
  app.outsideConflict = error !== null && error.kind === "outside";
  byId("saveBannerAction").hidden = !app.outsideConflict;
  if (error === null) {
    if (!banner.hidden && state.fileName !== null) {
      toast(str("messages.saved", { file: state.fileName }));
    }
    banner.hidden = true;
    return;
  }
  if (app.outsideConflict) {
    byId("saveBannerText").textContent = str("messages.notSavedOutside", { file: error.file });
    banner.hidden = false;
    if (!wasOutside) {
      // Asked once when the conflict appears; the banner's Choose… button asks again.
      setTimeout(() => askOutside(error), 0);
    }
    return;
  }
  let text = str("messages.notSavedOther", { detail: error.detail });
  if (error.kind === "locked") {
    text = str("messages.notSavedLocked");
  } else if (error.kind === "check") {
    text = str("messages.notSavedCheck", { log: app.logFile });
  } else if (error.kind === "meta") {
    text = str("messages.notSavedMeta", { file: error.file, detail: error.detail });
  } else if (error.kind === "damaged") {
    text = str("messages.notSavedDamaged", { file: state.fileName });
  } else if (error.kind === "journal") {
    text = str("messages.notSavedJournal", { folder: error.folder, detail: error.detail });
  }
  byId("saveBannerText").textContent = text;
  banner.hidden = false;
}

async function askOutside(info) {
  // #9: the file on disk changed outside Counter. Nothing is written until the user chooses; the default loses nothing.
  if (app.outsideAsking) {
    return;
  }
  app.outsideAsking = true;
  try {
    const choice = await showModal({
      place: "message.outsideChoice",
      title: str("messages.outsideConflictTitle", { file: info.file }),
      body: str("messages.outsideConflictBody", { file: info.file }),
      buttons: [
        { id: "cancel", label: str("buttons.decideLater") },
        { id: "overwrite", label: str("buttons.overwrite") },
        { id: "reload", label: str("buttons.reload") },
        { id: "saveAs", label: str("buttons.saveAs"), className: "primary" },
      ],
      focus: "saveAs",
    });
    if (choice === "saveAs") {
      toastSaved(await call("resolveOutside", "saveAs"));
    } else if (choice === "reload") {
      const sure = await showModal({
        place: "message.reload",
        title: str("messages.reloadTitle", { file: info.file }),
        body: str("messages.reloadBody", { file: info.file, changes: info.changes }),
        buttons: [
          { id: "cancel", label: str("buttons.cancel") },
          { id: "reload", label: str("buttons.reload"), className: "danger" },
        ],
        focus: "cancel",
      });
      if (sure === "reload") {
        await afterOpen(await call("resolveOutside", "reload"));
      }
    } else if (choice === "overwrite") {
      const sure = await showModal({
        place: "message.overwrite",
        title: str("messages.overwriteTitle", { file: info.file }),
        body: str("messages.overwriteBody", { file: info.file }),
        buttons: [
          { id: "cancel", label: str("buttons.cancel") },
          { id: "overwrite", label: str("buttons.overwrite"), className: "danger" },
        ],
        focus: "cancel",
      });
      if (sure === "overwrite") {
        await call("resolveOutside", "overwrite");
      }
    }
  } finally {
    app.outsideAsking = false;
  }
}

function renderSaveStatus(state) {
  const chip = byId("saveStatus");
  let kind = "saved";
  let text = state.savedAt === null ? str("labels.saved") : str("labels.savedAt", { time: state.savedAt });
  if (state.saveError !== null) {
    kind = "failed";
    text = str("labels.saveFailed");
  } else if (state.dirty) {
    kind = "pending";
    text = str("labels.notSavedYet");
  }
  if (app.savingShown) {
    kind = "saving";
    text = str("labels.saving");
  }
  chip.hidden = state.fileName === null && !state.dirty && !app.savingShown;
  chip.className = `save-status ${kind}`;
  chip.textContent = text;
}

function applyProfileState(profileState) {
  app.profileState = profileState;
  app.pressMap = profileState.active.pressMap;
  buildTiles();
  buildFieldBoxes();
  renderActiveKeys();
  renderEditor();
  if (app.dropdown !== null) {
    renderDropdown();
  }
}

function update(state) {
  // #39: a state pushed from a timer can arrive after a newer one. Show only the newest.
  if (typeof state.seq === "number") {
    if (state.seq < app.stateSeq) {
      return;
    }
    app.stateSeq = state.seq;
  }
  if (state.profileState !== undefined) {
    applyProfileState(state.profileState);
  }
  render(state);
  if (state.error) {
    showError(str("messages.error", { action: str(`actions.${state.error.action}`), detail: state.error.detail, log: app.logFile }));
  }
}

function render(state) {
  renderSaveBanner(state);
  renderSaveStatus(state);
  app.state = state;
  const columnsKey = JSON.stringify(state.columns);
  if (columnsKey !== app.columnsKey && state.records !== undefined) {
    app.columnsKey = columnsKey;
    buildHeader(state.columns);
  }
  applyColumnWidths();
  if (state.records !== undefined) {
    app.records = state.records;
    renderRecords(state.records);
  }
  renderCurrent(state);
}

// ---------- setup ----------

function applyStrings() {
  document.title = str("app.name");
  for (const element of document.querySelectorAll("[data-str]")) {
    element.textContent = str(element.dataset.str);
  }
  for (const element of document.querySelectorAll("[data-str-label]")) {
    element.setAttribute("aria-label", str(element.dataset.strLabel));
    element.placeholder = str(element.dataset.strLabel);
  }
}

function buildTiles() {
  const columns = app.profileState.active.columns;
  const textColors = app.profileState.active.textColors;
  const key = JSON.stringify([columns.counting, columns.calculated]);
  if (key === app.tilesKey) {
    return;
  }
  app.tilesKey = key;
  const tiles = columns.counting.map((column) => {
    const tile = document.createElement("div");
    tile.className = "tile";
    tile.dataset.column = column.id;
    tile.title = column.name;
    const kbd = document.createElement("kbd");
    const label = document.createElement("span");
    label.className = "label";
    label.textContent = column.name;
    const count = document.createElement("span");
    count.className = "count";
    count.textContent = "0";
    tile.append(kbd, label, count);
    if (column.color) {
      tile.classList.add("colored");
      tile.style.backgroundColor = column.color;
      tile.style.color = textColors[column.id];
    }
    return tile;
  });
  byId("tiles").replaceChildren(...tiles);
  byId("tiles").classList.toggle("compact", tiles.length > 12);
  const stats = columns.calculated.map((column) => {
    const stat = document.createElement("div");
    stat.className = "stat";
    stat.dataset.column = column.id;
    const label = document.createElement("span");
    label.textContent = column.name;
    const value = document.createElement("strong");
    stat.append(label, value);
    if (column.color) {
      stat.classList.add("colored");
      stat.style.borderLeftColor = column.color;
    }
    return stat;
  });
  byId("stats").replaceChildren(...stats);
  byId("stats").classList.toggle("compact", stats.length > 4);
}

function buildHands() {
  const options = app.hands.map((hand) => {
    const option = document.createElement("option");
    option.value = hand;
    option.textContent = str(`hands.${hand}`);
    return option;
  });
  byId("profileHand").replaceChildren(...options);
  byId("profileFormat").replaceChildren(...app.fileFormats.map((item) => makeOption(item, str(`formats.${item}`))));
}

function changeProfileFormat() {
  const edited = app.profileState.edited;
  call("setProfileFormat", edited.id, byId("profileFormat").value, byId("profileFormat").value === "csv" && byId("profileProtect").checked);
}

function bindEvents() {
  window.addEventListener("keydown", onKeyDown, true);
  window.addEventListener("keyup", trackKey, true);
  window.addEventListener("blur", () => app.held.clear());
  window.addEventListener("focus", refreshLayout);
  window.addEventListener("wheel", onWheel, { passive: false });
  document.addEventListener("focusin", updateMode);
  document.addEventListener("focusout", () => setTimeout(updateMode, 0));
  document.addEventListener("click", (e) => {
    const button = e.target.closest("button");
    if (button !== null && button.closest(".modal, .help-panel") === null) {
      button.blur();
    }
  });
  document.addEventListener("mousedown", (e) => {
    if (app.dropdown !== null && e.target.closest(".switcher") === null) {
      closeDropdown();
    }
  });
  for (const field of [byId("operator"), byId("target"), byId("profileTarget")]) {
    field.addEventListener("blur", () => commitField(field));
  }
  byId("recordRows").addEventListener("dblclick", onRecordsDoubleClick);
  byId("btnAddField").addEventListener("click", () => openFieldDialog(null));
  byId("fieldLevel").addEventListener("change", () => showFieldParts(byId("fieldFill").value, byId("fieldReset").value));
  byId("fieldFill").addEventListener("change", () => showFieldParts(byId("fieldFill").value, byId("fieldReset").value));
  byId("fieldType").addEventListener("change", () => showFieldParts(byId("fieldFill").value, byId("fieldReset").value));
  byId("btnFieldCancel").addEventListener("click", closeFieldDialog);
  byId("btnFieldSave").addEventListener("click", saveFieldDialog);
  byId("btnNew").addEventListener("click", newFile);
  byId("btnOpen").addEventListener("click", openFile);
  byId("btnSave").addEventListener("click", save);
  byId("btnSaveAs").addEventListener("click", saveAs);
  byId("btnUploadToLims").addEventListener("click", uploadToLims);
  // #33: the browser's own drag and drop would replace the page with a dropped file. Python opens the file instead.
  document.addEventListener("dragover", (e) => e.preventDefault());
  document.addEventListener("drop", (e) => e.preventDefault());
  byId("btnUseEdited").addEventListener("click", () => chooseProfile(app.profileState.edited.id));
  byId("btnEditActive").addEventListener("click", () => editProfile(app.profileState.activeId));
  byId("headRow").addEventListener("mousedown", startResize);
  byId("headRow").addEventListener("dblclick", fitColumn);
  byId("saveBannerAction").addEventListener("click", () => askOutside(app.state.saveError));
  byId("btnUndo").addEventListener("click", undo);
  byId("btnRedo").addEventListener("click", redo);
  byId("btnFinish").addEventListener("click", finishRecord);
  byId("btnClear").addEventListener("click", askClear);
  byId("btnPause").addEventListener("click", clickPause);
  byId("btnSound").addEventListener("click", toggleSound);
  byId("btnZoom").addEventListener("click", () => setZoom(1));
  byId("btnHelp").addEventListener("click", () => openHelp());
  byId("btnCloseHelp").addEventListener("click", closeHelp);
  document.addEventListener("click", onHelpButtonClick);
  byId("helpContentsList").addEventListener("click", onHelpClick);
  byId("helpBody").addEventListener("click", onHelpClick);
  byId("helpQuick").addEventListener("click", onHelpClick);
  byId("helpBody").addEventListener("scroll", markCurrentSection);
  byId("helpSearch").addEventListener("input", onHelpSearchInput);
  byId("btnHelpPrevious").addEventListener("click", () => nextMatch(-1));
  byId("btnHelpNext").addEventListener("click", () => nextMatch(1));
  byId("helpQuickCheck").addEventListener("change", toggleQuickStartAtStart);
  byId("btnProfile").addEventListener("click", () => (app.dropdown === null ? openDropdown() : closeDropdown()));
  byId("profileList").addEventListener("click", (e) => {
    const item = e.target.closest("li[data-id]");
    if (item !== null) {
      chooseProfile(item.dataset.id);
    }
  });
  byId("tabCounting").addEventListener("click", () => showTab("counting"));
  byId("tabKeys").addEventListener("click", () => showTab("keys"));
  byId("editProfile").addEventListener("change", (e) => {
    editProfile(e.target.value);
    e.target.blur();
  });
  byId("profileHand").addEventListener("change", (e) => {
    call("setProfileHand", app.profileState.edited.id, e.target.value);
    e.target.blur();
  });
  byId("btnCopyProfile").addEventListener("click", copyProfile);
  byId("btnRenameProfile").addEventListener("click", renameProfile);
  byId("btnDeleteProfile").addEventListener("click", deleteProfile);
  byId("btnExportProfile").addEventListener("click", exportProfile);
  byId("btnImportProfile").addEventListener("click", importProfile);
  byId("btnShareCancel").addEventListener("click", closeShare);
  byId("btnShareOk").addEventListener("click", confirmShare);
  byId("shareIssueCheck").addEventListener("change", showShareParts);
  byId("shareToNew").addEventListener("change", showShareParts);
  byId("shareToExisting").addEventListener("change", showShareParts);
  for (const note of document.querySelectorAll(".issued-note")) {
    note.addEventListener("click", (e) => {
      const button = e.target.closest("button[data-section]");
      if (button !== null) {
        makePersonalCopy(button.dataset.section);
      }
    });
  }
  byId("profileFormat").addEventListener("change", (e) => {
    changeProfileFormat();
    e.target.blur();
  });
  byId("profileProtect").addEventListener("change", (e) => {
    changeProfileFormat();
    e.target.blur();
  });
  byId("modalSelect").addEventListener("change", showModalCheck);
  byId("fieldRows").addEventListener("click", (e) => {
    const button = e.target.closest("button[data-op]");
    if (button !== null) {
      onColumnButton(button);
    }
  });
  byId("keyRows").addEventListener("click", onKeyRowsClick);
  byId("calcRows").addEventListener("click", (e) => {
    const button = e.target.closest("button[data-op]");
    if (button !== null) {
      onColumnButton(button);
    }
  });
  byId("btnAddSum").addEventListener("click", () => openCalc(null, "sum"));
  byId("btnAddRatio").addEventListener("click", () => openCalc(null, "ratio"));
  byId("btnAddPercent").addEventListener("click", addPercentColumns);
  byId("targetColumn").addEventListener("change", (e) => {
    setTargetColumn(e.target.value);
    e.target.blur();
  });
  byId("calcType").addEventListener("change", showCalcType);
  byId("calcSumAll").addEventListener("change", showCalcType);
  byId("calcSumChosen").addEventListener("change", showCalcType);
  byId("calcInputs").addEventListener("change", () => {
    byId("calcSumChosen").checked = true;
    showCalcType();
  });
  byId("btnCalcCancel").addEventListener("click", closeCalc);
  byId("btnCalcSave").addEventListener("click", saveCalc);
  byId("btnCaptureCancel").addEventListener("click", closeCapture);
  byId("btnCaptureAssign").addEventListener("click", assignCapture);
  byId("btnDismissError").addEventListener("click", () => {
    byId("errorBanner").hidden = true;
  });
}

async function start() {
  if (app.strings !== null) {
    return;
  }
  const init = await window.pywebview.api.init();
  app.strings = init.strings;
  app.commands = init.commands;
  app.hands = init.hands;
  app.rareCodes = init.rareCodes;
  app.maxDecimals = init.maxDecimals;
  app.fieldTypes = init.fieldTypes;
  app.fieldLevels = init.fieldLevels;
  app.fieldFills = init.fieldFills;
  app.fillTypes = init.fillTypes;
  app.palette = init.palette;
  app.fileFormats = init.fileFormats;
  app.sections = init.sections;

  app.soundOn = init.soundOn;
  app.logFile = init.logFile;
  app.zoomLimits = init.zoomLimits;
  app.zoom = init.zoom;
  app.quickStartAtStart = init.quickStartAtStart;
  applyStrings();
  document.querySelector(".records .hint").title = str("labels.handEditHint");
  byId("version").textContent = init.version;
  buildHands();
  buildKeyboard();
  bindEvents();
  app.state = init.state;
  applyProfileState(init.profileState);
  render(init.state);
  updateMode();
  updateSound();
  if (app.zoom !== 1) {
    setZoom(app.zoom);
  }
  app.ready = true;
  refreshLayout();
  setInterval(refreshLayout, LAYOUT_POLL_MS);
  for (const notice of init.notices) {
    await showNotice(notice);
  }
  if (app.quickStartAtStart) {
    await showQuickStartAtStart();
  }
}

function changesText(changes) {
  return Object.entries(changes)
    .map(([op, count]) => `${str(`changes.${op}`)}: ${count}`)
    .join(", ");
}

function noticeText(notice) {
  if (notice.kind === "recovered") {
    let where = str("messages.recoveredUntitled");
    if (notice.fileName !== null) {
      where = str(notice.saved ? "messages.recoveredSaved" : "messages.recoveredNotSaved", { file: notice.fileName });
    }
    return [str("messages.recoveredTitle"), `${str("messages.recoveredBody", { first: notice.first, last: notice.last, changes: changesText(notice.changes) })} ${where}`];
  }
  if (notice.kind === "recoveryFailed") {
    return [str("messages.recoveryFailedTitle"), str("messages.recoveryFailedBody", { detail: notice.detail, file: notice.file, log: app.logFile })];
  }
  if (notice.kind === "columnRenamed") {
    return [str("messages.columnRenamedTitle"), str("messages.columnRenamedBody", { profile: notice.profile, old: notice.old, new: notice.new })];
  }
  if (notice.kind === "profileMissing") {
    return [str("messages.profileMissingTitle"), str("messages.profileMissingBody", { profile: notice.profile, using: notice.using })];
  }
  const values = { file: notice.file, detail: notice.detail, log: app.logFile };
  return [str(`messages.${notice.kind}Title`), str(`messages.${notice.kind}Body`, values)];
}

async function showNotice(notice) {
  const [title, body] = noticeText(notice);
  await showMessage(`notice.${notice.kind}`, title, body);
  if (notice.kind === "recovered" && notice.columns) {
    await showColumnsNotice(notice.columns, "recover");
  }
}

window.addEventListener("error", (e) => reportPageError(e.error || e.message));
window.addEventListener("unhandledrejection", (e) => reportPageError(e.reason));

if (window.pywebview !== undefined && window.pywebview.api !== undefined && window.pywebview.api.init !== undefined) {
  start().catch(reportPageError);
} else {
  window.addEventListener("pywebviewready", () => start().catch(reportPageError));
}
