// Shopping list UI (reference implementation, React).
import { useEffect, useState } from "react";

const T = {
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
  open: "Open",
  shareId: "Share this ID with your family:",
  itemName: "Item name",
  quantity: "Quantity",
  note: "Note",
  add: "Add",
  toBuy: "To buy",
  bought: "Bought",
  increase: "Increase quantity",
  decrease: "Decrease quantity",
  delete: "Delete",
  finish: "Finish shopping",
  history: "History",
  addAllAgain: "Add all again",
  itemsCount: (n) => (n === 1 ? "1 item" : `${n} items`),
};

const TOKEN_KEY = "shopping_token";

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

function itemLabel(item) {
  return item.quantity > 1 ? `${item.name} (${item.quantity})` : item.name;
}

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [me, setMe] = useState(null);
  const [lists, setLists] = useState([]);
  const [current, setCurrent] = useState(null);
  const [items, setItems] = useState([]);
  const [trips, setTrips] = useState([]);
  const [error, setError] = useState("");

  // Runs an action and shows its error, if any. Returns true on success.
  async function run(action) {
    setError("");
    try {
      await action();
      return true;
    } catch (err) {
      if (err.status === 401) {
        localStorage.removeItem(TOKEN_KEY);
        setToken(null);
        setMe(null);
        setCurrent(null);
      }
      setError(err.message);
      return false;
    }
  }

  useEffect(() => {
    if (!token) return;
    run(async () => {
      setMe(await api("/api/me"));
      setLists(await api("/api/lists"));
    });
  }, [token]);

  async function refreshList(listId) {
    const [newItems, newTrips] = await Promise.all([
      api(`/api/lists/${listId}/items`),
      api(`/api/lists/${listId}/trips`),
    ]);
    setItems(newItems);
    setTrips(newTrips);
  }

  const inList = (action) =>
    run(async () => {
      await action();
      await refreshList(current.id);
    });

  const actions = {
    signUp: (name) =>
      run(async () => {
        const user = await api("/api/users", { method: "POST", body: { name } });
        localStorage.setItem(TOKEN_KEY, user.token);
        setToken(user.token);
      }),
    createList: (title) =>
      run(async () => {
        await api("/api/lists", { method: "POST", body: { title } });
        setLists(await api("/api/lists"));
      }),
    joinList: (id) =>
      run(async () => {
        await api(`/api/lists/${encodeURIComponent(id.trim())}/join`, { method: "POST" });
        setLists(await api("/api/lists"));
      }),
    openList: (id) =>
      run(async () => {
        setCurrent(await api(`/api/lists/${encodeURIComponent(id)}`));
        await refreshList(id);
      }),
    addItem: (item) =>
      inList(() => api(`/api/lists/${current.id}/items`, { method: "POST", body: item })),
    changeQuantity: (item, delta) =>
      inList(() =>
        api(`/api/items/${item.id}`, { method: "PATCH", body: { quantity: item.quantity + delta } }),
      ),
    deleteItem: (item) => inList(() => api(`/api/items/${item.id}`, { method: "DELETE" })),
    setBought: (item, bought) =>
      inList(() => api(`/api/items/${item.id}/bought`, { method: "PUT", body: { bought } })),
    finishTrip: () => inList(() => api(`/api/lists/${current.id}/trips`, { method: "POST" })),
    readdTrip: (trip) => inList(() => api(`/api/trips/${trip.id}/readd`, { method: "POST" })),
  };

  let body;
  if (!token) body = <SignUp onSubmit={actions.signUp} />;
  else if (!me) body = <p>{T.loading}</p>;
  else
    body = (
      <>
        <Lists me={me} lists={lists} actions={actions} />
        {current && (
          <ListView me={me} list={current} items={items} trips={trips} actions={actions} />
        )}
      </>
    );

  return (
    <main>
      <h1>{T.appTitle}</h1>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {body}
    </main>
  );
}

function TextField({ id, label, value, onChange, ...rest }) {
  return (
    <p>
      <label htmlFor={id}>{label}</label>{" "}
      <input id={id} value={value} onChange={(e) => onChange(e.target.value)} {...rest} />
    </p>
  );
}

function SignUp({ onSubmit }) {
  const [name, setName] = useState("");
  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(name); }}>
      <TextField id="user-name" label={T.yourName} value={name} onChange={setName} />
      <button type="submit">{T.start}</button>
    </form>
  );
}

