// Shopping list UI. Renders into <main id="app">.
"use strict";

const app = document.getElementById("app");

// State (research.md D10): the token lives in localStorage under "shopping_token".
const state = {
  token: localStorage.getItem("shopping_token"),
  me: null,
  lists: [],
  openListId: null,
  list: null,
  items: [],
  deleted: [],
  trips: [],
  frequent: [],
  templates: [],
  activity: [],
  summary: null,
  comments: [],
  openCommentsItemId: null,
  categoryFilter: "All categories",
  error: null,
};

const CATEGORIES = ["Produce", "Dairy", "Bakery", "Meat", "Household", "Other"];
const UNITS = ["pcs", "kg", "l", "pack"];

// The action texts of US-20, in the order of the story's table.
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

// ---------------------------------------------------------------------------
// API helper and DOM helpers
// ---------------------------------------------------------------------------

async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json" };
  if (state.token) headers.Authorization = "Bearer " + state.token;
  const res = await fetch(path, { ...opts, headers: { ...headers, ...(opts.headers || {}) } });
  if (res.status === 204) return null;
  let body = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  if (!res.ok) {
    const error = new Error((body && body.detail) || "Request failed");
    error.status = res.status;
    throw error;
  }
  return body;
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2).toLowerCase(), value);
    else if (value === true) node.setAttribute(key, "");
    else node.setAttribute(key, String(value));
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child);
  }
  return node;
}

// Every field gets a <label>, so tests find it by accessible name (CONTRACT.md).
function field(labelText, input) {
  return el("label", { class: "field" }, el("span", { text: labelText }), input);
}

function money(cents) {
  return (cents / 100).toFixed(2);
}

// `Milk`, `Milk (3)` for pcs; any other unit always shows quantity and unit.
function itemTitle(item) {
  if (item.unit === "pcs") {
    return item.quantity > 1 ? `${item.name} (${item.quantity})` : item.name;
  }
  return `${item.name} (${item.quantity} ${item.unit})`;
}

function itemsWord(count) {
  return `${count} ${count === 1 ? "item" : "items"}`;
}

function tripsWord(count) {
  return `${count} ${count === 1 ? "trip" : "trips"}`;
}

// ---------------------------------------------------------------------------
// Data loading
// ---------------------------------------------------------------------------

async function loadLists() {
  state.lists = await api("/api/lists");
}

async function loadOpenList() {
  const id = state.openListId;
  state.list = await api(`/api/lists/${id}`);
  state.items = await api(`/api/lists/${id}/items`);
  state.deleted = await api(`/api/lists/${id}/deleted`);
  state.trips = await api(`/api/lists/${id}/trips`);
  state.frequent = await api(`/api/lists/${id}/frequent`);
  state.summary = await api(`/api/lists/${id}/summary`);
  state.activity = await api(`/api/lists/${id}/activity`);
  state.templates = await api("/api/templates");
  if (state.openCommentsItemId !== null) {
    state.comments = await api(`/api/items/${state.openCommentsItemId}/comments`);
  }
}

async function afterChange() {
  state.error = null;
  try {
    await loadLists();
    if (state.openListId !== null) await loadOpenList();
  } catch (err) {
    state.error = err.message;
  }
  await render();
}

async function runAction(action) {
  try {
    await action();
    await afterChange();
  } catch (err) {
    state.error = err.message;
    await render();
  }
}

// ---------------------------------------------------------------------------
// Roles
// ---------------------------------------------------------------------------

const isShopper = () => state.list && state.list.owner_id === state.me.id;

function myRole() {
  const member = (state.list && state.list.members ? state.list.members : []).find(
    (m) => m.id === state.me.id
  );
  return member ? member.role : null;
}

const isHelper = () => myRole() === "helper";

// Checkboxes, "Not available"/"Back to list" and "Finish shopping": shopper+helper.
const canShop = () => isShopper() || isHelper();

