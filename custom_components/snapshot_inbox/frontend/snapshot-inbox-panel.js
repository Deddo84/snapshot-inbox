/*
 * Snapshot Inbox panel: gallery and viewer.
 *
 * /snapshot-inbox                        gallery (sidebar entry): recent and
 *                                        saved snapshots of each camera
 * /snapshot-inbox?entry=<id>&file=<name> viewer, as opened from a notification
 *   [&view=recent|saved][&label=<l>]     (or a gallery / dashboard card tap):
 *                                        that exact snapshot full screen with
 *                                        pinch / wheel / double-tap zoom,
 *                                        older / newer, save, delete, clip.
 * Media are loaded through Home Assistant signed paths: nothing is public.
 */

const STRINGS = {
  en: {
    close: "Close",
    previous: "Newer",
    next: "Older",
    save: "Save",
    saved: "Saved",
    unsave: "Remove from saved",
    delete: "Delete",
    confirmDelete: "Tap again to delete",
    missing: "This snapshot is no longer available. Showing the latest one.",
    empty: "No snapshots yet.",
    error: "Could not load the snapshots.",
    noEntry: "This link is not valid.",
    retry: "Retry",
    clip: "Clip",
    photo: "Photo",
    playClip: "Play the clip",
    recording: "Recording the clip…",
    clipError: "Could not play the clip.",
    menu: "Menu",
    recent: "Recent",
    savedTab: "Saved",
    today: "Today",
    yesterday: "Yesterday",
    noRecent: "No recent snapshots.",
    noSaved: "No saved snapshots yet. Open a snapshot and tap Save to keep it.",
    noCameras: "No camera is set up yet. Add one from Settings › Devices & services › Snapshot Inbox.",
    share: "Share",
    shareReady: "Ready: tap Share again",
    downloading: "Downloaded: open it from the notification to send it",
    shareError: "Could not share this file.",
    deleteAll: "Delete all",
    confirmDeleteAll: "Tap again to delete all",
    deletedAll: "Recent snapshots deleted",
    space: "Space",
    spaceSaved: "saved",
    spaceHint: "Disk space used by this camera: recent {recent}, saved {saved}",
    allLabels: "All",
    noLabelMatch: "No snapshots with this label.",
  },
  it: {
    close: "Chiudi",
    previous: "Più recente",
    next: "Più vecchia",
    save: "Salva",
    saved: "Salvata",
    unsave: "Togli dalle salvate",
    delete: "Elimina",
    confirmDelete: "Tocca di nuovo per eliminare",
    missing: "Questa foto non è più disponibile. Ti mostro la più recente.",
    empty: "Ancora nessuna foto.",
    error: "Impossibile caricare le foto.",
    noEntry: "Questo link non è valido.",
    retry: "Riprova",
    clip: "Clip",
    photo: "Foto",
    playClip: "Guarda la clip",
    recording: "Clip in registrazione…",
    clipError: "Impossibile riprodurre la clip.",
    menu: "Menu",
    recent: "Recenti",
    savedTab: "Salvate",
    today: "Oggi",
    yesterday: "Ieri",
    noRecent: "Nessuna foto recente.",
    noSaved: "Nessuna foto salvata. Apri una foto e tocca Salva per tenerla.",
    noCameras: "Nessuna telecamera configurata. Aggiungila da Impostazioni › Dispositivi e servizi › Snapshot Inbox.",
    share: "Condividi",
    shareReady: "Pronto: tocca di nuovo Condividi",
    downloading: "Scaricato: aprilo dalla notifica per inviarlo",
    shareError: "Impossibile condividere il file.",
    deleteAll: "Elimina tutte",
    confirmDeleteAll: "Tocca di nuovo per eliminarle tutte",
    deletedAll: "Foto recenti eliminate",
    space: "Spazio",
    spaceSaved: "salvate",
    spaceHint: "Spazio occupato da questa telecamera: recenti {recent}, salvate {saved}",
    allLabels: "Tutte",
    noLabelMatch: "Nessuna foto con questa etichetta.",
  },
};

const ICONS = {
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  left: "M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z",
  right: "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z",
  bookmark: "M17,3H7A2,2 0 0,0 5,5V21L12,18L19,21V5C19,3.89 18.1,3 17,3Z",
  bookmarkOutline: "M17,18L12,15.82L7,18V5H17M17,3H7A2,2 0 0,0 5,5V21L12,18L19,21V5C19,3.89 18.1,3 17,3Z",
  delete: "M19,4H15.5L14.5,3H9.5L8.5,4H5V6H19M6,19A2,2 0 0,0 8,21H16A2,2 0 0,0 18,19V7H6V19Z",
  play: "M8,5.14V19.14L19,12.14L8,5.14Z",
  photo: "M8.5,13.5L11,16.5L14.5,12L19,18H5M21,19V5C21,3.89 20.1,3 19,3H5A2,2 0 0,0 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19Z",
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  disk: "M6,2H18A2,2 0 0,1 20,4V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V4A2,2 0 0,1 6,2M12,4A6,6 0 0,0 6,10C6,13.31 8.69,16 12.1,16L11.22,13.77C10.95,13.29 11.11,12.68 11.59,12.4L12.45,11.9C12.93,11.63 13.54,11.79 13.82,12.27L15.74,14.69C17.12,13.59 18,11.9 18,10A6,6 0 0,0 12,4M12,9A1,1 0 0,1 13,10A1,1 0 0,1 12,11A1,1 0 0,1 11,10A1,1 0 0,1 12,9M7,18A1,1 0 0,0 6,19A1,1 0 0,0 7,20A1,1 0 0,0 8,19A1,1 0 0,0 7,18M12.09,13.27L14.58,19.58L17.17,18.08L12.95,12.77L12.09,13.27Z",
  share: "M18,16.08C17.24,16.08 16.56,16.38 16.04,16.85L8.91,12.7C8.96,12.47 9,12.24 9,12C9,11.76 8.96,11.53 8.91,11.3L15.96,7.19C16.5,7.69 17.21,8 18,8A3,3 0 0,0 21,5A3,3 0 0,0 18,2A3,3 0 0,0 15,5C15,5.24 15.04,5.47 15.09,5.7L8.04,9.81C7.5,9.31 6.79,9 6,9A3,3 0 0,0 3,12A3,3 0 0,0 6,15C6.79,15 7.5,14.69 8.04,14.19L15.16,18.34C15.11,18.55 15.08,18.77 15.08,19C15.08,20.61 16.39,21.91 18,21.91C19.61,21.91 20.92,20.61 20.92,19A2.92,2.92 0 0,0 18,16.08Z",
};

const MIN_SCALE = 1;
const MAX_SCALE = 6;
const DOUBLE_TAP_SCALE = 2.5;
const SIGN_EXPIRES = 600; // seconds
const DOUBLE_TAP_MS = 400;
const DOUBLE_TAP_PX = 40;
const DELETE_CONFIRM_MS = 4000;
const LOAD_RETRIES = 4;
const PENDING_POLL_MS = 3000;
const PENDING_POLL_MAX_MS = 180000;

