// Shopping list UI. Renders into <main id="app">.
// One state object, one api() wrapper, one render() per view (research.md R12).
// Every action refetches the affected data and re-renders in place — no full reloads.

const CATEGORIES = ["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"];
const UNITS = ["pcs", "kg", "l", "pack"];
const ACTION_TEXTS = {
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
};

const state = {
  token: localStorage.getItem("shopping_token") || null,
  user: null,
  lists: [],
  openListId: null,
  list: null, // open list detail (with members)
  items: [],
  deleted: [],
  trips: [],
  frequent: [],
  templates: [],
  activity: [],
  summary: null,
  categoryFilter: "All categories",
  openCommentsItemId: null,
  comments: [],
  error: null,
};

const appEl = document.getElementById("app");

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function money(cents) {
  return (cents / 100).toFixed(2);
}

function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

// quantity display rule (contracts/ui.md): pcs as `Milk` / `Milk (3)`,
// any other unit always shows quantity and unit: `Flour (1 kg)`.
function itemLabel(it) {
  if (it.unit === "pcs") {
    return it.quantity > 1 ? `${it.name} (${it.quantity})` : it.name;
  }
  return `${it.name} (${it.quantity} ${it.unit})`;
}

async function api(path, opts = {}) {
  const headers = {};
  if (state.token) headers["Authorization"] = "Bearer " + state.token;
  let body = opts.body;
  if (opts.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.json);
  }
  let res;
  try {
    res = await fetch("/api" + path, { method: opts.method || "GET", headers, body });
  } catch (e) {
    state.error = "Network error";
    throw e;
  }
  if (res.status === 401) {
    localStorage.removeItem("shopping_token");
    state.token = null;
    state.user = null;
    state.openListId = null;
    render();
    throw new Error("signed out");
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = new Error((data && JSON.stringify(data.detail)) || `Request failed (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return data;
}

function myRole() {
  if (!state.list) return null;
  const m = state.list.members.find((m) => m.id === state.user.id);
  return m ? m.role : null;
}

const isShopper = () => myRole() === "shopper";
const isHelper = () => myRole() === "helper";
const canShop = () => isShopper() || isHelper(); // tick items off, finish trips
const isArchived = () => !!state.list && state.list.archived;

// ------------------------------------------------------------------ data loading

async function loadLists() {
  state.lists = await api("/lists");
}

async function loadOpenListData() {
  const id = state.openListId;
  const [list, items, deleted, trips, frequent, activity, templates, summary] =
    await Promise.all([
      api(`/lists/${encodeURIComponent(id)}`),
      api(`/lists/${encodeURIComponent(id)}/items`),
      api(`/lists/${encodeURIComponent(id)}/deleted`),
      api(`/lists/${encodeURIComponent(id)}/trips`),
      api(`/lists/${encodeURIComponent(id)}/frequent`),
      api(`/lists/${encodeURIComponent(id)}/activity`),
      api("/templates"),
      api(`/lists/${encodeURIComponent(id)}/summary`),
    ]);
  state.list = list;
  state.items = items;
  state.deleted = deleted;
  state.trips = trips;
  state.frequent = frequent;
  state.activity = activity;
  state.templates = templates;
  state.summary = summary;
  if (!list.members.some((m) => m.id === state.user.id)) {
    state.openListId = null; // removed or left
    await loadLists();
  }
  await loadComments();
}

async function loadComments() {
  if (state.openCommentsItemId == null) {
    state.comments = [];
    return;
  }
  state.comments = await api(`/items/${state.openCommentsItemId}/comments`);
}

// ------------------------------------------------------------------------ views

function render() {
  state.error = state.error || null;
  const errorHtml = state.error ? `<p class="error">${esc(state.error)}</p>` : "";
  if (!state.user) {
    appEl.innerHTML =
      errorHtml +
      `<form data-action="start">
         <h1>Shopping list</h1>
         <label>Your name <input type="text" name="name" autocomplete="off"></label>
         <button type="submit">Start</button>
       </form>`;
    return;
  }
  if (state.openListId == null || !state.list) {
    appEl.innerHTML = errorHtml + homeHtml();
    return;
  }
  appEl.innerHTML = errorHtml + openListHtml();
}

function homeHtml() {
  const mine = state.lists.filter((l) => !l.archived);
  const archived = state.lists.filter((l) => l.archived);
  const listItems = (lists) =>
    lists
      .map(
        (l) =>
          `<li><span class="list-title">${esc(l.title)}</span>
             <button data-action="open-list" data-id="${esc(l.id)}">Open</button></li>`
      )
      .join("");
  return `
    <h1>${esc(state.user.name)}</h1>
    <form data-action="create-list">
      <label>List title <input type="text" name="title" autocomplete="off"></label>
      <button type="submit">Create list</button>
    </form>
    <form data-action="join-list">
      <label>List ID <input type="text" name="id" autocomplete="off"></label>
      <button type="submit">Join list</button>
    </form>
    <ul aria-label="My lists">${listItems(mine)}</ul>
    <ul aria-label="Archived lists">${listItems(archived)}</ul>`;
}

function openListHtml() {
  const l = state.list;
  const archived = isArchived();
  const archivedNote = archived ? `<p>This list is archived.</p>` : "";
  return `
    <h1>${esc(l.title)}</h1>
    <p class="list-id">${esc(l.id)}</p>
    <button data-action="back-home">Back</button>
    ${archivedNote}
    ${addFormHtml()}
    ${budgetHtml()}
    ${filterHtml()}
    ${finishHtml()}
    ${toBuyHtml()}
    ${boughtHtml()}
    ${notAvailableHtml()}
    ${membersHtml()}
    ${historyHtml()}
    ${frequentHtml()}
    ${deletedHtml()}
    ${templatesHtml()}
    ${commentsHtml()}
    ${activityHtml()}
    ${listControlsHtml()}`;
}

function addFormHtml() {
  if (isArchived()) return ""; // hidden when archived
  const categoryOptions = CATEGORIES.map(
    (c) => `<option value="${c}"${c === "Other" ? " selected" : ""}>${c}</option>`
  ).join("");
  const unitOptions = UNITS.map(
    (u) => `<option value="${u}"${u === "pcs" ? " selected" : ""}>${u}</option>`
  ).join("");
  return `
    <form data-action="add-item">
      <span class="field"><label for="f-name">Item name</label>
        <input id="f-name" type="text" name="name" autocomplete="off" required></span>
      <span class="field"><label for="f-quantity">Quantity</label>
        <input id="f-quantity" type="number" name="quantity" min="1" max="99" step="1" value="1"></span>
      <span class="field"><label for="f-note">Note</label>
        <input id="f-note" type="text" name="note" autocomplete="off"></span>
      <span class="field"><label for="f-category">Category</label>
        <select id="f-category" name="category">${categoryOptions}</select></span>
      <span class="field"><label for="f-unit">Unit</label>
        <select id="f-unit" name="unit">${unitOptions}</select></span>
      <span class="field"><label for="f-price">Price</label>
        <input id="f-price" type="number" name="price" min="0" step="0.01" placeholder="0.00"></span>
      <button type="submit">Add</button>
    </form>`;
}

function budgetHtml() {
  const total = (state.summary ? state.summary.to_buy + state.summary.bought : 0);
  const over = state.summary && state.summary.over_budget
    ? `<span class="over-budget">Over budget</span>` : "";
  let controls = "";
  if (isShopper()) {
    const budgetValue = state.list.budget == null ? "" : money(state.list.budget);
    controls = `
      <form data-action="save-budget" class="budget-form">
        <label>Budget <input type="number" name="budget" min="0" step="0.01" value="${budgetValue}"></label>
        <button type="submit">Save budget</button>
      </form>`;
  }
  return `<div class="budget">${controls}<p>Total: ${money(total)} ${over}</p></div>`;
}

function filterHtml() {
  const options = ["All categories", ...CATEGORIES]
    .map(
      (c) =>
        `<option value="${esc(c)}"${state.categoryFilter === c ? " selected" : ""}>${esc(c)}</option>`
    )
    .join("");
  return `<span class="field"><label for="f-filter">Show category</label>
    <select id="f-filter" data-action="filter-change" name="categoryFilter">${options}</select></span>`;
}

function finishHtml() {
  if (!canShop() || isArchived()) return "";
  const boughtCount = state.items.filter((it) => it.bought).length;
  return `<button data-action="finish-trip"${boughtCount === 0 ? " disabled" : ""}>Finish shopping</button>`;
}

function toBuyItems() {
  let items = state.items.filter((it) => !it.bought && !it.unavailable);
  if (state.categoryFilter !== "All categories") {
    items = items.filter((it) => it.category === state.categoryFilter);
  }
  // urgent first, creation order kept within each group (stable sort)
  return [...items.filter((it) => it.urgent), ...items.filter((it) => !it.urgent)];
}

function itemMeta(it) {
  const bits = [`<span class="author">${esc(it.author_name)}</span>`];
  if (it.note) bits.push(`<span class="note">${esc(it.note)}</span>`);
  bits.push(`<span class="category">${esc(it.category)}</span>`);
  if (it.price != null) bits.push(`<span class="price">@ ${money(it.price)}</span>`);
  if (it.urgent) bits.push(`<span class="urgent">Urgent</span>`);
  if (it.comments > 0) bits.push(`<span class="comment-count">${plural(it.comments, "comment")}</span>`);
  return bits.join(" ");
}

function checkboxHtml(it) {
  if (!canShop() || it.unavailable || isArchived()) return "";
  return `<input type="checkbox" data-action="toggle-bought" data-id="${it.id}"
            aria-label="${esc(itemLabel(it))}"${it.bought ? " checked" : ""}>`;
}

function toBuyRow(it) {
  const own = it.author_id === state.user.id;
  const buttons = [];
  if (own && !isArchived()) {
    buttons.push(`<button data-action="inc-quantity" data-id="${it.id}"${it.quantity >= 99 ? " disabled" : ""}>Increase quantity</button>`);
    buttons.push(`<button data-action="dec-quantity" data-id="${it.id}"${it.quantity <= 1 ? " disabled" : ""}>Decrease quantity</button>`);
    buttons.push(`<button data-action="delete-item" data-id="${it.id}">Delete</button>`);
    buttons.push(`<button data-action="toggle-urgent" data-id="${it.id}">${it.urgent ? "Not urgent" : "Mark as urgent"}</button>`);
  }
  if (canShop() && !isArchived()) {
    buttons.push(`<button data-action="toggle-unavailable" data-id="${it.id}">Not available</button>`);
  }
  buttons.push(`<button data-action="comments" data-id="${it.id}">Comments</button>`);
  return `<li class="item" data-item-id="${it.id}">
      ${checkboxHtml(it)} <strong>${esc(itemLabel(it))}</strong> ${itemMeta(it)}
      <span class="actions">${buttons.join(" ")}</span>
    </li>`;
}

function boughtRow(it) {
  const buttons = [`<button data-action="comments" data-id="${it.id}">Comments</button>`];
  return `<li class="item" data-item-id="${it.id}">
      ${checkboxHtml(it)} <strong>${esc(itemLabel(it))}</strong> ${itemMeta(it)}
      <span class="actions">${buttons.join(" ")}</span>
    </li>`;
}

function toBuyHtml() {
  const rows = toBuyItems().map(toBuyRow).join("");
  return `<ul aria-label="To buy">${rows}</ul>`;
}

function boughtHtml() {
  const rows = state.items.filter((it) => it.bought).map(boughtRow).join("");
  return `<ul aria-label="Bought">${rows}</ul>`;
}

function notAvailableHtml() {
  const rows = state.items
    .filter((it) => it.unavailable)
    .map(
      (it) => `<li class="item" data-item-id="${it.id}">
        <strong>${esc(itemLabel(it))}</strong> ${itemMeta(it)}
        <span class="actions">${
          canShop() && !isArchived()
            ? `<button data-action="toggle-unavailable" data-id="${it.id}">Back to list</button>`
            : ""
        }</span>
      </li>`
    )
    .join("");
  return `<ul aria-label="Not available">${rows}</ul>`;
}

function membersHtml() {
  const shopper = isShopper();
  const rows = state.list.members
    .map((m) => {
      const suffix = m.role === "shopper" ? " (shopper)" : m.role === "helper" ? " (helper)" : "";
      const buttons = [];
      if (shopper) {
        if (m.id !== state.user.id) {
          buttons.push(`<button data-action="remove-member" data-user-id="${m.id}">Remove</button>`);
          buttons.push(`<button data-action="make-shopper" data-user-id="${m.id}">Make shopper</button>`);
          if (m.role === "member") {
            buttons.push(`<button data-action="make-helper" data-user-id="${m.id}">Make helper</button>`);
          } else if (m.role === "helper") {
            buttons.push(`<button data-action="make-member" data-user-id="${m.id}">Make member</button>`);
          }
        }
      }
      return `<li><span class="member-name">${esc(m.name)}${suffix}</span>
        <span class="actions">${buttons.join(" ")}</span></li>`;
    })
    .join("");
  return `<ul aria-label="Members">${rows}</ul>`;
}

function historyHtml() {
  const rows = state.trips
    .map(
      (t) => `<li>
        <span class="trip-date">${esc(t.finished_at.slice(0, 10))}</span>
        <span class="trip-count">${plural(t.items.length, "item")}</span>
        <span class="actions">${
          !isArchived()
            ? `<button data-action="readd-trip" data-trip-id="${t.id}">Add all again</button>`
            : ""
        }</span>
      </li>`
    )
    .join("");
  return `<ul aria-label="History">${rows}</ul>`;
}

function frequentHtml() {
  const rows = state.frequent
    .map((e) => {
      const label = e.unit === "pcs" ? `${e.name}: ${e.trips} trip${e.trips === 1 ? "" : "s"}`
        : `${e.name}, ${e.unit}: ${e.trips} trip${e.trips === 1 ? "" : "s"}`;
      return `<li><span class="frequent-label">${esc(label)}</span>
        <span class="actions">${
          !isArchived()
            ? `<button data-action="add-to-list" data-name="${esc(e.name)}" data-unit="${esc(e.unit)}">Add to list</button>`
            : ""
        }</span></li>`;
    })
    .join("");
  return `<ul aria-label="Often bought">${rows}</ul>`;
}

function deletedHtml() {
  const rows = state.deleted
    .map((it) => `<li class="item">
        <strong>${esc(itemLabel(it))}</strong> <span class="author">${esc(it.author_name)}</span>
        <span class="actions">${
          it.author_id === state.user.id && !isArchived()
            ? `<button data-action="restore-item" data-id="${it.id}">Restore</button>`
            : ""
        }</span>
      </li>`)
    .join("");
  return `<ul aria-label="Recently deleted">${rows}</ul>`;
}

function templatesHtml() {
  const rows = state.templates
    .map(
      (t) => `<li>
        <span class="template-label">${esc(t.name)}: ${plural(t.items.length, "item")}</span>
        <span class="actions">
          ${!isArchived() ? `<button data-action="use-template" data-id="${t.id}">Use</button>` : ""}
          <button data-action="delete-template" data-id="${t.id}">Delete template</button>
        </span>
      </li>`
    )
    .join("");
  return `
    <form data-action="save-template">
      <label>Template name <input type="text" name="name" autocomplete="off"></label>
      <button type="submit">Save as template</button>
    </form>
    <ul aria-label="Templates">${rows}</ul>`;
}

function commentsHtml() {
  if (state.openCommentsItemId == null) return "";
  const rows = state.comments
    .map(
      (c) => `<li><span class="comment-text">${esc(c.text)}</span>
        <span class="author">${esc(c.author_name)}</span></li>`
    )
    .join("");
  const form = isArchived()
    ? ""
    : `<form data-action="send-comment">
         <label>Comment <input type="text" name="text" autocomplete="off"></label>
         <button type="submit">Send</button>
       </form>`;
  return `<ul aria-label="Comments">${rows}</ul>${form}`;
}

function activityHtml() {
  const rows = state.activity
    .map((a) => {
      const text = ACTION_TEXTS[a.action] || a.action;
      const subject = a.subject == null ? "" : ` ${esc(a.subject)}`;
      return `<li>${esc(a.user_name)}: ${esc(text)}${subject}</li>`;
    })
    .join("");
  return `<ul aria-label="Activity">${rows}</ul>`;
}

function listControlsHtml() {
  const parts = [];
  if (isShopper()) {
    parts.push(`
      <form data-action="rename">
        <label>New title <input type="text" name="title" autocomplete="off"></label>
        <button type="submit">Rename</button>
      </form>
      <button data-action="archive-toggle">${isArchived() ? "Restore list" : "Archive list"}</button>`);
  }
  if (myRole() === "member" || myRole() === "helper") {
    parts.push(`<button data-action="leave-list">Leave list</button>`);
  }
  return `<div class="list-controls">${parts.join(" ")}</div>`;
}

// ------------------------------------------------------------ event handling

async function refreshOpenList() {
  await loadOpenListData();
  render();
}

function findItem(id) {
  return state.items.find((it) => it.id === Number(id));
}

async function onSubmit(e) {
  e.preventDefault();
  const form = e.target.closest("form[data-action]");
  if (!form) return;
  const action = form.dataset.action;
  const el = form.elements;
  state.error = null;
  try {
    if (action === "start") {
      const user = await api("/users", { method: "POST", json: { name: el["name"].value } });
      state.token = user.token;
      localStorage.setItem("shopping_token", user.token);
      state.user = { id: user.id, name: user.name };
      await loadLists();
      render();
    } else if (action === "create-list") {
      await api("/lists", { method: "POST", json: { title: el["title"].value } });
      await loadLists();
      render();
    } else if (action === "join-list") {
      await api(`/lists/${encodeURIComponent(el["id"].value.trim())}/join`, { method: "POST" });
      await loadLists();
      render();
    } else if (action === "add-item") {
      const priceRaw = el["price"].value;
      await api(`/lists/${encodeURIComponent(state.openListId)}/items`, {
        method: "POST",
        json: {
          name: el["name"].value,
          quantity: el["quantity"].value === "" ? 1 : Number(el["quantity"].value),
          note: el["note"].value === "" ? null : el["note"].value,
          category: el["category"].value,
          unit: el["unit"].value,
          price: priceRaw === "" ? null : Math.round(Number(priceRaw) * 100),
        },
      });
      await refreshOpenList(); // render recreates the form: fields reset (Quantity 1, Category Other, Unit pcs)
    } else if (action === "save-budget") {
      const raw = el["budget"].value;
      await api(`/lists/${encodeURIComponent(state.openListId)}`, {
        method: "PATCH",
        json: { budget: raw === "" ? null : Math.round(Number(raw) * 100) },
      });
      await refreshOpenList();
    } else if (action === "rename") {
      await api(`/lists/${encodeURIComponent(state.openListId)}`, {
        method: "PATCH",
        json: { title: el["title"].value },
      });
      await loadLists();
      await refreshOpenList();
    } else if (action === "save-template") {
      await api(`/lists/${encodeURIComponent(state.openListId)}/templates`, {
        method: "POST",
        json: { name: el["name"].value },
      });
      state.templates = await api("/templates");
      render();
    } else if (action === "send-comment") {
      await api(`/items/${state.openCommentsItemId}/comments`, {
        method: "POST",
        json: { text: el["text"].value },
      });
      await refreshOpenList();
    }
  } catch (err) {
    if (err.message !== "signed out") state.error = err.message;
    render();
  }
}

async function onClick(e) {
  const btn = e.target.closest("button[data-action]");
  if (!btn) return;
  const action = btn.dataset.action;
  const id = btn.dataset.id;
  state.error = null;
  try {
    if (action === "open-list") {
      state.openListId = btn.dataset.id;
      state.openCommentsItemId = null;
      await refreshOpenList();
    } else if (action === "back-home") {
      state.openListId = null;
      state.list = null;
      state.openCommentsItemId = null;
      await loadLists();
      render();
    } else if (action === "inc-quantity" || action === "dec-quantity") {
      const it = findItem(id);
      const quantity = Math.min(99, Math.max(1, it.quantity + (action === "inc-quantity" ? 1 : -1)));
      await api(`/items/${id}`, { method: "PATCH", json: { quantity } });
      await refreshOpenList();
    } else if (action === "delete-item") {
      await api(`/items/${id}`, { method: "DELETE" });
      await refreshOpenList();
    } else if (action === "restore-item") {
      await api(`/items/${id}/restore`, { method: "POST" });
      await refreshOpenList();
    } else if (action === "toggle-urgent") {
      const it = findItem(id);
      await api(`/items/${id}`, { method: "PATCH", json: { urgent: !it.urgent } });
      await refreshOpenList();
    } else if (action === "toggle-unavailable") {
      const it = findItem(id);
      await api(`/items/${id}/unavailable`, { method: "PUT", json: { unavailable: !it.unavailable } });
      await refreshOpenList();
    } else if (action === "comments") {
      state.openCommentsItemId = state.openCommentsItemId === Number(id) ? null : Number(id);
      await refreshOpenList();
    } else if (action === "finish-trip") {
      await api(`/lists/${encodeURIComponent(state.openListId)}/trips`, { method: "POST" });
      await refreshOpenList();
    } else if (action === "readd-trip") {
      await api(`/trips/${btn.dataset.tripId}/readd`, { method: "POST" });
      await refreshOpenList();
    } else if (action === "add-to-list") {
      await api(`/lists/${encodeURIComponent(state.openListId)}/items`, {
        method: "POST",
        json: { name: btn.dataset.name, quantity: 1, unit: btn.dataset.unit },
      });
      await refreshOpenList();
    } else if (action === "remove-member") {
      await api(`/lists/${encodeURIComponent(state.openListId)}/members/${btn.dataset.userId}`, {
        method: "DELETE",
      });
      await refreshOpenList();
    } else if (action === "make-shopper") {
      await api(`/lists/${encodeURIComponent(state.openListId)}/owner`, {
        method: "PUT",
        json: { user_id: Number(btn.dataset.userId) },
      });
      await refreshOpenList();
    } else if (action === "make-helper" || action === "make-member") {
      await api(
        `/lists/${encodeURIComponent(state.openListId)}/members/${btn.dataset.userId}/role`,
        { method: "PUT", json: { role: action === "make-helper" ? "helper" : "member" } }
      );
      await refreshOpenList();
    } else if (action === "archive-toggle") {
      await api(`/lists/${encodeURIComponent(state.openListId)}`, {
        method: "PATCH",
        json: { archived: !isArchived() },
      });
      await loadLists();
      await refreshOpenList();
    } else if (action === "leave-list") {
      await api(`/lists/${encodeURIComponent(state.openListId)}/leave`, { method: "POST" });
      state.openListId = null;
      state.list = null;
      await loadLists();
      render();
    } else if (action === "use-template") {
      await api(`/lists/${encodeURIComponent(state.openListId)}/templates/${id}/use`, {
        method: "POST",
      });
      await refreshOpenList();
    } else if (action === "delete-template") {
      await api(`/templates/${id}`, { method: "DELETE" });
      state.templates = await api("/templates");
      render();
    }
  } catch (err) {
    if (err.message !== "signed out") state.error = err.message;
    render();
  }
}

async function onChange(e) {
  const el = e.target.closest("[data-action]");
  if (!el) return;
  const action = el.dataset.action;
  state.error = null;
  try {
    if (action === "toggle-bought") {
      await api(`/items/${el.dataset.id}/bought`, { method: "PUT", json: { bought: el.checked } });
      await refreshOpenList();
    } else if (action === "filter-change") {
      state.categoryFilter = el.value;
      render();
    }
  } catch (err) {
    if (err.message !== "signed out") state.error = err.message;
    render();
  }
}

appEl.addEventListener("submit", onSubmit);
appEl.addEventListener("click", onClick);
appEl.addEventListener("change", onChange);

// ------------------------------------------------------------------------ boot

async function boot() {
  if (state.token) {
    try {
      state.user = await api("/me"); // session restore (401 clears the token)
      await loadLists();
    } catch (err) {
      if (state.user == null) state.user = null;
    }
  }
  render();
}

boot();