// ---------------------------------------------------------------------------
// Rendering
// ---------------------------------------------------------------------------

async function render() {
  app.replaceChildren();
  if (!state.me) {
    renderSignIn();
    return;
  }
  renderSignedIn();
}

function errorParagraph() {
  return state.error ? el("p", { class: "error", role: "alert", text: state.error }) : null;
}

// `append(null)` would stringify to the text "null", so only append real nodes.
function appendError(...nodes) {
  const err = errorParagraph();
  app.append(...nodes, ...(err ? [err] : []));
}

function renderSignIn() {
  const name = el("input", { type: "text", "aria-label": "Your name" });
  const form = el(
    "form",
    {
      class: "row",
      onsubmit: async (ev) => {
        ev.preventDefault();
        await runAction(async () => {
          const user = await api("/api/users", {
            method: "POST",
            body: JSON.stringify({ name: name.value }),
          });
          state.token = user.token;
          localStorage.setItem("shopping_token", user.token);
          state.me = { id: user.id, name: user.name };
          await loadLists();
        });
      },
    },
    field("Your name", name),
    el("button", { type: "submit", text: "Start" })
  );
  app.append(el("h1", { text: "Shopping list" }), form);
  appendError();
}

function renderSignedIn() {
  app.append(el("h1", { text: state.me.name }));
  appendError();

  const title = el("input", { type: "text", "aria-label": "List title" });
  app.append(
    el(
      "form",
      {
        class: "row",
        onsubmit: (ev) => {
          ev.preventDefault();
          runAction(async () => {
            const list = await api("/api/lists", {
              method: "POST",
              body: JSON.stringify({ title: title.value }),
            });
            title.value = "";
            await openList(list.id);
          });
        },
      },
      field("List title", title),
      el("button", { type: "submit", text: "Create list" })
    )
  );

  const listId = el("input", { type: "text", "aria-label": "List ID" });
  app.append(
    el(
      "form",
      {
        class: "row",
        onsubmit: (ev) => {
          ev.preventDefault();
          runAction(async () => {
            await api(`/api/lists/${listId.value.trim()}/join`, { method: "POST" });
            listId.value = "";
            // the joined list now shows in "My lists" after the re-render
          });
        },
      },
      field("List ID", listId),
      el("button", { type: "submit", text: "Join list" })
    )
  );

  app.append(
    listsSection("My lists", state.lists.filter((l) => !l.archived)),
    listsSection("Archived lists", state.lists.filter((l) => l.archived))
  );

  if (state.openListId !== null && state.list) renderOpenList();
}

function listsSection(name, lists) {
  const items = lists.map((l) =>
    el(
      "li",
      {},
      el("span", { class: "list-title", text: l.title }),
      el("button", { text: "Open", onclick: () => openList(l.id) })
    )
  );
  return el("section", {}, el("h2", { text: name }), el("ul", { "aria-label": name }, items));
}

async function openList(id) {
  if (id === null || id === undefined) return;
  state.openListId = id;
  state.openCommentsItemId = null;
  state.categoryFilter = "All categories";
  try {
    await loadOpenList();
    state.error = null;
  } catch (err) {
    state.error = err.message;
    state.list = null;
  }
  await render();
}

