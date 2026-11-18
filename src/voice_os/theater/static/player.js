/* Theater player: plays an aios.episode/1 timeline in a drawn room, on a fictional "movie OS".
 *
 * State is a pure fold of the events up to the play head (apply), so seeking anywhere rebuilds it
 * deterministically; in-flight motions (typing, output, pointer travel, sliders) are drawn from the
 * event's start and duration at the play head. Every string from the episode reaches the page through
 * textContent (never innerHTML): file excerpts are untrusted. Animation uses requestAnimationFrame and
 * CSS transforms; each part redraws only when its revision or visible progress changed.
 */
(function () {
  "use strict";

  // ------------------------------------------------------------------------------------ utilities

  var $ = function (id) { return document.getElementById(id); };
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }
  function svg(tag, attrs) {
    var node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (var key in attrs) if (Object.prototype.hasOwnProperty.call(attrs, key)) node.setAttribute(key, String(attrs[key]));
    return node;
  }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }
  function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }
  function lerp(a, b, k) { return a + (b - a) * k; }
  function ease(k) { return k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2; }
  function str(v) { return v === undefined || v === null ? "" : String(v); }
  function color(v, fallback) { return /^#[0-9a-fA-F]{3,8}$/.test(str(v)) ? v : fallback; }
  function base(path) { var s = str(path); var i = s.lastIndexOf("/"); return i >= 0 ? s.slice(i + 1) : s; }
  function pad2(n) { return (n < 10 ? "0" : "") + n; }
  function fmt(t) { t = Math.max(0, Math.floor(t)); return Math.floor(t / 60) + ":" + pad2(t % 60); }
  function clockText(minute) { minute = Math.floor(minute); return pad2(Math.floor(minute / 60) % 24) + ":" + pad2(minute % 60); }
  function hash(text) { var h = 2166136261; for (var i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
  function rng(seed) { var a = seed >>> 0; return function () { a = (a + 0x6D2B79F5) >>> 0; var t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  function hexRgb(h) { h = h.replace("#", ""); if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2]; return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)]; }
  function mix(a, b, k) { var x = hexRgb(a), y = hexRgb(b); return "rgb(" + Math.round(lerp(x[0], y[0], k)) + "," + Math.round(lerp(x[1], y[1], k)) + "," + Math.round(lerp(x[2], y[2], k)) + ")"; }
  function smooth(a, b, x) { var k = clamp((x - a) / (b - a), 0, 1); return k * k * (3 - 2 * k); }
  function setVar(node, name, value) { node.style.setProperty(name, String(value)); }
  // Writes a style or text only when it changed: an unchanged write still costs a style recalculation.
  var written = new WeakMap();
  function setStyle(node, prop, value) {
    var seen = written.get(node); if (!seen) { seen = {}; written.set(node, seen); }
    if (seen[prop] !== value) { seen[prop] = value; node.style[prop] = value; }
  }
  function setText(node, value) { if (node.textContent !== value) node.textContent = value; }
  function progress(item, t) { if (!item) return 1; return item.d > 0 ? clamp((t - item.t) / item.d, 0, 1) : (t >= item.t ? 1 : 0); }

  var LABELS = { files: "Files", browser: "Browser", editor: "Code", terminal: "Terminal", chat: "Crew chat", settings: "Settings", dashboard: "Lifecycle" };
  var BADGE = { files: "#5aa8ff", browser: "#46d1c2", editor: "#6d6bff", terminal: "#3b4252", chat: "#ff8fb4", settings: "#a7b0c2", dashboard: "#ffc46b" };
  var PHASES = { "discovery": "#5b6b8c", "prototype": "#6d8fd6", "MVP": "#7cc4ff", "beta": "#6be0d0", "1.0 release": "#a8e6a1", "scale": "#ffd66b", "maintenance": "#a7b0c2",
    "concept study": "#8a6d5b", "prototype boards": "#c98a5a", "pilot run": "#ffb86b", "certification": "#ff8f8f", "production ramp": "#f49ac2", "sustaining": "#c3a6ff",
    "internal tools": "#4f5d78", "beta support": "#6fa8b8", "launch and on-call": "#ffc46b", "fleet operations": "#8fdc8a" };
  function phaseColor(name) { return PHASES[name] || ("hsl(" + (hash(str(name)) % 360) + ",45%,62%)"); }
  var SPEEDS = [1, 10, 60, 300];
  var SKY = [ // story minute, sky top, middle, low, sun colour, room light (1 bright .. 0 dark)
    [450, "#6f8fc4", "#c9b8c8", "#f4c9a0", "#ffe3b0", 0.78], [540, "#6fa6df", "#a9cdee", "#f2dcc0", "#fff3d6", 0.92],
    [720, "#5a9be0", "#9cc7ef", "#dcecf7", "#ffffff", 1.0], [900, "#6a9fd8", "#a9c9e8", "#f0dcc0", "#fff0d0", 0.95],
    [1000, "#5b7fb8", "#d9a77f", "#f5b36b", "#ffcf8a", 0.78], [1060, "#3b4f86", "#b86f6a", "#f08a4b", "#ff9a5a", 0.58],
    [1100, "#1f2b55", "#5b4a78", "#c46a52", "#ff7a4a", 0.42], [1140, "#121a38", "#2a3262", "#5e4566", "#ff6a40", 0.3]];

  // ------------------------------------------------------------------------------------ loading

  // The console's key: the console, the Studio and the Theater share one token per tab (review of fb898c3: a key
  // of its own left the Theater without a token when opened from the console's navigation).
  var TOKEN_KEY = "voice-os-console-token";
  var params = new URLSearchParams(location.search);
  var token = "";
  try {
    if (params.get("t")) { sessionStorage.setItem(TOKEN_KEY, params.get("t")); }
    token = sessionStorage.getItem(TOKEN_KEY) || "";
    if (params.get("t")) { params.delete("t"); history.replaceState(null, "", location.pathname + (params.toString() ? "?" + params : "") + location.hash); }
  } catch (err) { token = params.get("t") || ""; }
  var embeddedNode = $("episode-data");
  var EMBEDDED = null;
  if (embeddedNode) { try { EMBEDDED = JSON.parse(embeddedNode.textContent); } catch (err) { EMBEDDED = null; } }
  var API = !embeddedNode && location.protocol !== "file:";

  function api(route, query) {
    var qs = new URLSearchParams(query || {}).toString();
    return fetch("/api/theater/" + route + (qs ? "?" + qs : ""), { headers: { "X-Console-Token": token }, credentials: "same-origin" })
      .then(function (r) { return r.json().then(function (body) { if (!r.ok) throw new Error(str(body.error) || ("HTTP " + r.status)); return body; }); });
  }

  // ------------------------------------------------------------------------------------ state

  var EP = null, EVENTS = [], SCENES = [], DURATION = 3600;
  var S = null, cursor = 0, T = 0, playing = false, speed = 1, captionsOn = true, cameraMode = "cinematic";
  var instantFrames = 0; // frames drawn without transitions after a seek, so a jump does not animate

  function freshState() {
    return {
      awake: false, endT: null, order: [], win: {}, rev: 0,
      pointer: { fx: 640, fy: 420, x: 640, y: 420, t: 0, d: 0 }, click: null, hit: null, toasts: [],
      files: { rev: 0, tree: [], expanded: {}, folder: null, items: [], selected: "", preview: null },
      browser: { rev: 0, tabs: [], active: "", scroll: {}, hl: {}, typing: null },
      editor: { rev: 0, tabs: [], active: "", files: {}, panel: "explorer", cursor: null, typing: null, replace: null, exts: [], ext: null,
        extValues: {}, settings: [], values: {}, changes: [], staged: false, message: null, commit: null },
      terminal: { rev: 0, lines: [], run: null, out: null },
      chat: { rev: 0, channel: "", members: [], msgs: [], typing: null, compose: null },
      settings: { rev: 0, pane: "", controls: [], values: { brightness: 82, warmth: 35, night_light: false, focus: false }, anim: null },
      dash: { rev: 0, view: "plan", hl: null, track: null }
    };
  }

  function addTab(list, id, kind) { if (!list.some(function (tab) { return tab.id === id; })) list.push({ id: id, kind: kind }); }

  function apply(st, e) {
    var key = e.app + "/" + e.action, f, lines, i;
    switch (key) {
      case "os/wake": st.awake = true; break;
      case "os/pointer": case "os/click":
        st.pointer = { fx: st.pointer.x, fy: st.pointer.y, x: +e.x || 0, y: +e.y || 0, t: e.t, d: e.d || 0 };
        if (key === "os/click") {
          st.click = { x: +e.x || 0, y: +e.y || 0, t: e.t + (e.d || 0) };
          if (str(e.target).indexOf("dock:") === 0) st.hit = { app: str(e.target).slice(5), t: e.t + (e.d || 0) };
        }
        break;
      case "os/open": st.win[e.target] = { rect: (e.rect || [100, 60, 800, 500]).slice(), openT: e.t };
        st.order = st.order.filter(function (a) { return a !== e.target; }).concat([e.target]); st.rev++; break;
      case "os/focus": st.order = st.order.filter(function (a) { return a !== e.target; }).concat([e.target]); st.rev++; break;
      case "os/move": if (st.win[e.target]) { st.win[e.target].rect = (e.rect || st.win[e.target].rect).slice(); st.rev++; } break;
      case "os/close": delete st.win[e.target]; st.order = st.order.filter(function (a) { return a !== e.target; }); st.rev++; break;
      case "os/notify": st.toasts.push({ t: e.t, title: str(e.target), text: str(e.text || e.caption) }); if (st.toasts.length > 6) st.toasts.shift(); break;
      case "os/end": st.endT = e.t; break;

      case "files/expand": {
        var folder = str(e.target), parent = -1;
        for (i = 0; i < st.files.tree.length; i++) if (st.files.tree[i].path === folder) { parent = i; break; }
        if (!st.files.expanded[folder] && (parent >= 0 || folder === "")) {
          var depth = parent >= 0 ? st.files.tree[parent].depth + 1 : 0;
          var rows = (e.items || []).map(function (name) { return { path: folder ? folder + "/" + name : str(name), name: str(name), depth: depth }; });
          Array.prototype.splice.apply(st.files.tree, [parent >= 0 ? parent + 1 : 0, 0].concat(rows));
          st.files.expanded[folder] = true;
        }
        st.files.rev++; break;
      }
      case "files/go": st.files.folder = str(e.target); st.files.items = e.items || []; st.files.selected = ""; st.files.preview = null; st.files.rev++; break;
      case "files/select": st.files.selected = str(e.target); st.files.rev++; break;
      case "files/preview": st.files.preview = { path: str(e.target), lines: e.lines || [] }; st.files.rev++; break;

      case "browser/address": st.browser.typing = { text: str(e.text), t: e.t, d: e.d || 0 }; st.browser.rev++; break;
      case "browser/tab_open": st.browser.tabs.push({ id: str(e.target), page: e.page || { title: "", address: "", blocks: [] } });
        st.browser.active = str(e.target); st.browser.typing = null; st.browser.scroll[e.target] = 0; st.browser.rev++; break;
      case "browser/tab_switch": st.browser.active = str(e.target); st.browser.rev++; break;
      case "browser/scroll": st.browser.scroll[e.target] = +e.value || 0; st.browser.rev++; break;
      case "browser/highlight": st.browser.hl[e.target] = +e.value || 0; st.browser.scroll[e.target] = +e.value || 0; st.browser.rev++; break;

      case "editor/open_file":
        st.editor.files[e.target] = { lines: (e.lines || [""]).slice(), language: str(e.language), source: str(e.source), total: +e.total || 0, dirty: false, typed: {} };
        addTab(st.editor.tabs, str(e.target), "file"); st.editor.active = str(e.target); st.editor.cursor = { path: str(e.target), line: 1 }; st.editor.rev++; break;
      case "editor/tab_switch": addTab(st.editor.tabs, str(e.target), "file"); st.editor.active = str(e.target);
        if (st.editor.files[e.target]) st.editor.cursor = { path: str(e.target), line: (st.editor.cursor && st.editor.cursor.path === e.target) ? st.editor.cursor.line : 1 };
        st.editor.rev++; break;
      case "editor/goto": if (st.editor.files[e.target]) { st.editor.active = str(e.target); st.editor.cursor = { path: str(e.target), line: +e.line || 1 }; } st.editor.rev++; break;
      case "editor/type": case "editor/insert":
        f = st.editor.files[e.target];
        if (f) {
          lines = key === "editor/type" ? str(e.text).split("\n") : (e.lines || []).map(str);
          var at = clamp(+e.line || 0, 0, f.lines.length);
          Array.prototype.splice.apply(f.lines, [at, 0].concat(lines));
          var typed = {}; for (var k in f.typed) if (Object.prototype.hasOwnProperty.call(f.typed, k)) typed[+k >= at ? +k + lines.length : +k] = 1;
          for (i = 0; i < lines.length; i++) typed[at + i] = 1;
          f.typed = typed; f.dirty = f.dirty || key === "editor/type";
          st.editor.active = str(e.target);
          st.editor.cursor = { path: str(e.target), line: at + lines.length };
          st.editor.typing = key === "editor/type" ? { path: str(e.target), at: at, count: lines.length, text: str(e.text), t: e.t, d: e.d || 0 } : null;
        }
        st.editor.rev++; break;
      case "editor/replace":
        f = st.editor.files[e.target];
        if (f && e.line >= 1 && e.line <= f.lines.length) { f.lines[e.line - 1] = str(e.text); f.dirty = true; f.typed[e.line - 1] = 1;
          st.editor.replace = { path: str(e.target), line: +e.line, old: str(e.old), text: str(e.text), t: e.t, d: e.d || 0 }; st.editor.cursor = { path: str(e.target), line: +e.line }; }
        st.editor.rev++; break;
      case "editor/save": if (st.editor.files[e.target]) st.editor.files[e.target].dirty = false; st.editor.rev++; break;
      case "editor/panel": st.editor.panel = str(e.value); st.editor.rev++; break;
      case "editor/ext_list": st.editor.exts = e.items || []; st.editor.rev++; break;
      case "editor/ext_open": st.editor.ext = e.detail || null; addTab(st.editor.tabs, "@ext:" + str(e.target), "ext"); st.editor.active = "@ext:" + str(e.target); st.editor.rev++; break;
      case "editor/ext_setting": st.editor.extValues[str(e.key)] = e.value; st.editor.rev++; break;
      case "editor/settings_open": st.editor.settings = e.items || []; addTab(st.editor.tabs, "@settings", "settings"); st.editor.active = "@settings"; st.editor.rev++; break;
      case "editor/setting": st.editor.values[str(e.key)] = e.value; st.editor.rev++; break;
      case "editor/changes": st.editor.changes = e.items || []; st.editor.staged = false; st.editor.commit = null; st.editor.message = null; st.editor.rev++; break;
      case "editor/stage": st.editor.staged = true; st.editor.rev++; break;
      case "editor/commit_message": st.editor.message = { text: str(e.text), t: e.t, d: e.d || 0 }; st.editor.rev++; break;
      case "editor/commit": st.editor.commit = { hash: str(e.value), text: str(e.text), parent: str(e.parent), t: e.t };
        for (var p in st.editor.files) if (Object.prototype.hasOwnProperty.call(st.editor.files, p)) st.editor.files[p].dirty = false;
        st.editor.rev++; break;

      case "terminal/run": st.terminal.lines.push({ kind: "cmd", text: str(e.text) }); st.terminal.run = { index: st.terminal.lines.length - 1, text: str(e.text), t: e.t, d: e.d || 0 }; st.terminal.out = null; st.terminal.rev++; break;
      case "terminal/output": {
        var start = st.terminal.lines.length;
        (e.lines || []).forEach(function (line) { st.terminal.lines.push({ kind: "out", text: str(line) }); });
        st.terminal.out = { start: start, count: (e.lines || []).length, t: e.t, d: e.d || 0 };
        if (st.terminal.lines.length > 400) { var cut = st.terminal.lines.length - 400; st.terminal.lines.splice(0, cut); st.terminal.out.start -= cut; if (st.terminal.run) st.terminal.run.index -= cut; }
        st.terminal.rev++; break;
      }
      case "chat/channel": st.chat.channel = str(e.target); st.chat.members = e.items || []; st.chat.rev++; break;
      case "chat/typing": st.chat.typing = { who: str(e.source), t: e.t, d: e.d || 0 }; st.chat.rev++; break;
      case "chat/message": st.chat.msgs.push({ who: str(e.source), text: str(e.text), t: e.t }); st.chat.typing = null; st.chat.rev++; break;
      case "chat/compose": st.chat.compose = { text: str(e.text), t: e.t, d: e.d || 0 }; st.chat.rev++; break;
      case "chat/send": st.chat.msgs.push({ who: str(e.source), text: str(e.text), t: e.t, me: true }); st.chat.compose = null; st.chat.rev++; break;

      case "settings/pane": st.settings.pane = str(e.target); st.settings.controls = e.items || [];
        st.settings.controls.forEach(function (c) { if (!(c.key in st.settings.values)) st.settings.values[c.key] = c.value; }); st.settings.anim = null; st.settings.rev++; break;
      case "settings/set": st.settings.anim = { key: str(e.key), from: st.settings.values[e.key], to: e.value, t: e.t, d: e.d || 0 }; st.settings.values[str(e.key)] = e.value; st.settings.rev++; break;

      case "dashboard/view": st.dash.view = str(e.value); st.dash.rev++; break;
      case "dashboard/highlight": st.dash.hl = +e.value || null; st.dash.track = e.track ? str(e.track) : null; st.dash.rev++; break;
      default: break;
    }
  }

  // ------------------------------------------------------------------------------------ the clock

  function eventAt(t) { // index of the last event with event.t <= t, or -1
    var lo = 0, hi = EVENTS.length - 1, found = -1;
    while (lo <= hi) { var mid = (lo + hi) >> 1; if (EVENTS[mid].t <= t) { found = mid; lo = mid + 1; } else hi = mid - 1; }
    return found;
  }
  function sceneAt(t) { var found = null; for (var i = 0; i < SCENES.length; i++) if (SCENES[i].t <= t) found = SCENES[i]; return found; }

  function seek(t) {
    t = clamp(t, 0, DURATION);
    if (!S || t < T) { S = freshState(); cursor = 0; }
    while (cursor < EVENTS.length && EVENTS[cursor].t <= t) apply(S, EVENTS[cursor++]);
    T = t; instantFrames = 2; snapCamera = true;
  }
  function advance(t) {
    t = clamp(t, 0, DURATION);
    while (cursor < EVENTS.length && EVENTS[cursor].t <= t) apply(S, EVENTS[cursor++]);
    T = t;
  }

  // ------------------------------------------------------------------------------------ room

  var stage = $("stage"), camera = $("camera"), screenHost = $("screen-host"), screen = $("screen");
  var room = document.documentElement;
  var lastSky = -1, stageW = 1600, stageH = 900, camNow = { s: 1, x: 800, y: 450 }, snapCamera = true, mouse = { x: 0, y: 0 };
  var MONITOR = { x: 954, y: 335 };

  function storyMinute(t) { var c = (EP && EP.clock) || { start: 510, end: 1110 }; return lerp(+c.start || 510, +c.end || 1110, clamp(t / DURATION, 0, 1)); }

  function updateSky(minute) {
    if (Math.abs(minute - lastSky) < 0.5) return;
    lastSky = minute;
    var a = SKY[0], b = SKY[SKY.length - 1], i;
    for (i = 0; i < SKY.length - 1; i++) if (minute >= SKY[i][0] && minute <= SKY[i + 1][0]) { a = SKY[i]; b = SKY[i + 1]; break; }
    if (minute < SKY[0][0]) { a = b = SKY[0]; } else if (minute > SKY[SKY.length - 1][0]) { a = b = SKY[SKY.length - 1]; }
    var k = a === b ? 0 : (minute - a[0]) / (b[0] - a[0]);
    setVar(room, "--sky-top", mix(a[1], b[1], k)); setVar(room, "--sky-mid", mix(a[2], b[2], k));
    setVar(room, "--sky-low", mix(a[3], b[3], k)); setVar(room, "--sun", mix(a[4], b[4], k));
    var light = lerp(a[5], b[5], k);
    var day = clamp((minute - 420) / (1150 - 420), 0, 1);
    setVar(room, "--sun-x", (12 + day * 76).toFixed(1) + "%");
    setVar(room, "--sun-y", (78 - Math.sin(day * Math.PI) * 62 + Math.max(0, day - 0.82) * 120).toFixed(1) + "%");
    setVar(room, "--dim", (1 - light).toFixed(3));
    setVar(room, "--lamp", smooth(1000, 1050, minute).toFixed(3));
    setVar(room, "--lights", smooth(990, 1100, minute).toFixed(3));
    setVar(room, "--glow", (0.25 + (1 - light) * 0.9).toFixed(3));
    setVar(room, "--shaft-x", (-40 + day * 120).toFixed(1) + "%");
    setVar(room, "--shaft-o", (0.5 * light * (1 - smooth(1030, 1090, minute))).toFixed(3));
  }

  function cameraTarget(t) {
    if (cameraMode === "room") return { s: 1, x: 800, y: 450 };
    if (cameraMode === "screen") return { s: 1.56, x: MONITOR.x, y: MONITOR.y };
    if (speed >= 60) return { s: 1.3, x: 900, y: 360 };
    var scene = sceneAt(t);
    if (!scene || t < 6) return { s: 1, x: 800, y: 450 };
    var into = t - scene.t, kind = scene.kind;
    if (kind === "arrival" || kind === "wrapup") return { s: 1.04, x: 790, y: 440 };
    if (into < 5) return { s: 1.12, x: 860, y: 400 };
    if (kind === "chat" || kind === "system_settings" || kind === "dashboard") return { s: 1.22, x: 900, y: 370 };
    var drift = Math.sin((t - scene.t) / 40) * 12;
    return { s: 1.4, x: MONITOR.x - 30 + drift, y: MONITOR.y + 22 };
  }

  function updateCamera(t, dt) {
    var target = cameraTarget(t);
    var k = snapCamera ? 1 : 1 - Math.exp(-dt * 1.6);
    snapCamera = false;
    camNow.s = lerp(camNow.s, target.s, k); camNow.x = lerp(camNow.x, target.x, k); camNow.y = lerp(camNow.y, target.y, k);
    var unit = stageW / 1600;
    var tx = (800 - camNow.s * camNow.x) * unit, ty = (450 - camNow.s * camNow.y) * unit;
    setStyle(camera, "transform", "translate(" + tx.toFixed(1) + "px," + ty.toFixed(1) + "px) scale(" + camNow.s.toFixed(4) + ")");
    var breathe = Math.sin(t / 23) * 2;
    setStyle($("layer-far"), "transform", "translate(" + (mouse.x * -5 + breathe).toFixed(1) + "px," + (mouse.y * -3).toFixed(1) + "px)");
    setStyle($("layer-near"), "transform", "translate(" + (mouse.x * 9 - breathe).toFixed(1) + "px," + (mouse.y * 6).toFixed(1) + "px)");
  }

  function resize() {
    stageW = stage.clientWidth || 1600; stageH = stage.clientHeight || 900;
    var hostW = screenHost.offsetWidth || 640; // layout width: the camera's transform is not in it
    setVar(screen, "--screen-scale", (hostW / 1280).toFixed(5));
    snapCamera = true;
  }

  function buildCity() {
    var city = $("city"); clear(city);
    var company = (EP && EP.company) || {};
    var style = str(company.office && company.office.skyline) || "towers";
    var random = rng(hash(str(company.slug) + "|" + style));
    var W = 430, H = 500, groundY = style === "harbor" || style === "river" ? 430 : 470;
    if (style === "mountains") {
      city.appendChild(svg("path", { "class": "mount", d: "M0 330 L70 250 L120 290 L190 200 L260 280 L320 230 L430 300 L430 500 L0 500 Z" }));
    }
    if (style === "hills") city.appendChild(svg("path", { "class": "hill", d: "M0 420 Q120 360 230 400 T430 380 L430 500 L0 500 Z" }));
    var rows = [["b3", 0.55, 120, 260], ["b2", 0.75, 90, 230], ["b", 1, 60, 200]];
    var windows = 0;
    rows.forEach(function (row, depth) {
      var x = -10;
      while (x < W) {
        var w = 22 + Math.floor(random() * (style === "towers" ? 34 : 46));
        var tall = style === "towers" ? 1.35 : 1;
        var h = (row[2] + random() * row[3]) * row[1] * tall;
        var hillLift = style === "hills" ? 40 * Math.sin((x / W) * Math.PI) : 0;
        var y = groundY - h - hillLift - depth * 4;
        city.appendChild(svg("rect", { "class": row[0], x: x, y: y, width: w, height: groundY - y + 40 }));
        if (random() < 0.18 && depth > 0) {
          city.appendChild(svg("rect", { "class": row[0], x: x + w / 2 - 1.5, y: y - 26, width: 3, height: 28 }));
          city.appendChild(svg("circle", { "class": "beacon", cx: x + w / 2, cy: y - 27, r: 2.2 }));
        }
        if (depth > 0 && windows < 620) {
          for (var wy = y + 8; wy < groundY - 6 && windows < 620; wy += 11) {
            for (var wx = x + 4; wx < x + w - 5; wx += 7) {
              var roll = random();
              if (roll < 0.42) { city.appendChild(svg("rect", { "class": roll < 0.27 ? "lit" : "day", x: wx, y: wy, width: 3.4, height: 5 })); windows++; }
            }
          }
        }
        x += w + 2 + Math.floor(random() * 6);
      }
    });
    if (style === "harbor" || style === "river") {
      city.appendChild(svg("rect", { "class": "water", x: 0, y: groundY, width: W, height: H - groundY }));
      for (var r = 0; r < 26; r++) city.appendChild(svg("rect", { "class": "lit", x: random() * W, y: groundY + 6 + random() * (H - groundY - 10), width: 8 + random() * 16, height: 1.4 }));
      if (style === "river") {
        city.appendChild(svg("path", { "class": "b2", d: "M0 " + (groundY - 10) + " Q215 " + (groundY - 60) + " 430 " + (groundY - 10) + " L430 " + (groundY - 4) + " Q215 " + (groundY - 52) + " 0 " + (groundY - 4) + " Z" }));
      }
    }
    if (style === "bridges") {
      city.appendChild(svg("rect", { "class": "b2", x: 60, y: 300, width: 8, height: 180 }));
      city.appendChild(svg("rect", { "class": "b2", x: 330, y: 300, width: 8, height: 180 }));
      city.appendChild(svg("path", { "class": "b2", d: "M0 420 Q64 300 64 300 Q200 420 334 300 Q430 420 430 420 L430 424 Q334 306 334 306 Q200 426 64 306 Q0 424 0 424 Z" }));
      city.appendChild(svg("rect", { "class": "b", x: 0, y: 420, width: W, height: 8 }));
    }
  }

  // ------------------------------------------------------------------------------------ the movie OS

  var V = { windows: {}, rev: -1, apps: {}, dock: {}, toastKey: "", clockKey: "", sleepKey: "" };
  var M = {};

  function metrics() { return (EP && EP.screen && EP.screen.metrics) || {}; }

  function buildDock() {
    var dock = $("os-dock"); clear(dock); V.dock = {};
    var apps = (EP && EP.screen && EP.screen.dock) || ["files", "browser", "editor", "terminal", "chat", "settings", "dashboard"];
    var icon = M.dock_icon || 46, gap = M.dock_gap || 14;
    var total = apps.length * icon + (apps.length - 1) * gap;
    var left = (1280 - total) / 2;
    dock.style.left = (left - 10) + "px"; dock.style.width = (total + 20) + "px";
    apps.forEach(function (app, i) {
      var node = el("div", "os-icon"); node.setAttribute("data-app", app); node.title = LABELS[app] || app;
      node.style.left = (10 + i * (icon + gap)) + "px";
      node.appendChild(el("span", "os-glyph"));
      dock.appendChild(node); V.dock[app] = node;
    });
  }

  function dockCenter(app) {
    var apps = (EP && EP.screen && EP.screen.dock) || [];
    var icon = M.dock_icon || 46, gap = M.dock_gap || 14, total = apps.length * icon + (apps.length - 1) * gap;
    var i = Math.max(0, apps.indexOf(app));
    return [(1280 - total) / 2 + icon / 2 + i * (icon + gap), (M.dock_y || 742) + icon / 2];
  }

  function makeWindow(app) {
    var node = el("div", "win"); node.setAttribute("data-app", app);
    var title = el("div", "win-title"); var badge = el("span", "win-badge"); badge.style.background = BADGE[app] || "#888";
    var text = el("span", "win-title-text", LABELS[app] || app); var ctl = el("span", "win-ctl");
    ctl.appendChild(el("span", "", "–")); ctl.appendChild(el("span", "", "×"));
    title.appendChild(badge); title.appendChild(text); title.appendChild(ctl);
    var body = el("div", "win-body");
    node.appendChild(title); node.appendChild(body);
    $("os-windows").appendChild(node);
    var view = { node: node, title: text, body: body, app: app, rev: -1, key: "", rect: null };
    V.apps[app] = view;
    BUILD[app](view);
    return view;
  }

  function placeWindow(view, rect, entering, instant) {
    var w = rect[2], h = rect[3];
    if (!view.rect || view.rect[2] !== w || view.rect[3] !== h) { view.node.style.width = w + "px"; view.node.style.height = h + "px"; }
    view.rect = rect.slice();
    var final = "translate(" + rect[0] + "px," + rect[1] + "px) scale(1)";
    if (entering && !instant) {
      var c = dockCenter(view.app);
      view.node.style.transition = "none";
      view.node.style.transform = "translate(" + (c[0] - w * 0.1) + "px," + (c[1] - h * 0.1) + "px) scale(.2)";
      void view.node.offsetWidth; // one forced style flush, only when a window opens
      view.node.style.transition = "";
      view.node.classList.add("shown");
      view.node.style.transform = final;
    } else {
      view.node.classList.add("shown");
      view.node.style.transform = final;
    }
  }

  function closeWindow(app, instant) {
    var view = V.apps[app]; if (!view) return;
    delete V.apps[app];
    if (instant) { view.node.remove(); return; }
    var c = dockCenter(app);
    view.node.classList.remove("shown");
    view.node.style.transform = "translate(" + (c[0] - view.rect[2] * 0.1) + "px," + (c[1] - view.rect[3] * 0.1) + "px) scale(.2)";
    setTimeout(function () { view.node.remove(); }, 420);
  }

  function renderWindows(instant) {
    if (V.rev === S.rev && !instant) return;
    V.rev = S.rev;
    Object.keys(V.apps).forEach(function (app) { if (!S.win[app]) closeWindow(app, instant); });
    S.order.forEach(function (app, z) {
      var view = V.apps[app], entering = false;
      if (!view) { view = makeWindow(app); entering = true; }
      view.node.style.zIndex = String(10 + z);
      view.node.classList.toggle("focused", z === S.order.length - 1);
      var rect = S.win[app].rect;
      if (entering || !view.rect || view.rect.join() !== rect.join()) placeWindow(view, rect, entering, instant);
    });
    Object.keys(V.dock).forEach(function (app) { V.dock[app].classList.toggle("open", !!S.win[app]); });
  }

  // ---- files

  function fileIcon(name) { var node = el("span", "fm-file"); var ext = str(name).split(".").pop(); if (["py", "md", "js", "json"].indexOf(ext) >= 0) node.classList.add(ext); return node; }

  var BUILD = {}, UPDATE = {};
  BUILD.files = function (v) {
    v.path = el("div", "fm-path"); v.tree = el("div", "fm-tree"); v.list = el("div", "fm-list"); v.preview = el("div", "fm-preview");
    v.previewName = el("div", "fm-preview-name"); v.previewPre = el("pre"); v.preview.appendChild(v.previewName); v.preview.appendChild(v.previewPre);
    v.body.appendChild(v.path); v.body.appendChild(v.tree); v.body.appendChild(v.list); v.body.appendChild(v.preview);
  };
  UPDATE.files = function (v) {
    var st = S.files;
    if (v.rev === st.rev) return; v.rev = st.rev;
    var project = (EP.project && EP.project.name) || "project";
    v.title.textContent = project + " — " + (st.folder ? st.folder : "Files");
    clear(v.path);
    v.path.appendChild(el("span", "fm-crumb", project));
    str(st.folder).split("/").filter(Boolean).forEach(function (part) { v.path.appendChild(el("span", "", "›")); v.path.appendChild(el("span", "fm-crumb", part)); });
    clear(v.tree);
    st.tree.slice(0, 22).forEach(function (row) {
      var node = el("div", "fm-row" + (row.path === st.folder ? " on" : ""));
      node.style.paddingLeft = (12 + row.depth * (M.files_indent || 14)) + "px";
      node.appendChild(el("span", "fm-caret", st.expanded[row.path] ? "▾" : "▸"));
      node.appendChild(el("span", "fm-folder")); node.appendChild(el("span", "", row.name));
      v.tree.appendChild(node);
    });
    clear(v.list);
    var head = el("div", "fm-head"); head.appendChild(el("span", "", "Name")); head.appendChild(el("span", "", "Kind")); v.list.appendChild(head);
    st.items.forEach(function (item) {
      var path = st.folder ? st.folder + "/" + str(item.name) : str(item.name);
      var row = el("div", "fm-item" + (path === st.selected ? " on" : ""));
      var name = el("span"); name.appendChild(item.kind === "dir" ? el("span", "fm-folder") : item.kind === "more" ? el("span", "fm-more") : fileIcon(item.name));
      name.appendChild(el("span", "", item.kind === "more" ? "… " + str(item.name) : str(item.name)));
      row.appendChild(name); row.appendChild(el("span", "k", item.kind === "dir" ? "Folder" : item.kind === "more" ? "" : (str(item.name).split(".").pop() || "file").toUpperCase()));
      v.list.appendChild(row);
    });
    v.preview.classList.toggle("on", !!st.preview);
    if (st.preview) { v.previewName.textContent = base(st.preview.path); v.previewPre.textContent = st.preview.lines.map(str).join("\n"); }
  };

  // ---- browser

  BUILD.browser = function (v) {
    v.tabs = el("div", "br-tabs"); v.address = el("div", "br-address"); v.field = el("div", "br-field");
    v.field.appendChild(el("span", "br-lock")); v.addressText = el("span", ""); v.field.appendChild(v.addressText); v.address.appendChild(v.field);
    v.page = el("div", "br-page"); v.pages = {};
    v.body.appendChild(v.tabs); v.body.appendChild(v.address); v.body.appendChild(v.page);
  };
  function buildPage(page) {
    var content = el("div", "br-content");
    if (page.kind === "issue") content.appendChild(el("div", "br-chrome-issue", "Issue"));
    (page.blocks || []).forEach(function (block) {
      var kind = ["h1", "h2", "p", "li", "kv", "code"].indexOf(block.k) >= 0 ? block.k : "p";
      var node = el("div", kind, block.s); content.appendChild(node);
      if (kind === "code") content.appendChild(el("br"));
    });
    return content;
  }
  UPDATE.browser = function (v, t) {
    var st = S.browser;
    var typing = st.typing && t < st.typing.t + st.typing.d + 0.4 ? st.typing : null;
    var chars = typing ? Math.floor(typing.text.length * progress(typing, t)) : -1;
    var key = st.rev + "|" + chars;
    if (v.key === key) return;
    var structural = v.rev !== st.rev; v.key = key; v.rev = st.rev;
    var active = st.tabs.filter(function (tab) { return tab.id === st.active; })[0];
    if (typing) v.addressText.textContent = typing.text.slice(0, chars);
    else v.addressText.textContent = active ? str(active.page.address) : "";
    if (!structural) return;
    v.title.textContent = active ? str(active.page.title) : "Browser";
    clear(v.tabs);
    var tw = M.tab_w || 176;
    st.tabs.forEach(function (tab, i) {
      var node = el("div", "br-tab" + (tab.id === st.active ? " on" : "")); node.style.left = (8 + i * (tw + 4)) + "px";
      var dot = el("i"); dot.style.background = { issue: "#ffb86b", doc: "#7cc4ff", docs: "#c3a6ff", dashboard: "#a8e6a1", search: "#f49ac2" }[tab.page.kind] || "#8d97ab";
      node.appendChild(dot); node.appendChild(el("b", "", tab.page.title)); node.appendChild(el("span", "", "×"));
      v.tabs.appendChild(node);
    });
    var plus = el("div", "br-new", "+"); plus.style.left = (8 + st.tabs.length * (tw + 4) + 6) + "px"; v.tabs.appendChild(plus);
    Object.keys(v.pages).forEach(function (id) { v.pages[id].style.display = id === st.active ? "" : "none"; });
    if (active) {
      var content = v.pages[active.id];
      if (!content) { content = buildPage(active.page); v.pages[active.id] = content; v.page.appendChild(content); }
      content.style.display = "";
      v.page.classList.toggle("dark", active.page.kind === "dashboard");
      var hl = st.hl[active.id];
      Array.prototype.forEach.call(content.querySelectorAll(".h1,.h2,.p,.li,.kv,.code"), function (node, i) { node.classList.toggle("hl", hl === i); });
      var index = st.scroll[active.id] || 0;
      content.style.transform = "translateY(" + (-Math.max(0, index - 6) * 30) + "px)";
    }
  };

  // ---- editor

  var KEYWORDS = /^(def|class|return|if|elif|else|for|while|in|not|and|or|import|from|as|with|try|except|finally|raise|pass|None|True|False|lambda|yield|async|await|is|function|const|let|var|export|null|new|this|typeof|of)$/;
  var PY_TOKENS = /(#.*$)|("""[^]*?"""|"(?:[^"\\]|\\.)*"?|'(?:[^'\\]|\\.)*'?)|(@[\w.]+)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_]\w*)/g;
  var JS_TOKENS = /(\/\/.*$)|("(?:[^"\\]|\\.)*"?|'(?:[^'\\]|\\.)*'?|`[^`]*`?)|(@[\w.]+)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_$][\w$]*)/g;
  function highlight(line, language, into) {
    if (language === "markdown") {
      var cls = /^#/.test(line) ? "tk-h" : /^\s*[-*] /.test(line) ? "tk-a" : "";
      into.appendChild(cls ? el("span", cls, line) : document.createTextNode(line)); return;
    }
    if (language !== "python" && language !== "javascript" && language !== "typescript") { into.appendChild(document.createTextNode(line)); return; }
    var re = language === "python" ? PY_TOKENS : JS_TOKENS;
    re.lastIndex = 0;
    var last = 0, m, afterDef = false;
    while ((m = re.exec(line)) !== null) {
      if (m.index > last) into.appendChild(document.createTextNode(line.slice(last, m.index)));
      var cls2 = "";
      if (m[1]) cls2 = "tk-c";
      else if (m[2]) cls2 = "tk-s"; else if (m[3]) cls2 = "tk-a"; else if (m[4]) cls2 = "tk-n";
      else if (m[5]) { if (afterDef) { cls2 = "tk-d"; afterDef = false; } else if (KEYWORDS.test(m[5])) { cls2 = "tk-k"; afterDef = m[5] === "def" || m[5] === "class" || m[5] === "function"; } }
      into.appendChild(cls2 ? el("span", cls2, m[0]) : document.createTextNode(m[0]));
      last = m.index + m[0].length;
    }
    if (last < line.length) into.appendChild(document.createTextNode(line.slice(last)));
  }

  BUILD.editor = function (v) {
    v.activity = el("div", "ed-activity"); v.acts = {};
    ["explorer", "search", "changes", "extensions"].forEach(function (k, i) { var a = el("div", "ed-act"); a.setAttribute("data-k", k); a.style.top = (22 + i * 44 - 13) + "px"; v.activity.appendChild(a); v.acts[k] = a; });
    var gear = el("div", "ed-act"); gear.setAttribute("data-k", "settings"); gear.style.bottom = "13px"; v.activity.appendChild(gear); v.acts.settings = gear;
    v.side = el("div", "ed-side"); v.sideHead = el("div", "ed-side-head"); v.sideBody = el("div", "ed-side-body"); v.side.appendChild(v.sideHead); v.side.appendChild(v.sideBody);
    v.tabs = el("div", "ed-tabs"); v.area = el("div", "ed-area"); v.status = el("div", "ed-status");
    v.code = el("div", "ed-code"); v.map = el("div", "ed-map"); v.ruler = el("div", "ed-ruler"); v.page = el("div", "ed-page");
    v.area.appendChild(v.ruler); v.area.appendChild(v.code); v.area.appendChild(v.map); v.area.appendChild(v.page);
    [v.activity, v.side, v.tabs, v.area, v.status].forEach(function (n) { v.body.appendChild(n); });
  };

  function displayed(st, path, t) { // the lines as they look at time t (typing and replacing drawn partway), and the caret
    var f = st.files[path]; if (!f) return { lines: [""], caret: null, typed: {} };
    var lines = f.lines, caret = null;
    var ty = st.typing && st.typing.path === path && t < st.typing.t + st.typing.d ? st.typing : null;
    if (ty) {
      var n = Math.floor(ty.text.length * progress(ty, t));
      var part = ty.text.slice(0, n).split("\n");
      lines = lines.slice(0, ty.at).concat(part, lines.slice(ty.at + ty.count));
      caret = { line: ty.at + part.length, col: part[part.length - 1].length };
    }
    var rp = st.replace && st.replace.path === path && t < st.replace.t + st.replace.d ? st.replace : null;
    if (rp && !ty) {
      var k = progress(rp, t), old = rp.old, neu = rp.text, prefix = 0;
      while (prefix < old.length && prefix < neu.length && old[prefix] === neu[prefix]) prefix++;
      var shown = k < 0.5 ? old.slice(0, Math.round(lerp(old.length, prefix, k * 2))) : neu.slice(0, Math.round(lerp(prefix, neu.length, (k - 0.5) * 2)));
      lines = lines.slice(); lines[rp.line - 1] = shown; caret = { line: rp.line, col: shown.length };
    }
    return { lines: lines, caret: caret, typed: f.typed };
  }

  function themeClass(name) { return name === "Paper Day" ? "theme-paper" : name === "Ember Dusk" ? "theme-ember" : ""; }

  function settingControl(type, value) {
    if (type === "boolean") { var t = el("span", "ctl-toggle" + (value ? " on" : "")); return t; }
    return el("span", "ctl-value", value);
  }

  function renderEditorSide(v, st) {
    clear(v.sideBody);
    var panel = st.panel || "explorer";
    Object.keys(v.acts).forEach(function (k) { v.acts[k].classList.toggle("on", k === panel || (k === "settings" && st.active === "@settings")); });
    if (panel === "extensions") {
      v.sideHead.textContent = "Extensions · installed";
      st.exts.forEach(function (x) {
        var row = el("div", "ed-ext" + (st.ext && st.ext.id === x.id ? " on" : "") + (x.enabled ? "" : " off"));
        var icon = el("i"); icon.style.background = "hsl(" + (hash(str(x.id)) % 360) + ",55%,58%)";
        var text = el("div"); text.appendChild(el("b", "", str(x.name) + "  " + str(x.version))); text.appendChild(el("span", "", str(x.publisher) + " · " + str(x.desc)));
        row.appendChild(icon); row.appendChild(text); v.sideBody.appendChild(row);
      });
      return;
    }
    if (panel === "changes") {
      v.sideHead.textContent = "Changes · version control";
      var msg = st.message ? st.message : null, text = st.commit ? st.commit.text : "";
      var box = el("div", "ed-commit-box" + (msg || text ? "" : " empty"));
      box.textContent = st.commit ? text : msg ? msg.text.slice(0, Math.floor(msg.text.length * progress(msg, T))) : "Message (the project's style)";
      v.sideBody.appendChild(box);
      v.sideBody.appendChild(el("div", "ed-commit-btn" + (st.commit ? " done" : ""), st.commit ? "Committed " + st.commit.hash : "Commit"));
      (st.commit ? [] : st.changes).forEach(function (c) {
        var row = el("div", "ed-side-row" + (st.staged ? " on" : ""));
        row.appendChild(fileIcon(c.path)); row.appendChild(el("span", "", base(c.path)));
        row.appendChild(el("span", "badge" + (c["new"] ? " new" : ""), c["new"] ? "new" : "+" + str(c.added)));
        v.sideBody.appendChild(row);
      });
      if (st.commit) { v.sideBody.appendChild(el("div", "ed-side-row", st.commit.hash + "  " + st.commit.text)); v.sideBody.appendChild(el("div", "ed-side-row", "parent " + st.commit.parent)); }
      return;
    }
    if (panel === "search") { v.sideHead.textContent = "Search"; return; }
    v.sideHead.textContent = "Explorer · " + ((EP.project && EP.project.name) || "");
    v.sideBody.appendChild(el("div", "ed-side-row", "Open files"));
    st.tabs.filter(function (tab) { return tab.kind === "file"; }).forEach(function (tab) {
      var row = el("div", "ed-side-row" + (tab.id === st.active ? " on" : "")); row.style.paddingLeft = "24px";
      row.appendChild(fileIcon(tab.id)); row.appendChild(el("span", "", base(tab.id)));
      if (st.files[tab.id] && st.files[tab.id].dirty) row.appendChild(el("span", "badge", "●"));
      v.sideBody.appendChild(row);
    });
    var active = st.files[st.active];
    if (active) {
      v.sideBody.appendChild(el("div", "ed-side-row", "Outline"));
      active.lines.forEach(function (line) {
        var m = /^(\s*)(?:async\s+)?(def|class|function)\s+([A-Za-z_]\w*)/.exec(line);
        if (m && v.sideBody.childNodes.length < 24) { var row = el("div", "ed-side-row", (m[2] === "class" ? "◆ " : "ƒ ") + m[3]); row.style.paddingLeft = (24 + Math.min(m[1].length, 8) * 3) + "px"; v.sideBody.appendChild(row); }
      });
    }
  }

  UPDATE.editor = function (v, t) {
    var st = S.editor;
    var ty = st.typing && t < st.typing.t + st.typing.d + 0.05 ? Math.floor(st.typing.text.length * progress(st.typing, t)) : -1;
    var rp = st.replace && t < st.replace.t + st.replace.d + 0.05 ? Math.floor(progress(st.replace, t) * 40) : -1;
    var msg = st.message && !st.commit && t < st.message.t + st.message.d + 0.05 ? Math.floor(st.message.text.length * progress(st.message, t)) : -1;
    var key = st.rev + "|" + ty + "|" + rp + "|" + msg;
    if (v.key === key) return;
    var structural = v.rev !== st.rev; v.key = key; v.rev = st.rev;
    if (structural || msg >= 0) renderEditorSide(v, st);
    var values = st.values;
    var fontSize = +values["font.size"] || 14;
    setVar(v.area, "--ed-font", (12.5 * fontSize / 14).toFixed(2) + "px");
    v.area.className = "ed-area " + themeClass(str(values.theme));
    v.map.classList.toggle("off", values["overview.map"] === false);
    if (structural) {
      clear(v.tabs);
      var tw = M.editor_tab_w || 160;
      st.tabs.forEach(function (tab, i) {
        var f = st.files[tab.id];
        var name = tab.kind === "settings" ? "Settings" : tab.kind === "ext" ? "Extension: " + str(st.ext && st.ext.name) : base(tab.id);
        var node = el("div", "ed-tab" + (tab.id === st.active ? " on" : "") + (f && f.dirty ? " dirty" : "")); node.style.left = (i * tw) + "px";
        node.appendChild(fileIcon(tab.kind === "file" ? tab.id : "x")); node.appendChild(el("b", "", name)); node.appendChild(el("span", "dot"));
        v.tabs.appendChild(node);
      });
    }
    var activeTab = st.tabs.filter(function (tab) { return tab.id === st.active; })[0];
    var kind = activeTab ? activeTab.kind : "file";
    v.page.style.display = kind === "file" ? "none" : "";
    v.code.style.display = kind === "file" ? "" : "none";
    v.map.style.display = kind === "file" ? "" : "none";
    v.ruler.style.display = kind === "file" ? "" : "none";
    if (kind === "settings" && structural) renderSettingsPage(v, st);
    if (kind === "ext" && structural) renderExtensionPage(v, st);
    var f = st.files[st.active];
    if (kind === "file" && f) {
      var shown = displayed(st, st.active, t);
      var caretLine = shown.caret ? shown.caret.line : (st.cursor && st.cursor.path === st.active ? st.cursor.line : 1);
      var top = Math.max(0, caretLine - 9);
      var rows = Math.ceil(((v.rect ? v.rect[3] : 680) - 30 - 32 - 22 - 8) / 19) + 1;
      clear(v.code);
      for (var i = top; i < Math.min(shown.lines.length, top + rows); i++) {
        var line = el("div", "ed-line" + (i + 1 === caretLine ? " cur" : "") + (shown.typed[i] ? " typed" : ""));
        line.appendChild(el("span", "n", i + 1));
        var src = el("span", "src");
        var textLine = str(shown.lines[i]);
        if (shown.caret && shown.caret.line === i + 1) {
          highlight(textLine.slice(0, shown.caret.col), f.language, src); src.appendChild(el("span", "ed-caret"));
          highlight(textLine.slice(shown.caret.col), f.language, src);
        } else highlight(textLine, f.language, src);
        line.appendChild(src); v.code.appendChild(line);
      }
      if (structural) {
        clear(v.map);
        for (var j = 0; j < Math.min(f.lines.length, 160); j += 2) { var bar = el("i"); bar.style.width = clamp(str(f.lines[j]).length / 1.6, 2, 52) + "px"; v.map.appendChild(bar); }
      }
      v.ruler.style.left = (52 + (+values["ruler.column"] || 100) * 7.5 * fontSize / 14) + "px";
      var col = shown.caret ? shown.caret.col + 1 : 1;
      renderStatus(v, st, f, caretLine, col);
    } else renderStatus(v, st, null, 0, 0);
    v.title.textContent = (kind === "file" ? base(st.active) : kind === "settings" ? "Settings" : "Extension") + " — " + ((EP.project && EP.project.name) || "") + " · Code";
  };

  function renderStatus(v, st, f, line, col) {
    clear(v.status);
    var issue = (EP.focus && EP.focus.issue) ? str(EP.focus.issue).toLowerCase() : "work";
    v.status.appendChild(el("span", "", "⑂ theater/" + issue));
    if (st.commit) v.status.appendChild(el("span", "", "✓ " + st.commit.hash));
    var ext = st.ext ? str(st.ext.name) : "";
    if (ext) v.status.appendChild(el("span", "", ext + " ready"));
    var sp = el("span", "sp", f ? "Ln " + line + ", Col " + col : ""); v.status.appendChild(sp);
    if (f) { v.status.appendChild(el("span", "", "UTF-8")); v.status.appendChild(el("span", "", f.language || "text")); if (f.source) v.status.appendChild(el("span", "", "from " + f.source)); }
  }

  function renderSettingsPage(v, st) {
    clear(v.page);
    v.page.appendChild(el("h3", "", "Settings"));
    v.page.appendChild(el("div", "sub", "Code editor · user settings"));
    st.settings.forEach(function (item) {
      var value = Object.prototype.hasOwnProperty.call(st.values, item.key) ? st.values[item.key] : item.value;
      var row = el("div", "ed-set" + (value !== item.value ? " changed" : ""));
      row.appendChild(el("div", "k", str(item.label) + "  ·  " + str(item.key)));
      var control = el("div", "v"); control.appendChild(settingControl(item.type, value)); row.appendChild(control);
      row.appendChild(el("div", "d", item.desc)); v.page.appendChild(row);
    });
  }

  function renderExtensionPage(v, st) {
    clear(v.page);
    var x = st.ext; if (!x) return;
    v.page.appendChild(el("h3", "", x.name));
    v.page.appendChild(el("div", "sub", str(x.publisher) + " · version " + str(x.version) + " · " + str(x.description)));
    var props = el("dl", "ed-props");
    [["Identifier", x.id], ["Categories", (x.categories || []).join(", ")], ["Activates on", (x.activation || []).join(", ")],
      ["Commands", x.commands], ["Key bindings", x.keybindings], ["Languages", (x.languages || []).join(", ")], ["Views", (x.views || []).join(", ") || "none"]]
      .forEach(function (pair) { props.appendChild(el("dt", "", pair[0])); props.appendChild(el("dd", "", pair[1])); });
    v.page.appendChild(props);
    v.page.appendChild(el("div", "sub", "Settings"));
    (x.settings || []).forEach(function (s) {
      var value = Object.prototype.hasOwnProperty.call(st.extValues, s.key) ? st.extValues[s.key] : s.value;
      var row = el("div", "ed-set" + (value !== s["default"] ? " changed" : ""));
      row.appendChild(el("div", "k", s.key + "  (" + str(s.type) + ", default " + str(s["default"]) + ")"));
      var control = el("div", "v"); control.appendChild(settingControl(s.type, value)); row.appendChild(control);
      row.appendChild(el("div", "d", s.desc)); v.page.appendChild(row);
    });
  }

  // ---- terminal

  BUILD.terminal = function (v) { v.term = el("div", "tm-body"); v.body.appendChild(v.term); };
  function promptText() {
    var persona = (EP.persona && EP.persona.name) || "agent";
    var user = persona.split(" ")[0].toLowerCase().replace(/[^a-z0-9]/g, "") || "agent";
    var host = (str(EP.company && EP.company.slug).split("-")[0] || "desk") + "-ws";
    return [user + "@" + host, "~/" + str(EP.project && EP.project.name).toLowerCase().replace(/[^a-z0-9._-]/g, "")];
  }
  UPDATE.terminal = function (v, t) {
    var st = S.terminal;
    var run = st.run && t < st.run.t + st.run.d + 0.05 ? Math.floor(st.run.text.length * progress(st.run, t)) : -1;
    var out = st.out && t < st.out.t + st.out.d + 0.05 ? Math.floor(st.out.count * progress(st.out, t)) : -1;
    var key = st.rev + "|" + run + "|" + out;
    if (v.key === key) return; v.key = key;
    var pr = promptText();
    v.title.textContent = pr[0] + " — " + pr[1];
    var lines = st.lines.slice();
    if (out >= 0 && st.out) lines = lines.slice(0, st.out.start + out);
    var rows = Math.floor(((v.rect ? v.rect[3] : 300) - 30 - 20) / 18);
    var showPrompt = !(out >= 0 && st.out && out < st.out.count);
    var start = Math.max(0, lines.length + (showPrompt ? 1 : 0) - rows);
    clear(v.term);
    for (var i = start; i < lines.length; i++) {
      var line = lines[i], node = el("div", "tm-line");
      if (line.kind === "cmd") {
        node.appendChild(el("span", "tm-prompt", pr[0])); node.appendChild(el("span", "tm-dim", ":")); node.appendChild(el("span", "tm-path", pr[1])); node.appendChild(el("span", "tm-dim", "$ "));
        var text = run >= 0 && st.run && st.run.index === i ? line.text.slice(0, run) : line.text;
        node.appendChild(document.createTextNode(text));
        if (run >= 0 && st.run && st.run.index === i) node.appendChild(el("span", "tm-cursor"));
      } else {
        var cls = /FAILED|failed|Error|^E /.test(line.text) ? "tm-bad" : /passed|green|clean/.test(line.text) ? "tm-ok" : /^[.F]+\s/.test(line.text) ? "" : "tm-dim";
        node.appendChild(cls ? el("span", cls, line.text) : document.createTextNode(line.text));
      }
      v.term.appendChild(node);
    }
    if (showPrompt && run < 0) {
      var p = el("div", "tm-line"); p.appendChild(el("span", "tm-prompt", pr[0])); p.appendChild(el("span", "tm-dim", ":")); p.appendChild(el("span", "tm-path", pr[1]));
      p.appendChild(el("span", "tm-dim", "$ ")); p.appendChild(el("span", "tm-cursor")); v.term.appendChild(p);
    }
  };

  // ---- chat

  function person(id) { var roster = (EP.company && EP.company.roster) || []; for (var i = 0; i < roster.length; i++) if (roster[i].id === id) return roster[i]; return { name: id, title: "", initials: "?", color: "#8d97ab" }; }
  BUILD.chat = function (v) {
    v.head = el("div", "ch-head"); v.channel = el("b", "", "#"); v.members = el("div", "ch-members"); v.head.appendChild(v.channel); v.head.appendChild(v.members);
    v.list = el("div", "ch-list"); v.typing = el("div", "ch-typing"); v.input = el("div", "ch-input empty", "Message");
    [v.head, v.list, v.typing, v.input].forEach(function (n) { v.body.appendChild(n); });
  };
  UPDATE.chat = function (v, t) {
    var st = S.chat;
    var typing = st.typing && t < st.typing.t + st.typing.d ? st.typing.who : "";
    var compose = st.compose && t >= st.compose.t ? Math.floor(st.compose.text.length * progress(st.compose, t)) : -1;
    var key = st.rev + "|" + typing + "|" + compose;
    if (v.key === key) return;
    var structural = v.rev !== st.rev; v.key = key; v.rev = st.rev;
    v.title.textContent = str(EP.company && EP.company.chat) + " — #" + st.channel;
    if (structural) {
      v.channel.textContent = "#" + st.channel;
      clear(v.members);
      st.members.slice(0, 8).forEach(function (id) { var p = person(id); var dot = el("i"); dot.style.background = color(p.color, "#8d97ab"); dot.title = str(p.name); v.members.appendChild(dot); });
      clear(v.list);
      st.msgs.slice(-7).forEach(function (m) {
        var p = person(m.who); var node = el("div", "ch-msg" + (m.me ? " me" : ""));
        var av = el("div", "ch-av", p.initials); av.style.background = color(p.color, "#8d97ab");
        var right = el("div"); var meta = el("div", "ch-meta"); meta.appendChild(el("b", "", p.name)); meta.appendChild(document.createTextNode(str(p.title) + " · " + clockText(storyMinute(m.t))));
        right.appendChild(meta); right.appendChild(el("div", "ch-text", m.text));
        node.appendChild(av); node.appendChild(right); v.list.appendChild(node);
      });
    }
    v.typing.textContent = typing ? person(typing).name + " is typing…" : "";
    if (compose >= 0 && st.compose) { v.input.classList.remove("empty"); v.input.textContent = st.compose.text.slice(0, compose); v.input.appendChild(el("span", "ed-caret")); }
    else { v.input.classList.add("empty"); v.input.textContent = "Message #" + st.channel; }
  };

  // ---- system settings

  var PANES = [["display", "Display", "#6fd3ff"], ["night_light", "Night light", "#ffb86b"], ["notifications", "Notifications", "#f49ac2"], ["appearance", "Appearance", "#c3a6ff"]];
  BUILD.settings = function (v) { v.side = el("div", "st-side"); v.main = el("div", "st-main"); v.body.appendChild(v.side); v.body.appendChild(v.main); };
  UPDATE.settings = function (v, t) {
    var st = S.settings;
    var anim = st.anim && t < st.anim.t + st.anim.d + 0.05 ? Math.floor(progress(st.anim, t) * 30) : -1;
    var key = st.rev + "|" + anim;
    if (v.key === key) return; v.key = key;
    v.title.textContent = "Settings";
    var panes = (EP.panes && EP.panes.length) ? EP.panes.map(function (p) { return [p.id, p.title, "#8d97ab"]; }) : PANES;
    clear(v.side);
    panes.forEach(function (p, i) { var row = el("div", "st-pane" + (p[0] === st.pane ? " on" : "")); var icon = el("i"); icon.style.background = (PANES[i] || p)[2]; row.appendChild(icon); row.appendChild(el("span", "", p[1])); v.side.appendChild(row); });
    clear(v.main);
    var title = panes.filter(function (p) { return p[0] === st.pane; })[0];
    v.main.appendChild(el("div", "st-title", title ? title[1] : "Settings"));
    st.controls.forEach(function (c) {
      var value = st.values[c.key];
      var row = el("div", "st-row" + (value !== c.value ? " changed" : "")); row.appendChild(el("span", "", c.label));
      var ctl;
      if (c.kind === "toggle") ctl = el("span", "ctl-toggle" + (value ? " on" : ""));
      else if (c.kind === "slider") {
        var shown = +value || 0;
        if (st.anim && st.anim.key === c.key && anim >= 0) shown = lerp(+st.anim.from || 0, +st.anim.to || 0, ease(progress(st.anim, t)));
        ctl = el("span", "ctl-slider"); var fill = el("i"); fill.style.width = clamp(shown, 0, 100) + "%"; var knob = el("b"); knob.style.left = clamp(shown, 0, 100) + "%";
        ctl.appendChild(fill); ctl.appendChild(knob); ctl.title = String(Math.round(shown));
      } else ctl = el("span", "ctl-value", value);
      row.appendChild(ctl); v.main.appendChild(row);
    });
  };

  // ---- the lifecycle dashboard

  BUILD.dashboard = function (v) {
    v.db = el("div", "db-body"); var head = el("div", "db-head");
    v.dbTitle = el("b"); head.appendChild(v.dbTitle); head.appendChild(el("span", "db-badge", "Projection"));
    v.dbNote = el("span", "db-note"); head.appendChild(v.dbNote); v.db.appendChild(head);
    v.views = el("div", "db-views"); v.viewNodes = {};
    [["plan", "Plan"], ["growth", "Growth"], ["staff", "Staff"]].forEach(function (p) { var n = el("span", "", p[1]); v.views.appendChild(n); v.viewNodes[p[0]] = n; });
    v.db.appendChild(v.views); v.grid = el("div", "db-grid"); v.db.appendChild(v.grid); v.body.appendChild(v.db);
  };
  UPDATE.dashboard = function (v) {
    var st = S.dash;
    if (v.rev === st.rev) return; v.rev = st.rev;
    var life = EP.lifecycle || { quarters: [], milestones: [] };
    var quarters = life.quarters || [];
    v.title.textContent = "Lifecycle — " + str(EP.company && EP.company.product) + " (projection)";
    v.dbTitle.textContent = str(EP.company && EP.company.name) + " · " + str(EP.company && EP.company.product) + " · five years";
    v.dbNote.textContent = str(life.note);
    Object.keys(v.viewNodes).forEach(function (k) { v.viewNodes[k].classList.toggle("on", k === st.view); });
    clear(v.grid);
    var W = (v.rect ? v.rect[2] : 1080) - 40, H = (v.rect ? v.rect[3] : 664) - 30 - 108 - 16;
    var left = 150, colW = (W - left) / 20, current = +EP.quarter || +life.current || 1;
    quarters.forEach(function (q, i) {
      var col = el("div", "db-col" + (q.n === current ? " now" : "") + (q.n === st.hl ? " hl" : ""));
      col.style.left = (left + i * colW) + "px"; col.style.width = colW + "px";
      if (q.quarter === 1) { var yh = el("div", "db-yh", "Year " + q.year); col.appendChild(yh); }
      col.appendChild(el("div", "db-qh", "Q" + q.quarter));
      if (q.n === current) { var here = el("div", "db-here", "today · " + q.label); here.style.left = (colW / 2) + "px"; col.appendChild(here); }
      v.grid.appendChild(col);
    });
    var tracks = life.tracks || ["software", "hardware", "operations"];
    if (st.view === "plan") {
      tracks.forEach(function (track, r) {
        var y = 26 + r * ((H - 30) / 3);
        var label = el("div", "db-track" + (st.track === track ? " hl" : ""), track); label.style.top = y + "px"; label.style.height = "30px"; v.grid.appendChild(label);
        var startI = 0;
        for (var i = 1; i <= quarters.length; i++) {
          var phase = quarters[startI] && quarters[startI].tracks[track].phase;
          if (i === quarters.length || quarters[i].tracks[track].phase !== phase) {
            var bar = el("div", "db-bar", phase); bar.style.background = phaseColor(phase);
            bar.style.left = (left + startI * colW + 2) + "px"; bar.style.width = ((i - startI) * colW - 4) + "px"; bar.style.top = y + "px";
            bar.title = phase + " (" + quarters[startI].label + " to " + quarters[i - 1].label + ")";
            v.grid.appendChild(bar); startI = i;
          }
        }
        (life.milestones || []).filter(function (m) { return m.track === track; }).forEach(function (m) {
          var d = el("div", "db-ms"); d.style.left = (left + (m.quarter - 1) * colW + 4) + "px"; d.style.top = (y + 40) + "px"; d.title = m.name + " · " + quarters[m.quarter - 1].label; v.grid.appendChild(d);
          var name = el("div", "db-qh", m.name); name.style.left = (left + (m.quarter - 1) * colW + 10) + "px"; name.style.top = (y + 34) + "px"; name.style.color = "#c9d4e8"; v.grid.appendChild(name);
        });
      });
    } else {
      var chart = el("div", "db-chart"); chart.style.left = left + "px"; chart.style.top = "30px"; chart.style.width = (W - left) + "px"; chart.style.height = (H - 50) + "px";
      var cw = W - left, ch = H - 50, root = svg("svg", { viewBox: "0 0 " + cw + " " + ch, preserveAspectRatio: "none" });
      root.appendChild(svg("line", { "class": "axis", x1: 0, y1: ch, x2: cw, y2: ch }));
      if (st.view === "growth") {
        var max = Math.max.apply(null, quarters.map(function (q) { return q.size.lines; }).concat([1]));
        var pts = quarters.map(function (q, i) { return [(i + 0.5) * colW, ch - (q.size.lines / max) * (ch - 20)]; });
        var band = "M" + pts.map(function (p) { return p[0].toFixed(1) + " " + (p[1] - 14).toFixed(1); }).join(" L") + " L" + pts.slice().reverse().map(function (p) { return p[0].toFixed(1) + " " + Math.min(ch, p[1] + 14).toFixed(1); }).join(" L") + " Z";
        root.appendChild(svg("path", { "class": "band", d: band }));
        root.appendChild(svg("path", { "class": "proj", d: "M" + pts.map(function (p) { return p[0].toFixed(1) + " " + p[1].toFixed(1); }).join(" L") }));
        quarters.forEach(function (q, i) { if (q.observed) root.appendChild(svg("circle", { "class": "obs", cx: pts[i][0], cy: pts[i][1], r: 6 })); });
        var lbl = svg("text", { "class": "lbl", x: 6, y: 14 }); lbl.textContent = "lines of code, projected to " + max.toLocaleString() + " (dots: real versions)"; root.appendChild(lbl);
      } else {
        var most = Math.max.apply(null, quarters.map(function (q) { return q.staff.software + q.staff.hardware + q.staff.operations; }).concat([1]));
        quarters.forEach(function (q, i) {
          var y0 = ch;
          [["software", "sw"], ["hardware", "hw"], ["operations", "op"]].forEach(function (pair) {
            var h = (q.staff[pair[0]] / most) * (ch - 24);
            root.appendChild(svg("rect", { "class": pair[1], x: i * colW + 6, y: y0 - h, width: colW - 12, height: Math.max(0, h - 1), rx: 2 }));
            y0 -= h;
          });
        });
        var lbl2 = svg("text", { "class": "lbl", x: 6, y: 14 }); lbl2.textContent = "people per quarter: software, hardware, operations (projected; up to " + most + ")"; root.appendChild(lbl2);
      }
      chart.appendChild(root); v.grid.appendChild(chart);
    }
  };

  // ---- pointer, toasts, overlays, top bar

  function renderPointer(t) {
    var p = S.pointer, k = ease(progress(p, t));
    var dx = p.x - p.fx, dy = p.y - p.fy, arc = Math.sin(k * Math.PI) * Math.min(40, Math.hypot(dx, dy) * 0.08);
    var x = lerp(p.fx, p.x, k) - dy / (Math.hypot(dx, dy) || 1) * arc, y = lerp(p.fy, p.y, k) + dx / (Math.hypot(dx, dy) || 1) * arc;
    setStyle($("os-pointer"), "transform", "translate(" + x.toFixed(1) + "px," + y.toFixed(1) + "px)");
    setStyle($("mouse"), "transform", "translate(" + ((x / 1280 - 0.5) * 26).toFixed(1) + "px," + ((y / 800 - 0.5) * 14).toFixed(1) + "px)");
    var ripple = $("os-ripple"), c = S.click;
    if (c && t >= c.t && t < c.t + 0.5) {
      var r = (t - c.t) / 0.5;
      setStyle(ripple, "opacity", (1 - r).toFixed(2));
      setStyle(ripple, "transform", "translate(" + c.x + "px," + c.y + "px) scale(" + (0.4 + r * 1.2).toFixed(2) + ")");
    } else setStyle(ripple, "opacity", "0");
    Object.keys(V.dock).forEach(function (app) { V.dock[app].classList.toggle("hit", !!(S.hit && S.hit.app === app && t >= S.hit.t && t < S.hit.t + 0.35)); });
  }

  function renderToasts(t) {
    var focus = !!S.settings.values.focus;
    var live = S.toasts.filter(function (toast) { return t >= toast.t && t < toast.t + 7 && (!focus || toast.title === "summary" || toast.title === "version control"); }).slice(-3);
    var key = live.map(function (toast) { return toast.t; }).join(",");
    if (key === V.toastKey) return; V.toastKey = key;
    var box = $("os-toasts"); clear(box);
    live.forEach(function (toast) {
      var node = el("div", "toast"); node.appendChild(el("b", "", toast.title === "summary" ? "Evening summary" : toast.title === "version control" ? "Version control" : "Day plan"));
      node.appendChild(el("span", "", toast.text)); box.appendChild(node);
      requestAnimationFrame(function () { node.classList.add("on"); });
    });
  }

  function renderTop(t) {
    var minute = storyMinute(t);
    var front = S.order[S.order.length - 1];
    var key = Math.floor(minute) + "|" + front + "|" + S.settings.values.night_light + "|" + S.settings.values.focus;
    if (V.clockKey !== key) {
      V.clockKey = key;
      var day = /^\d{4}-\d{2}-\d{2}/.test(str(EP.version && EP.version.date)) ? new Date(str(EP.version.date).slice(0, 10) + "T12:00:00") : null;
      var dayText = day && !isNaN(day) ? day.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" }) : "";
      $("os-clock").textContent = (dayText ? dayText + "  " : "") + clockText(minute);
      $("os-app-name").textContent = front ? LABELS[front] || front : "";
      $("ind-night").classList.toggle("on", !!S.settings.values.night_light);
      $("ind-focus").classList.toggle("on", !!S.settings.values.focus);
      $("time-story").textContent = clockText(minute) + " at the desk";
    }
    var night = S.settings.values.night_light ? 0.08 + (+S.settings.values.warmth || 35) / 100 * 0.22 : 0;
    setStyle($("os-night"), "opacity", night.toFixed(3));
    setStyle($("os-bright"), "opacity", ((100 - (+S.settings.values.brightness || 82)) / 100 * 0.45).toFixed(3));
    var asleep = !S.awake || (S.endT !== null && t > S.endT + 4);
    var sleepKey = asleep + "|" + (asleep ? Math.floor(minute) : "");
    if (V.sleepKey !== sleepKey) {
      V.sleepKey = sleepKey;
      $("os-sleep").classList.toggle("off", !asleep);
      $("os-sleep-clock").textContent = clockText(minute);
      $("os-sleep-line").textContent = S.endT !== null ? "Locked · " + str(EP.company && EP.company.name) : str(EP.company && EP.company.os_name);
    }
    var typing = (S.editor.typing && t < S.editor.typing.t + S.editor.typing.d) || (S.terminal.run && t < S.terminal.run.t + S.terminal.run.d) ||
      (S.chat.compose && t < S.chat.compose.t + S.chat.compose.d) || (S.browser.typing && t < S.browser.typing.t + S.browser.typing.d) ||
      (S.editor.message && t < S.editor.message.t + S.editor.message.d) || (S.editor.replace && t < S.editor.replace.t + S.editor.replace.d);
    $("keyboard").classList.toggle("typing", !!(typing && playing));
  }

  // ------------------------------------------------------------------------------------ captions, controls, list

  var lastIndex = -2, lastScene = null, listNodes = [], lastListUpdate = -1000, listIndex = -2;

  function renderOverlays(t) {
    var index = eventAt(t);
    if (index !== lastIndex) {
      lastIndex = index;
      var e = EVENTS[index];
      $("caption").textContent = e ? str(e.caption) : "";
    }
    var now = performance.now();
    if (listIndex !== index && listNodes.length && now - lastListUpdate > 180) { lastListUpdate = now; listIndex = index; markList(index); }
    if ($("caption").classList.contains("off") === captionsOn) $("caption").classList.toggle("off", !captionsOn);
    var scene = sceneAt(t);
    var lower = $("lower"), showLower = scene && t - scene.t < 4.5 && scene !== SCENES[0] && t > 6;
    if (scene !== lastScene) {
      lastScene = scene;
      if (scene) {
        $("lower-scene").textContent = scene.title;
        $("lower-meta").textContent = str(EP.persona && EP.persona.name) + " · " + str(EP.persona && EP.persona.title) + " · " + clockText(storyMinute(scene.t));
      }
      Array.prototype.forEach.call($("events-scenes").childNodes, function (b) { b.classList.toggle("on", scene && b.getAttribute("data-id") === scene.id); });
    }
    lower.classList.toggle("on", !!showLower);
    $("titlecard").classList.toggle("on", t < 4.5);
    setText($("time-now"), fmt(t));
    var k = t / DURATION;
    setStyle($("scrub-fill"), "transform", "scaleX(" + k.toFixed(4) + ")");
    setStyle($("scrub-handle"), "left", (k * 100).toFixed(2) + "%");
    if (Math.floor(t) !== +$("scrub").getAttribute("aria-valuenow")) $("scrub").setAttribute("aria-valuenow", String(Math.floor(t)));
  }

  function markList(index) {
    var old = $("events-list").querySelector("li.now"); if (old) old.classList.remove("now");
    var node = listNodes[index];
    if (node) { node.classList.add("now"); if (!listHover) node.scrollIntoView({ block: "nearest" }); }
  }

  var listHover = false;
  function buildList() {
    var list = $("events-list"); clear(list); listNodes = [];
    var fragment = document.createDocumentFragment();
    EVENTS.forEach(function (e, i) {
      var li = el("li"); li.setAttribute("data-i", String(i));
      li.appendChild(el("span", "t", fmt(e.t))); li.appendChild(el("span", "a", e.app + " " + e.action)); li.appendChild(el("span", "c", e.caption));
      fragment.appendChild(li); listNodes.push(li);
    });
    list.appendChild(fragment);
    $("events-count").textContent = EVENTS.length + " events · " + SCENES.length + " scenes";
    var chips = $("events-scenes"); clear(chips);
    SCENES.forEach(function (scene) { var b = el("button", "", scene.title); b.type = "button"; b.setAttribute("data-id", scene.id); b.title = fmt(scene.t); b.addEventListener("click", function () { seek(scene.t + 0.01); render(0); }); chips.appendChild(b); });
  }

  function buildScrubMarks() {
    var marks = $("scrub-marks"); clear(marks);
    SCENES.forEach(function (scene) { var m = el("div", "th-scrub-mark"); m.style.left = (scene.t / DURATION * 100) + "%"; m.setAttribute("data-kind", scene.kind); marks.appendChild(m); });
  }

  function buildStrip() {
    var strip = $("strip"); clear(strip);
    var life = EP.lifecycle; if (!life || !life.quarters) return;
    var current = +EP.quarter || +life.current || 1;
    strip.appendChild(el("div", "lbl badge", "Projection"));
    life.quarters.forEach(function (q) { strip.appendChild(el("div", "hdr" + (q.quarter === 1 ? " y" : ""), q.quarter === 1 ? "Y" + q.year : "Q" + q.quarter)); });
    (life.tracks || []).forEach(function (track) {
      strip.appendChild(el("div", "lbl", track));
      life.quarters.forEach(function (q) {
        var info = q.tracks[track];
        var cell = el("div", "cell" + (q.observed ? " obs" : "") + (info.milestone ? " ms" : "") + (q.n === current ? " now" : ""));
        cell.style.background = phaseColor(info.phase);
        cell.title = q.label + " · " + track + ": " + info.phase + (info.milestone ? " · milestone " + info.milestone : "") + " · " + q.staff[track] + " people · " +
          q.size.lines.toLocaleString() + " lines" + (q.observed ? " (a real version: " + q.version + ")" : " (projected)");
        strip.appendChild(cell);
      });
    });
    var row = life.quarters[current - 1];
    var note = el("div", "note");
    note.appendChild(el("span", "", "This episode: " + row.label + " · software " + row.tracks.software.phase + " · hardware " + row.tracks.hardware.phase + " · operations " + row.tracks.operations.phase));
    note.appendChild(el("span", "", str(life.note)));
    strip.appendChild(note);
  }

  // ------------------------------------------------------------------------------------ the loop

  var lastNow = 0;
  function render(dt) {
    if (!EP || !S) return;
    var instant = instantFrames > 0;
    if (instantFrames > 0) instantFrames--;
    screen.classList.toggle("instant", instant);
    renderWindows(instant);
    S.order.forEach(function (app) { var view = V.apps[app]; if (view && UPDATE[app]) UPDATE[app](view, T); });
    renderPointer(T); renderToasts(T); renderTop(T);
    updateSky(storyMinute(T)); updateCamera(T, dt);
    renderOverlays(T);
  }

  function frame(now) {
    var dt = lastNow ? Math.min(0.1, (now - lastNow) / 1000) : 0; lastNow = now;
    if (EP && playing) {
      advance(T + dt * speed);
      if (T >= DURATION) setPlaying(false);
    }
    render(dt);
    requestAnimationFrame(frame);
  }

  function setPlaying(on) {
    playing = !!on && !!EP;
    if (playing && T >= DURATION) seek(0);
    $("btn-play").classList.toggle("playing", playing);
    $("btn-play").setAttribute("aria-label", playing ? "Pause" : "Play");
  }
  function setSpeed(value) {
    speed = value;
    Array.prototype.forEach.call($("speeds").childNodes, function (b) { b.setAttribute("aria-pressed", String(+b.getAttribute("data-speed") === value)); });
  }

  // ------------------------------------------------------------------------------------ loading an episode

  function resetScreen() {
    Object.keys(V.apps).forEach(function (app) { V.apps[app].node.remove(); });
    V = { windows: {}, rev: -1, apps: {}, dock: {}, toastKey: "", clockKey: "", sleepKey: "" };
    clear($("os-windows")); clear($("os-toasts"));
  }

  function load(episode) {
    if (!episode || episode.schema !== "aios.episode/1" || !Array.isArray(episode.events)) { showEmpty("This is not an aios.episode/1 episode."); return; }
    EP = episode; EVENTS = episode.events.slice().sort(function (a, b) { return a.t - b.t || a.i - b.i; }); SCENES = episode.scenes || []; DURATION = +episode.duration || 3600;
    M = metrics();
    resetScreen(); buildDock(); buildCity(); buildList(); buildScrubMarks(); buildStrip();
    $("empty").hidden = true;
    $("ep-title").textContent = str(episode.title);
    $("ep-subtitle").textContent = str(episode.subtitle) + " · " + str(episode.project && episode.project.name) + " " + str(episode.version && episode.version.short) +
      " · " + str(episode.company && episode.company.office && episode.company.office.city) + " · seed " + str(episode.seed);
    $("os-name").textContent = str(episode.company && episode.company.os_name);
    $("os-wall-mark").textContent = str(episode.company && episode.company.name);
    $("tc-company").textContent = str(episode.company && episode.company.name) + " · " + str(episode.company && episode.company.office && episode.company.office.city);
    $("tc-title").textContent = str(episode.persona && episode.persona.name) + ", " + str(episode.persona && episode.persona.title).toLowerCase();
    $("tc-meta").textContent = str(episode.subtitle) + " — " + str(episode.project && episode.project.name) + " at " + str(episode.version && episode.version.short) +
      " · one hour at the desk · " + (episode.lifecycle ? "lifecycle " + str((episode.lifecycle.quarters[(+episode.quarter || 1) - 1] || {}).label) + " (a projection)" : "");
    $("time-total").textContent = fmt(DURATION);
    var mug = $("mug"); mug.className = "th-mug " + ({ "speckled stone": "stone", "cream enamel": "cream", "terracotta": "terra" }[str(episode.company && episode.company.office && episode.company.office.mug)] || "");
    document.title = str(episode.title) + " · Theater";
    S = null; T = 0; cursor = 0; lastIndex = -2; listIndex = -2; lastScene = null; lastSky = -1;
    var fragment = new URLSearchParams(location.hash.slice(1));
    seek(fragment.get("t") ? +fragment.get("t") || 0 : 0);
    if (fragment.get("cam")) setCamera(fragment.get("cam"));
    if (fragment.get("speed")) setSpeed(+fragment.get("speed") || 1);
    document.body.classList.toggle("th-still", fragment.get("still") === "1");
    resize(); render(0);
    if (fragment.get("play") === "1") setPlaying(true);
  }

  function showEmpty(text) { var box = $("empty"); box.hidden = false; box.textContent = text; }

  // ------------------------------------------------------------------------------------ memories

  function card(entry, current, onOpen) {
    var node = el("button", "th-card" + (current ? " current" : "")); node.type = "button";
    node.appendChild(el("div", "th-card-sky"));
    node.appendChild(el("div", "th-card-title", entry.title));
    node.appendChild(el("div", "th-card-meta", str(entry.persona_title || entry.persona) + " · " + str(entry.project) + " " + str(entry.version) + " · " + str(entry.quarter_label)));
    node.appendChild(el("div", "th-card-meta", str(entry.company) + ", " + str(entry.city) + (entry.created ? " · kept " + str(entry.created).replace("T", " ").slice(0, 16) : "")));
    node.addEventListener("click", onOpen);
    return node;
  }

  function openGallery() {
    $("gallery").hidden = false;
    var cards = $("cards"); clear(cards);
    if (!API) {
      $("generate").hidden = true;
      $("gallery-note").textContent = "This file holds one memory. Open the Theater in the console to see every kept episode and make new ones.";
      if (EP) cards.appendChild(card({ title: EP.title, persona_title: EP.persona && EP.persona.title, project: EP.project && EP.project.name, version: EP.version && EP.version.short,
        quarter_label: (EP.lifecycle && EP.lifecycle.quarters[(+EP.quarter || 1) - 1] || {}).label, company: EP.company && EP.company.name, city: EP.company && EP.company.office && EP.company.office.city }, true, closeGallery));
      return;
    }
    $("generate").hidden = false;
    $("gallery-note").textContent = "Each episode is kept as a memory, generated from a Studio design version.";
    api("memories").then(function (body) {
      (body.memories || []).forEach(function (entry) {
        cards.appendChild(card(entry, EP && EP.id === entry.id, function () { loadMemory(entry.id); closeGallery(); }));
      });
      if (!(body.memories || []).length) cards.appendChild(el("div", "th-gallery-note", "No memories yet: make one above."));
    }).catch(function (err) { $("gallery-note").textContent = "Memories could not be read: " + err.message; });
    api("projects").then(function (body) {
      var select = $("gen-project"); clear(select); PROJECTS = body.projects || [];
      PROJECTS.forEach(function (p) { var o = el("option", "", p.name + " (" + p.slug + ")"); o.value = p.slug; select.appendChild(o); });
      fillVersions();
    }).catch(function () { /* no Studio snapshots yet */ });
  }
  var PROJECTS = [];
  function fillVersions() {
    var slug = $("gen-project").value, select = $("gen-version"); clear(select);
    var project = PROJECTS.filter(function (p) { return p.slug === slug; })[0];
    (project ? project.versions.slice().reverse() : []).forEach(function (v) { var o = el("option", "", v.short + " · " + str(v.subject).slice(0, 48)); o.value = v.commit; select.appendChild(o); });
  }
  function closeGallery() { $("gallery").hidden = true; }

  function loadMemory(id) {
    return api("episode", { id: id }).then(load).catch(function (err) { showEmpty("The memory could not be loaded: " + err.message); });
  }
  function generate(query) {
    $("gen-status").textContent = "Generating…";
    return api("generate", query).then(function (body) { $("gen-status").textContent = "Kept " + body.memory.id; load(body.episode); closeGallery(); setPlaying(true); })
      .catch(function (err) { $("gen-status").textContent = err.message; showEmpty("No episode: " + err.message); });
  }

  // ------------------------------------------------------------------------------------ input

  function setCamera(mode) {
    cameraMode = ["cinematic", "room", "screen"].indexOf(mode) >= 0 ? mode : "cinematic";
    $("btn-camera").textContent = { cinematic: "Cinematic", room: "Room", screen: "Screen" }[cameraMode];
    snapCamera = false;
  }

  function scrubTo(clientX) {
    var rect = $("scrub").getBoundingClientRect();
    seek(clamp((clientX - rect.left) / rect.width, 0, 1) * DURATION); render(0);
  }

  function wire() {
    SPEEDS.forEach(function (value) {
      var b = el("button", "", value + "×"); b.type = "button"; b.setAttribute("data-speed", String(value)); b.title = "Speed " + value + "×";
      b.addEventListener("click", function () { setSpeed(value); }); $("speeds").appendChild(b);
    });
    setSpeed(1);
    $("btn-play").addEventListener("click", function () { setPlaying(!playing); });
    $("btn-captions").addEventListener("click", function () { captionsOn = !captionsOn; this.setAttribute("aria-pressed", String(captionsOn)); });
    $("btn-camera").addEventListener("click", function () { setCamera({ cinematic: "room", room: "screen", screen: "cinematic" }[cameraMode]); });
    $("btn-events").addEventListener("click", function () { var main = document.querySelector(".th-main"); main.classList.toggle("no-events"); this.setAttribute("aria-pressed", String(!main.classList.contains("no-events"))); setTimeout(resize, 50); });
    $("btn-memories").addEventListener("click", openGallery);
    $("btn-gallery-close").addEventListener("click", closeGallery);
    $("gallery").addEventListener("click", function (ev) { if (ev.target === this) closeGallery(); });
    $("gen-project").addEventListener("change", fillVersions);
    $("generate").addEventListener("submit", function (ev) {
      ev.preventDefault();
      generate({ project: $("gen-project").value, version: $("gen-version").value, persona: $("gen-persona").value, seed: String(Math.max(0, Math.floor(+$("gen-seed").value || 0))) });
    });
    var scrub = $("scrub"), dragging = false;
    scrub.addEventListener("pointerdown", function (ev) { dragging = true; scrub.setPointerCapture(ev.pointerId); scrubTo(ev.clientX); });
    scrub.addEventListener("pointermove", function (ev) {
      var rect = scrub.getBoundingClientRect(), k = clamp((ev.clientX - rect.left) / rect.width, 0, 1), t = k * DURATION;
      if (dragging) scrubTo(ev.clientX);
      var tip = $("scrub-tip"), e = EVENTS[eventAt(t)], scene = sceneAt(t);
      tip.hidden = false; tip.style.left = (k * 100) + "%"; tip.textContent = fmt(t) + " · " + (scene ? scene.title + " · " : "") + (e ? str(e.caption) : "");
    });
    scrub.addEventListener("pointerup", function () { dragging = false; });
    scrub.addEventListener("pointerleave", function () { $("scrub-tip").hidden = true; });
    $("events-list").addEventListener("click", function (ev) { var li = ev.target.closest("li"); if (li) { seek(EVENTS[+li.getAttribute("data-i")].t + 0.001); render(0); } });
    $("events-list").addEventListener("pointerenter", function () { listHover = true; });
    $("events-list").addEventListener("pointerleave", function () { listHover = false; });
    stage.addEventListener("pointermove", function (ev) { var r = stage.getBoundingClientRect(); mouse.x = (ev.clientX - r.left) / r.width - 0.5; mouse.y = (ev.clientY - r.top) / r.height - 0.5; });
    stage.addEventListener("click", function () { setPlaying(!playing); });
    document.addEventListener("keydown", function (ev) {
      if (ev.target && /INPUT|SELECT|TEXTAREA/.test(ev.target.tagName)) return;
      var k = ev.key;
      if (k === " ") { ev.preventDefault(); setPlaying(!playing); }
      else if (k === "ArrowRight") { seek(T + (ev.shiftKey ? 60 : 10)); render(0); }
      else if (k === "ArrowLeft") { seek(T - (ev.shiftKey ? 60 : 10)); render(0); }
      else if (k === "Home") { seek(0); render(0); } else if (k === "End") { seek(DURATION); render(0); }
      else if (k >= "1" && k <= "4") setSpeed(SPEEDS[+k - 1]);
      else if (k === "c" || k === "C") $("btn-captions").click();
      else if (k === "v" || k === "V") $("btn-camera").click();
      else if (k === "e" || k === "E") $("btn-events").click();
      else if (k === "m" || k === "M") openGallery();
      else if (k === "Escape") closeGallery();
    });
    window.addEventListener("resize", resize);
  }

  wire();
  resize();
  requestAnimationFrame(frame);
  if (EMBEDDED) load(EMBEDDED);
  else if (API) {
    var q = new URLSearchParams(location.search);
    if (q.get("id")) loadMemory(q.get("id"));
    else if (q.get("project")) generate({ project: q.get("project"), version: q.get("version") || "", persona: q.get("persona") || "coding", seed: q.get("seed") || "1" });
    else api("memories").then(function (body) { var first = (body.memories || [])[0]; if (first) loadMemory(first.id); else { showEmpty("No memories yet. Open Memories to make an episode from a Studio design version."); openGallery(); } })
      .catch(function (err) { showEmpty("The Theater could not reach the console: " + err.message); });
  } else showEmpty("No episode in this page.");
})();
