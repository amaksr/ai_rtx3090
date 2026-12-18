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
  archivedLists: "Архив списков",
  open: "Открыть",
  shareId: "Сообщите этот ID семье:",
  itemName: "Товар",
  quantity: "Количество",
  note: "Заметка",
  category: "Категория",
  price: "Цена",
  add: "Добавить",
  showCategory: "Показать категорию",
  allCategories: "Все категории",
  categories: {
    Produce: "Овощи и фрукты",
    Dairy: "Молочное",
    Bakery: "Выпечка",
    Meat: "Мясо",
    Household: "Хозтовары",
    Other: "Другое",
  },
  toBuy: "Купить",
  bought: "Куплено",
  increase: "Увеличить количество",
  decrease: "Уменьшить количество",
  delete: "Удалить",
  finish: "Завершить покупки",
  history: "История",
  addAllAgain: "Добавить снова",
  itemsCount: (n) => `${n} ${plural(n, "товар", "товара", "товаров")}`,
  total: "Итого:",
  budget: "Бюджет",
  saveBudget: "Сохранить бюджет",
  overBudget: "Бюджет превышен",
  members: "Участники",
  shopperMark: "(шоппер)",
  remove: "Исключить",
  makeShopper: "Сделать шоппером",
  leaveList: "Выйти из списка",
  newTitle: "Новое название",
  rename: "Переименовать",
  oftenBought: "Часто покупаем",
  tripsCount: (n) => `${n} ${plural(n, "поход", "похода", "походов")}`,
  addToList: "В список",
  archiveList: "В архив",
  restoreList: "Вернуть из архива",
  archivedNote: "Список в архиве.",
};

// 1 товар, 2 товара, 5 товаров, 11 товаров, 21 товар.
function plural(n, one, few, many) {
  const last = n % 10;
  const lastTwo = n % 100;
  if (last === 1 && lastTwo !== 11) return one;
  if (last >= 2 && last <= 4 && (lastTwo < 12 || lastTwo > 14)) return few;
  return many;
}

const CATEGORIES = ["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"];
const TOKEN_KEY = "shopping_token";

const state = {
  me: null,
  lists: [],
  current: null, // the open list, with members
  items: [],
  trips: [],
  summary: null,
  frequent: [],
  filter: "", // category shown in "To buy"; "" is all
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
  const id = encodeURIComponent(state.current.id);
  [state.current, state.items, state.trips, state.summary, state.frequent, state.lists] =
    await Promise.all([
      api(`/api/lists/${id}`),
      api(`/api/lists/${id}/items`),
      api(`/api/lists/${id}/trips`),
      api(`/api/lists/${id}/summary`),
      api(`/api/lists/${id}/frequent`),
      api("/api/lists"),
    ]);
}

// Money: the API keeps cents, the UI shows and reads units with two decimals.
const money = (cents) => (cents / 100).toFixed(2);
const toCents = (text) => (text.trim() === "" ? null : Math.round(Number(text) * 100));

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
    state.current = { id };
    state.filter = "";
    await refreshList();
  });

const inList = (action) =>
  run(async () => {
    await action();
    await refreshList();
  });

const listPath = () => `/api/lists/${encodeURIComponent(state.current.id)}`;

const addItem = (name, quantity, note, category, price) =>
  inList(() =>
    api(`${listPath()}/items`, {
      method: "POST",
      body: { name, quantity: Number(quantity) || 1, note: note.trim() ? note : null, category,
        price: toCents(price) },
    }),
  );

const addOne = (name) => inList(() => api(`${listPath()}/items`, { method: "POST", body: { name } }));

const changeQuantity = (item, delta) =>
  inList(() => api(`/api/items/${item.id}`, { method: "PATCH", body: { quantity: item.quantity + delta } }));

const deleteItem = (item) => inList(() => api(`/api/items/${item.id}`, { method: "DELETE" }));