function renderOpenList() {
  const list = state.list;
  const archived = list.archived;
  const section = el("section", { class: "open-list" });

  section.append(el("h2", { class: "list-heading", text: list.title }));
  section.append(el("p", { class: "list-id", text: list.id }));
  if (archived) section.append(el("p", { text: "This list is archived." }));

  if (isShopper() && !archived) {
    section.append(
      el("button", {
        text: "Archive list",
        onclick: () =>
          runAction(() =>
            api(`/api/lists/${list.id}`, {
              method: "PATCH",
              body: JSON.stringify({ archived: true }),
            })
          ),
      })
    );
  }
  if (isShopper() && archived) {
    section.append(
      el("button", {
        text: "Restore list",
        onclick: () =>
          runAction(() =>
            api(`/api/lists/${list.id}`, {
              method: "PATCH",
              body: JSON.stringify({ archived: false }),
            })
          ),
      })
    );
  }

  if (!archived) section.append(addForm(list.id));

  // Templates: "Save as template" is visible in any state, incl. archived (US-18).
  const templateName = el("input", { type: "text", "aria-label": "Template name" });
  section.append(
    el(
      "form",
      {
        class: "row",
        onsubmit: (ev) => {
          ev.preventDefault();
          runAction(async () => {
            await api(`/api/lists/${list.id}/templates`, {
              method: "POST",
              body: JSON.stringify({ name: templateName.value }),
            });
            templateName.value = "";
          });
        },
      },
      field("Template name", templateName),
      el("button", { type: "submit", text: "Save as template" })
    )
  );

  // Money: Total and Over budget (US-08).
  const summary = state.summary;
  section.append(
    el("p", { class: "total", text: `Total: ${money(summary.to_buy + summary.bought)}` })
  );
  if (summary.over_budget) section.append(el("p", { class: "over-budget", text: "Over budget" }));

  if (isShopper() && !archived) {
    const budget = el("input", { type: "number", step: "0.01", min: "0", "aria-label": "Budget" });
    if (summary.budget !== null) budget.value = money(summary.budget);
    section.append(
      el(
        "form",
        {
          class: "row",
          onsubmit: (ev) => {
            ev.preventDefault();
            runAction(() =>
              api(`/api/lists/${list.id}`, {
                method: "PATCH",
                body: JSON.stringify({
                  budget: budget.value === "" ? null : Math.round(Number(budget.value) * 100),
                }),
              })
            );
          },
        },
        field("Budget", budget),
        el("button", { type: "submit", text: "Save budget" })
      )
    );
  }

  if (canShop() && !archived) {
    const boughtCount = state.items.filter((i) => i.bought).length;
    section.append(
      el("button", {
        text: "Finish shopping",
        disabled: boughtCount === 0,
        onclick: () => runAction(() => api(`/api/lists/${list.id}/trips`, { method: "POST" })),
      })
    );
  }

  section.append(toBuySection(list.id));
  section.append(boughtSection(list.id));
  section.append(notAvailableSection(list.id));
  section.append(deletedSection(list.id));
  section.append(historySection(list.id));
  section.append(frequentSection(list.id));
  section.append(templatesSection(list.id));
  section.append(membersSection(list.id));
  section.append(activitySection());
  if (state.openCommentsItemId !== null) section.append(commentsSection(list.id));

  app.append(section);
}

function addForm(listId) {
  const name = el("input", { type: "text", "aria-label": "Item name" });
  const quantity = el("input", { type: "number", min: "1", max: "99", value: "1", "aria-label": "Quantity" });
  const note = el("input", { type: "text", "aria-label": "Note" });
  const category = el(
    "select",
    { "aria-label": "Category" },
    CATEGORIES.map((c) => el("option", { value: c, text: c }))
  );
  category.value = "Other";
  const unit = el("select", { "aria-label": "Unit" }, UNITS.map((u) => el("option", { value: u, text: u })));
  unit.value = "pcs";
  const price = el("input", { type: "number", step: "0.01", min: "0", "aria-label": "Price" });
  return el(
    "form",
    {
      class: "add-form",
      onsubmit: (ev) => {
        ev.preventDefault();
        runAction(async () => {
          const body = { name: name.value };
          if (quantity.value !== "") body.quantity = Number(quantity.value);
          if (note.value !== "") body.note = note.value;
          body.category = category.value;
          body.unit = unit.value;
          if (price.value !== "") body.price = Math.round(Number(price.value) * 100);
          await api(`/api/lists/${listId}/items`, {
            method: "POST",
            body: JSON.stringify(body),
          });
        });
      },
    },
    field("Item name", name),
    field("Quantity", quantity),
    field("Note", note),
    field("Category", category),
    field("Unit", unit),
    field("Price", price),
    el("button", { type: "submit", text: "Add" })
  );
}