const icon = (path) =>
  `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;

class SnapshotInboxPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._started = false;
    this._entry = null;
    this._snapshots = [];
    this._index = 0;
    this._title = "";
    this._signed = new Map();
    this._resetZoom();
    this._pointers = new Map();
    this._gesture = null;
    this._lastTapAt = null;
    this._lastToggle = 0;
    this._deleteArmed = false;
    this._videoMode = false;
    this._pollTimer = null;
    this._pollStarted = 0;
    this._mode = null; // "gallery" | "viewer"
    this._narrow = false;
    this._fromGallery = false;
    this._entries = [];
    this._galleryEntry = null;
    this._galleryTab = "recent";
    this._galleryLabel = null; // label filter of the gallery
    this._unsubscribe = null;
    this._gallerySnaps = [];
    this._galleryUsage = null;
    this._observer = null;
    this._deleteAllArmed = false;
    this._sharing = false;
    this._shareFile = null; // last file read for sharing, reused on a second tap
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._started) {
      this._started = true;
      this._render();
      this._route();
      this._subscribe(true);
    }
  }

  get hass() {
    return this._hass;
  }

  set narrow(value) {
    this._narrow = Boolean(value);
    if (this.$menu) this.$menu.hidden = !this._narrow;
  }

  // Not used, but Home Assistant sets them on panels.
  set route(_v) {}
  set panel(_v) {}

  /* ---------- routing ---------- */

  // Viewer when the URL names a file (notifications, gallery taps),
  // gallery otherwise (sidebar).
  _route() {
    const params = new URLSearchParams(window.location.search);
    if (params.get("file")) {
      this._setMode("viewer");
      this._load();
    } else {
      this._setMode("gallery");
      this._loadGallery(params.get("entry"));
    }
  }

  _setMode(mode) {
    if (this._mode === mode) return;
    this._mode = mode;
    this.$viewer.hidden = mode !== "viewer";
    this.$gallery.hidden = mode !== "gallery";
    if (mode === "gallery") {
      this._exitVideo();
      clearTimeout(this._pollTimer);
      this._pollTimer = null;
    }
  }

  _navigate(search, push = true) {
    const url = `${window.location.pathname}${search ? `?${search}` : ""}`;
    if (push) history.pushState(null, "", url);
    else history.replaceState(null, "", url);
    this._route();
  }

  _t(key) {
    const lang = (this._hass?.language || "en").split("-")[0];
    return (STRINGS[lang] || STRINGS.en)[key] || STRINGS.en[key];
  }

  /* ---------- data ---------- */

  async _load(preferredFile) {
    const params = new URLSearchParams(window.location.search);
    this._entry = params.get("entry");
    const wanted = preferredFile ?? params.get("file");
    if (!this._entry) {
      this._message(this._t("noEntry"));
      return;
    }
    let result;
    // Right after the app opens from a notification the connection may still
    // be settling: retry a few times before giving up.
    for (let attempt = 0; ; attempt++) {
      try {
        result = await this._hass.callWS({
          type: "snapshot_inbox/list",
          entry_id: this._entry,
        });
        break;
      } catch (err) {
        if (attempt >= LOAD_RETRIES) {
          this._message(this._t("error"), true);
          return;
        }
        await new Promise((r) => setTimeout(r, 1500 * (attempt + 1)));
      }
    }
    this._title = result.title;
    // Opened from the gallery: move only through the tab it came from.
    const view = params.get("view");
    const label = params.get("label");
    this._snapshots = result.snapshots.filter(
      (s) =>
        (!view || (view === "saved") === s.saved) &&
        (!label || (s.label || "").toLocaleLowerCase() === label.toLocaleLowerCase()),
    );
    if (!this._snapshots.length) {
      this._message(this._t("empty"));
      this._updateChrome();
      return;
    }
    let index = this._snapshots.findIndex((s) => s.file === wanted);
    if (index < 0) {
      if (wanted) this._toast(this._t("missing"));
      index = 0;
    }
    this._show(index);
  }

  async _signedUrl(path) {
    const cached = this._signed.get(path);
    if (cached && cached.until > Date.now()) return cached.url;
    const result = await this._hass.callWS({
      type: "auth/sign_path",
      path,
      expires: SIGN_EXPIRES,
    });
    this._signed.set(path, {
      url: result.path,
      until: Date.now() + (SIGN_EXPIRES - 30) * 1000,
    });
    return result.path;
  }

  async _show(index) {
    if (index !== this._index) this._imgRetried = false;
    this._index = index;
    this._deleteArmed = false;
    this._exitVideo();
    this._resetZoom();
    const snap = this._snapshots[index];
    this._updateChrome();
    this._schedulePendingPoll();
    this._syncUrl(snap.file);
    this.$msg.hidden = true;
    this.$img.classList.add("loading");
    try {
      const url = await this._signedUrl(snap.path);
      if (this._snapshots[this._index] !== snap) return; // user moved on
      this.$img.src = url;
    } catch (err) {
      this._message(this._t("error"));
    }
    // Warm up the neighbours so swiping feels instant.
    for (const n of [index - 1, index + 1]) {
      const s = this._snapshots[n];
      if (s) this._signedUrl(s.path).then((u) => (new Image().src = u)).catch(() => {});
    }
  }

  /* ---------- gallery ---------- */

  async _callWithRetry(msg) {
    for (let attempt = 0; ; attempt++) {
      try {
        return await this._hass.callWS(msg);
      } catch (err) {
        if (attempt >= LOAD_RETRIES) throw err;
        await new Promise((r) => setTimeout(r, 1500 * (attempt + 1)));
      }
    }
  }

  async _loadGallery(wantedEntry) {
    this._galleryMessage("");
    let entries;
    try {
      entries = (await this._callWithRetry({ type: "snapshot_inbox/entries" })).entries;
    } catch (err) {
      this._galleryMessage(this._t("error"), true);
      return;
    }
    this._entries = entries;
    if (!entries.length) {
      this._galleryEntry = null;
      this._gallerySnaps = [];
      this._renderGallery();
      this._galleryMessage(this._t("noCameras"));
      return;
    }
    const keep = wantedEntry || this._galleryEntry;
    this._galleryEntry = entries.some((e) => e.entry_id === keep)
      ? keep
      : entries[0].entry_id;
    await this._loadGallerySnaps();
  }

  async _loadGallerySnaps() {
    const entryId = this._galleryEntry;
    let result;
    try {
      result = await this._callWithRetry({ type: "snapshot_inbox/list", entry_id: entryId });
    } catch (err) {
      this._galleryMessage(this._t("error"), true);
      return;
    }
    if (entryId !== this._galleryEntry) return; // user switched camera
    this._gallerySnaps = result.snapshots;
    this._galleryUsage = result.usage || null;
    this._renderGallery();
  }

  _galleryMessage(text, withRetry = false) {
    if (!this.$gmsg) return;
    this.$gmsg.textContent = "";
    this.$gmsg.hidden = !text;
    if (!text) return;
    const p = document.createElement("div");
    p.textContent = text;
    this.$gmsg.appendChild(p);
    if (withRetry) {
      const b = document.createElement("button");
      b.className = "retry";
      b.textContent = this._t("retry");
      b.addEventListener("click", () => {
        this._signed.clear();
        this._loadGallery(this._galleryEntry);
      });
      this.$gmsg.appendChild(b);
    }
  }

  _dayLabel(date) {
    const startOf = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    const days = Math.round((startOf(new Date()) - startOf(date)) / 86400000);
    if (days === 0) return this._t("today");
    if (days === 1) return this._t("yesterday");
    const locale = this._hass?.locale?.language || this._hass?.language || undefined;
    return date.toLocaleDateString(locale, { weekday: "long", day: "numeric", month: "long" });
  }

  _renderGallery() {
    const saved = this._gallerySnaps.filter((s) => s.saved);
    const recent = this._gallerySnaps.filter((s) => !s.saved);
    const tab = this._galleryTab;

    // Camera chips (only when there is more than one camera).
    this.$cams.textContent = "";
    this.$cams.hidden = this._entries.length < 2;
    for (const entry of this._entries) {
      const chip = document.createElement("button");
      chip.className = "cam" + (entry.entry_id === this._galleryEntry ? " on" : "");
      chip.textContent = entry.title;
      chip.addEventListener("click", () => {
        if (entry.entry_id === this._galleryEntry) return;
        this._disarmDeleteAll();
        this._galleryEntry = entry.entry_id;
        this._galleryLabel = null;
        this._gallerySnaps = [];
        this._galleryUsage = null;
        this._renderGallery();
        this._loadGallerySnaps();
      });
      this.$cams.appendChild(chip);
    }

    const tabList = tab === "saved" ? saved : recent;
    this._renderLabels(tabList);
    const filter = this._galleryLabel;

    this.$tabRecent.textContent = `${this._t("recent")} · ${recent.length}`;
    this.$tabSaved.textContent = `${this._t("savedTab")} · ${saved.length}`;
    this.$tabRecent.classList.toggle("on", tab === "recent");
    this.$tabSaved.classList.toggle("on", tab === "saved");
    this.$tabs.hidden = !this._entries.length;

    if (this._observer) this._observer.disconnect();
    this._observer = new IntersectionObserver(
      (items) => {
        for (const item of items) {
          if (!item.isIntersecting) continue;
          this._observer.unobserve(item.target);
          this._fillThumb(item.target);
        }
      },
      { rootMargin: "300px" },
    );

    const list = filter ? tabList.filter((s) => s.label === filter) : tabList;
    // Saved photos are never bulk-deleted: only the Recent tab has the button.
    // Hidden while a label filter is on, so it is never read as "delete these".
    this.$deleteAll.hidden = tab !== "recent" || !recent.length || Boolean(filter);
    this._updateDeleteAll();
    this._renderUsage();
    this.$tools.hidden = this.$deleteAll.hidden && this.$usage.hidden;

    this.$grid.textContent = "";
    if (this._entries.length) {
      this._galleryMessage(
        list.length
          ? ""
          : this._t(filter ? "noLabelMatch" : tab === "saved" ? "noSaved" : "noRecent"),
      );
    }
    let day = null;
    let section = null;
    for (const snap of list) {
      const date = new Date(snap.taken_at);
      const label = this._dayLabel(date);
      if (label !== day) {
        day = label;
        const h = document.createElement("div");
        h.className = "day";
        h.textContent = label;
        this.$grid.appendChild(h);
        section = document.createElement("div");
        section.className = "tiles";
        this.$grid.appendChild(section);
      }
      const tile = document.createElement("button");
      tile.className = "tile";
      tile.dataset.path = snap.path;
      const time = date.toLocaleTimeString(
        this._hass?.locale?.language || this._hass?.language || undefined,
        { hour: "2-digit", minute: "2-digit", second: "2-digit" },
      );
      tile.innerHTML = `<img alt="" /><span class="time"><span></span><span class="lbl"></span></span>${
        snap.clip_path ? `<span class="tag">${icon(ICONS.play)}</span>` : ""
      }`;
      tile.querySelector(".time span").textContent = time;
      const lbl = tile.querySelector(".lbl");
      if (snap.label) lbl.textContent = snap.label;
      else lbl.remove();
      tile.title = snap.label ? `${time} · ${snap.label}` : time;
      tile.addEventListener("click", () => this._openFromGallery(snap));
      section.appendChild(tile);
      this._observer.observe(tile);
    }
  }

  // Label chips: shown only when the snapshots of the tab have labels.
  _renderLabels(list) {
    const counts = new Map();
    for (const s of list) if (s.label) counts.set(s.label, (counts.get(s.label) || 0) + 1);
    if (this._galleryLabel && !counts.has(this._galleryLabel)) this._galleryLabel = null;
    this.$labels.textContent = "";
    this.$labels.hidden = !counts.size;
    if (!counts.size) return;
    const labels = [...counts.keys()].sort((a, b) =>
      a.localeCompare(b, this._hass?.language || undefined, { sensitivity: "base" }),
    );
    for (const value of [null, ...labels]) {
      const chip = document.createElement("button");
      chip.className = "lchip" + (value === this._galleryLabel ? " on" : "");
      chip.textContent = value === null ? this._t("allLabels") : `${value} · ${counts.get(value)}`;
      chip.addEventListener("click", () => {
        if (value === this._galleryLabel) return;
        this._disarmDeleteAll();
        this._galleryLabel = value;
        this._renderGallery();
      });
      this.$labels.appendChild(chip);
    }
  }

  _formatBytes(bytes) {
    const locale = this._hass?.locale?.language || this._hass?.language || undefined;
    const units = ["B", "KB", "MB", "GB", "TB"];
    let value = bytes;
    let unit = 0;
    while (value >= 1000 && unit < units.length - 1) {
      value /= 1000;
      unit += 1;
    }
    const digits = unit >= 2 && value < 10 ? 1 : 0;
    const number = new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(value);
    return `${number} ${units[unit]}`;
  }

  _renderUsage() {
    const usage = this._galleryUsage;
    if (!usage || !this._entries.length) {
      this.$usage.hidden = true;
      return;
    }
    const recent = usage.recent || 0;
    const saved = usage.saved || 0;
    let text = this._formatBytes(recent + saved);
    if (saved > 0 && recent > 0) text += ` (${this._t("spaceSaved")} ${this._formatBytes(saved)})`;
    const hint = this._t("spaceHint")
      .replace("{recent}", this._formatBytes(recent))
      .replace("{saved}", this._formatBytes(saved));
    this.$usage.innerHTML = `${icon(ICONS.disk)}<span></span>`;
    this.$usage.querySelector("span").textContent = text;
    this.$usage.title = hint;
    this.$usage.setAttribute("aria-label", `${this._t("space")}: ${text}`);
    this.$usage.hidden = false;
  }

  async _fillThumb(tile) {
    const img = tile.querySelector("img");
    try {
      img.src = await this._signedUrl(tile.dataset.path);
    } catch (err) {
      tile.classList.add("broken");
    }
    img.addEventListener("load", () => tile.classList.add("ready"), { once: true });
  }

  _updateDeleteAll() {
    const count = this._gallerySnaps.filter((s) => !s.saved).length;
    this.$deleteAll.innerHTML = `${icon(ICONS.delete)}<span>${
      this._deleteAllArmed ? this._t("confirmDeleteAll") : `${this._t("deleteAll")} (${count})`
    }</span>`;
    this.$deleteAll.classList.toggle("armed", this._deleteAllArmed);
  }

  _disarmDeleteAll() {
    clearTimeout(this._deleteAllTimer);
    this._deleteAllArmed = false;
    if (this.$deleteAll) this._updateDeleteAll();
  }

  async _deleteAll() {
    if (!this._deleteAllArmed) {
      this._deleteAllArmed = true;
      this._updateDeleteAll();
      clearTimeout(this._deleteAllTimer);
      this._deleteAllTimer = setTimeout(() => this._disarmDeleteAll(), DELETE_CONFIRM_MS);
      return;
    }
    this._disarmDeleteAll();
    try {
      await this._hass.callWS({
        type: "snapshot_inbox/delete_recent",
        entry_id: this._galleryEntry,
      });
    } catch (err) {
      this._toast(this._t("error"));
      return;
    }
    this._toast(this._t("deletedAll"));
    await this._loadGallerySnaps();
  }

  _selectTab(tab) {
    if (this._galleryTab === tab) return;
    this._disarmDeleteAll();
    this._galleryTab = tab;
    this._renderGallery();
    this.$gallery.scrollTop = 0;
  }

  _openFromGallery(snap) {
    this._fromGallery = true;
    const params = new URLSearchParams({
      entry: this._galleryEntry,
      file: snap.file,
      view: snap.saved ? "saved" : "recent",
    });
    if (this._galleryLabel) params.set("label", this._galleryLabel);
    this._navigate(params.toString(), true);
  }

  /* ---------- share ---------- */

  // What is on screen: the clip while it plays, otherwise the photo.
  _shareTarget() {
    const snap = this._snapshots[this._index];
    if (!snap) return null;
    if (this._videoMode && snap.clip_path) {
      return { path: snap.clip_path, name: snap.file.replace(/\.jpg$/, ".mp4"), type: "video/mp4" };
    }
    return { path: snap.path, name: snap.file, type: "image/jpeg" };
  }

  // Share the real file through the system sheet (WhatsApp, mail, gallery...)
  // where the app supports it, otherwise download it. The file is read with
  // a short-lived signed path; nothing is uploaded anywhere.
  async _share() {
    const target = this._shareTarget();
    if (!target || this._sharing) return;
    const cached = this._shareFile;
    const canShareFiles = typeof navigator.share === "function" && typeof navigator.canShare === "function";
    try {
      if (canShareFiles && cached && cached.key === target.path) {
        await navigator.share({ files: [cached.file] });
        return;
      }
      this._sharing = true;
      this._updateChrome();
      const url = await this._signedUrl(target.path);
      if (canShareFiles) {
        const response = await fetch(url, { credentials: "same-origin" });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const blob = await response.blob();
        const file = new File([blob], target.name, { type: target.type });
        if (navigator.canShare({ files: [file] })) {
          this._shareFile = { key: target.path, file };
          try {
            await navigator.share({ files: [file] });
          } catch (err) {
            // The tap "expired" while downloading: the next tap shares at once.
            if (err?.name === "NotAllowedError") this._toast(this._t("shareReady"));
            else if (err?.name !== "AbortError") throw err;
          }
          return;
        }
      }
      this._download(url, target.name);
    } catch (err) {
      if (err?.name !== "AbortError") this._toast(this._t("shareError"));
    } finally {
      this._sharing = false;
      this._updateChrome();
    }
  }

  _download(url, name) {
    const a = document.createElement("a");
    a.href = new URL(url, window.location.origin).href;
    a.download = name;
    a.rel = "noopener";
    a.style.display = "none";
    this.shadowRoot.appendChild(a);
    a.click();
    a.remove();
    this._toast(this._t("downloading"), 4500);
  }

  /* ---------- clips ---------- */

  async _playClip() {
    const snap = this._snapshots[this._index];
    if (!snap?.clip_path) return;
    try {
      const url = await this._signedUrl(snap.clip_path);
      if (this._snapshots[this._index] !== snap) return;
      this._videoMode = true;
      this.$player.hidden = false;
      this.$video.src = url;
      await this.$video.play().catch(() => {});
    } catch (err) {
      this._toast(this._t("clipError"));
      this._exitVideo();
    }
    this._updateChrome();
  }

  _exitVideo() {
    if (!this.$video) return;
    this._videoMode = false;
    this.$video.pause();
    this.$video.removeAttribute("src");
    this.$video.load();
    this.$player.hidden = true;
  }

  _toggleClip() {
    if (this._videoMode) {
      this._exitVideo();
      this._updateChrome();
    } else {
      this._playClip();
    }
  }

  // While a clip is being recorded, ask the server again every few seconds.
  _schedulePendingPoll() {
    const pending = this._snapshots.some((s) => s.clip_pending);
    if (!pending) {
      clearTimeout(this._pollTimer);
      this._pollTimer = null;
      this._pollStarted = 0;
      return;
    }
    if (this._pollTimer) return;
    if (!this._pollStarted) this._pollStarted = Date.now();
    if (Date.now() - this._pollStarted > PENDING_POLL_MAX_MS) return;
    this._pollTimer = setTimeout(() => {
      this._pollTimer = null;
      this._refreshPending();
    }, PENDING_POLL_MS);
  }

  async _refreshPending() {
    if (!this.isConnected) return;
    let result;
    try {
      result = await this._hass.callWS({
        type: "snapshot_inbox/list",
        entry_id: this._entry,
      });
    } catch (err) {
      this._schedulePendingPoll();
      return;
    }
    const fresh = new Map(result.snapshots.map((s) => [s.file, s]));
    this._snapshots = this._snapshots
      .filter((s) => fresh.has(s.file))
      .map((s) => fresh.get(s.file));
    if (this._index >= this._snapshots.length) {
      this._index = Math.max(0, this._snapshots.length - 1);
    }
    this._updateChrome();
    this._schedulePendingPoll();
  }

  // Update label, clip and saved state of the photos being browsed, without
  // adding, removing or moving any: the photo on screen never changes.
  async _refreshDetails() {
    let result;
    try {
      result = await this._hass.callWS({
        type: "snapshot_inbox/list",
        entry_id: this._entry,
      });
    } catch (err) {
      return; // the next change or poll tries again
    }
    const fresh = new Map(result.snapshots.map((s) => [s.file, s]));
    this._snapshots = this._snapshots.map((s) => fresh.get(s.file) || s);
    this._updateChrome();
    this._schedulePendingPoll();
  }

  _syncUrl(file) {
    const params = new URLSearchParams(window.location.search);
    if (params.get("file") === file) return;
    params.set("file", file);
    history.replaceState(history.state, "", `${window.location.pathname}?${params}`);
  }

  async _toggleSaved() {
    const snap = this._snapshots[this._index];
    if (!snap) return;
    try {
      const updated = await this._hass.callWS({
        type: "snapshot_inbox/set_saved",
        entry_id: this._entry,
        file: snap.file,
        saved: !snap.saved,
      });
      this._snapshots[this._index] = updated;
      this._updateChrome();
      this._toast(updated.saved ? this._t("saved") : this._t("unsave"));
    } catch (err) {
      this._toast(this._t("error"));
    }
  }

  async _delete() {
    const snap = this._snapshots[this._index];
    if (!snap) return;
    if (!this._deleteArmed) {
      this._deleteArmed = true;
      this._updateChrome();
      clearTimeout(this._armTimer);
      this._armTimer = setTimeout(() => {
        this._deleteArmed = false;
        this._updateChrome();
      }, DELETE_CONFIRM_MS);
      return;
    }
    clearTimeout(this._armTimer);
    this._deleteArmed = false;
    try {
      await this._hass.callWS({
        type: "snapshot_inbox/delete",
        entry_id: this._entry,
        file: snap.file,
      });
    } catch (err) {
      this._toast(this._t("error"));
      return;
    }
    this._exitVideo();
    this._snapshots.splice(this._index, 1);
    if (!this._snapshots.length) {
      this.$img.removeAttribute("src");
      this._message(this._t("empty"));
      this._updateChrome();
      return;
    }
    this._show(Math.min(this._index, this._snapshots.length - 1));
  }

  _close() {
    if (this._fromGallery || window.history.length > 1) {
      window.history.back();
    } else {
      // Opened directly (e.g. app started by a notification): go to the gallery.
      this._navigate("", false);
    }
  }

  /* ---------- zoom & gestures ---------- */

  _resetZoom() {
    this._scale = 1;
    this._tx = 0;
    this._ty = 0;
    if (this.$img) this._applyTransform(true);
  }

  _applyTransform(animate = false) {
    if (this.$badge) {
      const snap = this._snapshots[this._index];
      this.$badge.hidden = !snap?.clip_path || this._videoMode || this._scale > 1;
    }
    this.$img.classList.toggle("animate", animate);
    this.$img.style.transform = `translate(${this._tx}px, ${this._ty}px) scale(${this._scale})`;
  }

  _displayedSize() {
    const stage = this.$stage.getBoundingClientRect();
    const iw = this.$img.naturalWidth || stage.width;
    const ih = this.$img.naturalHeight || stage.height;
    const fit = Math.min(stage.width / iw, stage.height / ih);
    return { stage, w: iw * fit, h: ih * fit };
  }

  _clamp() {
    const { stage, w, h } = this._displayedSize();
    const maxX = Math.max(0, (w * this._scale - stage.width) / 2);
    const maxY = Math.max(0, (h * this._scale - stage.height) / 2);
    this._tx = Math.min(maxX, Math.max(-maxX, this._tx));
    this._ty = Math.min(maxY, Math.max(-maxY, this._ty));
  }

  // Point relative to the stage centre.
  _local(clientX, clientY) {
    const r = this.$stage.getBoundingClientRect();
    return { x: clientX - r.left - r.width / 2, y: clientY - r.top - r.height / 2 };
  }

  _zoomAt(point, newScale, animate = false) {
    newScale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, newScale));
    const k = newScale / this._scale;
    this._tx = point.x - (point.x - this._tx) * k;
    this._ty = point.y - (point.y - this._ty) * k;
    this._scale = newScale;
    if (this._scale === 1) {
      this._tx = 0;
      this._ty = 0;
    }
    this._clamp();
    this._applyTransform(animate);
  }

  _onPointerDown(ev) {
    try {
      this.$stage.setPointerCapture(ev.pointerId);
    } catch (_err) {
      // Some WebViews refuse capture for synthetic pointers: not needed to work.
    }
    this._pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    this._startGesture();
  }

  _startGesture() {
    const pts = [...this._pointers.values()];
    if (pts.length === 1) {
      this._gesture = {
        type: "pan",
        start: this._local(pts[0].x, pts[0].y),
        tx: this._tx,
        ty: this._ty,
        moved: false,
      };
    } else if (pts.length >= 2) {
      const [a, b] = pts;
      this._gesture = {
        type: "pinch",
        dist: Math.hypot(a.x - b.x, a.y - b.y),
        mid: this._local((a.x + b.x) / 2, (a.y + b.y) / 2),
        scale: this._scale,
        tx: this._tx,
        ty: this._ty,
      };
    }
  }

  _onPointerMove(ev) {
    if (!this._pointers.has(ev.pointerId) || !this._gesture) return;
    this._pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    const pts = [...this._pointers.values()];
    const g = this._gesture;
    if (g.type === "pinch" && pts.length >= 2) {
      const [a, b] = pts;
      const dist = Math.hypot(a.x - b.x, a.y - b.y);
      const mid = this._local((a.x + b.x) / 2, (a.y + b.y) / 2);
      const s = Math.min(MAX_SCALE, Math.max(MIN_SCALE, (g.scale * dist) / g.dist));
      // Keep the image point that was under the fingers under them.
      this._tx = mid.x - ((g.mid.x - g.tx) / g.scale) * s;
      this._ty = mid.y - ((g.mid.y - g.ty) / g.scale) * s;
      this._scale = s;
      this._clamp();
      this._applyTransform();
    } else if (g.type === "pan" && pts.length === 1) {
      const p = this._local(pts[0].x, pts[0].y);
      const dx = p.x - g.start.x;
      const dy = p.y - g.start.y;
      if (Math.hypot(dx, dy) > 8) g.moved = true;
      if (this._scale > 1) {
        this._tx = g.tx + dx;
        this._ty = g.ty + dy;
        this._clamp();
        this._applyTransform();
      } else {
        // Follow the finger a little to hint at the swipe.
        this.$img.style.transform = `translateX(${dx * 0.4}px)`;
      }
      g.dx = dx;
      g.dy = dy;
    }
  }

  _onPointerUp(ev) {
    if (!this._pointers.has(ev.pointerId)) return;
    this._pointers.delete(ev.pointerId);
    const g = this._gesture;
    if (this._pointers.size > 0) {
      // Pinch became a one-finger pan: restart from the current state.
      this._startGesture();
      if (this._gesture) this._gesture.moved = true;
      return;
    }
    this._gesture = null;
    if (!g) return;
    if (g.type === "pan" && this._scale === 1) {
      const dx = g.dx || 0;
      const dy = g.dy || 0;
      if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy)) {
        this._step(dx < 0 ? 1 : -1);
        return;
      }
      this._applyTransform(true); // snap back
    }
    if (g.type === "pan" && !g.moved) {
      const now = Date.now();
      const last = this._lastTapAt;
      if (
        last &&
        now - last.time < DOUBLE_TAP_MS &&
        Math.hypot(ev.clientX - last.x, ev.clientY - last.y) < DOUBLE_TAP_PX
      ) {
        this._lastTapAt = null;
        this._toggleZoomAt(ev.clientX, ev.clientY);
      } else {
        this._lastTapAt = { time: now, x: ev.clientX, y: ev.clientY };
      }
    }
  }

  _toggleZoomAt(clientX, clientY) {
    this._lastToggle = Date.now();
    const p = this._local(clientX, clientY);
    this._zoomAt(p, this._scale > 1 ? 1 : DOUBLE_TAP_SCALE, true);
  }

  // Fallback: the browser's own double-click / double-tap detection.
  _onDblClick(ev) {
    ev.preventDefault();
    if (Date.now() - (this._lastToggle || 0) < 600) return; // already handled
    this._toggleZoomAt(ev.clientX, ev.clientY);
  }

  _onWheel(ev) {
    ev.preventDefault();
    const p = this._local(ev.clientX, ev.clientY);
    this._zoomAt(p, this._scale * Math.exp(-ev.deltaY * 0.0015));
  }

  _step(delta) {
    const next = this._index + delta;
    if (next < 0 || next >= this._snapshots.length) {
      this._applyTransform(true);
      return;
    }
    this._show(next);
  }

  _onKey(ev) {
    if (this._mode !== "viewer") return;
    if (ev.key === "ArrowLeft") this._step(-1);
    else if (ev.key === "ArrowRight") this._step(1);
    else if (ev.key === "Escape") {
      if (this._videoMode) {
        this._exitVideo();
        this._updateChrome();
      } else this._close();
    }
  }

  /* ---------- UI ---------- */

  _formatDate(iso) {
    const d = new Date(iso);
    const locale = this._hass?.locale?.language || this._hass?.language || undefined;
    return d.toLocaleString(locale, {
      weekday: "short",
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  }

  _updateChrome() {
    const snap = this._snapshots[this._index];
    const total = this._snapshots.length;
    this.$title.textContent = this._title || "";
    // Say what is on screen, so a photo is never mistaken for a clip.
    const kind = this._videoMode ? this._t("clip") : this._t("photo");
    this.$sub.textContent = snap
      ? [kind, snap.label, this._formatDate(snap.taken_at), `${this._index + 1}/${total}`]
          .filter(Boolean)
          .join(" · ")
      : "";
    this.$prev.disabled = !snap || this._index === 0;
    this.$next.disabled = !snap || this._index >= total - 1;
    this.$save.disabled = !snap;
    this.$delete.disabled = !snap;
    this.$share.disabled = !snap || this._sharing;
    this.$share.innerHTML = `${icon(ICONS.share)}<span>${this._t("share")}</span>`;
    this.$share.title = this._t("share");
    this.$share.setAttribute("aria-label", this._t("share"));
    const saved = Boolean(snap?.saved);
    this.$save.innerHTML = `${icon(saved ? ICONS.bookmark : ICONS.bookmarkOutline)}<span>${
      saved ? this._t("saved") : this._t("save")
    }</span>`;
    this.$save.classList.toggle("on", saved);
    this.$save.title = saved ? this._t("unsave") : this._t("save");
    this.$delete.innerHTML = `${icon(ICONS.delete)}<span>${
      this._deleteArmed ? this._t("confirmDelete") : this._t("delete")
    }</span>`;
    this.$delete.classList.toggle("armed", this._deleteArmed);
    const hasClip = Boolean(snap?.clip_path);
    this.$clip.hidden = !hasClip;
    this.$clip.innerHTML = `${icon(this._videoMode ? ICONS.photo : ICONS.play)}<span>${
      this._videoMode ? this._t("photo") : this._t("clip")
    }</span>`;
    this.$clip.title = this._videoMode ? this._t("photo") : this._t("playClip");
    this.$badge.hidden = !hasClip || this._videoMode || this._scale > 1;
    this.$chip.hidden = !snap?.clip_pending;
  }

  _message(text, withRetry = false) {
    this.$msg.textContent = "";
    const p = document.createElement("div");
    p.textContent = text;
    this.$msg.appendChild(p);
    if (withRetry) {
      const b = document.createElement("button");
      b.textContent = this._t("retry");
      b.addEventListener("click", () => {
        this.$msg.hidden = true;
        this._signed.clear();
        this._load(this._snapshots[this._index]?.file);
      });
      this.$msg.appendChild(b);
    }
    this.$msg.hidden = false;
    this.$img.classList.remove("loading");
  }

  _toast(text, duration = 2200) {
    this.$toast.textContent = text;
    this.$toast.classList.add("show");
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => this.$toast.classList.remove("show"), duration);
  }

  _render() {
    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          position: relative;
          height: 100%;
          min-height: 100vh;
          background: var(--primary-background-color, #111);
          color: #fff;
          font-family: var(--ha-font-family-body, Roboto, sans-serif);
          overflow: hidden;
          -webkit-user-select: none;
          user-select: none;
        }
        .viewer { position: absolute; inset: 0; background: #000; overflow: hidden; }
        .viewer[hidden], .gallery[hidden] { display: none; }

        /* ----- gallery (follows the Home Assistant theme) ----- */
        .gallery {
          position: absolute;
          inset: 0;
          overflow-y: auto;
          -webkit-overflow-scrolling: touch;
          background: var(--primary-background-color, #111);
          color: var(--primary-text-color, #fff);
        }
        .ghead {
          position: sticky;
          top: 0;
          z-index: 2;
          display: flex;
          align-items: center;
          gap: 4px;
          min-height: 56px;
          padding: env(safe-area-inset-top) 12px 0;
          padding-left: max(12px, env(safe-area-inset-left));
          background: var(--app-header-background-color, var(--primary-color, #03a9f4));
          color: var(--app-header-text-color, #fff);
        }
        .ghead h1 { margin: 0 0 0 4px; font-size: 20px; font-weight: 400; }
        .gallery button { color: inherit; }
        .gallery .menu { background: transparent; border-radius: 50%; padding: 0; justify-content: center; }
        .gallery .menu[hidden] { display: none; }
        .cams { display: flex; gap: 8px; padding: 12px 16px 0; overflow-x: auto; }
        .cams[hidden] { display: none; }
        .gallery .cam {
          flex: none;
          min-height: 34px;
          padding: 0 14px;
          border-radius: 17px;
          font-size: 14px;
          background: var(--secondary-background-color, rgba(127,127,127,0.15));
          color: var(--primary-text-color, #fff);
        }
        .gallery .cam.on { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
        .labels { display: flex; gap: 8px; padding: 12px 16px 0; overflow-x: auto; }
        .labels[hidden] { display: none; }
        .gallery .lchip {
          flex: none;
          min-height: 32px;
          padding: 0 12px;
          border-radius: 16px;
          font-size: 13px;
          background: transparent;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.3));
          color: var(--secondary-text-color, #aaa);
        }
        .gallery .lchip.on {
          border-color: var(--primary-color, #03a9f4);
          color: var(--primary-color, #03a9f4);
          background: rgba(3,169,244,0.12);
        }
        .tabs {
          display: flex;
          padding: 4px 8px 0;
          border-bottom: 1px solid var(--divider-color, rgba(127,127,127,0.3));
        }
        .tabs[hidden] { display: none; }
        .gallery .tab {
          flex: 1;
          justify-content: center;
          min-height: 48px;
          padding: 0 12px;
          border-radius: 0;
          border-bottom: 2px solid transparent;
          background: transparent;
          color: var(--secondary-text-color, #aaa);
          font-size: 14px;
          font-weight: 500;
        }
        .gallery .tab.on { color: var(--primary-color, #03a9f4); border-bottom-color: var(--primary-color, #03a9f4); }
        .grid {
          padding: 0 16px max(24px, env(safe-area-inset-bottom));
          padding-left: max(16px, env(safe-area-inset-left));
          padding-right: max(16px, env(safe-area-inset-right));
        }
        .day {
          margin: 18px 0 8px;
          font-size: 14px;
          font-weight: 500;
          color: var(--secondary-text-color, #aaa);
        }
        .day::first-letter { text-transform: uppercase; }
        .tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; }
        .gallery .tile {
          position: relative;
          display: block;
          min-height: 0;
          min-width: 0;
          padding: 0;
          aspect-ratio: 4 / 3;
          border-radius: 12px;
          overflow: hidden;
          background: var(--secondary-background-color, rgba(127,127,127,0.15));
        }
        .tile img {
          display: block;
          width: 100%;
          height: 100%;
          max-width: none;
          max-height: none;
          object-fit: cover;
          opacity: 0;
          transition: opacity 0.25s;
        }
        .tile.ready img { opacity: 1; }
        .tile .time {
          position: absolute;
          left: 0;
          right: 0;
          bottom: 0;
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
          padding: 18px 8px 6px;
          font-size: 12px;
          text-align: left;
          color: #fff;
          background: linear-gradient(rgba(0,0,0,0), rgba(0,0,0,0.65));
        }
        .tile .lbl {
          min-width: 0;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
          padding: 2px 8px;
          border-radius: 10px;
          background: rgba(0,0,0,0.5);
          font-size: 11px;
        }
        .tile .tag {
          position: absolute;
          top: 6px;
          right: 6px;
          display: flex;
          align-items: center;
          justify-content: center;
          width: 26px;
          height: 26px;
          border-radius: 50%;
          background: rgba(0,0,0,0.55);
        }
        .tile .tag svg { width: 16px; height: 16px; fill: #fff; margin-left: 2px; }
        .gmsg {
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 16px;
          padding: 48px 24px;
          text-align: center;
          font-size: 15px;
          color: var(--secondary-text-color, #aaa);
        }
        .gmsg[hidden] { display: none; }
        .tools {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding: 10px 16px 0;
          padding-left: max(16px, env(safe-area-inset-left));
          padding-right: max(16px, env(safe-area-inset-right));
        }
        .usage {
          display: flex;
          align-items: center;
          gap: 6px;
          font-size: 13px;
          color: var(--secondary-text-color, #aaa);
        }
        .usage svg { flex: none; width: 16px; height: 16px; fill: currentColor; }
        .usage[hidden], .gallery .delall[hidden] { display: none; }
        .gallery .delall { margin-left: auto; }
        .tools[hidden] { display: none; }
        .gallery .delall {
          min-height: 36px;
          padding: 0 14px;
          border-radius: 18px;
          font-size: 14px;
          background: var(--secondary-background-color, rgba(127,127,127,0.15));
          color: var(--error-color, #db4437);
        }
        .gallery .delall svg { width: 18px; height: 18px; }
        .gallery .delall.armed { background: var(--error-color, #db4437); color: #fff; }
        .gallery .retry { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }

        /* ----- viewer ----- */
        .stage {
          position: absolute;
          inset: 0;
          display: flex;
          align-items: center;
          justify-content: center;
          touch-action: none;
          overflow: hidden;
        }
        img {
          max-width: 100%;
          max-height: 100%;
          transform-origin: center center;
          will-change: transform;
          pointer-events: none;
          -webkit-user-drag: none;
          transition: opacity 0.2s;
        }
        img.animate { transition: transform 0.2s ease-out, opacity 0.2s; }
        img.loading { opacity: 0.3; }
        .bar {
          position: absolute;
          left: 0;
          right: 0;
          display: flex;
          align-items: center;
          gap: 8px;
          padding: 8px;
          padding-left: max(8px, env(safe-area-inset-left));
          padding-right: max(8px, env(safe-area-inset-right));
          background: linear-gradient(rgba(0,0,0,0.7), rgba(0,0,0,0));
          z-index: 2;
        }
        .top { top: 0; padding-top: max(8px, env(safe-area-inset-top)); }
        .bottom {
          bottom: 0;
          justify-content: space-between;
          padding-bottom: max(12px, env(safe-area-inset-bottom));
          background: linear-gradient(rgba(0,0,0,0), rgba(0,0,0,0.7));
        }
        .titles { flex: 1; min-width: 0; }
        .title { font-size: 16px; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .sub { font-size: 13px; opacity: 0.8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        button {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          min-height: 44px;
          min-width: 44px;
          padding: 0 12px;
          border: 0;
          border-radius: 22px;
          background: rgba(255,255,255,0.12);
          color: #fff;
          font: inherit;
          font-size: 14px;
          cursor: pointer;
        }
        button:disabled { opacity: 0.3; cursor: default; }
        button svg { width: 22px; height: 22px; fill: currentColor; flex: none; }
        button.icon { padding: 0; justify-content: center; }
        button.on { background: rgba(255,193,7,0.25); color: #ffc107; }
        button.armed { background: #d32f2f; }
        .actions { display: flex; gap: 8px; }
        .msg {
          position: absolute;
          inset: 0;
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 24px;
          text-align: center;
          font-size: 16px;
          opacity: 0.85;
        }
        .msg { flex-direction: column; gap: 16px; }
        .msg[hidden] { display: none; }
        .toast {
          position: absolute;
          left: 50%;
          bottom: 96px;
          transform: translateX(-50%);
          width: max-content;
          max-width: calc(100% - 32px);
          box-sizing: border-box;
          text-align: center;
          padding: 10px 16px;
          border-radius: 20px;
          background: rgba(50,50,50,0.95);
          font-size: 14px;
          opacity: 0;
          transition: opacity 0.2s;
          pointer-events: none;
          z-index: 3;
        }
        .toast.show { opacity: 1; }
        /* A photo first: the clip is offered by a small pill in a corner,
           not by a big play button over the picture. */
        .badge {
          position: absolute;
          left: max(12px, env(safe-area-inset-left));
          bottom: calc(max(12px, env(safe-area-inset-bottom)) + 68px);
          min-height: 36px;
          padding: 0 14px 0 10px;
          border-radius: 18px;
          background: rgba(0,0,0,0.6);
          border: 1px solid rgba(255,255,255,0.35);
          font-size: 13px;
          z-index: 1;
        }
        .badge svg { width: 18px; height: 18px; }
        .badge[hidden], #clip[hidden], .chip[hidden], .player[hidden] { display: none; }
        .chip {
          position: absolute;
          top: calc(max(8px, env(safe-area-inset-top)) + 60px);
          left: 50%;
          transform: translateX(-50%);
          padding: 6px 12px;
          border-radius: 16px;
          background: rgba(0,0,0,0.6);
          font-size: 13px;
          z-index: 2;
          display: flex;
          align-items: center;
          gap: 8px;
          white-space: nowrap;
        }
        .chip::before {
          content: "";
          width: 8px;
          height: 8px;
          border-radius: 50%;
          background: #f44336;
          animation: blink 1s infinite;
        }
        @keyframes blink { 50% { opacity: 0.2; } }
        .player {
          position: absolute;
          left: 0;
          right: 0;
          top: calc(max(8px, env(safe-area-inset-top)) + 60px);
          bottom: calc(max(12px, env(safe-area-inset-bottom)) + 64px);
          display: flex;
          align-items: center;
          justify-content: center;
          background: #000;
          z-index: 1;
        }
        video { max-width: 100%; max-height: 100%; background: #000; }
        /* Labels only where four of them fit with the arrows. */
        @media (max-width: 560px) {
          .bottom button span { display: none; }
          .bottom button { padding: 0; justify-content: center; }
        }
      </style>
      <div class="gallery" id="gallery" hidden>
        <div class="ghead">
          <button class="icon menu" id="menu" hidden title="${this._t("menu")}" aria-label="${this._t("menu")}">${icon(ICONS.menu)}</button>
          <h1>Snapshot Inbox</h1>
        </div>
        <div class="cams" id="cams" hidden></div>
        <div class="tabs" id="tabs" hidden>
          <button class="tab on" id="tabRecent"></button>
          <button class="tab" id="tabSaved"></button>
        </div>
        <div class="labels" id="labels" hidden></div>
        <div class="tools" id="tools" hidden>
          <div class="usage" id="usage" hidden></div>
          <button class="delall" id="deleteAll" hidden></button>
        </div>
        <div class="gmsg" id="gmsg" hidden></div>
        <div class="grid" id="grid"></div>
      </div>
      <div class="viewer" id="viewer" hidden>
      <div class="stage" id="stage"><img id="img" alt="" /></div>
      <button class="badge" id="badge" hidden title="${this._t("playClip")}" aria-label="${this._t("playClip")}">${icon(ICONS.play)}<span>${this._t("playClip")}</span></button>
      <div class="player" id="player" hidden><video id="video" playsinline controls preload="metadata"></video></div>
      <div class="chip" id="chip" hidden>${this._t("recording")}</div>
      <div class="msg" id="msg" hidden></div>
      <div class="bar top">
        <button class="icon" id="close" title="${this._t("close")}" aria-label="${this._t("close")}">${icon(ICONS.close)}</button>
        <div class="titles"><div class="title" id="title"></div><div class="sub" id="sub"></div></div>
      </div>
      <div class="bar bottom">
        <button class="icon" id="prev" title="${this._t("previous")}" aria-label="${this._t("previous")}">${icon(ICONS.left)}</button>
        <div class="actions">
          <button id="clip" hidden></button>
          <button id="save"></button>
          <button id="share"></button>
          <button id="delete"></button>
        </div>
        <button class="icon" id="next" title="${this._t("next")}" aria-label="${this._t("next")}">${icon(ICONS.right)}</button>
      </div>
      </div>
      <div class="toast" id="toast"></div>
    `;
    const $ = (id) => this.shadowRoot.getElementById(id);
    this.$stage = $("stage");
    this.$img = $("img");
    this.$msg = $("msg");
    this.$title = $("title");
    this.$sub = $("sub");
    this.$prev = $("prev");
    this.$next = $("next");
    this.$save = $("save");
    this.$share = $("share");
    this.$delete = $("delete");
    this.$toast = $("toast");
    this.$clip = $("clip");
    this.$badge = $("badge");
    this.$chip = $("chip");
    this.$player = $("player");
    this.$video = $("video");
    this.$viewer = $("viewer");
    this.$gallery = $("gallery");
    this.$menu = $("menu");
    this.$cams = $("cams");
    this.$tabs = $("tabs");
    this.$tabRecent = $("tabRecent");
    this.$tabSaved = $("tabSaved");
    this.$labels = $("labels");
    this.$gmsg = $("gmsg");
    this.$grid = $("grid");
    this.$tools = $("tools");
    this.$usage = $("usage");
    this.$deleteAll = $("deleteAll");
    this.$deleteAll.addEventListener("click", () => this._deleteAll());
    this.$menu.hidden = !this._narrow;
    this.$menu.addEventListener("click", () =>
      this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true })),
    );
    this.$tabRecent.addEventListener("click", () => this._selectTab("recent"));
    this.$tabSaved.addEventListener("click", () => this._selectTab("saved"));
    this.$clip.addEventListener("click", () => this._toggleClip());
    this.$badge.addEventListener("click", () => this._playClip());
    this.$video.addEventListener("error", () => {
      if (this._videoMode && this.$video.getAttribute("src")) {
        this._toast(this._t("clipError"));
        this._exitVideo();
        this._updateChrome();
      }
    });

    this.$img.addEventListener("load", () => {
      this.$img.classList.remove("loading");
      this._imgRetried = false;
      this._resetZoom();
    });
    this.$img.addEventListener("error", () => {
      if (!this.$img.getAttribute("src")) return;
      const snap = this._snapshots[this._index];
      if (snap && !this._imgRetried) {
        // Expired or rejected signature: sign again once.
        this._imgRetried = true;
        this._signed.delete(snap.path);
        this._show(this._index);
        return;
      }
      this._message(this._t("error"), true);
    });
    $("close").addEventListener("click", () => this._close());
    this.$prev.addEventListener("click", () => this._step(-1));
    this.$next.addEventListener("click", () => this._step(1));
    this.$save.addEventListener("click", () => this._toggleSaved());
    this.$share.addEventListener("click", () => this._share());
    this.$delete.addEventListener("click", () => this._delete());
    this.$stage.addEventListener("pointerdown", (e) => this._onPointerDown(e));
    this.$stage.addEventListener("pointermove", (e) => this._onPointerMove(e));
    this.$stage.addEventListener("pointerup", (e) => this._onPointerUp(e));
    this.$stage.addEventListener("pointercancel", (e) => this._onPointerUp(e));
    this.$stage.addEventListener("dblclick", (e) => this._onDblClick(e));
    this.$stage.addEventListener("wheel", (e) => this._onWheel(e), { passive: false });
    this._keyHandler = (e) => this._onKey(e);
    this._locationHandler = () => this._checkLocation();
    if (this.isConnected) this._listen(true);
    this._updateChrome();
  }

  _listen(on) {
    if (!this._keyHandler) return;
    const method = on ? "addEventListener" : "removeEventListener";
    window[method]("keydown", this._keyHandler);
    window[method]("location-changed", this._locationHandler);
    window[method]("popstate", this._locationHandler);
  }

  // Back / forward, or opened again from another notification while the
  // page was kept alive.
  _checkLocation() {
    if (!this._started || !window.location.pathname.startsWith("/snapshot-inbox")) return;
    const params = new URLSearchParams(window.location.search);
    const file = params.get("file");
    if (!file) {
      this._fromGallery = false;
      if (this._mode !== "gallery") this._route();
      return;
    }
    const current = this._snapshots[this._index]?.file;
    if (this._mode !== "viewer") {
      this._route();
    } else if (params.get("entry") !== this._entry || file !== current) {
      this._load(file);
    }
  }

  // Live refresh of the gallery when snapshots change (new photo, clip ready,
  // cleanup). Only the camera id travels: the list is asked again.
  _subscribe(on) {
    if (!on) {
      if (this._unsubscribe) this._unsubscribe.then((u) => u()).catch(() => {});
      this._unsubscribe = null;
      return;
    }
    if (this._unsubscribe || !this._hass?.connection) return;
    this._unsubscribe = this._hass.connection
      .subscribeMessage((ev) => {
        if (this._mode === "viewer") {
          // A label or a clip may arrive while the photo is open.
          if (ev.entry_id === this._entry) this._refreshDetails();
          return;
        }
        if (ev.entry_id !== this._galleryEntry) return;
        clearTimeout(this._refreshTimer);
        this._refreshTimer = setTimeout(() => this._loadGallerySnaps(), 400);
      }, { type: "snapshot_inbox/subscribe" })
      .catch(() => {
        this._unsubscribe = null; // older backend: no live refresh
        return () => {};
      });
  }

  disconnectedCallback() {
    this._subscribe(false);
    clearTimeout(this._refreshTimer);
    this._listen(false);
    if (this._observer) this._observer.disconnect();
    clearTimeout(this._pollTimer);
    this._pollTimer = null;
    if (this.$video) this.$video.pause();
  }

  connectedCallback() {
    this._listen(true);
    if (this._started) this._subscribe(true);
    if (this._started && this._mode === "viewer") this._schedulePendingPoll();
    // Back to the gallery from another page: show what changed meanwhile.
    if (this._started && this._mode === "gallery") this._loadGallery(this._galleryEntry);
    this._checkLocation();
  }
}

if (!customElements.get("snapshot-inbox-panel")) {
  customElements.define("snapshot-inbox-panel", SnapshotInboxPanel);
}
