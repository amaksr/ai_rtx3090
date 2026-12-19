// Shopping list UI (vanilla, no build step). Renders into <main id="app">.
// Every action updates the page without a full reload (FR-007); labels,
// button texts and list names are copied verbatim from the stories.

const state = {
  token: localStorage.getItem("shopping_token"),
  me: null,
  lists: [],
  openListId: null,
  openList: null,
  // open-list data
  items: [],
  summary: null,
  trips: [],
  frequent: [],
  deleted: [],
  templates: [],
  activity: [],
  // UI state
  showCategory: "all",
  openCommentsItemId: null,
  comments: {}, // itemId -> loaded comments (US-16)
  status: "",
  form: {}, // kept field values, so a failed request keeps the user's input
};

// ---------------------------------------------------------------------------
// fetch wrapper (T009)
// ---------------------------------------------------------------------------

async function api(path, options = {}) {
  const headers = {};
  if (state.token) headers["Authorization"] = "Bearer " + state.token;
  let body = options.body;
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  const method = options.method || (body !== undefined ? "POST" : "GET");
  let res;
  try {
    res = await fetch(path, { method, headers, body });
  } catch (e) {
    state.status = "Network error — please try again.";
    render();
    return null;
  }
  if (res.status === 204) return {};
  let data = null;
  try {
    data = await res.json();
  } catch (e) {
    data = null;
  }
  if (!res.ok) {
    state.status = errorText(res.status, data);
    return null;
  }
  state.status = "";
  return data;
}

function errorText(status, data) {
  if (status === 401) return "Please sign in again.";
  if (status === 403) return "You are not allowed to do that.";
  if (status === 404) return "Not found.";
  if (status === 409) {
    if (data && data.detail === "This list is archived")
      return "This list is archived.";
    return "That is not possible right now.";
  }
  if (status === 422) return "Please check your input.";
  return "Something went wrong (" + status + ").";
}

// ---------------------------------------------------------------------------
// form value persistence (keeps the user's input across re-renders and errors)
// ---------------------------------------------------------------------------

function captureForms() {
  document.querySelectorAll("#app input, #app select").forEach((el) => {
    if (el.id && el.type !== "checkbox") state.form[el.id] = el.value;
  });
}

function restoreForms() {
  document.querySelectorAll("#app input, #app select").forEach((el) => {
    if (el.id && el.type !== "checkbox" && el.id in state.form) {
      el.value = state.form[el.id];
    }
  });
}

function val(id) {
  const el = document.getElementById(id);
  return el ? el.value : "";
}

function clearField(id) {
  delete state.form[id];
}

// reset a field to its HTML default after a successful action (FR-025 etc.):
// clears the kept value AND the live DOM, so the next capture does not
// re-apply the old input
function resetField(id) {
  clearField(id);
  const el = document.getElementById(id);
  if (!el) return;
  if (el.tagName === "SELECT") {
    const selected = el.querySelector("option[selected]");
    el.value = selected ? selected.value : el.options[0].value;
  } else {
    el.value = el.defaultValue;
  }
}

// ---------------------------------------------------------------------------
// render dispatcher (T009)
// ---------------------------------------------------------------------------

function render() {
  captureForms();
  const app = document.getElementById("app");
  let html = statusLine();
  if (!state.token) {
    html += renderSignedOut();
  } else if (!state.me) {
    html += "<p>Loading…</p>";
  } else if (state.openListId) {
    html += renderOpenList();
  } else {
    html += renderHome();
  }
  app.innerHTML = html;
  restoreForms();
}

function statusLine() {
  if (!state.status) return "";
  return (
    '<p id="status" role="status" class="status">' + esc(state.status) + "</p>"
  );
}