// Item line contents per contracts/ui.md.
function itemRow(item, sectionName) {
  const archived = state.list.archived;
  const own = item.author_id === state.me.id;
  const inBuySections = sectionName === "to-buy" || sectionName === "bought";
  const children = [];

  if (inBuySections && canShop() && !archived) {
    const box = el("input", {
      type: "checkbox",
      "aria-label": item.name,
      checked: item.bought,
      onchange: () =>
        runAction(() =>
          api(`/api/items/${item.id}/bought`, {
            method: "PUT",
            body: JSON.stringify({ bought: box.checked }),
          })
        ),
    });
    children.push(box);
  }

  children.push(el("span", { class: "item-name", text: itemTitle(item) }));

  const meta = [item.author_name];
  if (item.note) meta.push(item.note);
  meta.push(item.category);
  if (item.price !== null) meta.push(`@ ${money(item.price)}`);
  if (item.urgent) meta.push("Urgent");
  if (item.comments > 0) meta.push(`${item.comments} ${item.comments === 1 ? "comment" : "comments"}`);
  children.push(el("span", { class: "item-meta", text: meta.join(" · ") }));

  if (!archived) {
    if (sectionName === "to-buy" && own) {
      children.push(
        el("button", {
          text: "Increase quantity",
          onclick: () =>
            runAction(() =>
              api(`/api/items/${item.id}`, {
                method: "PATCH",
                body: JSON.stringify({ quantity: item.quantity + 1 }),
              })
            ),
        })
      );
      children.push(
        el("button", {
          text: "Decrease quantity",
          disabled: item.quantity === 1,
          onclick: () =>
            runAction(() =>
              api(`/api/items/${item.id}`, {
                method: "PATCH",
                body: JSON.stringify({ quantity: item.quantity - 1 }),
              })
            ),
        })
      );
      children.push(
        el("button", {
          text: "Delete",
          onclick: () => runAction(() => api(`/api/items/${item.id}`, { method: "DELETE" })),
        })
      );
      children.push(
        el("button", {
          text: item.urgent ? "Not urgent" : "Mark as urgent",
          onclick: () =>
            runAction(() =>
              api(`/api/items/${item.id}`, {
                method: "PATCH",
                body: JSON.stringify({ urgent: !item.urgent }),
              })
            ),
        })
      );
    }
    if (sectionName === "to-buy" && canShop()) {
      children.push(
        el("button", {
          text: "Not available",
          onclick: () =>
            runAction(() =>
              api(`/api/items/${item.id}/unavailable`, {
                method: "PUT",
                body: JSON.stringify({ unavailable: true }),
              })
            ),
        })
      );
    }
    if (sectionName === "not-available" && canShop()) {
      children.push(
        el("button", {
          text: "Back to list",
          onclick: () =>
            runAction(() =>
              api(`/api/items/${item.id}/unavailable`, {
                method: "PUT",
                body: JSON.stringify({ unavailable: false }),
              })
            ),
        })
      );
    }
  }

  if (inBuySections) {
    children.push(
      el("button", { text: "Comments", onclick: () => toggleComments(item.id) })
    );
  }

  return el("li", { class: "item" }, children);
}

function namedList(name, rows) {
  return el("ul", { "aria-label": name }, rows);
}

function toBuySection(listId) {
  const filter = el(
    "select",
    {
      "aria-label": "Show category",
      onchange: (ev) => {
        state.categoryFilter = ev.target.value;
        render();
      },
    },
    el("option", { value: "All categories", text: "All categories" }),
    CATEGORIES.map((c) => el("option", { value: c, text: c }))
  );
  filter.value = state.categoryFilter;

  const toBuy = state.items
    .filter((i) => !i.bought && !i.unavailable)
    .filter((i) => state.categoryFilter === "All categories" || i.category === state.categoryFilter);
  // Urgent items first; the sort is stable, so the order stays within both groups.
  toBuy.sort((a, b) => (b.urgent ? 1 : 0) - (a.urgent ? 1 : 0));

  return el(
    "section",
    {},
    el("h2", { text: "To buy" }),
    field("Show category", filter),
    namedList("To buy", toBuy.map((item) => itemRow(item, "to-buy")))
  );
}

