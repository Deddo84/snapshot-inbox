/*
 * Snapshot Inbox dashboard card: the latest photos and clips of one or more
 * cameras. A tap opens the snapshot in the Snapshot Inbox viewer (Back
 * returns to the dashboard). Refreshes live when snapshots change.
 *
 *   type: custom:snapshot-inbox-card
 *   title: Ingresso            # optional
 *   cameras: [camera.door]     # optional, default: every Snapshot Inbox camera
 *   label: pacco               # optional, only snapshots with this label
 *   show: all                  # all | recent | saved
 *   count: 6                   # how many snapshots (1-30)
 *   columns: 3                 # optional, default: as many as fit, full rows
 *
 * Loaded on every dashboard by the integration: no resource to add.
 * Media are shown through short-lived signed paths: nothing is public.
 */

const CARD_STRINGS = {
  en: {
    name: "Snapshot Inbox",
    description: "The latest photos and clips of your cameras, with their labels.",
    empty: "No snapshots yet.",
    emptyLabel: "No snapshots with this label.",
    noCameras: "No Snapshot Inbox camera matches this card.",
    error: "Could not load the snapshots.",
    openGallery: "Open the gallery",
    today: "Today",
    yesterday: "Yesterday",
    title: "Title",
    cameras: "Cameras",
    camerasHelp: "Leave empty to show every Snapshot Inbox camera.",
    label: "Label",
    labelHelp: "Only snapshots with this label (e.g. package). Leave empty for all.",
    show: "Show",
    showAll: "Recent and saved",
    showRecent: "Recent only",
    showSaved: "Saved only",
    count: "Number of snapshots",
    columns: "Columns",
    columnsHelp: "Leave empty to fit as many as the card allows, in full rows.",
  },
  it: {
    name: "Snapshot Inbox",
    description: "Le ultime foto e clip delle tue telecamere, con le etichette.",
    empty: "Ancora nessuna foto.",
    emptyLabel: "Nessuna foto con questa etichetta.",
    noCameras: "Nessuna telecamera di Snapshot Inbox corrisponde a questa card.",
    error: "Impossibile caricare le foto.",
    openGallery: "Apri la galleria",
    today: "Oggi",
    yesterday: "Ieri",
    title: "Titolo",
    cameras: "Telecamere",
    camerasHelp: "Lascia vuoto per mostrare tutte le telecamere di Snapshot Inbox.",
    label: "Etichetta",
    labelHelp: "Solo le foto con questa etichetta (es. pacco). Lascia vuoto per tutte.",
    show: "Mostra",
    showAll: "Recenti e salvate",
    showRecent: "Solo recenti",
    showSaved: "Solo salvate",
    count: "Numero di foto",
    columns: "Colonne",
    columnsHelp: "Lascia vuoto per metterne quante ne stanno, a righe complete.",
  },
};

const CARD_ICONS = {
  play: "M8,5.14V19.14L19,12.14L8,5.14Z",
  gallery: "M22,16V4A2,2 0 0,0 20,2H8A2,2 0 0,0 6,4V16A2,2 0 0,0 8,18H20A2,2 0 0,0 22,16M11,12L13.03,14.71L16,11L20,16H8M2,6V20A2,2 0 0,0 4,22H18V20H4V6",
  bookmark: "M17,3H7A2,2 0 0,0 5,5V21L12,18L19,21V5C19,3.89 18.1,3 17,3Z",
};

const CARD_SIGN_EXPIRES = 3600; // seconds
const CARD_DEFAULT_COUNT = 6;
const CARD_MAX_COUNT = 30;
const CARD_REDRAW_MS = 10 * 60 * 1000; // keeps "Today" / "Yesterday" right
const CARD_MIN_TILE = 120; // px
const CARD_GAP = 8; // px

