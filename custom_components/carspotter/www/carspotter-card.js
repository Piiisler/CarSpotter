/* CarSpotter card: charging sessions of all cars at one wallbox.
 * type: custom:carspotter-card
 * Optional: title, entry_id (only needed with more than one wallbox), rows (sessions shown at first, default 6) */
const TEXT = {
  de: {
    title: "Ladungen an der Wallbox", n1: "Ladung", n: "Ladungen", all: "Alle", open: "Offen", guest: "Gast", gone: "Gelöschtes Auto",
    charged: "Geladen", per: "pro kWh", cost: "Kosten", noCost: "Kosten unbekannt", day: "Pro Tag", none: "Keine Ladungen in diesem Monat.",
    which: "Welches Auto?", whichWas: "Welches Auto war das?", maybe: "vermutlich", now: "Lädt gerade oder steckt noch", auto: "Automatik", you: "Von dir bestätigt",
    why: "Darum", more: (n) => `Alle ${n} zeigen`, less: "Weniger zeigen", manage: "Autos verwalten", tell: "Fehler oder Idee melden", back: "Zurück", add: "Auto hinzufügen", edit: "Bearbeiten",
    archive: "Archivieren", sure: "Wirklich archivieren?", restore: "Zurückholen", archived: "Archiv", archNote: "Bleibt im Verlauf, wird aber nicht mehr erkannt.",
    precise: (a, b) => `Erkennung: ${a} von ${b} Hinweisen`, missing: "Es fehlt noch", complete: "Alles hinterlegt", total: "insgesamt",
    imp: "Frühere Ladungen einlesen", impBusy: "Wird eingelesen …", impDone: (n) => `${n} frühere Ladungen eingelesen`, impNote: "Liest die letzten 12 Monate aus der Langzeitstatistik von Home Assistant. Deine Antworten bleiben erhalten.",
    rep: "Ladebericht der Wallbox laden", repBusy: "Lädt …", repNote: "Holt den Bericht deiner go-e einmalig aus der go-e-Cloud: jeder Steckvorgang auf die Sekunde und mit höchster Leistung. Neue Ladungen misst CarSpotter selbst, ganz ohne Cloud.", repDone: (n, o) => (n ? `${n} Ladungen aus dem Bericht übernommen` : "Nichts Neues im Bericht") + (o ? `, ${o} davon noch offen` : ""),
    no_link: "Die Wallbox gibt keinen Link zum Bericht heraus. Ist in der go-e-App unter Internet die Schnittstelle „HTTP API v2“ an?", no_report: "Die go-e-Cloud hat keinen brauchbaren Bericht geliefert. Versuch es später noch einmal.",
    openN: (n) => (n === 1 ? "1 Ladung ohne Auto" : `${n} Ladungen ohne Auto`), assign: "Zuordnen",
    found: "In Home Assistant gefunden", foundNote: "Antippen füllt alles Passende aus.", searching: "Suche nach Autos …", nothing: "Kein weiteres Auto gefunden. Trag es einfach selbst ein.",
    name: "Name", color: "Farbe", save: "Speichern", cancel: "Abbrechen", better: "Genauer erkennen", betterNote: "Alles hier ist freiwillig. Jede Angabe macht die Erkennung sicherer.", no: "Keine Angabe", fits: "Passt vermutlich", others: "Weitere",
    capacity_kwh: "Akkugröße", capacity_kwh_w: "Schließt ein Auto aus, wenn mehr geladen wurde, als hineinpasst", max_kw: "Höchste Ladeleistung", max_kw_w: "Schließt ein Auto aus, das so schnell gar nicht laden kann",
    soc_entity: "Akkustand", soc_entity_w: "Der stärkste Hinweis, wirkt auch noch Tage später", car_plug_entity: "Eingesteckt", car_plug_entity_w: "Das Auto meldet selbst, dass das Kabel steckt",
    car_charging_entity: "Lädt", car_charging_entity_w: "Das Auto meldet selbst, dass es lädt", tracker_entity: "Standort", tracker_entity_w: "Ein Auto unterwegs hängt nicht an der Wallbox",
    hints_for: "Eigene Hinweise dafür", hints_for_w: "Zum Beispiel ein Schalter oder Sensor, der an ist, wenn dieses Auto da ist", hints_against: "Eigene Hinweise dagegen", hints_against_w: "Ist einer davon an, spricht das gegen dieses Auto", addHint: "Hinweis hinzufügen …",
    name_taken: "Diesen Namen gibt es schon.", failed: "Das hat nicht geklappt", setup: "CarSpotter ist noch nicht eingerichtet oder startet gerade.", csv: ["Start", "Ende", "Auto", "kWh", "Euro", "Von %", "Bis %", "Bestätigt"],
    r: { plugged: "Auto meldet „eingesteckt“", charging: "Auto meldet „lädt“", battery_rises: "Akkustand stieg beim Laden", battery_fits: "Anstieg des Akkus passt zur Menge", usual_power: "übliche Ladeleistung", own_hint: "eigener Hinweis", not_plugged: "Auto meldet „nicht eingesteckt“", away: "Auto war unterwegs", not_charging: "Auto meldet „lädt nicht“", battery_flat: "Akkustand blieb gleich", battery_may_rise: "Akkustand stieg, Akkugröße unbekannt", old_denial: "zuletzt „nicht eingesteckt“", too_much_energy: "mehr geladen, als hineinpasst", too_much_power: "schneller, als das Auto kann", unusual_power: "ungewohnte Ladeleistung", own_hint_against: "eigener Hinweis dagegen" },
    allWere: (n) => `Alle ${n} offenen Ladungen in diesem Monat waren`, allSure: (n, c) => `Wirklich alle ${n}: ${c}?`, byExclusion: "die anderen Autos passen nicht", unsure: "Dafür gab es noch zu wenig Hinweise.",
  },
  en: {
    title: "Charging at the wallbox", n1: "session", n: "sessions", all: "All", open: "Open", guest: "Guest", gone: "Deleted car",
    charged: "Charged", per: "per kWh", cost: "Cost", noCost: "Cost unknown", day: "Per day", none: "No charging in this month.",
    which: "Which car?", whichWas: "Which car was it?", maybe: "probably", now: "Charging or still plugged in", auto: "Automatic", you: "Confirmed by you",
    why: "Why", more: (n) => `Show all ${n}`, less: "Show less", manage: "Manage cars", tell: "Report a bug or idea", back: "Back", add: "Add car", edit: "Edit",
    archive: "Archive", sure: "Really archive?", restore: "Bring back", archived: "Archive", archNote: "Stays in the history but is no longer detected.",
    precise: (a, b) => `Detection: ${a} of ${b} clues`, missing: "Still missing", complete: "Everything set", total: "in total",
    imp: "Import earlier sessions", impBusy: "Importing …", impDone: (n) => `${n} earlier sessions imported`, impNote: "Reads the last 12 months from Home Assistant's long-term statistics. Your answers are kept.",
    rep: "Load the wallbox report", repBusy: "Loading …", repNote: "Fetches the report of your go-e once from the go-e cloud: every stay to the second, with its highest power. CarSpotter measures new sessions itself, without any cloud.", repDone: (n, o) => (n ? `${n} sessions taken from the report` : "Nothing new in the report") + (o ? `, ${o} still open` : ""),
    no_link: "The wallbox does not hand out a link to its report. Is “HTTP API v2” switched on in the go-e app?", no_report: "The go-e cloud did not deliver a usable report. Try again later.",
    openN: (n) => (n === 1 ? "1 session without a car" : `${n} sessions without a car`), assign: "Assign",
    found: "Found in Home Assistant", foundNote: "Tap to fill in everything that matches.", searching: "Looking for cars …", nothing: "No other car found. Just enter it yourself.",
    name: "Name", color: "Colour", save: "Save", cancel: "Cancel", better: "Detect better", betterNote: "Everything here is optional. Each entry makes the detection more certain.", no: "Not set", fits: "Probably fits", others: "Others",
    capacity_kwh: "Battery size", capacity_kwh_w: "Rules a car out when more was charged than fits", max_kw: "Highest charging power", max_kw_w: "Rules a car out that cannot charge this fast",
    soc_entity: "Battery level", soc_entity_w: "The strongest clue, even days later", car_plug_entity: "Plugged in", car_plug_entity_w: "The car itself reports the cable",
    car_charging_entity: "Charging", car_charging_entity_w: "The car itself reports charging", tracker_entity: "Location", tracker_entity_w: "A car on the road is not at the wallbox",
    hints_for: "Own hints for it", hints_for_w: "For example a switch or sensor that is on when this car is here", hints_against: "Own hints against it", hints_against_w: "If one of these is on, it speaks against this car", addHint: "Add hint …",
    name_taken: "This name is already taken.", failed: "That did not work", setup: "CarSpotter is not set up yet or still starting.", csv: ["Start", "End", "Car", "kWh", "Cost", "From %", "To %", "Confirmed"],
    r: { plugged: "car reports “plugged in”", charging: "car reports “charging”", battery_rises: "battery level rose while charging", battery_fits: "battery rise matches the energy", usual_power: "usual charging power", own_hint: "own hint", not_plugged: "car reports “not plugged in”", away: "car was away", not_charging: "car reports “not charging”", battery_flat: "battery level did not change", battery_may_rise: "battery level rose, battery size unknown", old_denial: "last heard “not plugged in”", too_much_energy: "more energy than fits", too_much_power: "faster than the car can charge", unusual_power: "unusual charging power", own_hint_against: "own hint against it" },
    allWere: (n) => `All ${n} open sessions of this month were`, allSure: (n, c) => `Really all ${n}: ${c}?`, byExclusion: "the other cars do not match", unsure: "There were not enough clues yet.",
  },
};
const CLUES = ["soc_entity", "capacity_kwh", "car_plug_entity", "car_charging_entity", "tracker_entity", "max_kw"];
const COLORS = ["#bf5af2", "#0091ff", "#30d158", "#ff9230", "#ff375f", "#3cd3fe", "#ffd60a"];
const OPEN = "#ffa14d", GUEST = "#8e8e93", OLD = "#6e6e73";
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const CSS = `
:host{display:block;container-type:inline-size;--line:var(--divider-color,rgba(127,127,127,.3));--dim:var(--secondary-text-color,#a5a5aa);--fill:rgba(127,127,127,.14)}
*{box-sizing:border-box}ha-card{overflow:hidden;font-size:14px;line-height:1.35}
button,input,select{font:inherit;color:inherit}button{background:none;border:0;padding:0;margin:0;cursor:pointer;text-align:left;-webkit-tap-highlight-color:transparent}
button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--primary-color,#0091ff);outline-offset:2px}
.kopf{display:flex;align-items:center;gap:12px;padding:14px 16px;border-bottom:1px solid var(--line)}
.kopf>ha-icon{color:#3fa9ff;--mdc-icon-size:26px;flex:none}.kopf .t{flex:1;min-width:0}.kopf b{display:block;font-size:1.05rem}.dim,.kopf .t span{color:var(--dim);font-size:.86rem}
a.pill{color:inherit;text-decoration:none}.pill{border:1px solid var(--line);border-radius:999px;height:36px;padding:0 14px;font-weight:600;font-size:.86rem;white-space:nowrap;display:inline-flex;align-items:center;gap:7px;--mdc-icon-size:18px}
.pill.rund{width:36px;padding:0;justify-content:center}.pill.voll{background:var(--primary-color,#0091ff);border-color:transparent;color:#fff}.pill.rot{border-color:#ff6b83;color:#ff6b83}.pill:disabled{opacity:.4;cursor:default}
.hin{display:flex;align-items:center;gap:12px;margin:14px 16px 0;padding:8px 8px 8px 14px;border-radius:12px;border:1px solid ${OPEN}88;background:${OPEN}26;font-weight:600}.hin span{flex:1}
.wahl{display:flex;flex-wrap:wrap;gap:8px;padding:14px 16px 0}
.ch{display:inline-flex;align-items:center;gap:8px;min-height:36px;padding:4px 13px;border-radius:999px;border:1px solid var(--line);font-size:.88rem;font-weight:600}.ch small{font-weight:400;color:var(--dim);font-size:.82rem}
.ch i,.pkt{width:10px;height:10px;border-radius:50%;background:var(--c);flex:none}.ch[aria-pressed=true]{border-color:var(--c,#8e8e93);background:color-mix(in srgb,var(--c,#8e8e93) 24%,transparent)}.ch.alt{opacity:.7}
.mon{display:flex;justify-content:center;align-items:center;gap:10px;padding:14px 0 12px;font-weight:600}.mon span{min-width:132px;text-align:center}.mon button{width:36px;height:36px;border:1px solid var(--line);border-radius:50%;text-align:center;font-size:1.15rem;line-height:1}.mon button:disabled{opacity:.35;cursor:default}
.kz{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;padding:0 16px}.kz div{background:var(--fill);border-radius:12px;padding:10px 14px;min-width:0}.kz b{display:block;font-size:1.25rem;font-variant-numeric:tabular-nums;white-space:nowrap}.kz small{font-size:.78rem}
.tag{padding:18px 16px 4px}.zw{display:flex;justify-content:space-between}.bal{display:flex;align-items:flex-end;gap:3px;height:76px;margin:8px 0 4px;border-bottom:1px solid var(--line)}
.bal div{flex:1;display:flex;flex-direction:column-reverse;gap:1px;border-radius:3px 3px 0 0;overflow:hidden}.bal i{display:block;min-height:2px;background:var(--c)}
.li{padding:6px 0 4px}.r{border-top:1px solid var(--line);margin:0 16px}.r:first-child{border-top:0}
.r>button{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:3px 12px;width:100%;padding:11px 0;align-items:center}.r .d{font-weight:600}.r .e{text-align:right;font-weight:600;font-variant-numeric:tabular-nums}.r .c{text-align:right;color:var(--dim);font-size:.86rem;font-variant-numeric:tabular-nums}
.r .m{display:flex;align-items:center;flex-wrap:wrap;gap:5px 9px;font-size:.86rem}.au{display:inline-flex;align-items:center;gap:6px;padding:2px 10px 2px 8px;border-radius:999px;border:1px solid color-mix(in srgb,var(--c) 60%,transparent);background:color-mix(in srgb,var(--c) 18%,transparent);font-weight:600}
.au .pkt{width:8px;height:8px}.soc{display:inline-flex;align-items:center;gap:7px;color:var(--dim)}.soc u{position:relative;width:56px;height:7px;border-radius:4px;background:var(--fill);overflow:hidden}.soc u i{position:absolute;top:0;bottom:0;border-radius:4px;background:var(--c)}
.alle{padding:14px 16px 4px}.alle .wahl{padding:8px 0 0}.ch.rot{border-color:#ff6b83;color:#ff6b83}.auf{padding:2px 0 14px}.auf p{margin:0 0 10px;color:var(--dim)}.auf .wahl{padding:8px 0 0}
.mehr{display:block;width:100%;padding:12px;text-align:center;font-weight:600;color:var(--primary-color,#3fa9ff);border-top:1px solid var(--line)}.leer{padding:30px 18px;text-align:center;color:var(--dim)}
.vw{padding:4px 16px 16px}.a{display:flex;flex-wrap:wrap;align-items:center;gap:10px 12px;padding:14px 0;border-top:1px solid var(--line)}.a:first-child{border-top:0}.a .n{flex:1 1 300px;min-width:0}.a .n b{display:flex;align-items:center;gap:9px;font-size:1rem}.a .n span{display:block;color:var(--dim);font-size:.86rem;margin-top:2px}
.met{display:inline-flex!important;gap:3px;margin-right:8px;vertical-align:middle}.met i{width:14px;height:5px;border-radius:3px;background:var(--fill)}.met i.an{background:#30d158}.kn{display:flex;gap:8px}
h4{margin:18px 0 2px;font-size:.95rem}.fuss{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}.not{margin:8px 0 0;color:var(--dim);font-size:.86rem}
.f{display:block;margin-top:14px}.f>b{display:block;font-size:.92rem}.f>b+input,.f>b+.far{margin-top:6px}.f>em{display:block;font-style:normal;color:var(--dim);font-size:.82rem;margin-bottom:6px}
.f input,.f select{width:100%;height:42px;padding:0 12px;border-radius:10px;border:1px solid var(--line);background:var(--fill);font-size:16px}.f select{appearance:auto}.f option,.f optgroup{color:#111;background:#fff}
.zwei{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 16px}.far{display:flex;gap:10px;margin-top:6px}.far button{width:34px;height:34px;border-radius:50%;background:var(--c)}.far button[aria-pressed=true]{box-shadow:0 0 0 2px var(--card-background-color,#222),0 0 0 4px var(--c)}
.fu{display:flex;flex-direction:column;gap:8px;margin-top:8px}.fu button{display:flex;align-items:center;gap:12px;padding:11px 14px;border:1px solid var(--line);border-radius:12px;background:var(--fill)}.fu span{flex:1}.fu small{display:block;color:var(--dim)}
.fehl{margin-top:14px;padding:10px 14px;border-radius:10px;border:1px solid #ff6b83;color:#ff8fa1}
@container (max-width:460px){.zwei{grid-template-columns:1fr}.kz{gap:8px}.kz div{padding:9px 10px}.kz b{font-size:1.08rem}.bal{gap:2px}.csv{display:none}}`;