function boughtSection() {
  const bought = state.items.filter((i) => i.bought); // "Bought" always shows all
  return el("section", {}, el("h2", { text: "Bought" }), namedList("Bought", bought.map((item) => itemRow(item, "bought"))));
}

function notAvailableSection() {
  const rows = state.items.filter((i) => i.unavailable).map((item) => itemRow(item, "not-available"));
  return el("section", {}, el("h2", { text: "Not available" }), namedList("Not available", rows));
}

function deletedSection(listId) {
  const archived = state.list.archived;
  const rows = state.deleted.map((item) => {
    const children = [
      el("span", { class: "item-name", text: itemTitle(item) }),
      el("span", { class: "item-meta", text: item.author_name }),
    ];
    if (item.author_id === state.me.id && !archived) {
      children.push(
        el("button", {
          text: "Restore",
          onclick: () => runAction(() => api(`/api/items/${item.id}/restore`, { method: "POST" })),
        })
      );
    }
    return el("li", { class: "item" }, children);
  });
  return el("section", {}, el("h2", { text: "Recently deleted" }), namedList("Recently deleted", rows));
}

function historySection(listId) {
  const archived = state.list.archived;
  const rows = state.trips.map((trip) => {
    const children = [
      el("span", {
        text: `${trip.finished_at.slice(0, 10)} · ${itemsWord(trip.items.length)}`,
      }),
    ];
    if (!archived) {
      children.push(
        el("button", {
          text: "Add all again",
          onclick: () => runAction(() => api(`/api/trips/${trip.id}/readd`, { method: "POST" })),
        })
      );
    }
    return el("li", {}, children);
  });
  return el("section", {}, el("h2", { text: "History" }), namedList("History", rows));
}

function frequentSection(listId) {
  const archived = state.list.archived;
  const rows = state.frequent.map((entry) => {
    const label =
      entry.unit === "pcs"
        ? `${entry.name}: ${tripsWord(entry.trips)}`
        : `${entry.name}, ${entry.unit}: ${tripsWord(entry.trips)}`;
    const children = [el("span", { text: label })];
    if (!archived) {
      children.push(
        el("button", {
          text: "Add to list",
          onclick: () =>
            runAction(() =>
              api(`/api/lists/${listId}/items`, {
                method: "POST",
                body: JSON.stringify({ name: entry.name, quantity: 1, unit: entry.unit }),
              })
            ),
        })
      );
    }
    return el("li", {}, children);
  });
  return el("section", {}, el("h2", { text: "Often bought" }), namedList("Often bought", rows));
}

function templatesSection(listId) {
  const archived = state.list.archived;
  const rows = state.templates.map((template) => {
    const children = [el("span", { text: `${template.name}: ${itemsWord(template.items.length)}` })];
    if (!archived) {
      children.push(
        el("button", {
          text: "Use",
          onclick: () =>
            runAction(() =>
              api(`/api/lists/${listId}/templates/${template.id}/use`, { method: "POST" })
            ),
        })
      );
    }
    children.push(
      el("button", {
        text: "Delete template",
        onclick: () => runAction(() => api(`/api/templates/${template.id}`, { method: "DELETE" })),
      })
    );
    return el("li", {}, children);
  });
  return el("section", {}, el("h2", { text: "Templates" }), namedList("Templates", rows));
}

