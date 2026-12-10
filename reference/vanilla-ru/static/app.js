// Shopping list UI (reference implementation, vanilla JS, Russian UI). Renders into <main id="app">.

const T = {
  appTitle: "Список покупок",
  yourName: "Ваше имя",
  start: "Начать",
  signedInAs: "Вы вошли как",
  loading: "Загрузка…",
  listTitle: "Название списка",
  createList: "Создать список",
  listId: "ID списка",
  joinList: "Присоединиться",
  myLists: "Мои списки",
  open: "Открыть",
  shareId: "Сообщите этот ID семье:",
  itemName: "Товар",
  quantity: "Количество",
  note: "Заметка",
  add: "Добавить",
  toBuy: "Купить",
  bought: "Куплено",
  increase: "Увеличить количество",
  decrease: "Уменьшить количество",
  delete: "Удалить",
  finish: "Завершить покупки",
  history: "История",
  addAllAgain: "Добавить снова",
  itemsCount: (n) => `${n} ${pluralItems(n)}`,
};

// 1 товар, 2 товара, 5 товаров, 11 товаров, 21 товар.
function pluralItems(n) {
  const last = n % 10;
  const lastTwo = n % 100;
  if (last === 1 && lastTwo !== 11) return "товар";
  if (last >= 2 && last <= 4 && (lastTwo < 12 || lastTwo > 14)) return "товара";
  return "товаров";
}

const TOKEN_KEY = "shopping_token";

const state = {
  me: null,
  lists: [],
  current: null, // the open list
  items: [],
  trips: [],
  error: "",
};

// API

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function api(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(errorText(data, response.status), response.status);
  return data;
}

function errorText(data, status) {
  const detail = data && data.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join("; ");
  return `Error ${status}`;
}

// Runs an action, shows its error if any, then re-renders.
async function run(action) {
  state.error = "";
  try {
    await action();
  } catch (error) {
    if (error.status === 401) {
      localStorage.removeItem(TOKEN_KEY);
      state.me = null;
      state.current = null;
    }
    state.error = error.message;
  }
  render();
}

async function loadAccount() {
  state.me = await api("/api/me");
  state.lists = await api("/api/lists");
}

async function refreshList() {
  const id = state.current.id;
  [state.items, state.trips] = await Promise.all([
    api(`/api/lists/${id}/items`),
    api(`/api/lists/${id}/trips`),
  ]);
}

// Actions

const signUp = (name) =>
  run(async () => {
    const user = await api("/api/users", { method: "POST", body: { name } });
    localStorage.setItem(TOKEN_KEY, user.token);
    await loadAccount();
  });

const createList = (title) =>
  run(async () => {
    await api("/api/lists", { method: "POST", body: { title } });
    state.lists = await api("/api/lists");
  });

const joinList = (id) =>
  run(async () => {
    await api(`/api/lists/${encodeURIComponent(id.trim())}/join`, { method: "POST" });
    state.lists = await api("/api/lists");
  });

const openList = (id) =>
  run(async () => {
    state.current = await api(`/api/lists/${encodeURIComponent(id)}`);
    await refreshList();
  });

const inList = (action) =>
  run(async () => {
    await action();
    await refreshList();
  });

const addItem = (name, quantity, note) =>
  inList(() =>
    api(`/api/lists/${state.current.id}/items`, {
      method: "POST",
      body: { name, quantity: Number(quantity) || 1, note: note.trim() ? note : null },
    }),
  );

const changeQuantity = (item, delta) =>
  inList(() => api(`/api/items/${item.id}`, { method: "PATCH", body: { quantity: item.quantity + delta } }));

const deleteItem = (item) => inList(() => api(`/api/items/${item.id}`, { method: "DELETE" }));

const setBought = (item, bought) =>
  inList(() => api(`/api/items/${item.id}/bought`, { method: "PUT", body: { bought } }));

const finishTrip = () => inList(() => api(`/api/lists/${state.current.id}/trips`, { method: "POST" }));

const readdTrip = (trip) => inList(() => api(`/api/trips/${trip.id}/readd`, { method: "POST" }));

// Rendering

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && !key.includes("-")) node[key] = value;
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) {
    if (child !== null && child !== undefined && child !== false) node.append(child);
  }
  return node;
}

function labeled(id, label, input) {
  input.id = id;
  return el("p", {}, el("label", { htmlFor: id }, label), " ", input);
}

