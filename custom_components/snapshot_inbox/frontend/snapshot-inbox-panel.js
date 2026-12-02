/*
 * Snapshot Inbox viewer panel.
 *
 * Opened from a notification as /snapshot-inbox?entry=<entry_id>&file=<name>.
 * Shows that exact snapshot full screen with pinch / wheel / double-tap zoom,
 * lets the user move to older or newer snapshots, save or delete them.
 * When a video clip was recorded with the snapshot it can be played too.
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
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._started) {
      this._started = true;
      this._render();
      this._load();
    }
  }

  get hass() {
    return this._hass;
  }

  // Not used, but Home Assistant sets them on panels.
  set narrow(_v) {}
  set route(_v) {}
  set panel(_v) {}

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
    this._snapshots = result.snapshots;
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
    if (window.history.length > 1) {
      window.history.back();
    } else {
      window.history.replaceState(null, "", "/");
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: true } }));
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
    this.$sub.textContent = snap
      ? `${this._formatDate(snap.taken_at)} · ${this._index + 1}/${total}`
      : "";
    this.$prev.disabled = !snap || this._index === 0;
    this.$next.disabled = !snap || this._index >= total - 1;
    this.$save.disabled = !snap;
    this.$delete.disabled = !snap;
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

  _toast(text) {
    this.$toast.textContent = text;
    this.$toast.classList.add("show");
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => this.$toast.classList.remove("show"), 2200);
  }

  _render() {
    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          position: relative;
          height: 100%;
          min-height: 100vh;
          background: #000;
          color: #fff;
          font-family: var(--ha-font-family-body, Roboto, sans-serif);
          overflow: hidden;
          -webkit-user-select: none;
          user-select: none;
        }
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
        .sub { font-size: 13px; opacity: 0.8; }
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
        .badge {
          position: absolute;
          left: 50%;
          top: 50%;
          transform: translate(-50%, -50%);
          width: 72px;
          height: 72px;
          min-width: 0;
          padding: 0;
          border-radius: 50%;
          justify-content: center;
          background: rgba(0,0,0,0.55);
          border: 2px solid rgba(255,255,255,0.85);
          z-index: 1;
        }
        .badge svg { width: 36px; height: 36px; margin-left: 4px; }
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
        @media (max-width: 420px) {
          .bottom button span { display: none; }
          .bottom button { padding: 0; justify-content: center; }
        }
      </style>
      <div class="stage" id="stage"><img id="img" alt="" /></div>
      <button class="badge" id="badge" hidden title="${this._t("playClip")}" aria-label="${this._t("playClip")}">${icon(ICONS.play)}</button>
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
          <button id="delete"></button>
        </div>
        <button class="icon" id="next" title="${this._t("next")}" aria-label="${this._t("next")}">${icon(ICONS.right)}</button>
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
    this.$delete = $("delete");
    this.$toast = $("toast");
    this.$clip = $("clip");
    this.$badge = $("badge");
    this.$chip = $("chip");
    this.$player = $("player");
    this.$video = $("video");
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

  // Opened again from another notification while the page was kept alive.
  _checkLocation() {
    if (!this._started || !window.location.pathname.startsWith("/snapshot-inbox")) return;
    const params = new URLSearchParams(window.location.search);
    const file = params.get("file");
    const current = this._snapshots[this._index]?.file;
    if (params.get("entry") !== this._entry || (file && file !== current)) {
      this._load(file);
    }
  }

  disconnectedCallback() {
    this._listen(false);
    clearTimeout(this._pollTimer);
    this._pollTimer = null;
    if (this.$video) this.$video.pause();
  }

  connectedCallback() {
    this._listen(true);
    if (this._started) this._schedulePendingPoll();
    this._checkLocation();
  }
}

if (!customElements.get("snapshot-inbox-panel")) {
  customElements.define("snapshot-inbox-panel", SnapshotInboxPanel);
}