const cardIcon = (path) =>
  `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;

const pageLanguage = () =>
  document.querySelector("home-assistant")?.hass?.language || navigator.language || "en";

const cardT = (key, lang) => {
  const code = (lang || pageLanguage()).split("-")[0];
  return (CARD_STRINGS[code] || CARD_STRINGS.en)[key] || CARD_STRINGS.en[key];
};

class SnapshotInboxCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._entries = []; // [{entry_id, title, camera}] shown by this card
    this._snaps = new Map(); // entry_id -> snapshots
    this._signed = new Map(); // path -> {url, until}
    this._state = "loading"; // loading | ready | error | nocameras
    this._loadKey = null;
    this._unsubscribe = null;
    this._refreshTimers = new Map();
  }

  /* ---------- Lovelace API ---------- */

  static getStubConfig() {
    return { count: CARD_DEFAULT_COUNT };
  }

  static getConfigForm() {
    const t = (k) => cardT(k);
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "cameras", selector: { entity: { domain: "camera", multiple: true } } },
        { name: "label", selector: { text: {} } },
        {
          type: "grid",
          name: "",
          schema: [
            {
              name: "show",
              selector: {
                select: {
                  mode: "dropdown",
                  options: [
                    { value: "all", label: t("showAll") },
                    { value: "recent", label: t("showRecent") },
                    { value: "saved", label: t("showSaved") },
                  ],
                },
              },
            },
            {
              name: "count",
              selector: { number: { min: 1, max: CARD_MAX_COUNT, mode: "box" } },
            },
            {
              name: "columns",
              selector: { number: { min: 1, max: 8, mode: "box" } },
            },
          ],
        },
      ],
      computeLabel: (schema) => t(schema.name) || undefined,
      computeHelper: (schema) =>
        ({ cameras: t("camerasHelp"), label: t("labelHelp"), columns: t("columnsHelp") })[schema.name],
    };
  }

  setConfig(config) {
    if (!config || typeof config !== "object") throw new Error("Invalid configuration");
    let cameras = config.cameras ?? [];
    if (typeof cameras === "string") cameras = [cameras];
    if (!Array.isArray(cameras)) throw new Error("cameras must be a list of camera entities");
    const count = Number(config.count ?? CARD_DEFAULT_COUNT);
    const show = config.show ?? "all";
    const columns = Number(config.columns);
    if (!["all", "recent", "saved"].includes(show)) throw new Error("show must be all, recent or saved");
    this._config = {
      title: config.title ?? "",
      cameras: cameras.filter(Boolean),
      label: String(config.label ?? "").trim(),
      show,
      count: Number.isFinite(count) ? Math.min(CARD_MAX_COUNT, Math.max(1, Math.round(count))) : CARD_DEFAULT_COUNT,
      columns: Number.isFinite(columns) && columns >= 1 ? Math.min(8, Math.round(columns)) : null,
    };
    this._renderShell();
    if (this._hass) this._load();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first && this._config) {
      this._renderShell();
      this._load();
    }
    if (first && this.isConnected) this._subscribe(true);
  }

  getCardSize() {
    const rows = Math.ceil((this._config?.count || CARD_DEFAULT_COUNT) / 3);
    return 1 + rows * 2;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 4 };
  }

  connectedCallback() {
    this._subscribe(true);
    if (this._resizer && this.$grid) this._resizer.observe(this.$grid);
    clearInterval(this._redrawTimer);
    this._redrawTimer = setInterval(() => this._renderTiles(), CARD_REDRAW_MS);
    // Back from the viewer: show what changed meanwhile.
    if (this._hass && this._config && this._state !== "loading") this._load();
  }

  disconnectedCallback() {
    this._subscribe(false);
    if (this._resizer) this._resizer.disconnect();
    clearInterval(this._redrawTimer);
    for (const timer of this._refreshTimers.values()) clearTimeout(timer);
    this._refreshTimers.clear();
  }

  /* ---------- data ---------- */

  _t(key) {
    return cardT(key, this._hass?.language);
  }

  async _load() {
    const key = JSON.stringify(this._config);
    this._loadKey = key;
    let entries;
    try {
      entries = (await this._hass.callWS({ type: "snapshot_inbox/entries" })).entries;
    } catch (err) {
      if (this._loadKey === key) this._setState("error");
      return;
    }
    if (this._loadKey !== key) return;
    const wanted = this._config.cameras;
    this._entries = wanted.length ? entries.filter((e) => wanted.includes(e.camera)) : entries;
    if (!this._entries.length) {
      this._snaps.clear();
      this._setState("nocameras");
      return;
    }
    const results = await Promise.allSettled(this._entries.map((e) => this._fetch(e.entry_id)));
    if (this._loadKey !== key) return;
    if (results.every((r) => r.status === "rejected")) {
      this._setState("error");
      return;
    }
    this._setState("ready");
  }

  async _fetch(entryId) {
    const result = await this._hass.callWS({ type: "snapshot_inbox/list", entry_id: entryId });
    this._snaps.set(entryId, result.snapshots || []);
  }

  async _refreshEntry(entryId) {
    if (!this._entries.some((e) => e.entry_id === entryId)) return;
    try {
      await this._fetch(entryId);
    } catch (err) {
      return; // keep what is on screen
    }
    this._setState("ready");
  }

  _subscribe(on) {
    if (!on) {
      if (this._unsubscribe) this._unsubscribe.then((u) => u()).catch(() => {});
      this._unsubscribe = null;
      return;
    }
    if (this._unsubscribe || !this._hass?.connection) return;
    this._unsubscribe = this._hass.connection
      .subscribeMessage((ev) => {
        const id = ev.entry_id;
        clearTimeout(this._refreshTimers.get(id));
        this._refreshTimers.set(
          id,
          setTimeout(() => {
            this._refreshTimers.delete(id);
            this._refreshEntry(id);
          }, 400),
        );
      }, { type: "snapshot_inbox/subscribe" })
      .catch(() => {
        this._unsubscribe = null;
        return () => {};
      });
  }

  _visible() {
    const { show, label, count } = this._config;
    const wanted = label.toLocaleLowerCase();
    const all = [];
    for (const entry of this._entries) {
      for (const snap of this._snaps.get(entry.entry_id) || []) {
        if (show === "recent" && snap.saved) continue;
        if (show === "saved" && !snap.saved) continue;
        if (wanted && (snap.label || "").toLocaleLowerCase() !== wanted) continue;
        all.push({ ...snap, entry });
      }
    }
    all.sort((a, b) => (a.taken_at < b.taken_at ? 1 : a.taken_at > b.taken_at ? -1 : 0));
    return all.slice(0, count);
  }

  async _signedUrl(path) {
    const cached = this._signed.get(path);
    if (cached && cached.until > Date.now()) return cached.url;
    const result = await this._hass.callWS({ type: "auth/sign_path", path, expires: CARD_SIGN_EXPIRES });
    this._signed.set(path, { url: result.path, until: Date.now() + (CARD_SIGN_EXPIRES - 60) * 1000 });
    return result.path;
  }

  /* ---------- actions ---------- */

  _navigate(url) {
    history.pushState(null, "", url);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  _open(snap) {
    const params = new URLSearchParams({ entry: snap.entry.entry_id, file: snap.file });
    if (this._config.show !== "all") params.set("view", this._config.show);
    if (this._config.label) params.set("label", this._config.label);
    this._navigate(`/snapshot-inbox?${params}`);
  }

  /* ---------- rendering ---------- */

  _setState(state) {
    this._state = state;
    this._renderTiles();
  }

  _when(iso) {
    const date = new Date(iso);
    const locale = this._hass?.locale?.language || this._hass?.language || undefined;
    const time = date.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
    const startOf = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    const days = Math.round((startOf(new Date()) - startOf(date)) / 86400000);
    if (days === 0) return `${this._t("today")} ${time}`;
    if (days === 1) return `${this._t("yesterday")} ${time}`;
    const day = date.toLocaleDateString(locale, { weekday: "short", day: "numeric", month: "short" });
    return `${day} ${time}`;
  }

  _renderShell() {
    if (this.$grid) {
      this._renderHeader();
      return;
    }
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; }
        ha-card { overflow: hidden; }
        .head {
          display: flex;
          align-items: center;
          gap: 8px;
          padding: 12px 8px 4px 16px;
          min-height: 40px;
        }
        .head[hidden] { display: none; }
        .name {
          flex: 1;
          min-width: 0;
          font-size: var(--ha-card-header-font-size, 20px);
          font-weight: 400;
          color: var(--ha-card-header-color, var(--primary-text-color));
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        .open {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          width: 40px;
          height: 40px;
          padding: 0;
          border: 0;
          border-radius: 50%;
          background: transparent;
          color: var(--secondary-text-color);
          cursor: pointer;
        }
        .open:hover { background: rgba(127,127,127,0.12); }
        .open svg { width: 22px; height: 22px; fill: currentColor; }
        .grid {
          display: grid;
          grid-template-columns: repeat(var(--cols, 3), minmax(0, 1fr));
          gap: 8px;
          padding: 8px 12px 12px;
        }
        .tile {
          position: relative;
          display: block;
          min-width: 0;
          padding: 0;
          border: 0;
          aspect-ratio: 4 / 3;
          border-radius: 10px;
          overflow: hidden;
          cursor: pointer;
          background: var(--secondary-background-color, rgba(127,127,127,0.15));
          font: inherit;
          color: #fff;
        }
        .tile img {
          display: block;
          width: 100%;
          height: 100%;
          object-fit: cover;
          opacity: 0;
          transition: opacity 0.25s;
        }
        .tile.ready img { opacity: 1; }
        .meta {
          position: absolute;
          left: 0;
          right: 0;
          bottom: 0;
          display: flex;
          flex-direction: column;
          align-items: flex-start;
          gap: 3px;
          padding: 16px 8px 6px;
          font-size: 12px;
          line-height: 1.2;
          text-align: left;
          background: linear-gradient(rgba(0,0,0,0), rgba(0,0,0,0.7));
        }
        .meta .when { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
        .lbl {
          max-width: 100%;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
          padding: 2px 8px;
          border-radius: 10px;
          background: var(--primary-color, #03a9f4);
          color: var(--text-primary-color, #fff);
          font-size: 11px;
        }
        .cam {
          position: absolute;
          top: 6px;
          left: 6px;
          max-width: calc(100% - 44px);
          box-sizing: border-box;
          padding: 2px 8px;
          border-radius: 10px;
          background: rgba(0,0,0,0.55);
          font-size: 11px;
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        .tile.two .cam { max-width: calc(100% - 72px); }
        .badges { position: absolute; top: 6px; right: 6px; display: flex; gap: 4px; }
        .badge {
          display: flex;
          align-items: center;
          justify-content: center;
          width: 24px;
          height: 24px;
          border-radius: 50%;
          background: rgba(0,0,0,0.55);
        }
        .badge svg { width: 15px; height: 15px; fill: #fff; }
        .badge.play svg { margin-left: 2px; }
        .badge.saved svg { fill: #ffc107; }
        .msg {
          padding: 16px;
          text-align: center;
          color: var(--secondary-text-color);
          font-size: 14px;
        }
        .msg[hidden], .grid[hidden] { display: none; }
        .skeleton { cursor: default; }
      </style>
      <ha-card>
        <div class="head" id="head">
          <div class="name" id="name"></div>
          <button class="open" id="open"></button>
        </div>
        <div class="grid" id="grid"></div>
        <div class="msg" id="msg" hidden></div>
      </ha-card>
    `;
    const $ = (id) => this.shadowRoot.getElementById(id);
    this.$head = $("head");
    this.$name = $("name");
    this.$open = $("open");
    this.$grid = $("grid");
    this.$msg = $("msg");
    this.$open.innerHTML = cardIcon(CARD_ICONS.gallery);
    this.$open.addEventListener("click", () => this._navigate("/snapshot-inbox"));
    this._resizer = new ResizeObserver(() => this._layout());
    this._resizer.observe(this.$grid);
    this._renderHeader();
    this._renderTiles();
  }

  _renderHeader() {
    const title = this._config?.title || "";
    this.$name.textContent = title;
    // No title: no header row, the photos start at the top of the card.
    this.$head.hidden = !title;
    this.$grid.style.paddingTop = title ? "" : "12px";
    this.$open.title = this._t("openGallery");
    this.$open.setAttribute("aria-label", this._t("openGallery"));
  }

  // Columns: the configured number, otherwise as many tiles as fit, but
  // never a lonely last row (6 photos in a wide card: 3 + 3, not 5 + 1).
  _layout() {
    if (!this.$grid || !this._config) return;
    let cols = this._config.columns;
    if (!cols) {
      const width = this.$grid.clientWidth - 24; // grid padding
      const fit = Math.max(1, Math.floor((width + CARD_GAP) / (CARD_MIN_TILE + CARD_GAP)));
      const n = this._shown || this._config.count;
      cols = fit;
      if (n > fit) {
        for (let c = fit; c >= Math.ceil(fit / 2); c--) {
          if (n % c === 0) {
            cols = c;
            break;
          }
        }
      }
    }
    if (this._cols !== cols) {
      this._cols = cols;
      this.$grid.style.setProperty("--cols", String(cols));
    }
  }

  _renderTiles() {
    if (!this.$grid || !this._config) return;
    const state = this._state;
    this.$msg.hidden = true;
    if (state === "loading") {
      this.$grid.hidden = false;
      this.$grid.textContent = "";
      this._shown = Math.min(this._config.count, 6);
      this._layout();
      for (let i = 0; i < this._shown; i++) {
        const tile = document.createElement("div");
        tile.className = "tile skeleton";
        this.$grid.appendChild(tile);
      }
      return;
    }
    if (state !== "ready") {
      this.$grid.hidden = true;
      this.$msg.textContent = this._t(state === "error" ? "error" : "noCameras");
      this.$msg.hidden = false;
      return;
    }
    const snaps = this._visible();
    if (!snaps.length) {
      this.$grid.hidden = true;
      this.$msg.textContent = this._t(this._config.label ? "emptyLabel" : "empty");
      this.$msg.hidden = false;
      return;
    }
    this.$grid.hidden = false;
    this._shown = snaps.length;
    this._layout();
    const showCamera = this._entries.length > 1;
    const existing = new Map([...this.$grid.querySelectorAll(".tile[data-key]")].map((t) => [t.dataset.key, t]));
    const tiles = snaps.map((snap) => {
      const key = `${snap.entry.entry_id}/${snap.file}/${snap.saved}/${snap.label || ""}/${Boolean(snap.clip_path)}/${snap.path}`;
      let tile = existing.get(key);
      if (!tile) tile = this._makeTile(snap, key, showCamera);
      tile.querySelector(".when").textContent = this._when(snap.taken_at);
      return tile;
    });
    this.$grid.replaceChildren(...tiles);
  }

  _makeTile(snap, key, showCamera) {
    const tile = document.createElement("button");
    tile.className = snap.saved && snap.clip_path ? "tile two" : "tile";
    tile.dataset.key = key;
    tile.innerHTML = `<img alt="" />${showCamera ? '<span class="cam"></span>' : ""}<span class="badges">${
      snap.saved ? `<span class="badge saved">${cardIcon(CARD_ICONS.bookmark)}</span>` : ""
    }${snap.clip_path ? `<span class="badge play">${cardIcon(CARD_ICONS.play)}</span>` : ""}</span><span class="meta">${
      snap.label ? '<span class="lbl"></span>' : ""
    }<span class="when"></span></span>`;
    if (showCamera) tile.querySelector(".cam").textContent = snap.entry.title;
    if (snap.label) tile.querySelector(".lbl").textContent = snap.label;
    const name = [snap.entry.title, snap.label, this._when(snap.taken_at)].filter(Boolean).join(" · ");
    tile.title = name;
    tile.setAttribute("aria-label", name);
    tile.addEventListener("click", () => this._open(snap));
    const img = tile.querySelector("img");
    img.addEventListener("load", () => tile.classList.add("ready"), { once: true });
    img.addEventListener("error", () => {
      // Expired signature (e.g. a wall tablet left on): sign once more.
      if (tile.dataset.retried) return;
      tile.dataset.retried = "1";
      this._signed.delete(snap.path);
      this._signedUrl(snap.path).then((url) => (img.src = url)).catch(() => {});
    });
    this._signedUrl(snap.path).then((url) => (img.src = url)).catch(() => {});
    return tile;
  }
}

if (!customElements.get("snapshot-inbox-card")) {
  customElements.define("snapshot-inbox-card", SnapshotInboxCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "snapshot-inbox-card",
    name: cardT("name"),
    description: cardT("description"),
    preview: true,
    documentationURL: "https://github.com/Deddo84/snapshot-inbox#dashboard-card",
  });
}
