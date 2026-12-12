"use strict";

const tg = window.Telegram && window.Telegram.WebApp;
if (tg) { tg.ready(); tg.expand(); }

const $app = document.getElementById("app");
const $result = document.getElementById("result");

const state = { data: null, cid: null, editing: false, mod: "", ac: "" };
let resultTimer = null;

// ---------- API ----------
async function api(path, method = "GET", body) {
  const url = "/api" + path + (state.cid ? (path.includes("?") ? "&" : "?") + "cid=" + state.cid : "");
  const res = await fetch(url, {
    method,
    headers: { "X-Init-Data": tg ? tg.initData : "", "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(json.error || "Ошибка " + res.status);
  return json;
}

function showResult(html, note, isErr) {
  clearTimeout(resultTimer);
  $result.className = "result" + (isErr ? " err" : "");
  $result.innerHTML = html + (note ? "<small>" + note + "</small>" : "");
  $result.onclick = () => $result.classList.add("hidden");
  resultTimer = setTimeout(() => $result.classList.add("hidden"), isErr ? 5000 : 20000);
}
function showError(err) { showResult(escapeHtml(err.message), "", true); }

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ---------- DOM helpers ----------
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== false && v !== null && v !== undefined) node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    node.append(c.nodeType ? c : document.createTextNode(String(c)));
  }
  return node;
}

async function guarded(fn) {
  try { await fn(); } catch (err) { showError(err); }
}

async function reload() {
  state.data = await api("/state");
  render();
}

// ---------- Actions ----------
async function doRoll(payload) {
  await guarded(async () => {
    const out = await api("/roll", "POST", payload);
    showResult(out.text, out.posted ? "Отправлено в чат" : "Виден только вам (откройте лист командой /sheet в чате, чтобы бросок попал в ветку)");
  });
}

async function setFields(fields) {
  await guarded(async () => {
    const char = await api("/character/set", "POST", { fields });
    state.data.character = char;
    render();
  });
}

async function counter(name, arg) {
  await guarded(async () => {
    state.data.character = await api("/character/counter", "POST", { name, arg });
    render();
  });
}

// ---------- Views ----------
function render() {
  const d = state.data;
  $app.replaceChildren();
  if (!tg || !tg.initData) {
    $app.append(el("p", { class: "muted center" }, "Откройте лист из Telegram: команда /sheet в чате игры."));
    return;
  }
  if (d.is_gm) $app.append(partyPicker(d));
  if (!d.character) {
    $app.append(d.is_gm && state.cid ? el("p", { class: "muted" }, "Персонаж не найден.") : createForm());
    return;
  }
  $app.append(state.editing ? editView(d.character) : sheetView(d.character));
}

function partyPicker(d) {
  const select = el("select", { onchange: (e) => { state.cid = e.target.value || null; state.editing = false; reload(); } },
    el("option", { value: "" }, "Мой персонаж"),
    d.party.map((c) => el("option", { value: c.id, selected: String(c.id) === String(state.cid) },
      `${c.name} (${c.char_class || "?"} ${c.level}) — ${c.hp_cur}/${c.hp_max} ХП, КД ${c.ac}`)));
  return el("div", { class: "card", style: "margin-bottom:12px" }, el("label", { class: "field" }, "Мастер: чей лист", select));
}

function createForm() {
  const name = el("input", { placeholder: "Имя" });
  const cls = el("input", { placeholder: "Класс (Воин, Маг…)" });
  const level = el("input", { type: "number", value: "1", min: "1", max: "14", inputmode: "numeric" });
  return el("div", { class: "card" },
    el("h1", {}, "Новый персонаж"),
    el("div", { class: "form", style: "margin-top:12px" },
      el("label", { class: "field wide" }, "Имя", name),
      el("label", { class: "field" }, "Класс", cls),
      el("label", { class: "field" }, "Уровень", level),
      el("button", { class: "wide", onclick: () => guarded(async () => {
        await api("/character", "POST", { name: name.value, char_class: cls.value, level: level.value });
        state.editing = true;
        await reload();
      }) }, "Создать")));
}

function rollButton(label, payload, cls = "") {
  return el("button", { class: cls, onclick: () => doRoll(payload) }, label);
}