function esc(value) {
  return String(value == null ? "" : value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// ---------------------------------------------------------------------------
// actions (event delegation; every action re-renders without a reload)
// ---------------------------------------------------------------------------

const actions = {
  async register() {
    const res = await api("/api/users", {
      method: "POST",
      body: { name: val("your-name") },
    });
    if (!res) return;
    state.token = res.token;
    localStorage.setItem("shopping_token", res.token);
    state.me = { id: res.id, name: res.name };
    clearField("your-name");
    state.lists = (await api("/api/lists")) || [];
  },

  async "create-list"() {
    const res = await api("/api/lists", {
      method: "POST",
      body: { title: val("list-title") },
    });
    if (!res) return;
    clearField("list-title");
    state.lists = (await api("/api/lists")) || [];
  },

  async "join-list"() {
    const id = val("list-id-input").trim();
    const res = await api("/api/lists/" + encodeURIComponent(id) + "/join", {
      method: "POST",
    });
    if (!res) return;
    clearField("list-id-input");
    state.lists = (await api("/api/lists")) || [];
  },

  async "open-list"(data) {
    await openListData(data.id);
  },

  async "back-home"() {
    state.openListId = null;
    state.openList = null;
    state.openCommentsItemId = null;
    state.showCategory = "all";
    state.lists = (await api("/api/lists")) || [];
  },

  async "add-item"() {
    const body = { name: val("item-name") };
    const qty = val("item-quantity");
    if (qty !== "") body.quantity = parseInt(qty, 10);
    const note = val("item-note");
    if (note !== "") body.note = note;
    body.category = val("item-category") || "Other";
    body.unit = val("item-unit") || "pcs";
    const price = val("item-price");
    if (price !== "") body.price = Math.round(parseFloat(price) * 100);
    const res = await api(
      "/api/lists/" + encodeURIComponent(state.openListId) + "/items",
      { method: "POST", body }
    );
    if (!res) return;
    [
      "item-name",
      "item-note",
      "item-quantity",
      "item-category",
      "item-unit",
      "item-price",
    ].forEach(resetField);
    await refreshOpenList();
  },

  async "item-quantity"(data) {
    const item = state.items.find((i) => i.id === Number(data.id));
    if (!item) return;
    const res = await api("/api/items/" + item.id, {
      method: "PATCH",
      body: { quantity: item.quantity + Number(data.delta) },
    });
    if (!res) return;
    await refreshOpenList();
  },

  async "item-delete"(data) {
    const res = await api("/api/items/" + data.id, { method: "DELETE" });
    if (!res) return;
    await refreshOpenList();
  },

  async "set-bought"(data, checked) {
    const res = await api("/api/items/" + data.id + "/bought", {
      method: "PUT",
      body: { bought: !!checked },
    });
    if (!res) return;
    await refreshOpenList();
  },

  async "finish-trip"() {
    const res = await api(
      "/api/lists/" + encodeURIComponent(state.openListId) + "/trips",
      { method: "POST" }
    );
    if (!res) return;
    await refreshOpenList();
  },

  async "set-urgent"(data) {
    // US-19.4: "Mark as urgent" / "Not urgent" (FR-127)
    const res = await api("/api/items/" + data.id, {
      method: "PATCH",
      body: { urgent: data.value === "true" },
    });
    if (!res) return;
    await refreshOpenList();
  },

  async "set-unavailable"(data) {
    // US-15.5: "Not available" / "Back to list" (FR-098)
    const res = await api("/api/items/" + data.id + "/unavailable", {
      method: "PUT",
      body: { unavailable: data.value === "true" },
    });
    if (!res) return;
    await refreshOpenList();
  },

  async "toggle-comments"(data) {
    // US-16.5: only one item's comments are open at a time
    const id = Number(data.id);
    if (state.openCommentsItemId === id) {
      state.openCommentsItemId = null;
      return;
    }
    state.openCommentsItemId = id;
    state.comments[id] = (await api("/api/items/" + id + "/comments")) || [];
  },

  async "send-comment"(data) {
    const id = Number(data.id);
    const res = await api("/api/items/" + id + "/comments", {
      method: "POST",
      body: { text: val("comment-" + id) },
    });
    if (!res) return;
    // the comment is in the list and "Comment" is empty (FR-104)
    resetField("comment-" + id);
    state.comments[id] = (await api("/api/items/" + id + "/comments")) || [];
    await refreshOpenList(); // refreshes the "N comments" count on the line
  },

  async "save-template"() {
    // US-18.5: "Save as template" (FR-120)
    const res = await api(
      "/api/lists/" + encodeURIComponent(state.openListId) + "/templates",
      { method: "POST", body: { name: val("template-name") } }
    );
    if (!res) return;
    resetField("template-name");
    state.templates = (await api("/api/templates")) || [];
  },

  async "use-template"(data) {
    // US-18.6: "Use" adds the template's items without a reload (FR-121)
    const res = await api(
      "/api/lists/" +
        encodeURIComponent(state.openListId) +
        "/templates/" +
        data.id +
        "/use",
      { method: "POST" }
    );
    if (!res) return;
    await refreshOpenList();
  },

  async "delete-template"(data) {
    const res = await api("/api/templates/" + data.id, { method: "DELETE" });
    if (!res) return;
    state.templates = (await api("/api/templates")) || [];
  },

  async "restore-item"(data) {
    // US-17.6: "Restore" moves the item back without a reload (FR-113)
    const res = await api("/api/items/" + data.id + "/restore", { method: "POST" });
    if (!res) return;
    await refreshOpenList();
  },

  async "readd-trip"(data) {
    const res = await api("/api/trips/" + data.id + "/readd", { method: "POST" });
    if (!res) return;
    await refreshOpenList();
  },

  async "save-budget"() {
    const v = val("budget");
    const body = { budget: v === "" ? null : Math.round(parseFloat(v) * 100) };
    const res = await api("/api/lists/" + encodeURIComponent(state.openListId), {
      method: "PATCH",
      body,
    });
    if (!res) return;
    await refreshOpenList();
  },

  async "remove-member"(data) {
    const res = await api(
      "/api/lists/" +
        encodeURIComponent(state.openListId) +
        "/members/" +
        data.user,
      { method: "DELETE" }
    );
    if (!res) return;
    await refreshOpenList();
  },

  async "set-role"(data) {
    // US-13.5: "Make helper" / "Make member" (FR-083)
    const res = await api(
      "/api/lists/" +
        encodeURIComponent(state.openListId) +
        "/members/" +
        data.user +
        "/role",
      { method: "PUT", body: { role: data.role } }
    );
    if (!res) return;
    await refreshOpenList();
  },

  async "make-shopper"(data) {
    const res = await api("/api/lists/" + encodeURIComponent(state.openListId) + "/owner", {
      method: "PUT",
      body: { user_id: Number(data.user) },
    });
    if (!res) return;
    // re-render the whole open list from the fresh state: the former shopper
    // now sees the member view (FR-068)
    await refreshOpenList();
  },

  async "add-frequent"(data) {
    const res = await api(
      "/api/lists/" + encodeURIComponent(state.openListId) + "/items",
      { method: "POST", body: { name: data.name, quantity: 1, unit: data.unit } }
    );
    if (!res) return;
    await refreshOpenList();
  },

  async "toggle-archive"() {
    const res = await api("/api/lists/" + encodeURIComponent(state.openListId), {
      method: "PATCH",
      body: { archived: !isArchived() },
    });
    if (!res) return;
    await refreshOpenList();
    state.lists = (await api("/api/lists")) || [];
  },

  async "leave-list"() {
    const res = await api(
      "/api/lists/" + encodeURIComponent(state.openListId) + "/leave",
      { method: "POST" }
    );
    if (!res) return;
    // the list closes and leaves "My lists" (FR-063)
    state.openListId = null;
    state.openList = null;
    state.lists = (await api("/api/lists")) || [];
  },

  async "rename-list"() {
    const res = await api("/api/lists/" + encodeURIComponent(state.openListId), {
      method: "PATCH",
      body: { title: val("new-title") },
    });
    if (!res) return;
    resetField("new-title");
    await refreshOpenList();
    state.lists = (await api("/api/lists")) || [];
  },
};

async function run(action, data, checked) {
  const fn = actions[action];
  if (!fn) return;
  // visible to the UI tests so they can wait for an action to finish
  window.__pendingAction = true;
  try {
    await fn(data || {}, checked);
  } finally {
    window.__pendingAction = false;
  }
  render();
}

document.getElementById("app").addEventListener("click", (ev) => {
  const btn = ev.target.closest("button");
  if (!btn || btn.disabled || !btn.dataset.action) return;
  run(btn.dataset.action, btn.dataset);
});

document.getElementById("app").addEventListener("change", (ev) => {
  const box = ev.target.closest("input[type=checkbox][data-action]");
  if (box) {
    run(box.dataset.action, box.dataset, box.checked);
    return;
  }
  const sel = ev.target.closest("select[data-action]");
  if (sel) {
    if (sel.dataset.action === "set-category-filter") {
      state.showCategory = sel.value;
      render();
    }
  }
});

// ---------------------------------------------------------------------------
// open-list data loading
// ---------------------------------------------------------------------------

async function openListData(id) {
  const lst = await api("/api/lists/" + encodeURIComponent(id));
  if (!lst) return;
  state.openListId = id;
  state.openList = lst;
  await refreshOpenList();
}

async function refreshOpenList() {
  const id = encodeURIComponent(state.openListId);
  // only fetch the sections that are implemented so far (flags flip per story)
  const jobs = [["/api/lists/" + id, "openList"], ["/api/lists/" + id + "/items", "items"]];
  if (enabled.summary) jobs.push(["/api/lists/" + id + "/summary", "summary"]);
  if (enabled.trips) jobs.push(["/api/lists/" + id + "/trips", "trips"]);
  if (enabled.frequent) jobs.push(["/api/lists/" + id + "/frequent", "frequent"]);
  if (enabled.deleted) jobs.push(["/api/lists/" + id + "/deleted", "deleted"]);
  if (enabled.activity) jobs.push(["/api/lists/" + id + "/activity", "activity"]);
  if (enabled.templates) jobs.push(["/api/templates", "templates"]);
  const results = await Promise.all(jobs.map(([p]) => api(p)));
  results.forEach((data, i) => {
    const key = jobs[i][1];
    if (key === "openList") {
      if (data) state.openList = data;
    } else {
      state[key] = data || (key === "summary" ? null : []);
    }
  });
}

// sections enabled so far; flipped on as the stories land
const enabled = {
  summary: true,
  trips: true,
  frequent: true,
  deleted: true,
  activity: true,
  templates: true,
  comments: false,
};

// ---------------------------------------------------------------------------
// views
// ---------------------------------------------------------------------------

function renderSignedOut() {
  return (
    '<section class="section">' +
    '<div class="field-row">' +
    '<label for="your-name">Your name</label>' +
    '<input id="your-name" type="text">' +
    '<button data-action="register">Start</button>' +
    "</div>" +
    "</section>"
  );
}

function renderHome() {
  let html =
    "<h1>Shopping list</h1>" +
    "<p>Signed in as " +
    esc(state.me.name) +
    "</p>" +
    '<div class="field-row">' +
    '<label for="list-title">List title</label>' +
    '<input id="list-title" type="text">' +
    '<button data-action="create-list">Create list</button>' +
    "</div>" +
    '<div class="field-row">' +
    '<label for="list-id-input">List ID</label>' +
    '<input id="list-id-input" type="text">' +
    '<button data-action="join-list">Join list</button>' +
    "</div>";
  html += namedList(
    "My lists",
    state.lists
      .filter((l) => !l.archived)
      .map(listRow)
      .join("")
  );
  html += namedList(
    "Archived lists",
    state.lists
      .filter((l) => l.archived)
      .map(listRow)
      .join("")
  );
  return html;
}

function listRow(l) {
  return (
    "<li><span>" +
    esc(l.title) +
    '</span> <button data-action="open-list" data-id="' +
    esc(l.id) +
    '">Open</button></li>'
  );
}

function namedList(label, itemsHtml) {
  return (
    '<section class="section"><h2>' +
    esc(label) +
    '</h2><ul aria-label="' +
    esc(label) +
    '">' +
    itemsHtml +
    "</ul></section>"
  );
}

function renderOpenList() {
  const list = state.openList;
  let html =
    '<p><button data-action="back-home">Back to My lists</button></p>' +
    "<h1>" +
    esc(list.title) +
    "</h1>" +
    '<p class="list-id" id="list-id">' +
    esc(list.id) +
    "</p>";
  if (isArchived()) {
    html += "<p>This list is archived.</p>";
  } else {
    html += renderAddForm();
  }
  // FR-114: saving a template works in an archived list too
  html +=
    '<div class="field-row"><label for="template-name">Template name</label>' +
    '<input id="template-name" type="text">' +
    '<button data-action="save-template">Save as template</button></div>';
  html += renderMoney();
  html += renderToList();
  html += renderBoughtList();
  html += renderNotAvailable();
  html += renderRecentlyDeleted();
  html += renderHistory();
  html += renderFrequent();
  html += renderTemplates();
  html += renderMembers();
  html += renderActivity();
  return html;
}

function isArchived() {
  return !!(state.openList && state.openList.archived);
}

// --- "Often bought" (FR-070, FR-071) -----------------------------------------

function renderFrequent() {
  return (
    '<section class="section"><h2>Often bought</h2><ul aria-label="Often bought">' +
    state.frequent
      .map(
        (e) =>
          "<li><span>" +
          esc(e.name) +
          // non-pcs units show their unit: "Flour, kg: 2 trips" (FR-091)
          (e.unit && e.unit !== "pcs" ? ", " + esc(e.unit) : "") +
          ": " +
          e.trips +
          (e.trips === 1 ? " trip" : " trips") +
          "</span>" +
          (isArchived()
            ? ""
            : ' <button data-action="add-frequent" data-name="' +
              esc(e.name) +
              '" data-unit="' +
              esc(e.unit) +
              '">Add to list</button>') +
          "</li>"
      )
      .join("") +
    "</ul></section>"
  );
}

// --- templates (FR-120, FR-121) -----------------------------------------------

function renderTemplates() {
  return (
    '<section class="section"><h2>Templates</h2><ul aria-label="Templates">' +
    state.templates
      .map(
        (t) =>
          "<li><span>" +
          esc(t.name) +
          ": " +
          t.items.length +
          (t.items.length === 1 ? " item" : " items") +
          "</span>" +
          // "Use" is hidden when archived (FR-121)
          (isArchived()
            ? ""
            : ' <button data-action="use-template" data-id="' +
              t.id +
              '">Use</button>') +
          ' <button data-action="delete-template" data-id="' +
          t.id +
          '">Delete template</button>' +
          "</li>"
      )
      .join("") +
    "</ul></section>"
  );
}

// --- activity (FR-132–FR-134) --------------------------------------------------

// action texts exactly per FR-133, in the FR-129 table order
const ACTIVITY_TEXTS = {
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

function renderActivity() {
  return (
    '<section class="section"><h2>Activity</h2><ul aria-label="Activity">' +
    state.activity
      .map((e) => {
        // "Bob: added Milk" — person, colon, action text, subject if any
        let text = esc(e.user_name) + ": " + (ACTIVITY_TEXTS[e.action] || e.action);
        if (e.subject) text += " " + esc(e.subject);
        return "<li><span>" + text + "</span></li>";
      })
      .join("") +
    "</ul></section>"
  );
}

// --- members (FR-062–FR-064; role labels and handover arrive with US-10/13) --

function renderMembers() {
  const role = myRole();
  let html =
    '<section class="section"><h2>Members</h2><ul aria-label="Members">' +
    state.openList.members
      .map((m) => {
        let label = esc(m.name);
        if (m.role === "shopper") label += " (shopper)";
        else if (m.role === "helper") label += " (helper)";
        let row = "<li><span>" + label + "</span>";
        if (role === "shopper" && m.id !== state.me.id) {
          row +=
            '<button data-action="make-shopper" data-user="' +
            m.id +
            '">Make shopper</button>' +
            '<button data-action="set-role" data-user="' +
            m.id +
            '" data-role="' +
            (m.role === "helper" ? "member" : "helper") +
            '">' +
            (m.role === "helper" ? "Make member" : "Make helper") +
            "</button>" +
            '<button data-action="remove-member" data-user="' +
            m.id +
            '">Remove</button>';
        }
        row += "</li>";
        return row;
      })
      .join("") +
    "</ul>";
  if (role === "shopper") {
    html +=
      '<div class="field-row"><label for="new-title">New title</label>' +
      '<input id="new-title" type="text">' +
      '<button data-action="rename-list">Rename</button></div>';
    html +=
      '<p><button data-action="toggle-archive">' +
      (isArchived() ? "Restore list" : "Archive list") +
      "</button></p>";
  } else {
    html += '<p><button data-action="leave-list">Leave list</button></p>';
  }
  html += "</section>";
  return html;
}

// --- money summary (FR-054–FR-057) ------------------------------------------

function renderMoney() {
  if (!state.summary) return "";
  let html =
    '<p id="total">Total: ' +
    ((state.summary.to_buy + state.summary.bought) / 100).toFixed(2) +
    "</p>";
  if (myRole() === "shopper") {
    html +=
      '<div class="field-row"><label for="budget">Budget</label>' +
      '<input id="budget" type="number" step="0.01" min="0">' +
      '<button data-action="save-budget">Save budget</button></div>';
  }
  if (state.summary.over_budget) {
    html += '<p id="over-budget">Over budget</p>';
  }
  return html;
}

// --- add form (FR-023; category/unit/price added by US-07/US-14/US-08) ---

const CATEGORIES = ["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"];
const UNITS = ["pcs", "kg", "l", "pack"];

function renderAddForm() {
  let html =
    '<section class="section">' +
    '<div class="field-row">' +
    '<label for="item-name">Item name</label>' +
    '<input id="item-name" type="text">' +
    '<label for="item-quantity">Quantity</label>' +
    '<input id="item-quantity" type="number" value="1" min="1" max="99">' +
    '<label for="item-note">Note</label>' +
    '<input id="item-note" type="text">' +
    "</div>" +
    '<div class="field-row">' +
    '<label for="item-category">Category</label>' +
    '<select id="item-category">' +
    CATEGORIES.map(
      (c) =>
        '<option value="' +
        c +
        '"' +
        (c === "Other" ? " selected" : "") +
        ">" +
        c +
        "</option>"
    ).join("") +
    "</select>" +
    '<label for="item-unit">Unit</label>' +
    '<select id="item-unit">' +
    UNITS.map(
      (u) =>
        '<option value="' +
        u +
        '"' +
        (u === "pcs" ? " selected" : "") +
        ">" +
        u +
        "</option>"
    ).join("") +
    "</select>" +
    '<label for="item-price">Price</label>' +
    '<input id="item-price" type="number" step="0.01" min="0">' +
    '<button data-action="add-item">Add</button>' +
    "</div>" +
    "</section>";
  return html;
}

// --- item display (FR-024, FR-055, FR-090, FR-105, FR-125) ----------------

function quantityText(item) {
  if (item.unit && item.unit !== "pcs") {
    return esc(item.name) + " (" + item.quantity + " " + esc(item.unit) + ")";
  }
  if (item.quantity > 1) return esc(item.name) + " (" + item.quantity + ")";
  return esc(item.name);
}

function priceText(item) {
  if (item.price == null) return "";
  return " @ " + (item.price / 100).toFixed(2);
}

function commentsText(item) {
  if (!item.comments) return "";
  return " " + item.comments + (item.comments === 1 ? " comment" : " comments");
}

// --- roles and checkboxes (US-04; helpers join in US-13) -------------------

function myRole() {
  if (!state.openList || !state.me) return null;
  const m = state.openList.members.find((m) => m.id === state.me.id);
  return m ? m.role : null;
}

function canShop() {
  // shopper and helper tick items off and finish trips (FR-080, FR-084)
  return myRole() === "shopper" || myRole() === "helper";
}

function boughtCheckbox(item) {
  if (!canShop() || isArchived()) return "";
  return (
    '<input type="checkbox" aria-label="Bought" data-action="set-bought" data-id="' +
    item.id +
    '"' +
    (item.bought ? " checked" : "") +
    ">"
  );
}

function itemRow(item, ownButtons, shopFlags) {
  const own = ownButtons && !isArchived() && state.me && item.author_id === state.me.id;
  let html = "<li>" + boughtCheckbox(item);
  html +=
    "<span>" +
    quantityText(item) +
    "</span>" +
    '<span class="muted">' +
    esc(item.author_name) +
    "</span>";
  if (item.note) html += '<span class="muted">' + esc(item.note) + "</span>";
  if (item.category)
    html += '<span class="muted">' + esc(item.category) + "</span>";
  if (item.price != null)
    html += '<span class="muted">' + esc(priceText(item).trim()) + "</span>";
  if (item.comments)
    html +=
      '<span class="muted">' +
      esc(commentsText(item).trim()) +
      "</span>";
  if (item.urgent) html += '<span class="urgent">Urgent</span>';
  if (own) {
    html +=
      '<button data-action="item-quantity" data-id="' +
      item.id +
      '" data-delta="1">Increase quantity</button>' +
      '<button data-action="item-quantity" data-id="' +
      item.id +
      '" data-delta="-1"' +
      (item.quantity <= 1 ? " disabled" : "") +
      ">Decrease quantity</button>" +
      '<button data-action="item-delete" data-id="' +
      item.id +
      '">Delete</button>' +
      // FR-127: on the user's own "To buy" items only
      '<button data-action="set-urgent" data-id="' +
      item.id +
      '" data-value="' +
      (item.urgent ? "false" : "true") +
      '">' +
      (item.urgent ? "Not urgent" : "Mark as urgent") +
      "</button>";
  }
  if (shopFlags && canShop() && !isArchived()) {
    // shopper and helpers on every "To buy" row (FR-098, US-15.5)
    html +=
      '<button data-action="set-unavailable" data-id="' +
      item.id +
      '" data-value="true">Not available</button>';
  }
  // "Comments" on every item of "To buy" and "Bought", for everyone (FR-103);
  // it stays in an archived list too (FR-106)
  html +=
    '<button data-action="toggle-comments" data-id="' +
    item.id +
    '">Comments</button>';
  if (state.openCommentsItemId === item.id) {
    html += commentsPanel(item);
  }
  html += "</li>";
  return html;
}

// --- comments panel (FR-103–FR-106) ------------------------------------------

function commentsPanel(item) {
  const comments = state.comments[item.id] || [];
  let html =
    '<ul aria-label="Comments">' +
    comments
      .map(
        (c) =>
          "<li><span>" +
          esc(c.text) +
          '</span> <span class="muted">' +
          esc(c.author_name) +
          "</span></li>"
      )
      .join("") +
    "</ul>";
  if (!isArchived()) {
    // an archived list keeps the button but hides field and "Send" (FR-106)
    html +=
      '<div class="field-row"><label for="comment-' +
      item.id +
      '">Comment</label>' +
      '<input id="comment-' +
      item.id +
      '" type="text">' +
      '<button data-action="send-comment" data-id="' +
      item.id +
      '">Send</button></div>';
  }
  return html;
}

// --- "To buy" and "Bought" --------------------------------------------------

function renderCategoryFilter() {
  return (
    '<div class="field-row"><label for="show-category">Show category</label>' +
    '<select id="show-category" data-action="set-category-filter">' +
    '<option value="all"' +
    (state.showCategory === "all" ? " selected" : "") +
    ">All categories</option>" +
    CATEGORIES.map(
      (c) =>
        '<option value="' +
        c +
        '"' +
        (state.showCategory === c ? " selected" : "") +
        ">" +
        c +
        "</option>"
    ).join("") +
    "</select></div>"
  );
}

function renderToList() {
  let items = state.items.filter((i) => !i.bought && !i.unavailable);
  if (state.showCategory !== "all") {
    items = items.filter((i) => i.category === state.showCategory);
  }
  // urgent items first, the previous order kept within both groups
  // (stable sort, FR-126 — also while one category is shown)
  items = items
    .slice()
    .sort((a, b) => (b.urgent ? 1 : 0) - (a.urgent ? 1 : 0));
  return (
    '<section class="section"><h2>To buy</h2>' +
    renderCategoryFilter() +
    '<ul aria-label="To buy">' +
    items.map((i) => itemRow(i, true, true)).join("") +
    "</ul></section>"
  );
}

function renderBoughtList() {
  const items = state.items.filter((i) => i.bought);
  let html =
    '<section class="section"><h2>Bought</h2><ul aria-label="Bought">' +
    items.map((i) => itemRow(i, false)).join("") +
    "</ul>";
  if (canShop() && !isArchived()) {
    html +=
      '<p><button data-action="finish-trip"' +
      (items.length === 0 ? " disabled" : "") +
      ">Finish shopping</button></p>";
  }
  html += "</section>";
  return html;
}

// --- "Not available" (FR-097, FR-098) ----------------------------------------

function renderNotAvailable() {
  const items = state.items.filter((i) => i.unavailable);
  return (
    '<section class="section"><h2>Not available</h2><ul aria-label="Not available">' +
    items
      .map((i) => {
        let row =
          "<li><span>" +
          quantityText(i) +
          '</span> <span class="muted">' +
          esc(i.author_name) +
          "</span>";
        if (canShop() && !isArchived()) {
          // no checkbox and no other buttons here (FR-098)
          row +=
            ' <button data-action="set-unavailable" data-id="' +
            i.id +
            '" data-value="false">Back to list</button>';
        }
        return row + "</li>";
      })
      .join("") +
    "</ul></section>"
  );
}

// --- "Recently deleted" (FR-112, FR-113) --------------------------------------

function renderRecentlyDeleted() {
  return (
    '<section class="section"><h2>Recently deleted</h2><ul aria-label="Recently deleted">' +
    state.deleted
      .map((i) => {
        let row =
          "<li><span>" +
          quantityText(i) +
          '</span> <span class="muted">' +
          esc(i.author_name) +
          "</span>";
        // "Restore" only on the user's own entries, never when archived
        if (!isArchived() && state.me && i.author_id === state.me.id) {
          row +=
            ' <button data-action="restore-item" data-id="' +
            i.id +
            '">Restore</button>';
        }
        return row + "</li>";
      })
      .join("") +
    "</ul></section>"
  );
}

function renderHistory() {
  return (
    '<section class="section"><h2>History</h2><ul aria-label="History">' +
    state.trips
      .map(
        (t) =>
          "<li><span>" +
          esc(t.finished_at.slice(0, 10)) +
          '</span> <span class="muted">' +
          t.items.length +
          (t.items.length === 1 ? " item" : " items") +
          "</span>" +
          (isArchived()
            ? ""
            : ' <button data-action="readd-trip" data-id="' + t.id + '">Add all again</button>') +
          "</li>"
      )
      .join("") +
    "</ul></section>"
  );
}

// ---------------------------------------------------------------------------
// boot
// ---------------------------------------------------------------------------

async function boot() {
  if (state.token) {
    const me = await api("/api/me");
    if (me) {
      state.me = me;
      state.lists = (await api("/api/lists")) || [];
    } else {
      localStorage.removeItem("shopping_token");
      state.token = null;
      state.me = null;
    }
  }
  render();
}

boot();