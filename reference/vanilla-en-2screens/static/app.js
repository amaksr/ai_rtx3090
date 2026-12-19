// Shopping list UI, the second reference: the same stories with another page structure.
// It checks that the acceptance tests demand only what the stories say.
// - "My lists" and the open list are two screens; a reload opens the same list again.
// - Comments open inside the line of the item, and labels wrap their inputs.
// - The sections of the open list stand in another order.

const T = {
  backToLists: "Back to my lists",
  appTitle: "Shopping list",
  yourName: "Your name",
  start: "Start",
  signedInAs: "Signed in as",
  loading: "Loading…",
  listTitle: "List title",
  createList: "Create list",
  listId: "List ID",
  joinList: "Join list",
  myLists: "My lists",
  archivedLists: "Archived lists",
  open: "Open",
  shareId: "Share this ID with your family:",
  itemName: "Item name",
  quantity: "Quantity",
  note: "Note",
  category: "Category",
  price: "Price",
  add: "Add",
  showCategory: "Show category",
  allCategories: "All categories",
  categories: {
    Produce: "Produce",
    Dairy: "Dairy",
    Bakery: "Bakery",
    Meat: "Meat",
    Household: "Household",
    Other: "Other",
  },
  toBuy: "To buy",
  bought: "Bought",
  increase: "Increase quantity",
  decrease: "Decrease quantity",
  delete: "Delete",
  finish: "Finish shopping",
  history: "History",
  addAllAgain: "Add all again",
  itemsCount: (n) => (n === 1 ? "1 item" : `${n} items`),
  total: "Total:",
  budget: "Budget",
  saveBudget: "Save budget",
  overBudget: "Over budget",
  members: "Members",
  shopperMark: "(shopper)",
  remove: "Remove",
  makeShopper: "Make shopper",
  leaveList: "Leave list",
  newTitle: "New title",
  rename: "Rename",
  oftenBought: "Often bought",
  tripsCount: (n) => (n === 1 ? "1 trip" : `${n} trips`),
  addToList: "Add to list",
  archiveList: "Archive list",
  restoreList: "Restore list",
  archivedNote: "This list is archived.",
  helperMark: "(helper)",
  makeHelper: "Make helper",
  makeMember: "Make member",
  unit: "Unit",
  units: { pcs: "pcs", kg: "kg", l: "l", pack: "pack" },
  notAvailable: "Not available",
  backToList: "Back to list",
  comments: "Comments",
  comment: "Comment",
  send: "Send",
  commentsCount: (n) => (n === 1 ? "1 comment" : `${n} comments`),
  recentlyDeleted: "Recently deleted",
  restore: "Restore",
  templates: "Templates",
  templateName: "Template name",
  saveTemplate: "Save as template",
  useTemplate: "Use",
  deleteTemplate: "Delete template",
  urgent: "Urgent",
  markUrgent: "Mark as urgent",
  notUrgent: "Not urgent",
  activity: "Activity",
  actions: {
    item_added: "added",
    item_deleted: "deleted",
    item_restored: "restored",
    item_bought: "bought",
    item_unbought: "not bought",
    item_unavailable: "not available",
    item_available: "available again",
    trip_finished: "finished a trip",
    trip_readded: "added a trip again",
    template_used: "used template",
    member_joined: "joined",
    member_left: "left",
    member_removed: "removed",
    shopper_changed: "made shopper",
    list_renamed: "renamed the list to",
    list_archived: "archived the list",
    list_restored: "restored the list",
  },
};

const CATEGORIES = ["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"];
const UNITS = ["pcs", "kg", "l", "pack"];
const TOKEN_KEY = "shopping_token";
const LIST_KEY = "open_list"; // the list to open again after a reload

const state = {
  me: null,
  lists: [],
  current: null, // the open list, with members
  items: [],
  trips: [],
  summary: null,
  frequent: [],
  deleted: [],
  templates: [],
  activity: [],
  commentsOf: null, // id of the item whose comments are open
  comments: [],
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
  const open = sessionStorage.getItem(LIST_KEY);
  if (open && state.lists.some((lst) => lst.id === open)) {
    state.current = { id: open };
    await refreshList();
  }
}

function closeList() {
  sessionStorage.removeItem(LIST_KEY);
  state.current = null;
}