function Lists({ me, lists, actions }) {
  const [title, setTitle] = useState("");
  const [listId, setListId] = useState("");

  async function create(e) {
    e.preventDefault();
    if (await actions.createList(title)) setTitle("");
  }

  async function join(e) {
    e.preventDefault();
    if (await actions.joinList(listId)) setListId("");
  }

  return (
    <>
      <p>
        {T.signedInAs} <strong>{me.name}</strong>
      </p>
      <form onSubmit={create}>
        <TextField id="list-title" label={T.listTitle} value={title} onChange={setTitle} />
        <button type="submit">{T.createList}</button>
      </form>
      <form onSubmit={join}>
        <TextField id="list-id" label={T.listId} value={listId} onChange={setListId} />
        <button type="submit">{T.joinList}</button>
      </form>
      <h2>{T.myLists}</h2>
      <ul aria-label={T.myLists}>
        {lists.map((lst) => (
          <li key={lst.id}>
            {lst.title}{" "}
            <button type="button" onClick={() => actions.openList(lst.id)}>
              {T.open}
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}

function ItemForm({ onAdd }) {
  const [name, setName] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [note, setNote] = useState("");

  async function submit(e) {
    e.preventDefault();
    const added = await onAdd({
      name,
      quantity: Number(quantity) || 1,
      note: note.trim() ? note : null,
    });
    if (added) {
      setName("");
      setQuantity("1");
      setNote("");
    }
  }

  return (
    <form onSubmit={submit}>
      <TextField id="item-name" label={T.itemName} value={name} onChange={setName} />
      <TextField
        id="item-quantity"
        label={T.quantity}
        type="number"
        min="1"
        max="99"
        value={quantity}
        onChange={setQuantity}
      />
      <TextField id="item-note" label={T.note} value={note} onChange={setNote} />
      <button type="submit">{T.add}</button>
    </form>
  );
}

function ItemRow({ item, me, isShopper, actions }) {
  const mine = item.author_id === me.id;
  return (
    <li>
      {isShopper && (
        <input
          type="checkbox"
          aria-label={item.name}
          checked={item.bought}
          onChange={() => actions.setBought(item, !item.bought)}
        />
      )}{" "}
      <span className="name">{itemLabel(item)}</span>
      <span className="author"> · {item.author_name}</span>
      {item.note && <span className="note"> — {item.note}</span>}
      {mine && !item.bought && (
        <>
          {" "}
          <button
            type="button"
            aria-label={T.increase}
            title={T.increase}
            disabled={item.quantity >= 99}
            onClick={() => actions.changeQuantity(item, 1)}
          >
            +
          </button>
          <button
            type="button"
            aria-label={T.decrease}
            title={T.decrease}
            disabled={item.quantity <= 1}
            onClick={() => actions.changeQuantity(item, -1)}
          >
            −
          </button>
          <button type="button" onClick={() => actions.deleteItem(item)}>
            {T.delete}
          </button>
        </>
      )}
    </li>
  );
}

function ListView({ me, list, items, trips, actions }) {
  const isShopper = list.owner_id === me.id;
  const toBuy = items.filter((item) => !item.bought);
  const bought = items.filter((item) => item.bought);
  const row = (item) => (
    <ItemRow key={item.id} item={item} me={me} isShopper={isShopper} actions={actions} />
  );

  return (
    <section className="list">
      <h2>{list.title}</h2>
      <p>
        {T.shareId} <code>{list.id}</code>
      </p>
      <ItemForm onAdd={actions.addItem} />
      <h3>{T.toBuy}</h3>
      <ul aria-label={T.toBuy}>{toBuy.map(row)}</ul>
      <h3>{T.bought}</h3>
      <ul aria-label={T.bought}>{bought.map(row)}</ul>
      {isShopper && (
        <button type="button" disabled={bought.length === 0} onClick={actions.finishTrip}>
          {T.finish}
        </button>
      )}
      <h3>{T.history}</h3>
      <ul aria-label={T.history}>
        {trips.map((trip) => (
          <li key={trip.id}>
            {trip.finished_at.slice(0, 10)} — {T.itemsCount(trip.items.length)}:{" "}
            {trip.items.map(itemLabel).join(", ")}{" "}
            <button type="button" onClick={() => actions.readdTrip(trip)}>
              {T.addAllAgain}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