function sheetView(c) {
  const pct = Math.max(0, Math.min(100, (c.hp_cur / c.hp_max) * 100));
  const hpInput = el("input", { type: "number", inputmode: "numeric", placeholder: "N", min: "0" });
  const apply = (sign) => () => { const n = parseInt(hpInput.value, 10); if (n > 0) { hpInput.value = ""; counter("hp", (sign < 0 ? "-" : "+") + n); } };
  const mod = el("input", { type: "number", inputmode: "numeric", placeholder: "0", value: state.mod, oninput: (e) => { state.mod = e.target.value; } });
  const ac = el("input", { type: "number", inputmode: "numeric", placeholder: "КД цели", value: state.ac, oninput: (e) => { state.ac = e.target.value; } });

  const weaponRow = (w) => el("div", { class: "weapon" },
    el("div", {}, el("b", {}, w.name), el("div", { class: "muted" }, `${w.damage}${w.bonus ? " " + (w.bonus > 0 ? "+" : "") + w.bonus : ""}, ${w.kind === "missile" ? "дальнее" : "ближнее"}`)),
    el("div", { class: "row" },
      el("button", { onclick: () => doRoll({ action: "attack", weapon: w.name, ac: ac.value, mod: mod.value }) }, "Атака"),
      el("button", { class: "ghost", onclick: () => doRoll({ action: "damage", weapon: w.name }) }, "Урон")));

  const free = el("input", { placeholder: "2d6+3", value: "1d20" });

  return el("div", {},
    el("div", { class: "row between" },
      el("div", {}, el("h1", {}, c.name), el("div", { class: "muted" }, `${c.char_class || "класс не указан"}, уровень ${c.level}`)),
      el("button", { class: "ghost small", onclick: () => { state.editing = true; render(); } }, "✏️ Править")),

    el("div", { class: "card", style: "margin-top:12px" },
      el("div", { class: "row between" },
        el("div", { class: "hp" }, `❤️ ${c.hp_cur}/${c.hp_max}`),
        el("div", { class: "stats" }, el("span", {}, `🛡 КД ${c.ac}`), el("span", {}, `⚔️ THAC0 ${c.thac0}`))),
      el("div", { class: "hpbar" + (pct <= 25 ? " low" : "") }, el("div", { style: `width:${pct}%` })),
      el("div", { class: "row" }, hpInput,
        el("button", { class: "danger", onclick: apply(-1) }, "Урон"),
        el("button", { onclick: apply(1) }, "Лечение"))),

    el("h2", {}, "Характеристики (проверка d20 ≤ значения)"),
    el("div", { class: "grid six" },
      Object.entries(c.abilities).map(([key, a]) =>
        el("button", { class: "tile", onclick: () => doRoll({ action: "check", ability: key }) },
          el("span", {}, a.label), el("b", {}, a.score), el("span", {}, a.mod ? (a.mod > 0 ? "+" : "") + a.mod : "—")))),

    el("h2", {}, "Спасброски (d20 ≥ значения)"),
    el("div", { class: "grid five" },
      [["death", "Смерть и яд"], ["wands", "Палочки"], ["paralysis", "Паралич"], ["breath", "Дыхание"], ["spells", "Заклинания"]].map(([k, label]) =>
        el("button", { class: "ghost", onclick: () => doRoll({ action: "save", save: k, mod: mod.value }) }, `${label}: ${c.saves[k]}`))),

    el("h2", {}, "Бой"),
    el("div", { class: "card" },
      el("div", { class: "form" },
        el("label", { class: "field" }, "КД цели", ac),
        el("label", { class: "field" }, "Бонус к броску", mod)),
      c.weapons.length ? c.weapons.map(weaponRow)
        : el("div", { class: "weapon" }, el("div", {}, el("b", {}, "Кулаки"), el("div", { class: "muted" }, "1d2")),
            el("div", { class: "row" },
              el("button", { onclick: () => doRoll({ action: "attack", weapon: "", ac: ac.value, mod: mod.value }) }, "Атака"),
              el("button", { class: "ghost", onclick: () => doRoll({ action: "damage", weapon: "" }) }, "Урон")))),

    el("h2", {}, "Подземелье (d6 ≤ значения)"),
    el("div", { class: "grid three" },
      rollButton(`Дверь ${c.doors}/6`, { action: "doors" }, "ghost"),
      rollButton(`Слух ${c.listen}/6`, { action: "listen" }, "ghost"),
      rollButton(`Поиск ${c.search}/6`, { action: "search" }, "ghost")),

    el("h2", {}, "Свободный бросок"),
    el("div", { class: "row" }, free, el("button", { onclick: () => doRoll({ action: "roll", expr: free.value }) }, "Бросить")),
    el("div", { class: "row", style: "margin-top:8px" },
      ["1d4", "1d6", "1d8", "1d10", "1d12", "1d20", "1d100"].map((e) => el("button", { class: "ghost small", onclick: () => doRoll({ action: "roll", expr: e }) }, e))),

    el("h2", {}, "Казна и опыт"),
    el("div", { class: "card" },
      counterRow("💰 Золото", "gold", c.gold),
      counterRow("✨ Опыт", "xp", c.xp)));
}