function form(onSubmit, ...children) {
  return el("form", { onsubmit: (event) => { event.preventDefault(); onSubmit(); } }, ...children);
}

function itemLabel(item) {
  return item.quantity > 1 ? `${item.name} (${item.quantity})` : item.name;
}

function signUpView() {
  const name = el("input", { type: "text" });
  return form(() => signUp(name.value),
    labeled("user-name", T.yourName, name),
    el("button", { type: "submit" }, T.start));
}

function listsView() {
  const title = el("input", { type: "text" });
  const listId = el("input", { type: "text" });
  return [
    el("p", {}, `${T.signedInAs} `, el("strong", {}, state.me.name)),
    form(() => createList(title.value),
      labeled("list-title", T.listTitle, title),
      el("button", { type: "submit" }, T.createList)),
    form(() => joinList(listId.value),
      labeled("list-id", T.listId, listId),
      el("button", { type: "submit" }, T.joinList)),
    el("h2", {}, T.myLists),
    el("ul", { "aria-label": T.myLists },
      state.lists.map((lst) =>
        el("li", {}, `${lst.title} `,
          el("button", { type: "button", onclick: () => openList(lst.id) }, T.open)))),
  ];
}

function itemRow(item, isShopper) {
  const mine = item.author_id === state.me.id;
  return el("li", {},
    isShopper
      ? el("input", { type: "checkbox", checked: item.bought, "aria-label": item.name,
          onchange: () => setBought(item, !item.bought) })
      : null,
    " ",
    el("span", { class: "name" }, itemLabel(item)),
    el("span", { class: "author" }, ` · ${item.author_name}`),
    item.note ? el("span", { class: "note" }, ` — ${item.note}`) : null,
    mine && !item.bought
      ? [
          " ",
          el("button", { type: "button", "aria-label": T.increase, title: T.increase,
            disabled: item.quantity >= 99, onclick: () => changeQuantity(item, 1) }, "+"),
          el("button", { type: "button", "aria-label": T.decrease, title: T.decrease,
            disabled: item.quantity <= 1, onclick: () => changeQuantity(item, -1) }, "−"),
          el("button", { type: "button", onclick: () => deleteItem(item) }, T.delete),
        ]
      : null);
}

function tripRow(trip) {
  const what = trip.items.map(itemLabel).join(", ");
  return el("li", {},
    `${trip.finished_at.slice(0, 10)} — ${T.itemsCount(trip.items.length)}: ${what} `,
    el("button", { type: "button", onclick: () => readdTrip(trip) }, T.addAllAgain));
}

function listView() {
  const lst = state.current;
  const isShopper = lst.owner_id === state.me.id;
  const toBuy = state.items.filter((item) => !item.bought);
  const bought = state.items.filter((item) => item.bought);
  const name = el("input", { type: "text" });
  const quantity = el("input", { type: "number", min: 1, max: 99, value: "1" });
  const note = el("input", { type: "text" });

  return el("section", { class: "list" },
    el("h2", {}, lst.title),
    el("p", {}, `${T.shareId} `, el("code", {}, lst.id)),
    form(() => addItem(name.value, quantity.value, note.value),
      labeled("item-name", T.itemName, name),
      labeled("item-quantity", T.quantity, quantity),
      labeled("item-note", T.note, note),
      el("button", { type: "submit" }, T.add)),
    el("h3", {}, T.toBuy),
    el("ul", { "aria-label": T.toBuy }, toBuy.map((item) => itemRow(item, isShopper))),
    el("h3", {}, T.bought),
    el("ul", { "aria-label": T.bought }, bought.map((item) => itemRow(item, isShopper))),
    isShopper
      ? el("button", { type: "button", disabled: bought.length === 0, onclick: finishTrip }, T.finish)
      : null,
    el("h3", {}, T.history),
    el("ul", { "aria-label": T.history }, state.trips.map(tripRow)));
}

function render() {
  const root = document.getElementById("app");
  const token = localStorage.getItem(TOKEN_KEY);
  let body;
  if (!token) body = [signUpView()];
  else if (!state.me) body = [el("p", {}, T.loading)];
  else body = [...listsView(), state.current ? listView() : null];
  root.replaceChildren(
    el("h1", {}, T.appTitle),
    state.error ? el("p", { role: "alert", class: "error" }, state.error) : null,
    ...body,
  );
}

if (localStorage.getItem(TOKEN_KEY)) run(loadAccount);
else render();