async function refreshList() {
  const id = encodeURIComponent(state.current.id);
  [state.current, state.items, state.trips, state.summary, state.frequent, state.deleted,
    state.templates, state.activity, state.lists] =
    await Promise.all([
      api(`/api/lists/${id}`),
      api(`/api/lists/${id}/items`),
      api(`/api/lists/${id}/trips`),
      api(`/api/lists/${id}/summary`),
      api(`/api/lists/${id}/frequent`),
      api(`/api/lists/${id}/deleted`),
      api("/api/templates"),
      api(`/api/lists/${id}/activity`),
      api("/api/lists"),
    ]);
  const commented = state.items.find((item) => item.id === state.commentsOf && !item.unavailable);
  if (!commented) state.commentsOf = null;
  state.comments = commented ? await api(`/api/items/${commented.id}/comments`) : [];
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
    state.commentsOf = null;
    await refreshList();
    sessionStorage.setItem(LIST_KEY, id);
  });

const inList = (action) =>
  run(async () => {
    await action();
    await refreshList();
  });

const listPath = () => `/api/lists/${encodeURIComponent(state.current.id)}`;

const addItem = (name, quantity, unit, note, category, price) =>
  inList(() =>
    api(`${listPath()}/items`, {
      method: "POST",
      body: { name, quantity: Number(quantity) || 1, unit, note: note.trim() ? note : null, category,
        price: toCents(price) },
    }),
  );

const addOne = (name, unit) =>
  inList(() => api(`${listPath()}/items`, { method: "POST", body: { name, unit } }));

const changeQuantity = (item, delta) =>
  inList(() => api(`/api/items/${item.id}`, { method: "PATCH", body: { quantity: item.quantity + delta } }));

const setUrgent = (item, urgent) =>
  inList(() => api(`/api/items/${item.id}`, { method: "PATCH", body: { urgent } }));

const deleteItem = (item) => inList(() => api(`/api/items/${item.id}`, { method: "DELETE" }));

const setBought = (item, bought) =>
  inList(() => api(`/api/items/${item.id}/bought`, { method: "PUT", body: { bought } }));

const setUnavailable = (item, unavailable) =>
  inList(() => api(`/api/items/${item.id}/unavailable`, { method: "PUT", body: { unavailable } }));

const restoreItem = (item) => inList(() => api(`/api/items/${item.id}/restore`, { method: "POST" }));

const openComments = (item) => inList(() => { state.commentsOf = item.id; });

const sendComment = (text) =>
  inList(() => api(`/api/items/${state.commentsOf}/comments`, { method: "POST", body: { text } }));

const saveTemplate = (name) => inList(() => api(`${listPath()}/templates`, { method: "POST", body: { name } }));

const useTemplate = (template) =>
  inList(() => api(`${listPath()}/templates/${template.id}/use`, { method: "POST" }));

const deleteTemplate = (template) => inList(() => api(`/api/templates/${template.id}`, { method: "DELETE" }));

const finishTrip = () => inList(() => api(`${listPath()}/trips`, { method: "POST" }));

const readdTrip = (trip) => inList(() => api(`/api/trips/${trip.id}/readd`, { method: "POST" }));

const updateList = (changes) => inList(() => api(listPath(), { method: "PATCH", body: changes }));

const removeMember = (member) =>
  inList(() => api(`${listPath()}/members/${member.id}`, { method: "DELETE" }));

const setRole = (member, role) =>
  inList(() => api(`${listPath()}/members/${member.id}/role`, { method: "PUT", body: { role } }));

const makeShopper = (member) =>
  inList(() => api(`${listPath()}/owner`, { method: "PUT", body: { user_id: member.id } }));