function counterRow(label, name, value) {
  const input = el("input", { type: "number", inputmode: "numeric", placeholder: "N", min: "0" });
  const go = (sign) => () => { const n = parseInt(input.value, 10); if (n > 0) { input.value = ""; counter(name, (sign < 0 ? "-" : "+") + n); } };
  return el("div", { class: "row", style: "margin:4px 0" },
    el("div", { style: "flex:1;min-width:110px" }, `${label}: `, el("b", {}, value)), input,
    el("button", { class: "ghost small", onclick: go(-1) }, "−"), el("button", { class: "small", onclick: go(1) }, "+"));
}

function editView(c) {
  const inputs = {};
  const field = (key, label, value, type = "text", wide = false) => {
    inputs[key] = el("input", { type, value: value ?? "", inputmode: type === "number" ? "numeric" : undefined });
    inputs[key]._orig = String(value ?? "");
    return el("label", { class: "field" + (wide ? " wide" : "") }, label, inputs[key]);
  };
  const a = c.abilities;
  const form = el("div", { class: "form" },
    field("name", "Имя", c.name, "text", true),
    field("class", "Класс", c.char_class),
    field("level", "Уровень", c.level, "number"),
    ...Object.entries(a).map(([k, v]) => field(k, v.label, v.score, "number")),
    field("hpmax", "Макс. ХП", c.hp_max, "number"),
    field("ac", "КД (по убыванию)", c.ac, "number"),
    field("thac0", "THAC0", c.thac0, "number"),
    field("xp", "Опыт", c.xp, "number"),
    field("gold", "Золото", c.gold, "number"),
    field("save_death", "Спасб.: смерть", c.saves.death, "number"),
    field("save_wands", "Спасб.: палочки", c.saves.wands, "number"),
    field("save_paralysis", "Спасб.: паралич", c.saves.paralysis, "number"),
    field("save_breath", "Спасб.: дыхание", c.saves.breath, "number"),
    field("save_spells", "Спасб.: заклинания", c.saves.spells, "number"),
    field("listen", "Слух (из 6)", c.listen, "number"),
    field("search", "Поиск (из 6)", c.search, "number"));

  // Сохраняет изменённые поля формы (перед операциями, которые перерисовывают экран).
  const flush = async () => {
    const changed = {};
    for (const [k, input] of Object.entries(inputs)) if (input.value !== input._orig) changed[k] = input.value;
    if (Object.keys(changed).length) state.data.character = await api("/character/set", "POST", { fields: changed });
  };
  const save = () => guarded(async () => {
    await flush();
    state.editing = false;
    render();
  });

  const wName = el("input", { placeholder: "Название" });
  const wDmg = el("input", { placeholder: "1d8" });
  const wKind = el("select", {}, el("option", { value: "melee" }, "Ближнее"), el("option", { value: "missile" }, "Дальнее"));
  const wBonus = el("input", { type: "number", inputmode: "numeric", placeholder: "+0", value: "" });

  return el("div", {},
    el("div", { class: "row between" }, el("h1", {}, "Редактирование"),
      el("button", { class: "ghost small", onclick: () => { state.editing = false; render(); } }, "Отмена")),
    el("p", { class: "muted" }, "Текущие ХП меняются на самом листе, здесь задаётся только максимум."),
    form,
    el("button", { style: "width:100%;margin-top:12px", onclick: save }, "Сохранить"),

    el("h2", {}, "Оружие"),
    el("div", { class: "card" },
      c.weapons.map((w) => el("div", { class: "weapon" },
        el("div", {}, el("b", {}, w.name), el("div", { class: "muted" }, `${w.damage}${w.bonus ? " " + (w.bonus > 0 ? "+" : "") + w.bonus : ""}, ${w.kind === "missile" ? "дальнее" : "ближнее"}`)),
        el("button", { class: "danger small", onclick: () => guarded(async () => { await flush(); state.data.character = await api("/weapons/" + w.id, "DELETE"); render(); }) }, "Удалить"))),
      el("div", { class: "form", style: "margin-top:8px" },
        el("label", { class: "field wide" }, "Название", wName),
        el("label", { class: "field" }, "Урон", wDmg),
        el("label", { class: "field" }, "Тип", wKind),
        el("label", { class: "field" }, "Магический бонус", wBonus),
        el("button", { onclick: () => guarded(async () => {
          await flush();
          state.data.character = await api("/weapons", "POST", { name: wName.value, damage: wDmg.value, kind: wKind.value, bonus: wBonus.value });
          render();
        }) }, "Добавить"))),

    state.cid ? null : el("div", { style: "margin-top:24px" },
      el("button", { class: "danger", onclick: () => {
        if (confirm("Удалить персонажа безвозвратно?")) guarded(async () => { await api("/character", "DELETE"); state.editing = false; await reload(); });
      } }, "Удалить персонажа")));
}

reload().catch((err) => {
  $app.replaceChildren(el("p", { class: "muted center" }, "Не удалось загрузить: " + err.message));
});