const setBought = (item, bought) =>
  inList(() => api(`/api/items/${item.id}/bought`, { method: "PUT", body: { bought } }));

const finishTrip = () => inList(() => api(`${listPath()}/trips`, { method: "POST" }));

const readdTrip = (trip) => inList(() => api(`/api/trips/${trip.id}/readd`, { method: "POST" }));

const updateList = (changes) => inList(() => api(listPath(), { method: "PATCH", body: changes }));

const removeMember = (member) =>
  inList(() => api(`${listPath()}/members/${member.id}`, { method: "DELETE" }));

const makeShopper = (member) =>
  inList(() => api(`${listPath()}/owner`, { method: "PUT", body: { user_id: member.id } }));

const leaveList = () =>
  run(async () => {
    await api(`${listPath()}/leave`, { method: "POST" });
    state.current = null;
    state.lists = await api("/api/lists");
  });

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

function select(options, value) {
  const node = el("select", {}, options.map(([v, text]) => el("option", { value: v }, text)));
  node.value = value;
  return node;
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

function listLinks(lists) {
  return lists.map((lst) =>
    el("li", {}, `${lst.title} `,
      el("button", { type: "button", onclick: () => openList(lst.id) }, T.open)));
}

function listsView() {
  const title = el("input", { type: "text" });
  const listId = el("input", { type: "text" });
  const active = state.lists.filter((lst) => !lst.archived);
  const archived = state.lists.filter((lst) => lst.archived);
  return [
    el("p", {}, `${T.signedInAs} `, el("strong", {}, state.me.name)),
    form(() => createList(title.value),
      labeled("list-title", T.listTitle, title),
      el("button", { type: "submit" }, T.createList)),
    form(() => joinList(listId.value),
      labeled("list-id", T.listId, listId),
      el("button", { type: "submit" }, T.joinList)),
    el("h2", {}, T.myLists),
    el("ul", { "aria-label": T.myLists }, listLinks(active)),
    el("h2", {}, T.archivedLists),
    el("ul", { "aria-label": T.archivedLists }, listLinks(archived)),
  ];
}

function itemRow(item, isShopper, editable) {
  const mine = item.author_id === state.me.id;
  return el("li", {},
    isShopper && editable
      ? el("input", { type: "checkbox", checked: item.bought, "aria-label": item.name,
          onchange: () => setBought(item, !item.bought) })
      : null,
    " ",
    el("span", { class: "name" }, itemLabel(item)),
    item.price !== null ? el("span", { class: "price" }, ` @ ${money(item.price)}`) : null,
    el("span", { class: "category" }, ` [${T.categories[item.category]}]`),
    el("span", { class: "author" }, ` · ${item.author_name}`),
    item.note ? el("span", { class: "note" }, ` — ${item.note}`) : null,
    mine && !item.bought && editable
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

function tripRow(trip, editable) {
  const what = trip.items.map(itemLabel).join(", ");
  return el("li", {},
    `${trip.finished_at.slice(0, 10)} — ${T.itemsCount(trip.items.length)}: ${what} `,
    editable ? el("button", { type: "button", onclick: () => readdTrip(trip) }, T.addAllAgain) : null);
}

function memberRow(member, lst, isShopper) {
  const isOwner = member.id === lst.owner_id;
  return el("li", {},
    isOwner ? `${member.name} ${T.shopperMark}` : member.name,
    isShopper && !isOwner
      ? [
          " ",
          el("button", { type: "button", onclick: () => removeMember(member) }, T.remove),
          el("button", { type: "button", onclick: () => makeShopper(member) }, T.makeShopper),
        ]
      : null);
}

function frequentRow(entry, editable) {
  return el("li", {},
    `${entry.name}: ${T.tripsCount(entry.trips)} `,
    editable ? el("button", { type: "button", onclick: () => addOne(entry.name) }, T.addToList) : null);
}

function addForm() {
  const name = el("input", { type: "text" });
  const quantity = el("input", { type: "number", min: 1, max: 99, value: "1" });
  const note = el("input", { type: "text" });
  const category = select(CATEGORIES.map((c) => [c, T.categories[c]]), "Other");
  const price = el("input", { type: "number", min: 0, step: "0.01" });
  return form(() => addItem(name.value, quantity.value, note.value, category.value, price.value),
    labeled("item-name", T.itemName, name),
    labeled("item-quantity", T.quantity, quantity),
    labeled("item-note", T.note, note),
    labeled("item-category", T.category, category),
    labeled("item-price", T.price, price),
    el("button", { type: "submit" }, T.add));
}

function shopperTools(lst) {
  const budget = el("input", { type: "number", min: 0, step: "0.01",
    value: lst.budget === null ? "" : money(lst.budget) });
  const title = el("input", { type: "text" });
  return [
    form(() => updateList({ budget: toCents(budget.value) }),
      labeled("list-budget", T.budget, budget),
      el("button", { type: "submit" }, T.saveBudget)),
    form(() => updateList({ title: title.value }),
      labeled("list-new-title", T.newTitle, title),
      el("button", { type: "submit" }, T.rename)),
  ];
}

function listView() {
  const lst = state.current;
  const isShopper = lst.owner_id === state.me.id;
  const editable = !lst.archived;
  const toBuy = state.items.filter((item) => !item.bought && (!state.filter || item.category === state.filter));
  const bought = state.items.filter((item) => item.bought);
  const filter = select([["", T.allCategories], ...CATEGORIES.map((c) => [c, T.categories[c]])], state.filter);
  filter.addEventListener("change", () => { state.filter = filter.value; render(); });
  const summary = state.summary;

  return el("section", { class: "list" },
    el("h2", {}, lst.title),
    el("p", {}, `${T.shareId} `, el("code", {}, lst.id)),
    lst.archived ? el("p", { class: "archived" }, T.archivedNote) : null,
    isShopper
      ? el("button", { type: "button", onclick: () => updateList({ archived: !lst.archived }) },
          lst.archived ? T.restoreList : T.archiveList)
      : el("button", { type: "button", onclick: leaveList }, T.leaveList),
    isShopper ? shopperTools(lst) : null,
    el("p", { class: "total" }, `${T.total} ${money(summary.to_buy + summary.bought)}`),
    summary.over_budget ? el("p", { class: "over-budget" }, T.overBudget) : null,
    editable ? addForm() : null,
    el("h3", {}, T.toBuy),
    labeled("show-category", T.showCategory, filter),
    el("ul", { "aria-label": T.toBuy }, toBuy.map((item) => itemRow(item, isShopper, editable))),
    el("h3", {}, T.bought),
    el("ul", { "aria-label": T.bought }, bought.map((item) => itemRow(item, isShopper, editable))),
    isShopper && editable
      ? el("button", { type: "button", disabled: bought.length === 0, onclick: finishTrip }, T.finish)
      : null,
    el("h3", {}, T.history),
    el("ul", { "aria-label": T.history }, state.trips.map((trip) => tripRow(trip, editable))),
    el("h3", {}, T.oftenBought),
    el("ul", { "aria-label": T.oftenBought }, state.frequent.map((entry) => frequentRow(entry, editable))),
    el("h3", {}, T.members),
    el("ul", { "aria-label": T.members }, lst.members.map((m) => memberRow(m, lst, isShopper))));
}

function render() {
  const root = document.getElementById("app");
  const token = localStorage.getItem(TOKEN_KEY);
  let body;
  if (!token) body = [signUpView()];
  else if (!state.me) body = [el("p", {}, T.loading)];
  else body = [...listsView(), state.current && state.current.members ? listView() : null];
  root.replaceChildren(
    el("h1", {}, T.appTitle),
    state.error ? el("p", { role: "alert", class: "error" }, state.error) : null,
    ...body,
  );
}

if (localStorage.getItem(TOKEN_KEY)) run(loadAccount);
else render();