const leaveList = () =>
  run(async () => {
    await api(`${listPath()}/leave`, { method: "POST" });
    closeList();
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
  return el("div", { class: id }, el("label", {}, el("span", {}, label), " ", input));
}

function form(onSubmit, ...children) {
  return el("form", { onsubmit: (event) => { event.preventDefault(); onSubmit(); } }, ...children);
}

function select(options, value) {
  const node = el("select", {}, options.map(([v, text]) => el("option", { value: v }, text)));
  node.value = value;
  return node;
}

function textButton(text, onclick) {
  return el("button", { type: "button", onclick }, text);
}

function itemLabel(item) {
  if (item.unit !== "pcs") return `${item.name} (${item.quantity} ${T.units[item.unit]})`;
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

function itemDetails(item) {
  return [
    el("span", { class: "name" }, itemLabel(item)),
    item.urgent ? el("strong", { class: "urgent" }, ` ${T.urgent}`) : null,
    item.price !== null ? el("span", { class: "price" }, ` @ ${money(item.price)}`) : null,
    el("span", { class: "category" }, ` [${T.categories[item.category]}]`),
    el("span", { class: "author" }, ` · ${item.author_name}`),
    item.note ? el("span", { class: "note" }, ` — ${item.note}`) : null,
    item.comments ? el("span", { class: "comments-count" }, ` · ${T.commentsCount(item.comments)}`) : null,
  ];
}

// An item in "To buy" or "Bought". `buys`: the user is the shopper or a helper.
function itemRow(item, buys, editable) {
  const mine = item.author_id === state.me.id;
  return el("li", {},
    buys && editable
      ? el("input", { type: "checkbox", checked: item.bought, "aria-label": item.name,
          onchange: () => setBought(item, !item.bought) })
      : null,
    " ",
    itemDetails(item),
    " ",
    mine && !item.bought && editable
      ? [
          el("button", { type: "button", "aria-label": T.increase, title: T.increase,
            disabled: item.quantity >= 99, onclick: () => changeQuantity(item, 1) }, "+"),
          el("button", { type: "button", "aria-label": T.decrease, title: T.decrease,
            disabled: item.quantity <= 1, onclick: () => changeQuantity(item, -1) }, "−"),
          textButton(T.delete, () => deleteItem(item)),
          textButton(item.urgent ? T.notUrgent : T.markUrgent, () => setUrgent(item, !item.urgent)),
        ]
      : null,
    buys && !item.bought && editable ? textButton(T.notAvailable, () => setUnavailable(item, true)) : null,
    textButton(T.comments, () => openComments(item)),
    item.id === state.commentsOf ? commentsView(editable) : null);
}

function unavailableRow(item, buys, editable) {
  return el("li", {}, itemDetails(item), " ",
    buys && editable ? textButton(T.backToList, () => setUnavailable(item, false)) : null);
}

function deletedRow(item, editable) {
  return el("li", {}, `${itemLabel(item)} · ${item.author_name} `,
    item.author_id === state.me.id && editable ? textButton(T.restore, () => restoreItem(item)) : null);
}

function commentsView(editable) {
  const item = state.items.find((i) => i.id === state.commentsOf);
  if (!item) return null;
  const text = el("input", { type: "text" });
  return el("section", { class: "comments" },
    el("ul", { "aria-label": T.comments },
      state.comments.map((c) => el("li", {}, `${c.author_name}: ${c.text}`))),
    editable
      ? form(() => sendComment(text.value),
          labeled("comment-text", T.comment, text),
          el("button", { type: "submit" }, T.send))
      : null);
}

function templateRow(template, editable) {
  return el("li", {}, `${template.name}: ${T.itemsCount(template.items.length)} `,
    editable ? textButton(T.useTemplate, () => useTemplate(template)) : null,
    textButton(T.deleteTemplate, () => deleteTemplate(template)));
}

function templatesView(editable) {
  const name = el("input", { type: "text" });
  return [
    el("h3", {}, T.templates),
    form(() => saveTemplate(name.value),
      labeled("template-name", T.templateName, name),
      el("button", { type: "submit" }, T.saveTemplate)),
    el("ul", { "aria-label": T.templates }, state.templates.map((tpl) => templateRow(tpl, editable))),
  ];
}

function activityRow(entry) {
  const subject = entry.subject === null ? "" : ` ${entry.subject}`;
  return el("li", {}, `${entry.user_name}: ${T.actions[entry.action]}${subject}`);
}

function tripRow(trip, editable) {
  const what = trip.items.map(itemLabel).join(", ");
  return el("li", {},
    `${trip.finished_at.slice(0, 10)} — ${T.itemsCount(trip.items.length)}: ${what} `,
    editable ? el("button", { type: "button", onclick: () => readdTrip(trip) }, T.addAllAgain) : null);
}

function memberRow(member, lst, isShopper) {
  const isOwner = member.id === lst.owner_id;
  const isHelper = member.role === "helper";
  const mark = isOwner ? ` ${T.shopperMark}` : isHelper ? ` ${T.helperMark}` : "";
  return el("li", {},
    member.name + mark,
    isShopper && !isOwner
      ? [
          " ",
          el("button", { type: "button", onclick: () => removeMember(member) }, T.remove),
          el("button", { type: "button", onclick: () => makeShopper(member) }, T.makeShopper),
          textButton(isHelper ? T.makeMember : T.makeHelper,
            () => setRole(member, isHelper ? "member" : "helper")),
        ]
      : null);
}

function frequentRow(entry, editable) {
  return el("li", {},
    `${entry.unit === "pcs" ? entry.name : `${entry.name}, ${T.units[entry.unit]}`}: ${T.tripsCount(entry.trips)} `,
    editable ? el("button", { type: "button", onclick: () => addOne(entry.name, entry.unit) }, T.addToList) : null);
}

function addForm() {
  const name = el("input", { type: "text" });
  const quantity = el("input", { type: "number", min: 1, max: 99, value: "1" });
  const unit = select(UNITS.map((u) => [u, T.units[u]]), "pcs");
  const note = el("input", { type: "text" });
  const category = select(CATEGORIES.map((c) => [c, T.categories[c]]), "Other");
  const price = el("input", { type: "number", min: 0, step: "0.01" });
  return form(() => addItem(name.value, quantity.value, unit.value, note.value, category.value, price.value),
    labeled("item-name", T.itemName, name),
    labeled("item-quantity", T.quantity, quantity),
    labeled("item-unit", T.unit, unit),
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
  const buys = isShopper || lst.members.some((m) => m.id === state.me.id && m.role === "helper");
  const editable = !lst.archived;
  const toBuy = state.items
    .filter((item) => !item.bought && !item.unavailable && (!state.filter || item.category === state.filter))
    .sort((a, b) => b.urgent - a.urgent); // stable: the order inside each group stays
  const unavailable = state.items.filter((item) => item.unavailable);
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
    el("h3", {}, T.members),
    el("ul", { "aria-label": T.members }, lst.members.map((m) => memberRow(m, lst, isShopper))),
    el("h3", {}, T.activity),
    el("ul", { "aria-label": T.activity }, state.activity.map(activityRow)),
    editable ? addForm() : null,
    el("h3", {}, T.toBuy),
    labeled("show-category", T.showCategory, filter),
    el("ul", { "aria-label": T.toBuy }, toBuy.map((item) => itemRow(item, buys, editable))),
    el("h3", {}, T.notAvailable),
    el("ul", { "aria-label": T.notAvailable }, unavailable.map((item) => unavailableRow(item, buys, editable))),
    el("h3", {}, T.bought),
    el("ul", { "aria-label": T.bought }, bought.map((item) => itemRow(item, buys, editable))),
    buys && editable
      ? el("button", { type: "button", disabled: bought.length === 0, onclick: finishTrip }, T.finish)
      : null,
    el("h3", {}, T.recentlyDeleted),
    el("ul", { "aria-label": T.recentlyDeleted }, state.deleted.map((item) => deletedRow(item, editable))),
    templatesView(editable),
    el("h3", {}, T.history),
    el("ul", { "aria-label": T.history }, state.trips.map((trip) => tripRow(trip, editable))),
    el("h3", {}, T.oftenBought),
    el("ul", { "aria-label": T.oftenBought }, state.frequent.map((entry) => frequentRow(entry, editable))));
}

function render() {
  const root = document.getElementById("app");
  const token = localStorage.getItem(TOKEN_KEY);
  let body;
  if (!token) body = [signUpView()];
  else if (!state.me) body = [el("p", {}, T.loading)];
  else if (state.current && state.current.members) {
    body = [textButton(T.backToLists, () => run(async () => {
      closeList();
      state.lists = await api("/api/lists");
    })), listView()];
  } else body = listsView();
  root.replaceChildren(
    el("h1", {}, T.appTitle),
    state.error ? el("p", { role: "alert", class: "error" }, state.error) : null,
    ...body,
  );
}

if (localStorage.getItem(TOKEN_KEY)) run(loadAccount);
else render();