function membersSection(listId) {
  const rows = (state.list.members || []).map((member) => {
    const label =
      member.role === "shopper"
        ? `${member.name} (shopper)`
        : member.role === "helper"
          ? `${member.name} (helper)`
          : member.name;
    const children = [el("span", { text: label })];
    if (isShopper() && member.id !== state.me.id) {
      children.push(
        el("button", {
          text: "Remove",
          onclick: () =>
            runAction(() => api(`/api/lists/${listId}/members/${member.id}`, { method: "DELETE" })),
        }),
        el("button", {
          text: "Make shopper",
          onclick: () =>
            runAction(() =>
              api(`/api/lists/${listId}/owner`, {
                method: "PUT",
                body: JSON.stringify({ user_id: member.id }),
              })
            ),
        }),
        el("button", {
          text: member.role === "helper" ? "Make member" : "Make helper",
          onclick: () =>
            runAction(() =>
              api(`/api/lists/${listId}/members/${member.id}/role`, {
                method: "PUT",
                body: JSON.stringify({ role: member.role === "helper" ? "member" : "helper" }),
              })
            ),
        })
      );
    }
    return el("li", {}, children);
  });

  const controls = [];
  if (!isShopper()) {
    controls.push(
      el("button", {
        text: "Leave list",
        onclick: () =>
          runAction(async () => {
            await api(`/api/lists/${listId}/leave`, { method: "POST" });
            state.openListId = null;
            state.list = null;
          }),
      })
    );
  }
  if (isShopper() && !state.list.archived) {
    const newTitle = el("input", { type: "text", "aria-label": "New title" });
    controls.push(
      el(
        "form",
        {
          class: "row",
          onsubmit: (ev) => {
            ev.preventDefault();
            runAction(() =>
              api(`/api/lists/${listId}`, {
                method: "PATCH",
                body: JSON.stringify({ title: newTitle.value }),
              })
            );
          },
        },
        field("New title", newTitle),
        el("button", { type: "submit", text: "Rename" })
      )
    );
  }

  return el(
    "section",
    {},
    el("h2", { text: "Members" }),
    namedList("Members", rows),
    ...controls
  );
}

function activitySection() {
  const rows = state.activity.map((entry) =>
    el("li", {
      text: `${entry.user_name}: ${ACTION_TEXTS[entry.action]}${entry.subject ? " " + entry.subject : ""}`,
    })
  );
  return el("section", {}, el("h2", { text: "Activity" }), namedList("Activity", rows));
}

async function toggleComments(itemId) {
  state.openCommentsItemId = state.openCommentsItemId === itemId ? null : itemId;
  if (state.openCommentsItemId !== null) {
    try {
      state.comments = await api(`/api/items/${state.openCommentsItemId}/comments`);
    } catch {
      state.comments = [];
    }
  }
  await render();
}

function commentsSection(listId) {
  const archived = state.list.archived;
  const rows = state.comments.map((comment) =>
    el("li", { text: `${comment.text} — ${comment.author_name}` })
  );
  const section = el("section", {}, el("h2", { text: "Comments" }), namedList("Comments", rows));
  if (!archived) {
    const text = el("input", { type: "text", "aria-label": "Comment" });
    section.append(
      el(
        "form",
        {
          class: "row",
          onsubmit: (ev) => {
            ev.preventDefault();
            runAction(async () => {
              await api(`/api/items/${state.openCommentsItemId}/comments`, {
                method: "POST",
                body: JSON.stringify({ text: text.value }),
              });
            });
          },
        },
        field("Comment", text),
        el("button", { type: "submit", text: "Send" })
      )
    );
  }
  return section;
}

// ---------------------------------------------------------------------------
// Boot
// ---------------------------------------------------------------------------

async function boot() {
  if (state.token) {
    try {
      state.me = await api("/api/me");
    } catch {
      state.token = null;
      localStorage.removeItem("shopping_token");
    }
  }
  if (state.me) {
    try {
      await loadLists();
    } catch {
      state.lists = [];
    }
  }
  await render();
}

boot();