class CarSpotterCard extends HTMLElement {
  static getStubConfig() { return {}; }
  setConfig(config) {
    this._c = config || {}; this._month = new Date(new Date().getFullYear(), new Date().getMonth(), 1);
    this._filter = "all"; this._view = "list"; this._row = null; this._all = false;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (e) => this._click(e));
      this.shadowRoot.addEventListener("change", (e) => this._change(e));
      this.shadowRoot.addEventListener("pointerdown", () => this._touch(true));
    }
    this._start();
  }
  set hass(h) { this._h = h; this._start(); }
  _release = () => { if (this._down) this._touch(false); };
  connectedCallback() { for (const n of ["pointerup", "pointercancel"]) window.addEventListener?.(n, this._release, true); this._start(); }
  disconnectedCallback() { for (const n of ["pointerup", "pointercancel"]) window.removeEventListener?.(n, this._release, true); this._drop()?.then((off) => off()).catch(() => {}); }
  getCardSize() { return 10; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  /* The connection came back: subscribe afresh, CarSpotter may still be starting */
  _ready = () => { this._drop(); this._start(); };
  _drop() { clearTimeout(this._again); this._link?.removeEventListener?.("ready", this._ready); this._link = null; const s = this._sub; this._sub = null; return s; }
  /* Never redraw under a finger, the tap would be lost */
  _news() {
    if (this._view === "form") return;
    if (this._down) { this._late = true; return; }
    this._draw();
  }
  _touch(down) {
    clearTimeout(this._up); this._down = true;
    /* The release may happen outside the window, so every press ends by itself */
    this._up = setTimeout(() => { this._down = false; if (this._late) { this._late = false; this._news(); } }, down ? 4000 : 350);
  }

  get _t() { return TEXT[(this._h?.locale?.language || this._h?.language || "en").slice(0, 2)] || TEXT.en; }
  get _lang() { return this._h?.locale?.language || this._h?.language || "en"; }
  _num(v, n) { return Number(v).toLocaleString(this._lang, { minimumFractionDigits: n, maximumFractionDigits: n }); }
  _money(v) { return Number(v).toLocaleString(this._lang, { style: "currency", currency: this._d.currency || "EUR" }); }

  _start() {
    if (this._sub || !this._h || !this._c || !this.isConnected) return;
    const msg = { type: "carspotter/subscribe" };
    if (this._c.entry_id) msg.entry_id = this._c.entry_id;
    const sub = (this._sub = this._h.connection.subscribeMessage((d) => {
      if (this._sub !== sub) return;
      if (d.patch) {
        if (!this._d) return;
        const i = this._d.sessions.findIndex((s) => s.start === d.patch.start);
        if (i >= 0) this._d.sessions[i] = d.patch; else this._d.sessions.push(d.patch);
      } else this._d = d;
      this._news();
    }, msg, { resubscribe: false }));
    this._link = this._h.connection;
    this._link.addEventListener?.("ready", this._ready);
    sub.catch(() => {
      if (this._sub !== sub) return;
      this._drop(); if (!this._d) this._frame(`<div class="leer">${this._t.setup}</div>`);
      this._again = setTimeout(() => this._start(), 10000);
    });
  }
  _call(type, data) { return this._h.callWS({ type: `carspotter/${type}`, entry_id: this._d.entry_id, ...data }); }

  _car(id) {
    const t = this._t;
    if (id == null) return { id: null, name: t.which, color: OPEN };
    if (id === "guest") return { id, name: t.guest, color: GUEST };
    return this._d.vehicles.find((v) => v.id === id) || { id, name: t.gone, color: OLD };
  }
  _needs(s) { return s.vehicle == null && s.kwh >= 0.5; }
  _inMonth() {
    const a = this._month.getTime(), b = new Date(this._month.getFullYear(), this._month.getMonth() + 1, 1).getTime();
    return this._d.sessions.filter((s) => { const t = Date.parse(s.start); return t >= a && t < b && (s.kwh >= 0.05 || s.start === this._d.active); }).reverse();
  }

  _frame(body, sub, knoepfe = "") {
    this.shadowRoot.innerHTML = `<style>${CSS}</style><ha-card><div class="kopf"><ha-icon icon="mdi:ev-station"></ha-icon><div class="t"><b>${esc(this._c.title || this._t.title)}</b><span>${esc(sub || "")}</span></div>${knoepfe}</div>${body}</ha-card>`;
  }
  _draw() {
    if (!this._d) return;
    if (this._view === "cars") return this._drawCars();
    if (this._view === "form") return this._drawForm();
    return this._drawList();
  }

  _drawList() {
    const t = this._t, d = this._d, month = this._inMonth(), now = new Date();
    const open = d.sessions.filter((s) => this._needs(s) && s.start !== d.active);
    const by = new Map();
    month.forEach((s) => by.set(s.vehicle, (by.get(s.vehicle) || 0) + s.kwh));
    const ids = [...d.vehicles.filter((v) => !v.archived || by.has(v.id)).map((v) => v.id), ...[...by.keys()].filter((k) => k != null && !d.vehicles.some((v) => v.id === k)), ...(by.has(null) ? [null] : [])];
    if (this._filter !== "all" && !ids.includes(this._filter)) this._filter = "all";
    const list = this._filter === "all" ? month : month.filter((s) => s.vehicle === this._filter);
    const kwh = list.reduce((a, s) => a + s.kwh, 0), paid = list.filter((s) => s.cost != null), eur = paid.reduce((a, s) => a + s.cost, 0), pk = paid.reduce((a, s) => a + s.kwh, 0);
    const chip = (key, car, small, extra = "") => `<button class="ch${extra}" data-do="filter" data-v="${esc(String(key))}" aria-pressed="${String(this._filter) === String(key)}" style="--c:${car.color}">${car.color ? "<i></i>" : ""}${esc(car.name)}${small ? ` <small>${small}</small>` : ""}</button>`;
    const chips = chip("all", { name: t.all }, "") + ids.map((id) => { const c = this._car(id); return chip(id, id == null ? { ...c, name: t.open } : c, by.has(id) ? `${this._num(by.get(id), 0)} kWh` : "", c.archived ? " alt" : ""); }).join("");
    const count = new Date(this._month.getFullYear(), this._month.getMonth() + 1, 0).getDate();
    const days = Array.from({ length: count }, () => new Map());
    list.forEach((s) => { const m = days[new Date(s.start).getDate() - 1]; m.set(s.vehicle, (m.get(s.vehicle) || 0) + s.kwh); });
    const sums = days.map((m) => [...m.values()].reduce((a, b) => a + b, 0)), max = Math.max(...sums, 1);
    const bars = days.map((m, i) => `<div style="height:${sums[i] ? Math.max(4, (sums[i] / max) * 100) : 0}%"${sums[i] ? ` title="${i + 1}.: ${this._num(sums[i], 1)} kWh"` : ""}>${[...m].map(([id, v]) => `<i style="flex:${v};--c:${this._car(id).color}"></i>`).join("")}</div>`).join("");
    const limit = Number(this._c.rows) || 6, shown = this._all ? list : list.slice(0, limit);
    const last = this._month.getFullYear() === now.getFullYear() && this._month.getMonth() === now.getMonth();
    const word = (n) => `${n} ${n === 1 ? t.n1 : t.n}`;
    this._frame(`
      ${open.length && this._filter !== null ? `<div class="hin"><span>${t.openN(open.length)}</span><button class="pill" data-do="open">${t.assign}</button></div>` : ""}
      ${this._error ? `<div class="fehl" style="margin:14px 16px 0">${esc(this._error)}</div>` : ""}
      <div class="wahl">${chips}</div>
      <div class="mon"><button data-do="month" data-v="-1" aria-label="‹">‹</button><span>${this._month.toLocaleDateString(this._lang, { month: "long", year: "numeric" })}</span><button data-do="month" data-v="1" aria-label="›"${last ? " disabled" : ""}>›</button></div>
      ${!list.length ? `<div class="leer">${t.none}</div>` : `
      <div class="kz"><div><b>${this._num(kwh, 1)} <small>kWh</small></b><span class="dim">${t.charged}</span></div>
      <div><b>${paid.length ? this._money(eur) : "–"}</b><span class="dim">${pk > 0 ? `${this._money(eur / pk)} ${t.per}` : t.cost}</span></div>
      <div><b>${list.length}</b><span class="dim">${list.length === 1 ? t.n1 : t.n}</span></div></div>
      <div class="tag"><div class="zw"><b>${t.day}</b><span class="dim">kWh</span></div><div class="bal">${bars}</div><div class="zw dim"><span>1</span><span>15</span><span>${count}</span></div></div>
      ${this._bulk(list)}<div class="li">${shown.map((s) => this._rowHtml(s)).join("")}</div>
      ${list.length > limit ? `<button class="mehr" data-do="more">${this._all ? t.less : t.more(list.length)}</button>` : ""}`}`,
      `${d.name} · ${word(list.length)}`,
      `<button class="pill csv" data-do="csv"${list.length ? "" : " disabled"}>CSV</button>${this._h.user?.is_admin === false ? "" : `<button class="pill rund" data-do="cars" title="${t.manage}" aria-label="${t.manage}"><ha-icon icon="mdi:car-cog"></ha-icon></button>`}`);
    this._list = list;
  }

  /* Several open sessions at once, with a second tap to confirm */
  _bulk(list) {
    if (this._filter !== null) return "";
    const n = list.filter((s) => s.start !== this._d.active).length, t = this._t; if (n < 2) return "";
    const cars = [...this._d.vehicles, { id: "guest", name: t.guest, color: GUEST }];
    return `<div class="alle"><b>${t.allWere(n)}</b><div class="wahl">${cars.map((v) => `<button class="ch${this._sure === "all" + v.id ? " rot" : ""}" data-do="all" data-v="${esc(v.id)}" style="--c:${v.color}"><i></i>${esc(this._sure === "all" + v.id ? t.allSure(n, v.name) : v.name)}</button>`).join("")}</div></div>`;
  }

  _rowHtml(s) {
    const t = this._t, d = this._d, c = this._car(s.vehicle), at = new Date(s.start), soc = s.soc[s.vehicle], offen = this._row === s.start, live = s.start === d.active;
    const maybe = s.vehicle == null && s.guess && s.guess !== "guest" && s.probability >= 0.4 ? `${t.maybe} ${esc(this._car(s.guess).name)}, ${Math.round(s.probability * 100)} %` : "";
    const why = s.answered ? t.you : s.vehicle == null ? (maybe ? maybe + (s.reasons.length ? `: ${s.reasons.map((x) => t.r[x] || x).join(", ")}` : "") : t.unsure) : s.reasons.length ? `${t.why}: ${s.reasons.map((x) => t.r[x] || x).join(", ")}` : `${t.why}: ${t.byExclusion}`;
    const pick = [...d.vehicles.filter((v) => !v.archived || v.id === s.vehicle), { id: "guest", name: t.guest, color: GUEST }]
      .map((v) => `<button class="ch" data-do="assign" data-s="${esc(s.start)}" data-v="${esc(v.id)}" aria-pressed="${s.answered && s.vehicle === v.id}" style="--c:${v.color}"><i></i>${esc(v.name)}</button>`).join("");
    return `<div class="r"><button data-do="row" data-s="${esc(s.start)}" aria-expanded="${offen}">
      <span class="d">${at.toLocaleDateString(this._lang, { day: "numeric", month: "short" })}, ${at.toLocaleTimeString(this._lang, { hour: "2-digit", minute: "2-digit" })}</span><span class="e">${this._num(s.kwh, 1)} kWh</span>
      <span class="m"><span class="au" style="--c:${c.color}"><i class="pkt"></i>${esc(c.name)}</span>${soc ? `<span class="soc" style="--c:${c.color}"><u><i style="left:${soc[0]}%;width:${soc[1] - soc[0]}%"></i></u>${Math.round(soc[0])}→${Math.round(soc[1])} %</span>` : ""}${live ? `<span class="dim">${t.now}</span>` : maybe && !offen ? `<span class="dim">${maybe}</span>` : ""}</span>
      <span class="c">${s.cost == null ? t.noCost : this._money(s.cost)}</span></button>
      ${offen ? `<div class="auf">${why ? `<p>${why}</p>` : ""}<b>${t.whichWas}</b><div class="wahl">${pick}${s.answered ? `<button class="ch" data-do="assign" data-s="${esc(s.start)}" data-v="">${t.auto}</button>` : ""}</div></div>` : ""}</div>`;
  }

  _drawCars() {
    const t = this._t, d = this._d;
    const row = (v) => {
      const s = d.sessions.filter((x) => x.vehicle === v.id), kwh = s.reduce((a, x) => a + x.kwh, 0), hints = v.hints_for?.length || v.hints_against?.length ? 1 : 0;
      const miss = CLUES.filter((k) => !v[k]), have = CLUES.length - miss.length;
      return `<div class="a"><div class="n"><b><i class="pkt" style="--c:${v.color}"></i>${esc(v.name)}</b><span>${s.length} ${s.length === 1 ? t.n1 : t.n}, ${this._num(kwh, 0)} kWh ${t.total}</span>
        ${v.archived ? "" : `<span><span class="met">${CLUES.map((_, i) => `<i${i < have ? ' class="an"' : ""}></i>`).join("")}${hints ? '<i class="an"></i>' : ""}</span>${t.precise(have + hints, CLUES.length + hints)}</span>${miss.length ? `<span>${t.missing}: ${miss.map((k) => t[k]).join(", ")}</span>` : ""}`}</div>
        <div class="kn">${v.archived ? `<button class="pill" data-do="restore" data-v="${esc(v.id)}">${t.restore}</button>` : `<button class="pill" data-do="edit" data-v="${esc(v.id)}">${t.edit}</button><button class="pill${this._sure === v.id ? " rot" : ""}" data-do="archive" data-v="${esc(v.id)}">${this._sure === v.id ? t.sure : t.archive}</button>`}</div></div>`;
    };
    const on = d.vehicles.filter((v) => !v.archived), off = d.vehicles.filter((v) => v.archived);
    this._frame(`<div class="vw">${on.map(row).join("")}
      <div class="fuss"><button class="pill voll" data-do="add"><ha-icon icon="mdi:plus"></ha-icon>${t.add}</button></div>
      ${off.length ? `<h4>${t.archived}</h4><p class="not">${t.archNote}</p>${off.map(row).join("")}` : ""}
      <h4>${t.imp}</h4><p class="not">${esc(this._impText || t.impNote)}</p><div class="fuss"><button class="pill" data-do="import"${this._busy ? " disabled" : ""}><ha-icon icon="mdi:history"></ha-icon>${this._busy === "imp" ? t.impBusy : t.imp}</button></div>
      ${d.report ? `<p class="not">${esc(this._repText || t.repNote)}</p><div class="fuss"><button class="pill" data-do="report"${this._busy ? " disabled" : ""}><ha-icon icon="mdi:file-download-outline"></ha-icon>${this._busy === "rep" ? t.repBusy : t.rep}</button></div>` : ""}
      ${this._error ? `<div class="fehl">${esc(this._error)}</div>` : ""}
      <div class="fuss"><a class="pill" href="https://github.com/Piiisler/CarSpotter/issues/new/choose" target="_blank" rel="noreferrer"><ha-icon icon="mdi:message-alert-outline"></ha-icon>${t.tell}</a></div></div>`,
      t.manage, `<button class="pill" data-do="back">${t.back}</button>`);
  }

  /* Entities for one clue, those that mention the car first */
  _options(key) {
    const st = this._h.states, plug = /plug|stecker|kabel|connect|charg|lade/i, words = (this._f.name || "").toLowerCase().split(/[^a-z0-9äöüß]+/).filter((w) => w.length > 2);
    const own = this._f.soc_entity || this._f.tracker_entity || "", stem = own.split(".")[1]?.split("_").slice(0, 2).join("_");
    const ok = (id, s) => {
      const dom = id.split(".")[0], a = s.attributes;
      if (key === "soc_entity") return dom === "sensor" && a.device_class === "battery" && a.unit_of_measurement === "%";
      if (key === "tracker_entity") return dom === "device_tracker";
      if (key.startsWith("hints")) return ["input_boolean", "binary_sensor", "person", "device_tracker"].includes(dom);
      return (dom === "binary_sensor" && (["plug", "battery_charging"].includes(a.device_class) || plug.test(id))) || (dom === "sensor" && !a.unit_of_measurement && plug.test(id));
    };
    const label = (id) => st[id]?.attributes.friendly_name || id, all = Object.keys(st).filter((id) => ok(id, st[id]) && this._h.entities?.[id]?.platform !== "carspotter");
    const near = (id) => (stem && id.includes(stem)) || words.some((w) => (id + label(id)).toLowerCase().includes(w));
    const sort = (l) => l.sort((a, b) => label(a).localeCompare(label(b)));
    return [sort(all.filter(near)), sort(all.filter((id) => !near(id)))].map((l) => l.map((id) => [id, label(id)]));
  }
  _select(key, value, first) {
    const t = this._t, [near, rest] = this._options(key), opt = ([id, l]) => `<option value="${esc(id)}"${id === value ? " selected" : ""}>${esc(l)}</option>`;
    const lost = value && ![...near, ...rest].some(([id]) => id === value) ? opt([value, value]) : "";
    return `<select data-k="${key}"><option value="">${first}</option>${lost}${near.length ? `<optgroup label="${t.fits}">${near.map(opt).join("")}</optgroup>` : ""}<optgroup label="${t.others}">${rest.map(opt).join("")}</optgroup></select>`;
  }
  _drawForm() {
    const t = this._t, f = this._f, field = (k, inner) => `<div class="f"><b>${t[k]}</b><em>${t[k + "_w"]}</em>${inner}</div>`;
    const num = (k, unit, hold) => field(k, `<input type="text" inputmode="decimal" data-k="${k}" value="${f[k] == null ? "" : esc(String(f[k]).replace(".", (1.1).toLocaleString(this._lang)[1]))}" placeholder="${hold} ${unit}" aria-label="${t[k]}">`);
    const hint = (k) => field(k, `${(f[k] || []).length ? `<div class="wahl" style="padding:0 0 8px">${f[k].map((id) => `<button class="ch" data-do="unhint" data-k="${k}" data-v="${esc(id)}">${esc(this._h.states[id]?.attributes.friendly_name || id)} <small>✕</small></button>`).join("")}</div>` : ""}${this._select(k, "", t.addHint)}`);
    const used = new Set(this._d.vehicles.map((v) => v.soc_entity).filter(Boolean)), cars = this._cars?.filter((c) => !used.has(c.soc_entity));
    this._frame(`<div class="vw">
      ${this._id ? "" : `<h4>${t.found}</h4>${!this._cars ? `<p class="not">${t.searching}</p>` : cars.length ? `<p class="not">${t.foundNote}</p><div class="fu">${cars.map((c, i) => `<button data-do="take" data-v="${esc(c.device_id)}"><ha-icon icon="mdi:car-electric"></ha-icon><span><b>${esc(c.name)}</b><small>${CLUES.filter((k) => c[k]).map((k) => t[k]).join(", ")}</small></span></button>`).join("")}</div>` : `<p class="not">${t.nothing}</p>`}`}
      <div class="f"><b>${t.name}</b><input data-k="name" maxlength="40" value="${esc(f.name || "")}" aria-label="${t.name}"></div>
      <div class="f"><b>${t.color}</b><div class="far">${COLORS.map((c) => `<button data-do="color" data-v="${c}" style="--c:${c}" aria-label="${c}" aria-pressed="${(f.color || "").toLowerCase() === c}"></button>`).join("")}</div></div>
      <h4>${t.better}</h4><p class="not">${t.betterNote}</p>
      <div class="zwei">${num("capacity_kwh", "kWh", "58")}${num("max_kw", "kW", "11")}${["soc_entity", "car_plug_entity", "car_charging_entity", "tracker_entity"].map((k) => field(k, this._select(k, f[k], t.no))).join("")}${hint("hints_for")}${hint("hints_against")}</div>
      ${this._error ? `<div class="fehl">${esc(this._error)}</div>` : ""}
      <div class="fuss"><button class="pill voll" data-do="save">${t.save}</button><button class="pill" data-do="cancel">${t.cancel}</button></div></div>`,
      this._id ? `${t.edit}: ${f.name}` : t.add);
  }

  _read() {
    /* keep what was typed before anything is drawn again */
    this.shadowRoot.querySelectorAll("input[data-k]").forEach((i) => {
      const v = i.value.trim(), k = i.dataset.k;
      this._f[k] = k === "name" ? v : v === "" ? null : Number(v.replace(",", "."));
    });
  }
  _change(e) {
    const k = e.target.dataset?.k; if (!k || !this._f) return;
    this._read();
    if (k.startsWith("hints")) { if (e.target.value) this._f[k] = [...new Set([...(this._f[k] || []), e.target.value])]; this._draw(); }
    else if (e.target.tagName === "SELECT") this._f[k] = e.target.value || null;
    else if (k === "name") this._draw();
  }
  async _try(action) {
    this._error = null;
    try { await action(); return true; } catch (e) { this._error = ["name_taken", "no_link", "no_report"].includes(e?.code) ? this._t[e.code] : `${this._t.failed}: ${e?.message || e}`; return false; }
  }
  async _click(e) {
    const b = e.target.closest("[data-do]"); if (!b) return;
    const v = b.dataset.v, s = b.dataset.s, what = b.dataset.do;
    if (what !== "archive" && what !== "all") this._sure = null;
    if (this._view === "list") this._error = null;
    if (what === "filter") { this._filter = v === "null" ? null : v; this._all = false; this._row = null; }
    else if (what === "month") { this._month = new Date(this._month.getFullYear(), this._month.getMonth() + Number(v), 1); this._all = false; this._row = null; }
    else if (what === "row") this._row = this._row === s ? null : s;
    else if (what === "more") this._all = !this._all;
    else if (what === "open") {
      const last = this._d.sessions.filter((x) => this._needs(x) && x.start !== this._d.active).pop(), at = new Date(last.start);
      this._month = new Date(at.getFullYear(), at.getMonth(), 1); this._filter = null; this._row = last.start;
    } else if (what === "assign") { if (await this._try(() => this._call("assign", { start: s, vehicle: v || null }))) this._row = null; }
    else if (what === "all") {
      if (this._sure !== "all" + v) this._sure = "all" + v;
      else { this._sure = null; await this._try(() => this._call("assign_open", { sessions: this._list.filter((x) => x.start !== this._d.active).map((x) => x.start), vehicle: v })); }
    } else if (what === "csv") return this._csv();
    else if (what === "cars" || what === "cancel") { this._view = "cars"; this._error = null; }
    else if (what === "back") { this._view = "list"; this._error = null; this._impText = this._repText = null; }
    else if (what === "add" || what === "edit") {
      const car = what === "edit" ? this._car(v) : null, used = this._d.vehicles.map((x) => x.color);
      this._id = car?.id || null; this._f = car ? { ...car } : { color: COLORS.find((c) => !used.includes(c)) || COLORS[0] }; this._view = "form"; this._error = null;
      if (!car) { this._cars = null; this._h.callWS({ type: "carspotter/find_cars" }).then((c) => (this._cars = c), () => (this._cars = [])).then(() => { if (this._view === "form" && !this._id) { this._read(); this._draw(); } }); }
    } else if (what === "take") { const car = this._cars.find((c) => c.device_id === v); this._read(); this._f.name = car.name.slice(0, 40); CLUES.forEach((k) => { if (car[k]) this._f[k] = car[k]; }); }
    else if (what === "color") { this._read(); this._f.color = v; }
    else if (what === "unhint") { this._read(); this._f[b.dataset.k] = this._f[b.dataset.k].filter((x) => x !== v); }
    else if (what === "save") {
      this._read();
      const data = Object.fromEntries(["name", "color", ...CLUES, "hints_for", "hints_against"].filter((k) => this._f[k] !== undefined).map((k) => [k, this._f[k]]));
      if (await this._try(() => this._call("vehicle/save", { vehicle_id: this._id, data }))) this._view = "cars";
    } else if (what === "archive") {
      if (this._sure !== v) this._sure = v;
      else { this._sure = null; await this._try(() => this._call("vehicle/archive", { vehicle_id: v, archived: true })); }
    } else if (what === "restore") await this._try(() => this._call("vehicle/archive", { vehicle_id: v, archived: false }));
    else if (what === "import") {
      this._busy = "imp"; this._draw();
      await this._try(async () => { const r = await this._call("import", { days: 365, ...(this._c.cost_entity ? { cost_entity: this._c.cost_entity } : {}) }); this._impText = this._t.impDone(r.count); });
      this._busy = false;
    } else if (what === "report") {
      this._busy = "rep"; this._draw();
      await this._try(async () => { const r = await this._call("report"); this._repText = this._t.repDone(r.count, r.open); });
      this._busy = false;
    }
    this._draw();
  }
  _csv() {
    const n = (v, k) => (v == null ? "" : this._num(v, k)), at = (x) => (x ? new Date(x).toLocaleString(this._lang) : "");
    const safe = (x) => (/[;"\n]/.test(x) ? `"${x.replace(/"/g, '""')}"` : /^[=+\-@]/.test(x) ? `'${x}` : x);
    const rows = [this._t.csv, ...this._list.map((s) => { const c = s.soc[s.vehicle] || []; return [at(s.start), at(s.end), s.vehicle ? this._car(s.vehicle).name : "", n(s.kwh, 2), n(s.cost, 2), c[0] ?? "", c[1] ?? "", s.answered ? "x" : ""]; })];
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + rows.map((r) => r.map((x) => safe(String(x))).join(";")).join("\r\n")], { type: "text/csv;charset=utf-8" }));
    a.download = `CarSpotter ${this._month.getFullYear()}-${String(this._month.getMonth() + 1).padStart(2, "0")}.csv`;
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  }
}
if (!customElements.get("carspotter-card")) {
  customElements.define("carspotter-card", CarSpotterCard);
  (window.customCards = window.customCards || []).push({ type: "carspotter-card", name: "CarSpotter", description: "Charging sessions of all cars at your wallbox" });
}
