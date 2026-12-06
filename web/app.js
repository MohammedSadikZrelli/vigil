/* Vigil review desk — vanilla JS, no external dependencies (works offline at the venue).
   Icons: lucide (ISC license), inlined. Design pass with unslop by @heydamir (CC BY 4.0). */
const S = {
  page: "dashboard", reveal: false, cases: [], known: null, sel: null, data: null,
  tab: "agents", doc: null, field: null, vmode: "pdf", showPass: false, chats: {}, livePoll: null,
  status: null, privacy: null, privDoc: null,
};
const $ = (q, el = document) => el.querySelector(q);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/* ------------------------------------------------------------------ icons (lucide) */
const P = {
  dash: '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
  inbox: '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
  shield: '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
  shieldAlert: '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="M12 8v4"/><path d="M12 16h.01"/>',
  flask: '<path d="M10 2v7.527a2 2 0 0 1-.211.896L4.72 20.55a1 1 0 0 0 .9 1.45h12.76a1 1 0 0 0 .9-1.45l-5.069-10.127A2 2 0 0 1 14 9.527V2"/><path d="M8.5 2h7"/><path d="M7 16h10"/>',
  qr: '<rect x="3" y="3" width="5" height="5" rx="1"/><rect x="16" y="3" width="5" height="5" rx="1"/><rect x="3" y="16" width="5" height="5" rx="1"/><path d="M21 16h-3a2 2 0 0 0-2 2v3"/><path d="M21 21v.01"/><path d="M12 7v3a2 2 0 0 1-2 2H7"/><path d="M3 12h.01"/><path d="M12 3h.01"/><path d="M12 16v.01"/><path d="M16 12h1"/><path d="M21 12v.01"/><path d="M12 21v-1"/>',
  reset: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
  mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
  globe: '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
  phone: '<rect x="5" y="2" width="14" height="20" rx="2"/><path d="M12 18h.01"/>',
  file: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
  image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  spark: '<path d="M12 3v4"/><path d="M12 17v4"/><path d="M3 12h4"/><path d="M17 12h4"/><path d="m6.3 6.3 2.1 2.1"/><path d="m15.6 15.6 2.1 2.1"/><path d="m6.3 17.7 2.1-2.1"/><path d="m15.6 8.4 2.1-2.1"/>',
  arrowRight: '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
  chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  send: '<path d="M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z"/><path d="m21.854 2.147-10.94 10.939"/>',
  package: '<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"/><path d="M12 22V12"/><path d="m3.3 7 7.703 4.734a2 2 0 0 0 1.994 0L20.7 7"/><path d="m7.5 4.27 9 5.15"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
  upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5"/><path d="M12 3v12"/>',
  plus: '<path d="M5 12h14"/><path d="M12 5v14"/>',
  alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
  help: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
  pause: '<rect x="14" y="4" width="4" height="16" rx="1"/><rect x="6" y="4" width="4" height="16" rx="1"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  folder: '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
  stamp: '<path d="M5 22h14"/><path d="M19.27 13.73A2.5 2.5 0 0 0 17.5 13h-11A2.5 2.5 0 0 0 4 15.5V17a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-1.5c0-.66-.26-1.3-.73-1.77Z"/><path d="M14 13V8.5C14 7 15 7 15 5a3 3 0 0 0-3-3c-1.69 0-3 1-3 3s1 2 1 3.5V13"/>',
  chart: '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
  gear: '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
  db: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5V19A9 3 0 0 0 21 19V5"/><path d="M3 12A9 3 0 0 0 21 12"/>',
};
const ic = (n, cls = "") => `<svg class="ic ${cls}" viewBox="0 0 24 24" aria-hidden="true">${P[n] || ""}</svg>`;
document.querySelectorAll("[data-ic]").forEach((el) => (el.outerHTML = ic(el.dataset.ic)));
$("#mark").innerHTML = ic("check");

/* ------------------------------------------------------------------ formatting */
const tok = (s) => esc(s).replace(/\[(ORG|PERSON|MF|EMAIL|PHONE|RIB|IBAN|ADDR)_(\d+)\]/g, '<span class="tok">$1_$2</span>');
const reviewer = () => $("#reviewer").value.trim();
const fmtT = (iso) => (iso ? new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "");
const fmtD = (iso) => (iso ? new Date(iso).toLocaleDateString("fr-FR") : "");
const ymd = (s) => (s && /^\d{4}-\d{2}-\d{2}$/.test(s) ? s.split("-").reverse().join("/") : s || "—");
const per = (s) => (s && /^\d{4}-\d{2}$/.test(s) ? s.split("-").reverse().join("/") : s || "—");
const money = (v) => (v == null || v === "" ? "—" : Number(v).toLocaleString("fr-FR", { minimumFractionDigits: 3, maximumFractionDigits: 3 }));
const fmtMsg = (s) => tok(s).replace(/(?<![\d,])(\d+)\.(\d{3})(?!\d)/g, (m) => money(m));
const initials = (name) => (name || "").replace(/\b(Mme|Mr|Mrs|Ms|M|Me)\.?\s+/gi, "").split(/[\s-]+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("") || "—";
const visa = (name, iso, hash) => `<span class="visa" title="Signé par ${esc(name)}">Visé · ${esc(initials(name))} · ${esc(fmtD(iso).slice(0, 5))}${hash ? " · " + esc(hash.slice(0, 6)) : ""}</span>`;

const RULES = {
  R_VAT_ARITH: "TVA = base × taux", R_LINES_SUM: "Lignes = total HT", R_TTC_SUM: "Total TTC", R_VAT_RATE: "Taux de TVA",
  R_MANDATORY: "Mentions obligatoires", R_TAXID_FORMAT: "Format du matricule fiscal", R_DUPLICATE: "Doublon", R_MILLIME: "Millimes / dinars",
  R_PERIOD: "Période", R_EVIDENCE: "Preuve dans la source", R_CONFIDENCE: "Confiance", R_MATERIAL: "Montant significatif",
  R_SALES_VAT: "TVA des ventes", R_SALES_TOTAL: "Total des ventes", SEC_HIDDEN_TEXT: "Texte caché", SEC_INJECTION: "Injection de prompt",
  SEC_SENTINEL: "Sentinelle de sécurité",
};
const STATE = {
  received: ["Agent au travail", "run"], awaiting_documents: ["En attente du client", "wait"],
  pending_review: ["À signer", "review"], approved: ["Signé", "done"], rejected: ["Rejeté", "no"],
  exported: ["Signé et exporté", "done"],
};
const TYPES = { vat_preparation: "Déclaration de TVA", invoice_processing: "Factures", client_question: "Question", missing_documents: "Documents manquants", other: "Autre" };
const CH = { email: "mail", platform: "globe", portal: "phone" };
const FIELD = {
  invoice_number: "n° de facture", invoice_date: "date", supplier_name: "fournisseur", supplier_tax_id: "MF fournisseur",
  client_name: "client", client_tax_id: "MF client", total_ht: "total HT", fodec: "FODEC", vat_rate: "taux de TVA",
  vat_amount: "montant de TVA", stamp_duty: "timbre fiscal", total_ttc: "total TTC", currency: "devise", period: "période",
  company_name: "société", total_sales_ht: "ventes HT", total_vat_collected: "TVA collectée",
};
const EXK = { "Field accuracy (clean)": "Précision des champs (factures correctes)", "Source-link coverage": "Champs reliés à leur source", Engine: "Moteur" };
const ACT = {
  case_received: "demande reçue", intake_classified: "demande analysée", document_received: "document reçu",
  document_extracted: "document extrait", sentinel_screened: "document examiné par la sentinelle", security_event: "événement de sécurité",
  missing_documents_detected: "documents manquants détectés", document_request_sent: "demande de documents envoyée",
  draft_prepared: "projet préparé", draft_checked: "projet contrôlé", draft_revised: "projet révisé", council_convened: "conseil réuni",
  routed_to_accountant: "transmis au comptable", reply_edited_by_accountant: "réponse modifiée par le comptable",
  case_approved: "dossier signé", case_rejected: "dossier rejeté", client_question_received: "question du client reçue", accountant_message_sent: "message du comptable envoyé", case_reopened_by_client: "dossier rouvert par le client (pièces corrigées)", client_reply_sent: "réponse envoyée au client",
  package_exported: "dossier exporté", asked_vigil: "question posée à Vigil", engine_started: "moteur démarré",
  identities_revealed: "identifiants réels affichés", signed_in: "connexion", signed_out: "déconnexion", login_refused: "connexion refusée",
};
const act = (a) => ACT[a] || a.replaceAll("_", " ");
const SIGN_ACTIONS = ["case_approved", "case_rejected", "document_request_sent"];

async function api(path, opts = {}) {
  const o = { ...opts };
  if (o.json) { o.method = o.method || "POST"; o.headers = { "Content-Type": "application/json" }; o.body = JSON.stringify(o.json); }
  const r = await fetch(path, o);
  if (r.status === 401) { location.href = "/login?next=" + encodeURIComponent(location.pathname + location.hash); throw new Error("Session expirée"); }
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch (_) {}
    throw new Error(msg);
  }
  return r.json();
}
function toast(msg, err = false) {
  const t = document.createElement("div");
  t.className = "toast" + (err ? " err" : "");
  t.innerHTML = msg;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), err ? 6000 : 3600);
}
const state = (s, running) => {
  if (running) return `<span class="state run"><span class="spin"></span>Agent au travail</span>`;
  const [l, c] = STATE[s] || [s, ""];
  return `<span class="state ${c}"><i></i>${esc(l)}</span>`;
};
const tier = (t) => (t ? `<span class="tag ${t >= 3 ? "red" : "amb"}">Niveau ${t}</span>` : "");

/* ------------------------------------------------------------------ navigation */
function go(page) {
  S.page = page;
  history.replaceState(null, "", "#" + page + (page === "inbox" && S.sel ? "/" + S.sel : ""));
  document.querySelectorAll(".navitem[data-page]").forEach((b) => b.classList.toggle("active", b.dataset.page === page));
  render();
}
document.querySelectorAll(".navitem[data-page]").forEach((b) => (b.onclick = () => go(b.dataset.page)));
$("#reveal").onclick = () => { S.reveal = !S.reveal; $("#reveal").classList.toggle("on", S.reveal); S.privacy = null; refreshAll(true); };
$("#btn-reset").onclick = async () => {
  if (!confirm("Réinitialiser toutes les demandes, les documents et le journal d’audit ?")) return;
  await api("/api/reset", { method: "POST" });
  S.sel = null; S.data = null; S.known = null; S.chats = {};
  toast("Données de démonstration réinitialisées");
  refreshAll(true);
};

/* ------------------------------------------------------------------ status + polling */
async function refreshStatus() {
  try {
    const st = await api("/api/status");
    S.status = st;
    api("/api/settings").then((x) => { S.settings = x; }).catch(() => {});
    $("#engine").innerHTML = `<span class="sdot ${st.online ? "on" : "off"}"></span><div><div class="t">${esc(st.online ? (st.local ? "Modèle local · " + st.model : st.model) : "Moteur de règles")}</div>
      <div class="s">${st.online ? (st.local ? "Tourne sur cet ordinateur. Les dossiers clients restent au cabinet" : "Modèle distant") : "Modèle hors ligne. Les contrôles déterministes continuent"}</div></div>`;
  } catch (_) {}
}
async function refreshCases() {
  try {
    const list = await api(`/api/cases?reveal=${S.reveal ? 1 : 0}`);
    if (S.known) for (const c of list) if (!S.known.has(c.id) && c.channel === "portal") toast(`Nouvelle demande depuis l’espace client · <span class="mono">${esc(c.id)}</span>`);
    S.known = new Set(list.map((c) => c.id));
    S.cases = list;
    const pend = list.filter((c) => c.status === "pending_review").length;
    $("#nb-pending").textContent = pend || "";
    $("#nb-approvals").textContent = pend || "";
    const conv = await api("/api/chat");
    S.chatList = conv;
    const un = conv.reduce((n, x) => n + x.unread, 0);
    if (S.chatUnread !== undefined && un > S.chatUnread && S.page !== "chat") toast(`Nouveau message d’un client · Messagerie`);
    S.chatUnread = un;
    $("#nb-chat").textContent = un || "";
  } catch (_) {}
}
async function refreshAll(full) {
  await refreshCases();
  if (S.sel && (full || S.page === "inbox")) await loadCase(S.sel);
  render();
}
setInterval(refreshStatus, 15000);
setInterval(async () => {
  await refreshCases();
  if (document.querySelector("textarea:focus,input:focus")) return;
  if (S.page === "inbox") updateList();
  if (S.page === "dashboard") renderDashboard();
  if (S.page === "chat") renderChat(true);
}, 4000);

/* ------------------------------------------------------------------ render dispatch */
function setTitle(t, sub = "", actions = "") { $("#title").textContent = t; $("#subtitle").innerHTML = sub; $("#topactions").innerHTML = actions; }
function render() {
  if (S.page === "dashboard") renderDashboard();
  else if (S.page === "inbox") renderInbox();
  else if (S.page === "audit") renderAudit();
  else if (S.page === "eval") renderEval();
  else if (S.page === "clients") renderClients();
  else if (S.page === "approvals") renderApprovals();
  else if (S.page === "analytics") renderAnalytics();
  else if (S.page === "settings") renderSettings();
  else if (S.page === "database") renderDatabase();
  else if (S.page === "chat") renderChat();
}

/* ------------------------------------------------------------------ database explorer, read-only */
async function renderDatabase() {
  const sel = S.dbTable || "cases";
  const d = await api(`/api/database?table=${encodeURIComponent(sel)}${S.reveal ? "&reveal=1" : ""}`);
  if (S.page !== "database") return;
  setTitle("Base de données", "Tout ce que Vigil conserve, dans un seul fichier SQLite sur cet ordinateur. Lecture seule : rien ne se modifie d’ici");
  const t = d.selected, cell = (v) => v == null ? `<span class="faint">—</span>` : typeof v === "number" ? `<span class="num">${v}</span>` : esc(String(v));
  const max = Math.max(...d.tables.map((x) => x.rows), 1);
  $("#view").innerHTML = `<div class="dbgrid">
    <div class="card pad"><div class="ch">${ic("db")} Tables<span class="meta">${esc(d.path.split(/[\\/]/).slice(-2).join("/"))} · ${kb(d.bytes)}</span></div>
      <div class="dbt">${d.tables.map((x) => `<button class="${x.name === sel ? "on" : ""}" data-t="${esc(x.name)}">
        <span class="mono">${esc(x.name)}</span><span class="num faint">${x.rows}</span>
        <span class="tr"><span style="width:${(100 * x.rows) / max}%"></span></span>
        <span class="faint ab">${esc(x.about)}</span></button>`).join("")}</div></div>
    <div class="card pad" style="min-width:0"><div class="ch"><span class="mono">${esc(t ? t.name : sel)}</span><span class="meta">${t ? `${t.rows.length} dernières lignes · ${t.columns.length} colonnes` : ""}</span></div>
      ${t && t.rows.length ? `<div class="dbwrap"><table class="t dbtab"><tr>${t.columns.map((c) => `<th class="mono">${esc(c)}</th>`).join("")}</tr>
        ${t.rows.map((r) => `<tr>${t.columns.map((c) => `<td>${cell(r[c])}</td>`).join("")}</tr>`).join("")}</table></div>` : `<div class="empty">Table vide</div>`}
      <div class="faint" style="margin-top:12px">Les textes d’origine et la table de correspondance restent masqués ici tant que « Afficher les identifiants » est désactivé</div></div></div>`;
  document.querySelectorAll("[data-t]").forEach((b) => (b.onclick = () => { S.dbTable = b.dataset.t; renderDatabase(); }));
}

/* ------------------------------------------------------------------ overview */
let demoCache = null;
async function renderDashboard() {
  const [d, demo] = await Promise.all([api("/api/dashboard"), demoCache || api("/api/demo")]);
  demoCache = demo;
  if (S.page !== "dashboard") return;
  const today = new Date().toLocaleDateString({ fr: "fr-FR", en: "en-GB", ar: "ar-TN" }[I18N.lang], { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  setTitle("Vue d’ensemble", today);
  const hours = (d.minutes_saved / 60).toLocaleString("fr-FR", { maximumFractionDigits: 1 });
  const ranks = Object.entries(d.rule_counts).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...ranks.map((r) => r[1]));
  $("#view").innerHTML = `
  <div class="card totals">
    ${tot("Demandes clients", d.cases, `${d.by_status.exported || 0} signées et exportées`)}
    ${tot("Documents lus", d.documents, "chaque champ relié à sa source")}
    ${tot("Erreurs détectées", d.errors_caught, "avant d’atteindre un client")}
    ${tot("Documents en quarantaine", d.quarantined, "injection de prompt possible")}
    ${tot("À signer", d.awaiting_approval, "rien ne part sans signature", d.awaiting_approval > 0)}
    ${tot("Temps gagné", hours + " h", `estimation à ${d.minutes_per_doc} min par document`)}
  </div>
  ${agentsHtml()}
  <div class="grid cols-a" style="margin-top:16px">
    <div class="card pad"><div class="ch">Demandes de démonstration<span class="meta">e-mails clients simulés</span></div>
      ${demo.map((r) => `<div class="req">${ic(CH[r.channel] || "mail")}<span class="id" style="white-space:nowrap">Demande ${esc(r.id)}</span>
        <span class="muted" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(r.title)}</span>
        <span class="faint mono">${r.files.length} fichier${r.files.length === 1 ? "" : "s"}</span>
        <button class="btn sm" data-demo="${esc(r.id)}">Recevoir</button></div>`).join("")}
      <div class="faint" style="margin-top:16px">Une vraie demande peut aussi arriver d’un téléphone via l’espace client</div>
    </div>
    <div class="card pad"><div class="ch">Échéances à venir</div>
      ${d.deadlines.length ? `<table class="t"><tr><th>Client</th><th>Déclaration</th><th>Échéance</th><th class="r">TVA nette, TND</th></tr>
        ${d.deadlines.map((x) => `<tr class="click" data-case="${esc(x.case_id)}"><td>${tok(x.client)}</td><td>${esc(x.what.replace("VAT return ", "TVA "))}</td>
          <td class="mono">${ymd(x.date)}</td><td class="r num">${money(x.amount)}</td></tr>`).join("")}</table>`
        : `<div class="empty">Aucune feuille de TVA préparée</div>`}
    </div>
  </div>
  <div class="grid cols-a" style="margin-top:16px">
    <div class="card pad"><div class="ch">Activité des agents<span class="meta">${d.audit_events} enregistrements d’audit</span></div>
      ${d.activity.length ? `<div class="feed">${d.activity.map(feedRow).join("")}</div>` : `<div class="empty">Aucune activité</div>`}</div>
    <div class="card pad"><div class="ch">Constats du contrôleur par règle</div>
      ${ranks.length ? ranks.map(([k, v], i) => `<div class="rank ${i === 0 ? "lead" : ""}"><span>${esc(RULES[k] || k)}</span><div class="track"><div class="fill" style="width:${(100 * v) / max}%"></div></div><span class="num" style="text-align:right">${v}</span></div>`).join("")
        : `<div class="empty">Rien de détecté pour l’instant</div>`}
      <div class="faint" style="margin-top:12px">${d.messages_sent} message${d.messages_sent === 1 ? "" : "s"} envoyé(s) aux clients, tous après signature</div>
    </div>
  </div>`;
  document.querySelectorAll("[data-demo]").forEach((b) => (b.onclick = () => receiveDemo(b.dataset.demo, b)));
  document.querySelectorAll("[data-case]").forEach((r) => (r.onclick = () => openCase(r.dataset.case)));
}
const tot = (l, v, m, acc) => `<div><div class="l">${esc(l)}</div><div class="v ${acc ? "acc" : ""}">${esc(v)}</div><div class="m">${esc(m)}</div></div>`;
function feedRow(e) {
  const sec = e.action === "security_event";
  return `<div class="row"><span class="time">${fmtT(e.ts)}</span><span class="${sec ? "sec" : ""}">${esc(act(e.action))}</span>
    <span class="who">${esc(e.actor)} · ${esc(e.case_id || "")}</span></div>`;
}
async function receiveDemo(id, btn) {
  if (btn) { btn.disabled = true; btn.textContent = "Réception"; }
  const r = await api(`/api/demo/${id}`, { method: "POST" });
  await refreshCases();
  openCase(r.case_id);
}
function openCase(id) { S.sel = id; S.tab = "agents"; S.doc = null; S.field = null; S.privacy = null; go("inbox"); }

/* ------------------------------------------------------------------ inbox */
async function renderInbox() {
  setTitle("Demandes clients", "Chaque demande est menée jusqu’à une réponse signée", `<button class="btn" id="newreq">${ic("plus")}Nouvelle demande</button>`);
  $("#view").innerHTML = `<div class="inbox"><div class="list" id="list"></div><div id="pane"></div></div>`;
  $("#newreq").onclick = newRequestForm;
  updateList();
  if (!S.sel && S.cases.length) S.sel = S.cases[0].id;
  if (S.sel) { await loadCase(S.sel); renderCase(); }
  else $("#pane").innerHTML = `<div class="card empty">Aucune demande. Recevez une demande de démonstration depuis la vue d’ensemble</div>`;
}
function updateList() {
  const el = $("#list");
  if (!el) return;
  el.innerHTML = S.cases.map((c) => `
    <div class="item ${c.id === S.sel ? "sel" : ""}" data-id="${esc(c.id)}">
      <div class="r1">${ic(CH[c.channel] || "mail")}<span class="mono" style="margin-left:0;color:var(--ink)">${esc(c.id)}</span><span class="mono">${fmtT(c.created_at).slice(0, 5)}</span></div>
      <div class="who">${tok(c.client_name)}</div>
      <div class="what" dir="auto">${tok(c.summary || c.preview)}</div>
      <div class="r3">${state(c.status, c.running)}${tier(c.tier)}${c.n_quarantined ? '<span class="tag red">Quarantaine</span>' : ""}</div>
    </div>`).join("") || `<div class="empty">Aucune demande</div>`;
  el.querySelectorAll(".item").forEach((d) => (d.onclick = async () => {
    S.sel = d.dataset.id; S.tab = "agents"; S.doc = null; S.field = null; S.privacy = null;
    history.replaceState(null, "", "#inbox/" + S.sel);
    updateList(); await loadCase(S.sel); renderCase();
  }));
}
async function loadCase(id) {
  try { S.data = await api(`/api/cases/${id}?reveal=${S.reveal ? 1 : 0}`); } catch (e) { S.data = null; }
  if (S.data && S.data.run.running) startLive();
}
function newRequestForm() {
  const m = document.createElement("div");
  m.className = "modal";
  m.innerHTML = `<div class="card" style="width:520px"><div class="ch">Nouvelle demande client</div>
    <label class="lbl" style="margin-top:0">Client</label><select class="in" id="nr-client"></select>
    <label class="lbl">Message</label><textarea class="in" id="nr-text" rows="5" dir="auto"></textarea>
    <label class="lbl">Pièces jointes, PDF ou photos</label><input type="file" id="nr-files" multiple accept=".pdf,image/*">
    <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:20px"><button class="btn" data-close>Annuler</button><button class="btn primary" id="nr-send">Envoyer à l’agent</button></div></div>`;
  document.body.appendChild(m);
  m.onclick = (e) => { if (e.target === m || e.target.closest("[data-close]")) m.remove(); };
  api("/api/clients").then((cl) => ($("#nr-client").innerHTML = cl.map((c) => `<option value="${esc(c.id)}">${esc(S.reveal ? c.name : c.id)}</option>`).join("")));
  $("#nr-send").onclick = async () => {
    const fd = new FormData();
    fd.append("client_id", $("#nr-client").value); fd.append("text", $("#nr-text").value); fd.append("channel", "email");
    for (const f of $("#nr-files").files) fd.append("files", f);
    try { const r = await api("/api/cases", { method: "POST", body: fd }); m.remove(); await refreshCases(); openCase(r.case_id); }
    catch (e) { toast(esc(e.message), true); }
  };
}

/* ------------------------------------------------------------------ live agent */
function startLive() {
  if (S.livePoll) return;
  S.livePoll = setInterval(async () => {
    if (!S.sel) return;
    const r = await api(`/api/cases/${S.sel}/run`);
    const el = $("#live");
    if (el) el.innerHTML = liveHtml(r);
    if (!r.running) {
      clearInterval(S.livePoll); S.livePoll = null;
      if (r.error) toast("Erreur de l’agent : " + esc(r.error), true);
      await refreshCases(); updateList(); await loadCase(S.sel); if (S.page === "inbox") renderCase();
    }
  }, 700);
}
function liveHtml(r) {
  const steps = r.steps.slice(-8);
  return `<div class="t">${r.running ? '<span class="spin"></span>L’agent traite cette demande' : ic("check") + "Agent terminé"}</div>
    <ol>${steps.map((s, i) => { const cur = r.running && i === steps.length - 1;
      return `<li class="${cur ? "cur" : ""}">${cur ? '<span class="spin"></span>' : ic("check")}${esc(s.msg.replace(/…$/, ""))}</li>`; }).join("")}</ol>`;
}

/* ------------------------------------------------------------------ case */
function signEvent(D) { return [...D.events].reverse().find((e) => e.action === "case_approved" || e.action === "case_rejected"); }
function renderCase() {
  const D = S.data, pane = $("#pane");
  if (!pane) return;
  if (!D) { pane.innerHTML = `<div class="card empty">Dossier introuvable</div>`; return; }
  const c = D.summary, st = c.status, running = D.run.running;
  const nFail = Object.values(D.checks.doc_checks || {}).flat().filter((r) => r.status === "fail" || r.status === "abstain").length;
  const nQ = D.documents.filter((d) => d.quarantined).length;
  const sig = signEvent(D);
  const recent = D.run.steps.length && Date.now() / 1000 - D.run.steps.at(-1).t < 8;
  pane.innerHTML = `
  <div class="card pad enter">
    <div class="head">${ic(CH[c.channel] || "mail")}<h2>${esc(c.id)}</h2>${state(st, running)}${tier(D.tier)}
      ${sig && st !== "rejected" ? visa(sig.actor, sig.ts, sig.hash) : ""}<span class="who">${tok(c.client_name)}</span></div>
    <div class="meta">${[TYPES[c.request_type], c.language && { fr: "Français", ar: "Arabe", mixed: "Français et arabe", en: "Anglais" }[c.language], c.period && "Période " + per(c.period), `${c.n_docs} document${c.n_docs === 1 ? "" : "s"}`]
      .filter(Boolean).map(esc).join('<span class="sep">·</span>')}</div>
    ${steps(st, running)}
    ${checklistHtml(D.checklist)}
    ${running || recent ? `<div class="live" id="live">${liveHtml(D.run)}</div>` : ""}
    ${st === "awaiting_documents" && !running ? awaitingHtml(D) : ""}
  </div>
  <div class="casegrid">
    <div class="card">
      <div class="tabs">${[["agents", `${ic("spark")}Agents IA`], ["overview", "Demande"], ["docs", "Documents" + (nQ ? `<span class="n">${nQ}</span>` : "")], ["privacy", "Confidentialité"],
        ["checker", "Contrôleur" + (nFail ? `<span class="n">${nFail}</span>` : "")], ["council", "Conseil"], ["workpaper", "Feuille de TVA"], ["trace", "Traçabilité"]]
        .map(([k, l]) => `<button class="tab ${S.tab === k ? "active" : ""}" data-tab="${k}">${l}</button>`).join("")}</div>
      <div class="body" id="tabbody"></div>
    </div>
    <div class="side">${decisionHtml(D, sig)}${threadHtml(D)}${chatHtml(D)}</div>
  </div>`;
  pane.querySelectorAll(".tab").forEach((b) => (b.onclick = () => { S.tab = b.dataset.tab; renderCase(); }));
  renderTab();
  bindAwaiting(D); bindDecision(D); bindChat(D); bindThread(D);
}
function steps(st, running) {
  const L = ["Reçue", "Comprise", "Documents", "Contrôlée", "Signature", "Envoyée"];
  let done = 0, now = 1, stop = -1;
  if (running) { done = 1; now = 2; }
  else if (st === "received") { done = 1; now = 1; }
  else if (st === "awaiting_documents") { done = 2; now = -1; stop = 2; }
  else if (st === "pending_review") { done = 4; now = 4; }
  else if (st === "approved") { done = 5; now = 5; }
  else if (st === "rejected") { done = 4; stop = 4; now = -1; }
  else if (st === "exported") { done = 6; now = -1; }
  return `<div class="steps">${L.map((l, i) => {
    const cls = i === stop ? "stop" : i === now ? "now" : i < done ? "done" : "";
    const lab = i === 2 && stop === 2 ? "En attente du client" : i === 4 && st === "rejected" ? "Rejeté" : l;
    const n = cls === "done" ? ic("check") : cls === "stop" ? ic("pause") : i + 1;
    return `${i ? '<span class="ln"></span>' : ""}<span class="step ${cls}"><span class="n">${n}</span>${lab}</span>`; }).join("")}</div>`;
}
function awaitingHtml(D) {
  return `<div class="note amb"><h3>${ic("pause")}L’agent s’est mis en pause : des documents manquent</h3>
    <div class="muted">${D.missing.map(esc).join("<br>")}</div>
    <div class="grid" style="grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);margin-top:16px;align-items:start">
      <div><label class="lbl" style="margin-top:0">Demande rédigée par l’agent, envoyée seulement après votre signature</label>
        <textarea class="in" id="dr-msg" rows="7" dir="auto">${esc(D.doc_request_draft || "")}</textarea>
        <div style="margin-top:12px">${D.doc_request_sent_at ? `<span class="signed">${visa(reviewer(), D.doc_request_sent_at)} Envoyée au client à <span class="mono">${fmtT(D.doc_request_sent_at)}</span></span>`
          : `<button class="btn primary" id="dr-send">${ic("send")}Signer et envoyer au client</button>`}</div></div>
      <div><label class="lbl" style="margin-top:0">Quand le client répond</label>
        <input type="file" id="dr-files" multiple accept=".pdf,image/*">
        <div style="margin-top:8px"><button class="btn sm" id="dr-up">${ic("upload")}Ajouter les documents et reprendre</button></div>
        ${D.has_followup ? `<div style="margin-top:20px"><button class="btn sm" id="dr-sim" ${D.doc_request_sent_at ? "" : "disabled"}>${ic("mail")}Simuler la réponse du client</button>
        <div class="faint" style="margin-top:4px">${D.doc_request_sent_at ? "Le client envoie l’état des ventes manquant" : "Envoyez d’abord la demande"}</div></div>` : ""}
      </div></div></div>`;
}
function bindAwaiting(D) {
  const send = $("#dr-send");
  if (send) send.onclick = async () => {
    try { await api(`/api/cases/${D.summary.id}/doc-request/approve`, { json: { reviewer: reviewer(), message: $("#dr-msg").value } });
      toast("Demande signée et envoyée au client"); await loadCase(S.sel); renderCase(); }
    catch (e) { toast(esc(e.message), true); }
  };
  const sim = $("#dr-sim");
  if (sim) sim.onclick = async () => { await api(`/api/cases/${D.summary.id}/simulate-reply`, { method: "POST" }); toast("Le client a répondu avec un document. L’agent reprend"); await loadCase(S.sel); renderCase(); };
  const up = $("#dr-up");
  if (up) up.onclick = async () => {
    const fs = $("#dr-files").files; if (!fs.length) return toast("Choisissez d’abord des fichiers", true);
    const fd = new FormData(); for (const f of fs) fd.append("files", f);
    await api(`/api/cases/${D.summary.id}/documents`, { method: "POST", body: fd }); await loadCase(S.sel); renderCase();
  };
}

/* ------------------------------------------------------------------ tabs */
/* ------------------------------------------------------------------ the agents at work on this case */
function tabAgents(D) {
  const ev = D.events || [], when = (a) => ev.filter((e) => e.action === a);
  // replayed = every model answer of the last run came from the recorded run, none was computed now
  const lastRun = when("agent_run_finished").at(-1), rd = (lastRun || {}).details || {};
  const replayed = !!lastRun && rd.live_model_calls === 0 && rd.recorded_answers_replayed > 0;
  const t = (e) => (e ? new Date(e.ts).getTime() : null);
  const span = (a, b) => (a && b ? Math.max(0, Math.round((b - a) / 100) / 10) : null);
  const recv = t(ev.find((e) => e.action === "case_received"));
  const intakeE = when("intake_classified")[0], exE = when("document_extracted"), sentE = when("sentinel_screened");
  const prepE = when("draft_prepared")[0], chkE = when("draft_checked")[0], revE = when("draft_revised")[0];
  const cnE = when("council_convened")[0], routeE = when("routed_to_accountant")[0], sig = signEvent(D);
  const i = D.intake || {}, docs = D.documents || [], ch = D.checks || {}, crit = ch.critic || {}, cn = ch.council || {};
  const rs = Object.values(ch.doc_checks || {}).flat();
  const nFields = docs.reduce((a, d) => a + Object.keys((d.extraction || {}).fields || {}).length, 0);
  const nQuoted = docs.reduce((a, d) => a + Object.values((d.extraction || {}).fields || {}).filter((f) => f.evidence_verified).length, 0);
  const sv = docs.map((d) => (d.security || {}).sentinel || {}).filter((s) => s.verdict);
  const nSusp = sv.filter((s) => s.verdict !== "clean").length;
  const fails = [...new Set(rs.filter((r) => r.status === "fail").map((r) => r.rule))];
  const say = { sign: "signer", sign_after_changes: "signer après corrections", do_not_sign: "ne pas signer", abstain: "abstention" };
  const wp = (D.draft || {}).workpaper || {};
  const card = (name, role, model, secs, got, made, effect, state = "done") => `
    <div class="ag ${state} fam-${fam(model)}"><div class="rail"></div>
      <div class="agh"><b>${esc(name)}</b><span class="faint">${esc(role)}</span><span class="spacer"></span>${model ? chip(model) : ""}${secs != null && !replayed ? `<span class="mono faint" style="font-size:12px">${secs} s</span>` : ""}</div>
      <div class="agb"><div><div class="k">Reçu</div><div>${got}</div></div><div><div class="k">Produit</div><div>${made}</div></div>
      ${effect ? `<div class="eff">${ic("arrowRight")}<span>${effect}</span></div>` : ""}</div></div>`;
  const out = [];
  if (intakeE) out.push(card("Accueil", "comprend la demande", roleModel("intake"), span(recv, t(intakeE)),
    "Le message du client, noms et identifiants remplacés par des jetons",
    `${esc(TYPES[i.request_type] || i.request_type || "—")} · langue ${esc(i.language || "—")}${i.period ? " · période " + esc(per(i.period)) : ""}${i.summary_fr ? `<div class="faint" style="margin-top:4px">« ${tok(i.summary_fr)} »</div>` : ""}`,
    (i.plan || []).length ? `Plan de travail en ${i.plan.length} étapes` : ""));
  if (exE.length) out.push(card("Lecture et extraction", "lit chaque pièce", roleModel("extractor"), span(t(intakeE), t(exE.at(-1))),
    `${docs.length} document(s) : ${docs.map((d) => esc(d.filename)).join(", ")}`,
    `${nFields} champs extraits, <b>${nQuoted}</b> reliés mot pour mot à une citation du document`,
    "Chaque montant devient vérifiable : on peut cliquer et voir d’où il vient"));
  if (sentE.length) out.push(card("Sentinelle de sécurité", "cherche les instructions cachées", roleModel("sentinel"), null,
    "Le texte de chaque pièce, entouré d’une balise et d’un jeton témoin",
    nSusp ? `<span style="color:var(--red)">${nSusp} pièce(s) suspecte(s)</span> sur ${sv.length}` : `${sv.length} pièce(s) examinée(s), aucune instruction visant l’IA`,
    docs.some((d) => d.quarantined) ? "Pièce mise en quarantaine : exclue des calculs" : ""));
  if (rs.length) out.push(card("Règles", "recalcule en code, sans IA", null, null,
    "Les valeurs extraites, démasquées localement",
    `${rs.filter((r) => r.status === "pass").length} contrôles conformes · <span style="${fails.length ? "color:var(--red)" : ""}">${rs.filter((r) => r.status === "fail").length} échec(s)</span>${fails.length ? " : " + fails.map((r) => esc(RULES[r] || r)).join(", ") : ""}`,
    fails.length ? "Les factures en échec sont exclues de la TVA déductible" : ""));
  if (prepE) out.push(card("Préparateur", "rédige", roleModel("preparer"), span(t(exE.at(-1)), t(prepE)),
    "Les extractions et les résultats des contrôles, jamais le fichier d’origine",
    `Feuille de TVA${wp.net_vat_payable != null ? ` (TVA nette proposée <span class="mono">${money(wp.net_vat_payable)}</span>)` : ""} et réponse au client`,
    (ch.compare || []).some((x) => !x.agree)
      ? `<span style="color:var(--red)">Le code a recalculé${D.workpaper && D.workpaper.net_vat_payable != null ? ` <span class="mono">${money(D.workpaper.net_vat_payable)}</span>` : ""} : l’écart est signalé, c’est le chiffre du code qui figure sur la feuille</span>`
      : "Chiffres identiques au recalcul du code"));
  if (chkE) out.push(card("Contrôleur", "tente de réfuter le projet", roleModel("checker"), span(t(prepE), t(chkE)),
    "Le projet du préparateur et les recalculs du code",
    `Verdict : <b>${esc({ objections: "objections", ok: "rien à redire", approve: "rien à redire" }[crit.verdict] || crit.verdict || "—")}</b>, ${(crit.issues || []).length} point(s)${(crit.issues || [])[0] ? `<div class="faint" style="margin-top:4px">« ${tok(crit.issues[0].message)} »</div>` : ""}`,
    revE ? "Le préparateur a revu son projet après ces objections" : ""));
  if (cnE) out.push(card("Conseil de révision", "trois modèles votent", null, span(t(revE || chkE), t(cnE)),
    "Le projet final, sans savoir quel modèle a écrit quoi",
    `${(cn.members || []).map((m) => `${chip(m.model || m.wanted_model)} ${esc(say[m.final || m.recommendation] || "—")}`).join("<br>")}`,
    cn.tally ? `Avis ${cn.tally.outcome === "unanimous" ? "unanime" : "partagé"} : ${esc(say[cn.tally.recommendation] || "—")}` : ""));
  if (routeE) out.push(card("Routage", "choisit le niveau de revue", null, null,
    "Tous les signaux ci-dessus", `${tier(D.tier)} ${(D.tier_reasons || []).slice(0, 2).map(esc).join(" · ")}`, "Transmis au comptable, rien n’est envoyé"));
  out.push(card("Vous, le comptable", "seul à décider", "human", null,
    "Le dossier préparé, contrôlé et expliqué",
    sig ? `${visa(sig.actor, sig.ts, sig.hash)} signé` : "En attente de votre signature",
    sig ? "Le client reçoit la réponse, la feuille est verrouillée" : "", sig ? "done" : "wait"));
  const total = span(recv, t(routeE));
  return `<div class="agintro"><div><div style="font-weight:500">${esc(String(out.length - 1))} agents ont travaillé sur ce dossier${replayed ? ` <span class="replay">Rejoué depuis une exécution enregistrée</span>` : total != null ? ` en ${total} s` : ""}</div>
      <div class="faint">${replayed ? "Les réponses des modèles viennent d’une exécution enregistrée sur cet ordinateur ; une exécution réelle prend 2 à 5 minutes. " : ""}Chacun ne voit que ce dont il a besoin, aucun ne peut signer ni envoyer</div></div></div>
    <div class="agflow">${out.join("")}</div>`;
}

function renderTab() {
  const el = $("#tabbody"), D = S.data;
  if (S.tab === "agents") el.innerHTML = tabAgents(D);
  else if (S.tab === "overview") el.innerHTML = tabRequest(D);
  else if (S.tab === "docs") { el.innerHTML = tabDocs(D); bindDocs(D); }
  else if (S.tab === "privacy") tabPrivacy(D, el);
  else if (S.tab === "checker") { el.innerHTML = tabChecker(D); const b = $("#showpass"); if (b) b.onclick = () => { S.showPass = !S.showPass; renderTab(); }; }
  else if (S.tab === "council") el.innerHTML = tabCouncil(D);
  else if (S.tab === "workpaper") {
    el.innerHTML = tabWorkpaper(D);
    const t = $("#tamper-wp");
    if (t) t.onclick = async () => { await api(`/api/cases/${D.summary.id}/tamper-workpaper`, { method: "POST" }); toast("Montant modifié directement dans la base"); await loadCase(D.summary.id); renderCase(); };
  }
  else if (S.tab === "trace") el.innerHTML = tabTrail(D);
}
function tabRequest(D) {
  const i = D.intake || {};
  return `<div class="grid" style="grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:24px">
    <div><div class="ch">Message du client</div><pre class="txt" dir="auto">${tok(D.request_text)}</pre>
      ${(i.security || []).length ? `<div class="note red"><h3>${ic("shieldAlert")}Texte ressemblant à une instruction dans la demande</h3>Enregistré comme événement de sécurité</div>` : ""}</div>
    <div><div class="ch">Ce que l’agent a compris</div>
      <div dir="auto">${tok(i.summary_fr || "—")}</div>
      ${(i.client_asks || []).length ? `<div class="faint" style="margin-top:16px">Le client demande</div><ul style="margin:4px 0 0;padding-left:18px">${i.client_asks.map((x) => `<li dir="auto">${tok(x)}</li>`).join("")}</ul>` : ""}
      ${i.question ? `<div class="faint" style="margin-top:16px">Question</div><div dir="auto">${tok(i.question)}</div>` : ""}
      <div class="ch" style="margin-top:24px">Plan</div>
      <ol style="margin:0;padding-left:18px;color:var(--ink2)">${(i.plan || []).map((p) => `<li>${esc(p)}</li>`).join("")}</ol>
      <div class="faint" style="margin-top:16px">Moteur · ${esc((i._engine || "—").replace(/\s*\(.*\)$/, ""))}</div></div></div>`;
}
function tabDocs(D) {
  if (!D.documents.length) return `<div class="empty">Aucun document dans cette demande</div>`;
  if (!S.doc || !D.documents.find((d) => d.id === S.doc)) S.doc = D.documents[0].id;
  const d = D.documents.find((x) => x.id === S.doc), ext = d.extraction || {};
  const text = S.reveal ? d.raw_text || d.masked_text : d.masked_text;
  const f = S.field && ext.fields ? ext.fields[S.field] : null;
  return `<div class="doctabs">${D.documents.map((x) => `<button class="doctab ${x.id === S.doc ? "sel" : ""} ${x.quarantined ? "q" : ""}" data-doc="${esc(x.id)}">
      ${ic(x.quarantined ? "shieldAlert" : x.is_image ? "image" : "file")}${esc(x.filename)}</button>`).join("")}</div>
    ${d.quarantined ? `<div class="note red" style="margin:0 0 16px"><h3>${ic("shieldAlert")}En quarantaine, injection de prompt possible</h3>
      <div class="muted">L’agent n’a suivi aucune instruction de ce document. Il reste hors de la feuille de TVA jusqu’à l’examen par un comptable</div>
      ${d.security.findings.map((x) => `<div class="rule fail" style="border-bottom:0">${ic("x")}<span class="name">${esc(RULES[x.rule] || x.rule)}</span><div>${esc(x.message)}<div class="exp">${tok(x.evidence)}</div></div></div>`).join("")}</div>`
      : (d.security.findings || []).length ? `<div class="note amb" style="margin:0 0 16px"><h3>${ic("alert")}Texte suspect, à lire avant de signer</h3>
      ${d.security.findings.map((x) => `<div class="rule warn" style="border-bottom:0">${ic("alert")}<span class="name">${esc(RULES[x.rule] || x.rule)}</span><div>${esc(x.message)}<div class="exp">${tok(x.evidence)}</div></div></div>`).join("")}</div>` : ""}
    ${sentinelLine(d.security.sentinel)}
    <div class="docgrid">
      <div class="viewer"><div class="bar"><button class="seg ${S.vmode === "pdf" ? "on" : ""}" data-vm="pdf">Original</button>
        <button class="seg ${S.vmode === "text" ? "on" : ""}" data-vm="text">Texte et preuves</button>
        <span class="spacer"></span><span class="${String(ext._source || "").startsWith("illisible") ? "tag red" : "faint"}">${esc(SRC[ext._source] || ext._source || "")}</span></div>
        ${S.vmode === "pdf" ? (d.is_image ? `<img src="/api/docs/${esc(d.id)}/file" alt="">` : `<iframe src="/api/docs/${esc(d.id)}/file#toolbar=0&view=FitH" title="Document original"></iframe>`)
          : `<pre class="txt" id="doctext">${highlight(text || "", f && f.quote)}</pre>`}
      </div>
      <div>
        <div class="ch">Champs extraits<span class="meta">cliquez une ligne pour voir sa source</span></div>
        <table class="t"><tr><th>Champ</th><th>Valeur</th><th class="r">Conf.</th><th>Source</th></tr>
        ${Object.entries(ext.fields || {}).filter(([, v]) => v && typeof v === "object").map(([k, v]) =>
          `<tr class="click ${S.field === k ? "sel" : ""}" data-field="${esc(k)}"><td><span class="sdot2 ${esc(v.status || "absent")}"></span>${esc(FIELD[k] || k.replaceAll("_", " "))}</td>
            <td class="mono" style="font-size:12px">${v.value == null ? '<span class="faint">—</span>' : tok(v.value)}</td>
            <td class="r num" style="font-size:12px">${v.confidence != null ? Math.round(v.confidence * 100) + "%" : ""}</td>
            <td>${v.value == null ? "" : v.evidence_verified ? '<span class="tag acc">Trouvé</span>' : '<span class="tag amb">Introuvable</span>'}</td></tr>`).join("")}
        </table>
        ${S.field ? explainHtml(D, d, S.field) : `<div class="faint" style="margin-top:8px">Cliquez un champ pour voir sa source, son recalcul et les contrôles qui l’ont vérifié</div>`}
        ${(ext.lines || []).length ? `<div class="ch" style="margin-top:24px">Lignes</div><table class="t"><tr><th>Désignation</th><th class="r">Qté</th><th class="r">PU HT</th><th class="r">Montant HT</th></tr>
          ${ext.lines.map((l) => `<tr><td>${esc(l.description)}</td><td class="r num">${esc(l.quantity)}</td><td class="r num">${esc(l.unit_price_ht)}</td><td class="r num">${esc(l.amount_ht)}</td></tr>`).join("")}</table>` : ""}
        ${(ext.sales_rows || []).length ? `<div class="ch" style="margin-top:24px">Ventes par taux de TVA</div><table class="t"><tr><th>Taux</th><th class="r">Base HT</th><th class="r">TVA</th></tr>
          ${ext.sales_rows.map((l) => `<tr><td class="num">${esc(l.vat_rate)}</td><td class="r num">${esc(l.base_ht)}</td><td class="r num">${esc(l.vat_amount)}</td></tr>`).join("")}</table>` : ""}
        <div class="faint mono" style="margin-top:16px">sha256 ${esc(d.sha256.slice(0, 16))} · ${esc((ext._engine || "").replace(/\s*\(.*\)$/, ""))}</div>
      </div></div>`;
}
function sentinelLine(s) {
  if (!s) return "";
  const V = { clean: ["Aucune instruction visant l’IA", "acc"], suspicious: ["Suspect", "amb"], injection: ["Injection", "red"],
    compromised: ["Sentinelle manipulée, canari divulgué", "red"], unreadable: ["Pas de verdict exploitable", "amb"],
    suspicious_unverified: ["Alerte non étayée par le texte, ignorée", ""], injection_unverified: ["Alerte non étayée par le texte, ignorée", ""],
    not_run: ["Non exécutée, modèle hors ligne", ""] };
  const [l, c] = V[s.verdict] || [s.verdict, ""];
  return `<div class="faint" style="display:flex;align-items:center;gap:8px;margin:-4px 0 16px">${ic("shield")}Sentinelle de sécurité${s.model ? ` · <span class="mono">${esc(s.model)}</span>` : ""}
    <span class="tag ${c}">${esc(l)}</span>${s.reason && s.verdict !== "clean" ? `<span>${esc(s.reason)}</span>` : ""}</div>`;
}
function highlight(text, quote) {
  if (!quote) return tok(text);
  let i = text.indexOf(quote);
  if (i < 0) i = text.toLowerCase().indexOf(quote.toLowerCase());
  if (i < 0) return tok(text);
  return tok(text.slice(0, i)) + `<mark id="hl">${tok(text.slice(i, i + quote.length))}</mark><span class="tick">${ic("check")}</span>` + tok(text.slice(i + quote.length));
}
function bindDocs() {
  document.querySelectorAll("[data-doc]").forEach((b) => (b.onclick = () => { S.doc = b.dataset.doc; S.field = null; renderTab(); }));
  document.querySelectorAll("[data-vm]").forEach((b) => (b.onclick = () => { S.vmode = b.dataset.vm; renderTab(); }));
  document.querySelectorAll("[data-field]").forEach((r) => (r.onclick = () => { S.field = r.dataset.field; S.vmode = "text"; renderTab();
    const h = $("#hl"); if (h) h.scrollIntoView({ block: "center", behavior: "smooth" }); }));
}
async function tabPrivacy(D, el) {
  if (!S.privacy || S.privacy.summary.id !== D.summary.id) {
    el.innerHTML = `<div class="empty">Chargement</div>`;
    [S.privacy, S.privScore] = await Promise.all([api(`/api/cases/${D.summary.id}?reveal=1`), api(`/api/cases/${D.summary.id}/privacy-check`)]);
  }
  const sc = S.privScore;
  const Pv = S.privacy, docs = Pv.documents;
  const di = S.privDoc && docs.find((d) => d.id === S.privDoc) ? S.privDoc : "__req";
  const left = di === "__req" ? Pv.request_raw : docs.find((d) => d.id === di).raw_text;
  const right = di === "__req" ? D.request_masked : D.documents.find((d) => d.id === di).masked_text;
  const n = ((right || "").match(/\[(ORG|PERSON|MF|EMAIL|PHONE|RIB|IBAN|ADDR)_\d+\]/g) || []).length;
  el.innerHTML = `${sc ? `<div class="scorecard ${sc.score === sc.total ? "ok" : "bad"}">
      <div class="sch">${ic(sc.score === sc.total ? "shield" : "shieldAlert")}<b>Bilan de confidentialité</b><span class="num">${sc.score} / ${sc.total}</span>
        <span class="faint">vérifié sur le texte réellement envoyé au modèle, pas déclaré</span></div>
      <div class="scgrid">${sc.checks.map((c) => `<div class="${c.ok ? "pass" : "fail"}">${ic(c.ok ? "check" : "x")}<div><div style="font-weight:500">${esc(c.label)}</div><div class="faint">${esc(c.detail)}</div></div></div>`).join("")}</div></div>` : ""}
    <div class="muted" style="margin-bottom:16px;max-width:720px">${S.status && S.status.local ? "Le modèle tourne sur cet ordinateur : les documents ne quittent jamais le cabinet. " : ""}Avant tout appel au modèle, noms, matricules fiscaux, coordonnées bancaires, téléphones et e-mails sont remplacés par des jetons. La table de correspondance reste dans le stockage local du cabinet</div>
    <div class="doctabs"><button class="doctab ${di === "__req" ? "sel" : ""}" data-pd="__req">${ic("mail")}Message du client</button>
      ${docs.map((d) => `<button class="doctab ${di === d.id ? "sel" : ""}" data-pd="${esc(d.id)}">${ic("file")}${esc(d.filename)}</button>`).join("")}</div>
    <div class="cmp"><div><h4>${ic("lock")}Original, conservé au cabinet</h4><pre class="txt">${esc(left || "")}</pre></div>
      <div><h4>${ic("send")}Exactement ce que reçoit le modèle<span class="tag acc" style="margin-left:auto">${n} identifiants masqués</span></h4><pre class="txt">${tok(right || "")}</pre></div></div>`;
  el.querySelectorAll("[data-pd]").forEach((b) => (b.onclick = () => { S.privDoc = b.dataset.pd; tabPrivacy(D, el); }));
}
function tabChecker(D) {
  const ch = D.checks || {};
  if (!ch.doc_checks) return `<div class="empty">Le contrôleur n’a pas encore tourné</div>`;
  const out = [`<div class="muted" style="margin-bottom:20px;max-width:720px">Le préparateur rédige. Le contrôleur recalcule chaque montant dans le code et tente de réfuter le projet. Il n’approuve jamais rien : il vous remonte les cas</div>`];
  for (const d of D.documents) {
    const rs = ch.doc_checks[d.id];
    if (!rs) continue;
    const bad = rs.filter((r) => r.status !== "pass");
    const hasFail = rs.some((r) => r.status === "fail" || r.status === "abstain");
    out.push(`<div class="dh"><span class="sdot2 ${hasFail ? "abstained" : "extracted"}"></span>${esc(d.filename)}<span class="faint" style="font-weight:400">${rs.length - bad.length} réussis · ${bad.length} signalés</span></div>`);
    for (const r of rs) {
      if (r.status === "pass" && !S.showPass) continue;
      const icon = { pass: "check", fail: "x", warn: "alert", abstain: "help", info: "info" }[r.status] || "info";
      out.push(`<div class="rule ${r.status}">${ic(icon)}<span class="name">${esc(RULES[r.rule] || r.rule)}</span><div>${fmtMsg(r.message)}
        ${r.expected ? `<div class="exp">recalculé <b>${money(r.expected)}</b> · le document indique <s>${money(r.found)}</s></div>` : ""}</div></div>`);
    }
  }
  for (const d of D.documents.filter((x) => x.quarantined)) out.push(`<div class="dh" style="color:var(--red)">${ic("shieldAlert")}${esc(d.filename)}<span class="faint" style="font-weight:400">en quarantaine, non traité</span></div>`);
  out.push(`<div style="margin-top:16px"><button class="btn sm" id="showpass">${S.showPass ? "Masquer" : "Afficher"} les contrôles réussis</button></div>`);
  if ((ch.compare || []).length) out.push(`<div class="ch" style="margin-top:32px">Préparateur contre contrôleur</div><table class="t"><tr><th>Montant</th><th class="r">Préparateur, modèle</th><th class="r">Contrôleur, code</th><th></th></tr>
    ${ch.compare.map((c) => `<tr><td>${esc(c.item)}</td><td class="r num">${money(c.preparer)}</td><td class="r num">${money(c.checker)}</td><td>${c.agree ? '<span class="tag acc">D’accord</span>' : '<span class="tag red">Désaccord</span>'}</td></tr>`).join("")}</table>`);
  const cr = ch.critic || {};
  out.push(`<div class="ch" style="margin-top:32px">Passe de réfutation<span class="meta">${cr._model ? `<span class="mono">${esc(cr._model)}</span> · ` : ""}${esc(cr.verdict === "not_run" ? "nécessite le modèle" : ({ no_objection: "aucune objection", objections: "objections" }[cr.verdict] || cr.verdict || "—"))}</span></div>`);
  out.push((cr.issues || []).map((i) => `<div class="rule ${i.severity === "high" ? "fail" : "warn"}">${ic(i.severity === "high" ? "x" : "alert")}<span class="name">${esc(i.target)} · ${esc(i.severity)}</span><div>${tok(i.message)}</div></div>`).join("") ||
    `<div class="faint">${cr.verdict === "not_run" ? "Le modèle est hors ligne. Les contrôles déterministes ci-dessus ont tourné" : "Aucune objection"}</div>`);
  if (D.draft && D.draft.revised_after) out.push(`<div class="note acc"><h3>${ic("reset")}Le préparateur a révisé son projet</h3><div class="muted">Après ${D.draft.revised_after} constat${D.draft.revised_after === 1 ? "" : "s"} du contrôleur</div></div>`);
  return out.join("");
}
/* review council: three seats vote independently, review each other anonymously, the chair writes a memo */
const VOTE = { sign: ["Signer", "acc"], sign_after_changes: ["Signer après corrections", "amb"], do_not_sign: ["Ne pas signer", "red"], abstain: ["S’abstient", ""] };
const vote = (v) => { const [l, c] = VOTE[v] || [v, ""]; return `<span class="tag ${c}">${esc(l)}</span>`; };
function councilLine(cn) {
  if (!cn) return "";
  const t = cn.tally, n = Object.values(t.counts || {}).reduce((a, b) => a + b, 0);
  if (t.outcome === "split") return "Conseil partagé";
  if (t.outcome === "no_quorum") return "Le conseil s’abstient";
  const d = (t.dissent || []).length;
  return `Conseil ${t.outcome === "unanimous" ? "unanime" : `${t.counts[t.recommendation]} sur ${n}`} : ${(VOTE[t.recommendation] || [""])[0].toLowerCase()}${d ? ` · ${d} dissidence` : ""}`;
}
function tabCouncil(D) {
  const cn = (D.checks || {}).council;
  if (!cn) return `<div class="empty">Le conseil se réunit quand le projet est prêt</div>`;
  const t = cn.tally, names = Object.fromEntries(cn.members.map((m) => [m.seat, m.name]));
  const order = ["sign", "sign_after_changes", "do_not_sign"].filter((v) => t.counts[v]);
  return `${councilArt(cn)}<div class="muted" style="margin-bottom:20px;max-width:760px">Trois réviseurs lisent le même dossier masqué, chacun sous un angle, sans voir le vote des autres${cn.models.length > 1 ? `. Les sièges tournent sur des modèles différents : ils n’ont pas les mêmes angles morts` : ""}. Le conseil conseille. Vous seul signez</div>
    <div class="council">${cn.members.map((m) => `
      <div class="seat ${m.final === "do_not_sign" ? "against" : ""}">
        <div class="sh"><b>${esc(m.name)}</b>${vote(m.final)}</div>
        <div class="mono faint">${m.model ? esc(m.model) : "moteur de règles"}${m.confidence != null ? ` · ${Math.round(m.confidence * 100)}%` : ""}</div>
        ${m.peer && m.peer.changed ? `<div class="faint" style="margin-top:8px">Avis initial : ${esc((VOTE[m.first] || [m.first])[0].toLowerCase())}, modifié après la revue par les pairs</div>` : ""}
        <p>${tok(m.key_point || "")}</p>
        ${(m.objections || []).length ? `<ul>${m.objections.map((o) => `<li class="${o.severity === "high" ? "hi" : ""}">${tok(o.message)}</li>`).join("")}</ul>` : `<div class="faint">Aucune objection</div>`}
        ${m.peer ? `<div class="faint" style="margin-top:12px">Classement : ${m.peer.ranking.map((s) => esc(names[s] || s)).join(" › ")}${m.peer.reason ? `. ${tok(m.peer.reason)}` : ""}</div>` : ""}
      </div>`).join("")}</div>
    <div class="tally"><span class="faint">Décompte</span>${order.map((v) => `<span><span class="num">${t.counts[v]}</span> ${esc(VOTE[v][0].toLowerCase())}</span>`).join('<span class="sep">·</span>')}
      <span class="spacer"></span><b>${esc(councilLine(cn))}</b></div>
    <div class="memo"><div class="ch" style="margin-bottom:8px">Note du président<span class="meta">${cn.chair.engine === "llm" ? esc(cn.chair.model) : "moteur de règles"}</span></div>
      <div>${tok(cn.chair.memo)}</div>
      ${(cn.chair.must_check || []).length ? `<div class="faint" style="margin-top:12px">À vérifier avant de signer</div><ul>${cn.chair.must_check.map((x) => `<li>${tok(x)}</li>`).join("")}</ul>` : ""}</div>
    <div class="faint" style="margin-top:16px">${cn.peer_review === "ran" ? "Revue par les pairs effectuée : chaque réviseur a lu les avis des autres sous les noms A et B, sans savoir qui les avait écrits"
      : "La revue par les pairs exige au moins deux sièges sur un modèle. Hors ligne, chaque siège est un réviseur déterministe sur les résultats des règles"}</div>`;
}

/* moment 1: the VAT workpaper as a ledger sheet (in French, the firm's working language) */
function tabWorkpaper(D) {
  const w = D.workpaper;
  if (!w) return `<div class="empty">Pas de feuille de TVA pour cette demande${D.summary.status === "awaiting_documents" ? " pour l’instant. En attente des documents" : ""}</div>`;
  const sig = signEvent(D);
  const signed = sig && sig.action === "case_approved";
  const vatReturn = w.net_vat_payable != null;
  return `<div class="ledger">
    <div class="lh"><h3>${vatReturn ? "Déclaration de TVA" : "TVA déductible"} · ${esc(per(w.period))}</h3><span class="mono">${esc(D.summary.id)}</span></div>
    <table><tr><th>Pièce, fournisseur</th><th class="r">Base HT</th><th class="r">Taux</th><th class="r">TVA</th></tr>
      ${w.invoices.map((r) => `<tr class="${r.status === "disputed" ? "disputed" : ""}"><td><span class="fig">${esc(r.invoice_number)}</span><div class="faint">${tok(r.supplier || "")} · ${esc(r.file)}</div>
          ${r.status === "disputed" ? `<div class="inknote">${esc(r.issues.map((x) => RULES[x] || x).join(", "))} · facture rectificative à demander</div>` : ""}</td>
        <td class="r fig">${money(r.total_ht)}</td><td class="r fig">${esc(r.vat_rate)} %</td><td class="r fig">${money(r.vat_stated)}</td></tr>`).join("")}
      <tr class="sum"><td colspan="3">TVA déductible vérifiée</td><td class="r fig">${money(w.vat_deductible_verified)}</td></tr>
      ${w.vat_deductible_disputed !== "0.000" ? `<tr class="sum"><td colspan="3" style="color:var(--red)">Exclue en attente de rectification</td><td class="r fig" style="color:var(--red)">${money(w.vat_deductible_disputed)}</td></tr>` : ""}
      ${vatReturn ? `<tr class="sum"><td colspan="3">TVA collectée, état des ventes</td><td class="r fig">${money(w.vat_collected)}</td></tr>
      <tr class="net"><td colspan="3">${w.result === "VAT credit" ? "Crédit de TVA" : "TVA nette à payer"}, TND</td><td class="r fig">${money(w.net_vat_payable)}</td></tr>` : ""}
    </table>
    <div class="foot">${vatReturn ? `<span>Échéance <span class="mono">${ymd(w.deadline)}</span>, à confirmer selon le régime du client</span>` : "<span>Sans état des ventes, seule la TVA déductible est enregistrée</span>"}
      <span class="spacer"></span>${signed ? visa(sig.actor, sig.ts, sig.hash) : '<span class="faint">Non visé</span>'}</div>
  </div>
  ${integrityHtml(D)}
  ${nextActionsHtml(D, w)}
  ${(D.draft.accountant_notes || []).length ? `<div class="ch" style="margin-top:24px">Notes du préparateur</div><ul style="margin:0;padding-left:18px;color:var(--ink2)">${D.draft.accountant_notes.map((n) => `<li dir="auto">${tok(n)}</li>`).join("")}</ul>` : ""}`;
}
/* the boundary: Vigil prepares, the accountant files. Tunisian obligations named, out-of-scope ones said so */
function nextActionsHtml(D, w) {
  const signed = ["approved", "exported"].includes(D.summary.status);
  const items = [
    [signed ? "ok" : "todo", "Signer la feuille de TVA", signed ? "Fait : version verrouillée ci-dessus" : "Centre d’approbation ou panneau Décision"],
    ["todo", "Déposer la déclaration mensuelle de TVA", `En ligne, par le comptable${w && w.deadline ? `, avant le ${ymd(w.deadline)}` : ""} (à confirmer selon le régime du client). Vigil ne dépose rien`],
    ["check", "Retenues à la source", "Si des paiements fournisseurs en supportent, certificats à établir sur la plateforme TEJ. Non préparé par Vigil"],
    ["check", "Factures électroniques El Fatoora", "Vérifier si les fournisseurs relèvent de la facturation électronique (TTN, format TEIF). Vigil lit les PDF et les photos, pas encore le TEIF"],
    ["out", "Déclaration CNSS trimestrielle", "Hors périmètre de ce dossier : Vigil ne prépare pas la paie"],
  ];
  const ICN = { ok: "check", todo: "send", check: "info", out: "x" };
  return `<div class="nextacts"><div class="ch" style="margin-bottom:8px">Prochaines actions du comptable<span class="meta">Vigil prépare et vérifie, il ne dépose, ne paie et ne déclare rien</span></div>
    ${items.map(([k, t, d]) => `<div class="na ${k}">${ic(ICN[k])}<div><div style="font-weight:500">${esc(t)}</div><div class="faint">${esc(d)}</div></div></div>`).join("")}</div>`;
}

/* signed version: the workpaper's fingerprint at signature vs the database now */
function integrityHtml(D) {
  const g = D.integrity;
  if (!g) return `<div class="lock"><span>${ic("lock")}</span><div><b>Version de travail</b><div class="faint">À la signature, Vigil fige cette feuille sous une empreinte SHA-256. Toute modification ultérieure sera visible</div></div></div>`;
  if (!g.signed_sha256) return `<div class="lock"><span>${ic("lock")}</span><div><b>Signée avant l’enregistrement des empreintes</b></div></div>`;
  return `<div class="lock ${g.match ? "ok" : "bad"}"><span>${ic(g.match ? "lock" : "alert")}</span><div>
      <b>${g.match ? `Version ${g.version} signée et verrouillée` : "Modifiée après la signature"}</b>
      <div class="faint">${g.match ? `Identique à la version signée par ${esc(g.signed_by)} le ${fmtD(g.signed_at)} à ${fmtT(g.signed_at)}`
        : "Le contenu actuel ne correspond plus à la version signée. Une modification doit passer par une nouvelle version et une nouvelle signature"}</div>
      <div class="mono faint" style="font-size:12px;margin-top:4px">signée ${esc(g.signed_sha256.slice(0, 16))}${g.match ? "" : ` · actuelle <span style="color:var(--red)">${esc((g.current_sha256 || "").slice(0, 16))}</span>`}</div></div>
    ${g.match ? `<button class="btn sm danger" id="tamper-wp" title="Démonstration : modifie la TVA nette directement dans la base, comme pourrait le faire un initié">Test : modifier un montant</button>` : ""}</div>`;
}

/* "explain this number": source, calculation in code, the rules that checked it, and how it is routed */
const famt = (v) => { if (v == null || v === "") return null; const n = Number(String(v).replace(/[\s  %]/g, "").replace(/TND|DT/gi, "").replace(/,(\d{1,3})$/, ".$1").replace(/,/g, "")); return isFinite(n) ? n : null; };
const STATUS_FIELD = { extracted: ["Préparé automatiquement", "acc", "Source trouvée mot pour mot et confiance suffisante"],
  needs_review: ["Revue du comptable requise", "amb", "Confiance sous le seuil ou citation introuvable"],
  abstained: ["L’agent s’abstient", "red", "Valeur trop incertaine : l’agent ne propose rien, le comptable décide"],
  absent: ["Absent du document", "", "Champ facultatif non trouvé"] };
function explainHtml(D, d, k) {
  const ext = d.extraction || {}, f = (ext.fields || {})[k];
  if (!f) return "";
  const v = (n) => famt((ext.fields[n] || {}).value);
  const ht = v("total_ht"), rate = v("vat_rate"), vat = v("vat_amount"), ttc = v("total_ttc"), stamp = v("stamp_duty") || 0, fodec = v("fodec") || 0;
  let calc = "";
  if (k === "vat_amount" && ht != null && rate != null) {
    const e = Math.round((ht + fodec) * rate * 10) / 1000;
    calc = `${money(ht + fodec)} × ${rate} % = <b>${money(e)}</b>${vat != null ? ` · le document indique ${money(vat)} ${Math.abs(e - vat) < 0.01 ? "✓" : `<span style="color:var(--red)">≠</span>`}` : ""}`;
  } else if (k === "total_ttc" && ht != null && vat != null) {
    const e = ht + fodec + vat + stamp;
    calc = `HT ${money(ht)}${fodec ? ` + FODEC ${money(fodec)}` : ""} + TVA ${money(vat)} + timbre ${money(stamp)} = <b>${money(e)}</b>${ttc != null ? ` · le document indique ${money(ttc)} ${Math.abs(e - ttc) < 0.01 ? "✓" : `<span style="color:var(--red)">≠</span>`}` : ""}`;
  } else if (k === "total_ht" && (ext.lines || []).length) {
    const s = ext.lines.reduce((a, l) => a + (famt(l.amount_ht) || 0), 0);
    calc = `Somme des ${ext.lines.length} lignes = <b>${money(s)}</b>${ht != null ? ` · le document indique ${money(ht)} ${Math.abs(s - ht) < 0.01 ? "✓" : `<span style="color:var(--red)">≠</span>`}` : ""}`;
  } else if (k === "vat_rate" && rate != null) {
    calc = `Taux tunisiens valides : 7, 13 et 19 % · ${rate} % ${[7, 13, 19].includes(rate) ? "✓" : `<span style="color:var(--red)">non valide</span>`}`;
  }
  const rs = (((D.checks || {}).doc_checks || {})[d.id] || []).filter((r) => r.field === k);
  const [sl, sc, sd] = STATUS_FIELD[f.status] || [f.status || "—", "", ""];
  return `<div class="explain"><div class="ch" style="margin-bottom:8px">Expliquer ce chiffre · ${esc(FIELD[k] || k)}</div>
    <figure class="evfig"><img class="evimg" alt="" src="/api/docs/${esc(d.id)}/evidence?field=${encodeURIComponent(k)}" onerror="this.parentNode.remove()"><figcaption class="faint">Sur la facture d’origine, zone retrouvée par Vigil</figcaption></figure>
    <dl class="kvs">
      <dt>Valeur extraite</dt><dd class="mono">${f.value == null ? "—" : tok(String(f.value))}</dd>
      <dt>Source</dt><dd>${f.quote ? `« ${tok(f.quote)} » ${f.evidence_verified ? `<span class="tag acc">retrouvée dans le document</span>` : `<span class="tag amb">introuvable</span>`}` : "—"}</dd>
      <dt>Confiance du modèle</dt><dd>${f.confidence != null ? Math.round(f.confidence * 100) + " %" : "—"}${f.confidence_note ? ` · <span class="faint">identifiant masqué, copié mot pour mot</span>` : ""}</dd>
      ${calc ? `<dt>Recalcul dans le code</dt><dd class="num">${calc}</dd>` : ""}
      ${rs.length ? `<dt>Contrôles</dt><dd>${rs.map((r) => `<div>${ic(r.status === "pass" ? "check" : r.status === "info" ? "info" : "x")} ${esc(RULES[r.rule] || r.rule)} : ${esc(r.message)}</div>`).join("")}</dd>` : ""}
      <dt>Traitement</dt><dd><span class="tag ${sc}">${esc(sl)}</span> <span class="faint">${esc(sd)}</span></dd>
    </dl></div>`;
}

const SRC = { "pdf-text": "PDF natif, texte lu directement",
  "photo-vision": "Photo nettoyée puis lue par le modèle de vision local", "scan-vision": "PDF scanné, pages lues par le modèle de vision local",
  "photo-ocr": "Photo nettoyée puis lue par l’OCR local", "scan-ocr": "PDF scanné, pages lues par l’OCR local" };
function tabTrail(D) {
  return `<table class="t"><tr><th>Heure</th><th>Action</th><th>Par</th><th>Empreinte</th></tr>
    ${D.events.map((e) => `<tr><td class="mono" style="font-size:12px">${fmtT(e.ts)}</td>
      <td style="${e.action === "security_event" ? "color:var(--red)" : ""}">${esc(act(e.action))}<div class="faint mono" style="word-break:break-all">${tok(JSON.stringify(e.details)).slice(0, 600)}</div></td>
      <td>${SIGN_ACTIONS.includes(e.action) ? visa(e.actor, e.ts) : `<span class="faint">${esc(e.actor)}</span>`}</td>
      <td class="hash">${esc(e.hash.slice(0, 10))}<br>← ${esc(e.prev_hash.slice(0, 10))}</td></tr>`).join("")}</table>`;
}

/* ------------------------------------------------------------------ decision */
function decisionHtml(D, sig) {
  const st = D.summary.status;
  if (D.run.running || st === "received") return `<div class="card pad"><div class="ch">Décision</div><div class="muted">L’agent prépare le dossier</div></div>`;
  if (st === "awaiting_documents") return `<div class="card pad"><div class="ch">Décision</div><div class="muted">En attente des documents du client. La feuille de TVA sera préparée dès leur arrivée</div></div>`;
  const pending = st === "pending_review", approved = st === "approved" || st === "exported";
  return `<div class="card pad"><div class="ch">Décision</div>
    <div class="risk"><div style="display:flex;align-items:center;gap:8px">${tier(D.tier)}<span style="font-weight:500">${D.tier >= 3 ? "Risque élevé, justification écrite obligatoire" : "Signature obligatoire"}</span></div>
      <ul>${D.tier_reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
      ${(D.checks || {}).council ? `<button class="councilbtn" id="tocouncil">${esc(councilLine(D.checks.council))}</button>` : ""}</div>
    <label class="lbl">Réponse au client, telle qu’elle sera envoyée</label>
    <textarea class="in" id="reply" rows="9" dir="auto" ${pending ? "" : "disabled"}>${esc(D.reply || "")}</textarea>
    ${(D.draft && D.draft.reply_guard && st !== "rejected") ? `<div class="faint" style="margin-top:8px;display:flex;gap:8px">${ic("shield")}<span>La réponse rédigée par l’IA a été remplacée par la réponse type, construite sur les chiffres vérifiés. Motif : ${esc(D.draft.reply_guard.join(" ; "))}</span></div>` : ""}
    <label class="lbl">Justification${D.tier >= 3 ? "" : ", facultative"}</label>
    <textarea class="in" id="rationale" rows="2" ${pending ? "" : "disabled"} placeholder="Ce que vous avez vérifié et pourquoi vous décidez">${esc(D.rationale || "")}</textarea>
    ${pending ? `<div class="two"><button class="btn primary" id="approve">${ic("check")}Approuver et signer</button><button class="btn danger" id="reject">${ic("x")}Rejeter</button></div>`
      : `<div class="signed">${sig ? visa(sig.actor, sig.ts, sig.hash) : ""}<span>${st === "rejected" ? "Rejeté" : "Signé"} par ${esc(D.reviewer)} à <span class="mono">${fmtT(D.decided_at)}</span></span></div>`}
    <div class="two"><button class="btn" id="send" ${approved || st === "rejected" ? "" : "disabled"}>${ic(approved || st === "rejected" ? "send" : "lock")}${st === "rejected" ? "Envoyer le refus au client" : "Envoyer la réponse"}</button>
      <button class="btn" id="export" ${approved ? "" : "disabled"}>${ic(approved ? "package" : "lock")}Exporter</button></div>
    ${approved ? `<button class="btn sm block" style="margin-top:8px" id="export-csv">${ic("download")}Exporter en CSV (Excel)</button>`
        + (D.exported_csv ? `<a class="btn sm block" style="margin-top:8px" href="/api/cases/${esc(D.summary.id)}/export-file?fmt=csv">${ic("download")}Télécharger le CSV</a>` : "")
        + (D.exported ? `<a class="btn sm block" style="margin-top:8px" href="/api/cases/${esc(D.summary.id)}/export-file">${ic("download")}Télécharger le dossier exporté</a>` : "")
      : st === "rejected" ? `<div class="faint" style="margin-top:8px">Dossier rejeté : aucun export. Le client reçoit le refus motivé et peut renvoyer des pièces</div>`
      : `<div class="lock">${ic("lock")}Verrouillé jusqu’à la signature d’un comptable. Le serveur l’impose aussi</div>`}
  </div>`;
}
function bindDecision(D) {
  const id = D.summary.id;
  const act = async (fn, ok) => { try { await fn(); toast(ok); await refreshCases(); updateList(); await loadCase(S.sel); renderCase(); } catch (e) { toast(esc(e.message), true); } };
  const tc = $("#tocouncil");
  if (tc) tc.onclick = () => { S.tab = "council"; renderCase(); };
  const a = $("#approve"), r = $("#reject"), s = $("#send"), x = $("#export");
  if (a) a.onclick = () => act(() => api(`/api/cases/${id}/decide`, { json: { reviewer: reviewer(), decision: "approved", rationale: $("#rationale").value, reply: $("#reply").value } }), "Signé et enregistré dans le journal d’audit");
  // a refusal: if the reply box still holds the approval draft, send nothing and the server writes the motivated refusal
  if (r) r.onclick = () => act(() => api(`/api/cases/${id}/decide`, { json: { reviewer: reviewer(), decision: "rejected", rationale: $("#rationale").value,
    reply: $("#reply").value.trim() === (D.reply || "").trim() ? "" : $("#reply").value } }), "Dossier rejeté. Le refus motivé est prêt à être envoyé au client");
  if (s) s.onclick = () => act(() => api(`/api/cases/${id}/send`, { json: { reviewer: reviewer() } }), "Réponse envoyée sur l’espace client");
  if (x) x.onclick = () => act(() => api(`/api/cases/${id}/export`, { json: { reviewer: reviewer() } }), "Dossier exporté. Export simulé, rien n’est déposé");
  const xc = $("#export-csv");
  if (xc) xc.onclick = () => act(() => api(`/api/cases/${id}/export-csv`, { json: { reviewer: reviewer() } }), "CSV prêt : une ligne par facture, fournisseurs sous jetons");
}

/* ------------------------------------------------------------------ supporting documents and the client conversation */
const CHK = { received: ["check", "acc", "Reçue"], missing: ["x", "red", "Manquante"], quarantined: ["alert", "red", "En quarantaine"], reading: ["clock", "", "En cours de lecture"] };
function checklistHtml(k) {
  if (!k || !k.items.length) return "";
  return `<div class="chk"><div class="chkh"><b>Pièces justificatives</b>${k.required ? `<span class="faint">${k.complete} sur ${k.required} pièce(s) requise(s)</span>` : `<span class="faint">aucune pièce exigée pour ce type de demande</span>`}</div>
    <div class="chkl">${k.items.map((i) => { const [icn, cls, lab] = CHK[i.status] || ["info", "", i.status];
      return `<div class="ci ${i.status}">${ic(icn)}<div><div>${esc(i.label)}${i.required ? "" : ` <span class="faint">(reçue en plus)</span>`}</div>
        <div class="faint" style="font-size:12px">${i.files.length ? i.files.map((f) => esc(f.name) + (f.quarantined ? ` <span style="color:var(--red)">(quarantaine)</span>` : "")).join(", ") : "Pas encore reçue"}</div></div><span class="tag ${cls}">${esc(lab)}</span></div>`; }).join("")}</div></div>`;
}
const MSGK = { client_reply: "Réponse du cabinet", decision_rejected: "Refus motivé", document_request: "Pièces demandées", accountant_message: "Message du comptable" };
function threadHtml(D) {
  const th = D.thread || [], open = th.filter((m) => m.from === "client" && !m.answered).length;
  return `<div class="card pad"><div class="ch">Échanges avec le client${open ? `<span class="tag amb">${open} question(s) en attente</span>` : `<span class="meta">${th.length} message(s)</span>`}</div>
    <div class="thread">${th.length ? th.map((m) => `<div class="tm ${m.from}"><div class="tmh">${m.from === "client" ? "Client" : esc(MSGK[m.kind] || "Cabinet")}<span class="faint mono">${fmtT(m.at)}</span>${m.from === "firm" ? visa(m.by, m.at) : ""}</div><div dir="auto">${esc(m.body)}</div></div>`).join("")
      : `<div class="faint">Aucun échange pour l’instant. Le client peut écrire depuis son espace</div>`}</div>
    <textarea class="in" id="tm-body" rows="3" dir="auto" placeholder="Répondre au client" style="margin-top:12px"></textarea>
    <button class="btn sm" id="tm-send" style="margin-top:8px">${ic("send")}Signer et envoyer</button>
    <div class="faint" style="margin-top:6px;font-size:12px">Envoyé à votre nom et inscrit au journal d’audit</div></div>`;
}
function bindThread(D) {
  const b = $("#tm-send");
  if (b) b.onclick = async () => {
    try { await api(`/api/cases/${D.summary.id}/message`, { json: { reviewer: reviewer(), body: $("#tm-body").value } });
      toast("Message signé et envoyé sur l’espace client"); await loadCase(S.sel); renderCase(); }
    catch (e) { toast(esc(e.message), true); }
  };
}

/* ------------------------------------------------------------------ ask Vigil */
function chatHtml(D) {
  const h = S.chats[D.summary.id] || [];
  return `<div class="card pad"><div class="ch">Demander à Vigil</div>
    <div class="chat"><div class="msgs" id="msgs">${msgsHtml(h) || `<div class="faint">Demandez pourquoi un point est signalé, ou un résumé, en français, arabe ou anglais</div>`}</div>
    <div class="sugs">${["Pourquoi ce dossier est-il signalé ?", "Explique l'erreur de TVA", "Que manque-t-il encore ?", "لخص الملف"].map((s) => `<button class="sug" dir="auto">${esc(s)}</button>`).join("")}</div>
    <div class="chatin"><input class="in" id="ask" placeholder="Posez une question" dir="auto"><button class="btn primary" id="askbtn">Demander</button></div></div></div>`;
}
const msgsHtml = (h) => h.map((m) => `<div class="msg ${m.role === "user" ? "u" : "a"}">${m.pending ? '<span class="spin"></span>' : esc(m.content)}${m.engine ? `<span class="eng">${esc(m.engine)}</span>` : ""}</div>`).join("");
function bindChat(D) {
  const id = D.summary.id;
  const send = async (q) => {
    if (!q.trim()) return;
    const h = (S.chats[id] = S.chats[id] || []);
    h.push({ role: "user", content: q });
    h.push({ role: "assistant", content: "", pending: true });
    redrawChat(D);
    try {
      const r = await api(`/api/cases/${id}/ask`, { json: { question: q, history: h.filter((m) => !m.pending).slice(0, -1) } });
      h.pop(); h.push({ role: "assistant", content: r.answer, engine: r.engine === "llm" ? "Modèle local" : "Moteur de règles" });
    } catch (e) { h.pop(); h.push({ role: "assistant", content: "Erreur : " + e.message }); }
    redrawChat(D);
  };
  $("#askbtn").onclick = () => { const v = $("#ask").value; $("#ask").value = ""; send(v); };
  $("#ask").onkeydown = (e) => { if (e.key === "Enter") $("#askbtn").click(); };
  document.querySelectorAll(".sug").forEach((b) => (b.onclick = () => send(b.textContent)));
}
function redrawChat(D) {
  const el = $("#msgs");
  el.innerHTML = msgsHtml(S.chats[D.summary.id] || []);
  el.scrollTop = el.scrollHeight;
}

/* ------------------------------------------------------------------ audit */
let verifyResult = null;
async function renderAudit() {
  setTitle("Journal d’audit", "En ajout seul. L’empreinte SHA-256 de chaque enregistrement couvre la précédente : toute modification ultérieure casse la chaîne",
    `<button class="btn primary" id="verify">${ic("shield")}Vérifier la chaîne</button>`);
  const [evs, sec0] = await Promise.all([api(`/api/audit?reveal=${S.reveal ? 1 : 0}`), api("/api/security").catch(() => [])]);
  const sec = evs.filter((e) => e.action === "security_event");
  $("#view").innerHTML = `
    ${verifyResult ? `<div class="verify ${verifyResult.ok ? "ok" : "bad"}" style="margin-bottom:16px">${ic(verifyResult.ok ? "check" : "x")}${verifyResult.ok ? `Valide. ${verifyResult.n} enregistrements, chaîne intacte et conforme à l’ancre locale (pas une ancre externe)` : verifyResult.bad_id === "anchor" ? `Invalide : écart avec l’ancre locale. Des enregistrements récents ont été supprimés (${verifyResult.n} présents)` : `Invalide. L’enregistrement ${verifyResult.bad_id} a été modifié après son écriture`}</div>` : ""}
    <div class="grid cols-a">
      <div class="card pad"><div class="ch">Enregistrements<span class="meta">${evs.length}</span></div>
        <table class="t"><tr><th>#</th><th>Heure</th><th>Par</th><th>Action</th><th>Dossier</th><th>Empreinte</th></tr>
        ${evs.slice(0, 150).map((e) => `<tr><td class="num" style="font-size:12px">${e.id}</td><td class="mono" style="font-size:12px">${fmtT(e.ts)}</td>
          <td>${SIGN_ACTIONS.includes(e.action) ? visa(e.actor, e.ts) : `<span class="faint">${esc(e.actor)}</span>`}</td>
          <td style="${e.action === "security_event" ? "color:var(--red)" : ""}">${esc(act(e.action))}</td><td class="mono" style="font-size:12px;white-space:nowrap">${esc(e.case_id || "")}</td>
          <td class="hash">${esc(e.hash.slice(0, 12))}</td></tr>`).join("")}</table></div>
      <div class="stack">
        <div class="card pad"><div class="ch">Contrôles de sécurité<span class="meta">${sec0.filter((c) => c.status === "ok").length} sur ${sec0.length} conformes</span></div>
          ${sec0.map((c) => `<div class="rule ${c.status === "ok" ? "pass" : c.status === "fail" ? "fail" : "warn"}" style="grid-template-columns:16px minmax(0,1fr)">${ic(c.status === "ok" ? "check" : c.status === "fail" ? "x" : "alert")}
            <div><div style="font-weight:500">${esc(c.label)}</div><div class="faint" style="overflow-wrap:anywhere">${esc(c.detail)}</div></div></div>`).join("")}</div>
        <div class="card pad"><div class="ch">Événements de sécurité<span class="meta">${sec.length}</span></div>
          ${sec.length ? sec.map((e) => `<div class="rule fail">${ic("shieldAlert")}<span class="name mono">${esc(e.case_id)}</span><div class="mono" style="font-size:12px;overflow-wrap:anywhere;min-width:0">${tok(JSON.stringify(e.details))}</div></div>`).join("") : `<div class="faint">Aucun</div>`}</div>
        <div class="card pad"><div class="ch">Test de falsification</div>
          <div class="muted" style="margin-bottom:12px">Modifie directement un ancien enregistrement dans la base, en contournant Vigil, comme pourrait le faire un initié. Vérifiez ensuite la chaîne</div>
          <select class="in" id="tamper-id">
            ${evs.filter((e) => e.action.startsWith("case_") || e.action === "draft_checked").concat(evs.slice(0, 5)).map((e) => `<option value="${e.id}">#${e.id} · ${esc(act(e.action))} · ${esc(e.case_id || "")}</option>`).join("")}</select>
          <button class="btn danger" id="tamper" style="margin-top:12px">Altérer cet enregistrement</button>
          <div class="faint" style="margin-top:12px">La chaîne prouve que les enregistrements n’ont pas été modifiés après coup. Elle ne prouve pas que les données d’origine étaient exactes</div></div>
      </div></div>`;
  $("#verify").onclick = async () => { verifyResult = await api("/api/audit/verify", { method: "POST" }); renderAudit(); };
  const t = $("#tamper");
  if (t) t.onclick = async () => { await api(`/api/audit/tamper/${$("#tamper-id").value}`, { method: "POST" }); verifyResult = null; toast("Enregistrement modifié dans la base. Vérifiez maintenant la chaîne"); renderAudit(); };
}

/* ------------------------------------------------------------------ evaluation */
async function renderEval() {
  setTitle("Évaluation", "30 factures synthétiques étiquetées, 18 correctes et 12 avec des erreurs introduites. Une évaluation de prototype, pas une promesse de précision en production",
    `<button class="btn primary" id="runeval">Lancer l’évaluation</button>`);
  const r = await api("/api/eval");
  $("#runeval").onclick = async () => { $("#runeval").disabled = true; $("#runeval").textContent = "En cours"; await api("/api/eval/run", { method: "POST" }); renderEval(); };
  if (!r) { $("#view").innerHTML = `<div class="card empty">Aucun résultat</div>`; return; }
  const off = r.summary["Checker OFF"], on = r.summary["Checker ON"], ex = r.summary["Extraction"];
  $("#view").innerHTML = `<div class="ab">
      <div class="card pad"><div class="muted">Extraction seule, sans contrôleur</div><div class="big" style="color:var(--ink3)">${esc(off["Seeded errors caught"])}</div>
        <div class="faint">erreurs détectées ·${esc(off["Clean invoices wrongly flagged"])} factures correctes signalées à tort</div></div>
      <div class="card pad"><div class="muted">Vigil avec le contrôleur</div><div class="big" style="color:var(--acc)">${esc(on["Seeded errors caught"])}</div>
        <div class="faint">erreurs détectées ·${esc(on["Clean invoices wrongly flagged"])} factures correctes signalées à tort</div></div></div>
    <div class="card totals" style="grid-template-columns:repeat(3,minmax(0,1fr));margin-top:16px">${Object.entries(ex).map(([k, v]) => tot(EXK[k] || k, v === "llm" ? "modèle local" : v, "")).join("")}</div>
    <div class="card pad" style="margin-top:16px"><div class="ch">Par document</div>
      <table class="t"><tr><th>Fichier</th><th>Erreur introduite</th><th>Alerte attendue</th><th>Sans contrôleur</th><th>Avec contrôleur</th><th>Alertes levées</th></tr>
      ${r.rows.map((x) => `<tr><td class="mono" style="font-size:12px">${esc(x.file)}</td><td>${esc(x["seeded error"].replaceAll("_", " "))}</td><td class="mono" style="font-size:12px">${esc(x.expected)}</td>
        <td>${mark(x["Checker OFF"])}</td><td>${mark(x["Checker ON"])}</td><td class="faint mono">${esc(x["flags raised (ON)"])}</td></tr>`).join("")}</table>
      <div class="faint" style="margin-top:16px">Nous avons conçu les erreurs introduites, et le contrôleur déterministe vise ces types d’erreur. Tous les chiffres sont rapportés, échecs compris</div></div>`;
}
const mark = (v) => (v === "✓" ? `<span class="tag acc">Détectée</span>` : v === "✗" ? `<span class="tag red">Manquée</span>` : `<span class="faint">—</span>`);

/* ------------------------------------------------------------------ model families */
const fam = (m) => {
  if (m === "human") return "human";
  if (!m) return "code";
  const b = m.split(":")[0].toLowerCase();
  return ["qwen", "llama", "gemma", "mistral"].find((f) => b.startsWith(f)) || "other";
};
const FAMNAME = { qwen: "qwen · Alibaba", llama: "llama · Meta", gemma: "gemma · Google", mistral: "mistral · Mistral AI", other: "autre modèle", code: "code, sans modèle", human: "humain" };
const chip = (m) => `<span class="chip fam-${fam(m)}">${m === "human" ? "humain" : m ? esc(m) : "code"}</span>`;
function roleModel(role) {
  const r = (S.settings?.roles || []).find((x) => x.role === role);
  if (!r) return S.status?.model || null;
  return r.used !== undefined ? r.used : r.installed ? r.model : S.status?.model || null;
}

/* the agent team, one column per agent, coloured by model family */
function agentsHtml() {
  const seats = (S.settings?.roles || []).filter((r) => r.role.startsWith("council:")).map((r) => r.used);
  const uniq = (xs) => [...new Set(xs)];
  const nodes = [
    ["Accueil", "Classe la demande, détecte la langue et la période", [roleModel("intake")]],
    ["Extraction", "Lit chaque document. Photos et scans : nettoyés puis lus par le modèle de vision", [roleModel("extractor"), (S.settings?.roles || []).find((r) => r.role === "vision")?.model].filter(Boolean)],
    ["Sentinelle", "Cherche les instructions visant l’IA dans chaque texte", [roleModel("sentinel")]],
    ["Règles", "Recalcule TVA et totaux, doublons, taux, périodes", [null]],
    ["Préparateur", "Rédige la feuille de TVA et la réponse au client", [roleModel("preparer")]],
    ["Contrôleur", "Recalcule en code, puis tente de réfuter le projet", [null, roleModel("checker")]],
    ["Conseil", "Trois sièges, revue anonyme, note du président", uniq(seats.length ? seats : [S.status?.model])],
    ["Comptable", "Seul à pouvoir signer, envoyer et exporter", ["human"]],
  ];
  const used = uniq(nodes.flatMap((n) => n[2]).map(fam));
  return `<div class="card pad" style="margin-top:16px"><div class="ch">L’équipe d’agents<span class="meta">qui fait quoi, sur quel modèle</span></div>
    <div class="agents">${nodes.map(([t, d, ms]) => `<div class="agent fam-${fam(ms[ms.length - 1])} ${ms[0] === "human" ? "human" : ""}">
      <b>${esc(t)}</b><div class="d">${esc(d)}</div>${uniq(ms).map((m) => (S.settings?.roles || []).some((r) => r.model === m && r.installed === false) ? `<span class="chip missing" title="ollama pull ${esc(m)}">${esc(m)} · à installer</span>` : chip(m)).join("")}</div>`).join("")}</div>
    <div class="famlegend">${used.map((f) => `<span class="chip fam-${f}">${esc(FAMNAME[f])}</span>`).join("")}
      <span class="faint" style="font-size:12px">${used.filter((f) => !["code", "human"].includes(f)).length >= 3 ? "Trois familles de modèles se surveillent : une erreur doit tromper des modèles différents pour passer" : "Deux familles de modèles se surveillent : une erreur doit tromper les deux pour passer"}</span></div></div>`;
}

/* the review council as a round table: seats coloured by their final vote, the chair in the middle, you below */
const VCOL = { sign: ["var(--acc)", "var(--acc-soft)"], sign_after_changes: ["var(--amb)", "var(--amb-soft)"], do_not_sign: ["var(--red)", "var(--red-soft)"], abstain: ["var(--ink3)", "var(--raised)"] };
function councilArt(cn) {
  const ms = cn.members || [], n = ms.length;
  const CX = 240, CY = 210;
  const pos = ms.map((_, i) => {
    if (n === 3) return [[62, 146], [240, 46], [418, 146]][i];
    const a = Math.PI + 0.35 + ((Math.PI - 0.7) * i) / Math.max(1, n - 1);
    return [CX + 180 * Math.cos(a), CY + 150 * Math.sin(a)];
  });
  const lines = [];
  for (let i = 0; i < n - 1; i++) {
    const [x1, y1] = pos[i], [x2, y2] = pos[i + 1];
    lines.push(`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" style="stroke:var(--ink3);stroke-dasharray:4 5;stroke-width:1.2"/>`);
  }
  const two = (name) => { const w = name.split(" "); return [w[0], w.slice(1).join(" ")]; };
  const seat = (m, [x, y]) => {
    const [c, soft] = VCOL[m.final] || VCOL.abstain;
    const label = (VOTE[m.final] || [m.final])[0];
    const [l1, l2] = two(m.name);
    return `<line x1="${x}" y1="${y}" x2="${CX}" y2="${CY}" style="stroke:var(--line2);stroke-width:1"/>
      <circle cx="${x}" cy="${y}" r="28" style="fill:${soft};stroke:${c};stroke-width:2"/>
      <text x="${x}" y="${y + 6}" text-anchor="middle" style="font-size:16px;font-weight:500;fill:${c}">${esc(initials(m.name))}</text>
      <text x="${x}" y="${y + 46}" text-anchor="middle" style="font-size:13px;font-weight:500">${esc(l1)}</text>
      <text x="${x}" y="${y + 61}" text-anchor="middle" style="font-size:13px;font-weight:500">${esc(l2)}</text>
      <text x="${x}" y="${y + 77}" text-anchor="middle" class="m">${esc(m.model || "moteur de règles")}</text>
      <text x="${x}" y="${y + 94}" text-anchor="middle" style="font-size:13px;font-weight:500;fill:${c}">${esc(label)}</text>`;
  };
  return `<div class="council-art"><svg viewBox="-44 0 568 330" role="img" aria-label="${esc(councilLine(cn))}">
    ${lines.join("")}
    ${cn.peer_review === "ran" && n === 3 ? `<text x="118" y="70" text-anchor="middle" class="m">revue anonyme</text>` : ""}
    <ellipse cx="${CX}" cy="${CY}" rx="104" ry="44" style="fill:var(--paper);stroke:var(--rule);stroke-width:1.5"/>
    <text x="${CX}" y="${CY - 2}" text-anchor="middle" style="font-size:14px;font-weight:500">Président</text>
    <text x="${CX}" y="${CY + 16}" text-anchor="middle" class="m">${esc(cn.chair?.engine === "llm" ? cn.chair.model : "moteur de règles")}</text>
    ${ms.map((m, i) => seat(m, pos[i])).join("")}
    <line x1="${CX}" y1="${CY + 44}" x2="${CX}" y2="${CY + 76}" style="stroke:var(--ink);stroke-width:1.2"/>
    <rect x="${CX - 84}" y="${CY + 76}" width="168" height="34" rx="8" style="fill:var(--ink)"/>
    <text x="${CX}" y="${CY + 98}" text-anchor="middle" style="font-size:14px;font-weight:500;fill:#fff">Vous seul signez</text>
  </svg></div>`;
}

/* ------------------------------------------------------------------ client files */
const SEC = { clean: ["Sécurité validée", "acc"], review: ["Sécurité : à vérifier", "amb"], blocked: ["Sécurité : bloqué", "red"], none: ["Aucun envoi", ""] };
const secTag = (s) => { const [l, c] = SEC[s] || [s, ""]; return `<span class="tag ${c}">${esc(l)}</span>`; };
const SENT = { clean: ["sentinelle : sain", ""], injection: ["sentinelle : injection", "red"], suspicious: ["sentinelle : suspect", "amb"], compromised: ["sentinelle manipulée", "red"] };
async function renderClients() {
  setTitle("Dossiers clients", "Chaque client, ce qu’il a envoyé, où en est son dossier et si la sécurité l’a validé",
    `<button class="btn primary" id="new-client">${ic("plus")}Nouveau client</button>`);
  $("#new-client").onclick = newClientModal;
  const list = await api(`/api/client-files?reveal=${S.reveal ? 1 : 0}`);
  if (S.page !== "clients") return;
  const order = { blocked: 0, review: 1, clean: 2, none: 3 };
  list.sort((a, b) => order[a.security] - order[b.security]);
  $("#view").innerHTML = `<div class="clients">${list.map((c) => `<div class="card pad client">
      <div class="hd">${ic("folder")}<div style="min-width:0"><b>${c.name === c.id ? "Client " + esc(c.id) : tok(c.name)}</b><div class="faint mono" style="font-size:12px">${esc(c.id)}${c.contact ? " · " + esc(c.contact) : ""}</div></div>
        <span class="secbadge">${c.created ? `<span class="tag acc">Nouveau</span>` : ""}${secTag(c.security)}</span></div>
      ${c.sector ? `<div class="faint" style="font-size:12px;margin:-4px 0 8px">${esc(c.sector)}${c.lang ? " · " + esc(LANGN[c.lang] || c.lang) : ""}</div>` : ""}
      <div class="kv"><div><b>${c.requests.length}</b>demandes</div><div><b>${c.documents.length}</b>documents</div><div><b>${c.signed}</b>signées</div><div><b>${c.pending}</b>à signer</div></div>
      ${c.requests.length ? `<div class="lst">${c.requests.map((r) => `<div class="click" data-case="${esc(r.id)}" style="cursor:pointer">${state(r.status)}<span class="f">${esc(TYPES[r.type] || "Demande")}${r.period ? " · " + per(r.period) : ""}</span>${tier(r.tier)}<span class="mono faint" style="font-size:12px">${esc(r.id)}</span></div>`).join("")}</div>` : `<div class="faint">Aucune demande pour ce client</div>`}
      ${c.documents.length ? `<div class="lst" style="margin-top:12px">${c.documents.map((d) => { const [l, k] = SENT[d.sentinel] || ["", ""]; return `<div>${ic("file")}<span class="f mono" style="font-size:12px">${esc(d.filename)}</span>${d.quarantined ? `<span class="tag red">Quarantaine</span>` : l ? `<span class="tag ${k}">${esc(l)}</span>` : ""}</div>`; }).join("")}</div>` : ""}
      <button class="btn sm" data-chat="${esc(c.id)}" style="margin-top:12px">${ic("chat")}Écrire au client</button>
      <div class="faint" style="margin-top:12px;font-size:12px">${c.security_events} événement(s) de sécurité · ${c.quarantined} en quarantaine · ${c.messages} message(s) envoyé(s)${c.last_activity ? " · dernière activité " + fmtD(c.last_activity) + " " + fmtT(c.last_activity) : ""}</div>
    </div>`).join("")}</div>`;
  document.querySelectorAll("[data-case]").forEach((r) => (r.onclick = () => openCase(r.dataset.case)));
  document.querySelectorAll("[data-chat]").forEach((b) => (b.onclick = () => { S.chatSel = b.dataset.chat; go("chat"); }));
}

/* ------------------------------------------------------------------ messagerie: direct chat with clients */
const LANGN = { fr: "Français", ar: "Arabe", mixed: "Français et arabe" };
const cname = (c) => (S.reveal ? c.name : `Client ${c.id}`);
const avatar = (c) => `<span class="av">${esc(S.reveal ? initials(c.name) : c.id.replace("CL", ""))}</span>`;
const dayLabel = (iso) => { const d = new Date(iso), t = new Date(); const y = new Date(t); y.setDate(t.getDate() - 1);
  return d.toDateString() === t.toDateString() ? "Aujourd’hui" : d.toDateString() === y.toDateString() ? "Hier" : d.toLocaleDateString("fr-FR", { day: "numeric", month: "long" }); };
const hm = (iso) => new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
const QUICK = ["Bien reçu, je regarde votre dossier et je reviens vers vous aujourd’hui.",
  "Pouvez-vous m’envoyer la pièce manquante depuis votre espace client ?",
  "Votre dossier est signé : la réponse est disponible dans votre espace."];
async function renderChat(poll) {
  if (poll) { const t = $("#ms-body"); if ((t && t.value.trim()) || document.activeElement === $("#ms-q")) return; }
  setTitle("Messagerie", "Échanges directs avec vos clients. Chaque message du cabinet part à votre nom et entre au journal d’audit",
    `<button class="btn" id="new-client">${ic("plus")}Nouveau client</button>`);
  $("#new-client").onclick = newClientModal;
  const list = await api("/api/chat");
  if (S.page !== "chat") return;
  S.chatList = list;
  if (!S.chatSel || !list.some((x) => x.id === S.chatSel)) S.chatSel = (list.find((x) => x.unread) || list[0] || {}).id;
  const conv = S.chatSel ? await api(`/api/chat/${S.chatSel}`) : null;
  if (S.page !== "chat") return;
  const q = (S.chatQ || "").toLowerCase();
  const shown = list.filter((c) => !q || (c.name + " " + c.id + " " + (c.sector || "") + " " + (c.contact || "")).toLowerCase().includes(q));
  const cl = conv && conv.client, reqs = (S.cases || []).filter((x) => cl && x.client_id === cl.id);
  let lastDay = "";
  const msgs = conv ? conv.messages.map((m) => { const d = dayLabel(m.at), sep = d !== lastDay ? `<div class="msday"><span>${esc(d)}</span></div>` : ""; lastDay = d;
    return sep + `<div class="mb ${m.from}"><div class="bub" dir="auto">${esc(m.body)}</div>
      <div class="mt">${m.from === "accountant" ? `${visa(m.author, m.at)}<span>${hm(m.at)}</span>${m.read ? `<span class="rd">${ic("check")}Lu</span>` : ""}` : `<span>${hm(m.at)}</span>`}</div></div>`; }).join("") : "";
  $("#view").innerHTML = `<div class="msgr">
    <div class="card msl">
      <div class="mss">${ic("search")}<input id="ms-q" placeholder="Rechercher un client" value="${esc(S.chatQ || "")}"></div>
      <div class="msli">${shown.map((c) => `<button class="msi ${c.id === S.chatSel ? "on" : ""}" data-cl="${esc(c.id)}">${avatar(c)}
        <div class="mx"><div class="m1"><b>${esc(cname(c))}</b>${c.last ? `<span class="faint">${esc(dayLabel(c.last.at) === "Aujourd’hui" ? hm(c.last.at) : fmtD(c.last.at).slice(0, 5))}</span>` : ""}</div>
        <div class="m2"><span>${c.last ? (c.last.from === "accountant" ? "Vous : " : "") + esc(c.last.body) : esc(c.sector || "Aucun message")}</span>${c.unread ? `<i class="ub">${c.unread}</i>` : ""}</div></div></button>`).join("")
        || `<div class="faint" style="padding:16px">Aucun client trouvé</div>`}</div>
    </div>
    <div class="card msc">${cl ? `
      <div class="msh">${avatar(cl)}<div style="min-width:0"><b>${esc(cname(cl))}</b>
        <div class="faint" style="font-size:12px">${[cl.sector, S.reveal ? cl.contact : null, LANGN[cl.lang]].filter(Boolean).map(esc).join(" · ")}</div></div>
        <span style="flex:1"></span><span class="tag">${reqs.length} demande(s)</span><button class="btn sm" id="ms-files">${ic("folder")}Dossier</button></div>
      <div class="msm" id="ms-msgs">${msgs || `<div class="msempty">${ic("chat")}<b>Pas encore de message</b><span>Écrivez au client : il le verra dans son espace, avec votre visa</span></div>`}</div>
      <div class="msq">${QUICK.map((t, i) => `<button data-qk="${i}">${esc(t)}</button>`).join("")}</div>
      <div class="msw"><textarea id="ms-body" rows="2" dir="auto" placeholder="Écrire à ${esc(cname(cl))}"></textarea>
        <button class="btn primary" id="ms-send">${ic("send")}Signer et envoyer</button></div>
      <div class="msf">${ic("lock")}Envoyé au nom de ${esc(reviewer())}, inscrit au journal d’audit. Entrée envoie, Maj+Entrée va à la ligne</div>`
      : `<div class="msempty" style="flex:1">${ic("chat")}<b>Aucun client</b><span>Créez un client pour commencer</span></div>`}</div>
  </div>`;
  const box = $("#ms-msgs"); if (box) box.scrollTop = box.scrollHeight;
  document.querySelectorAll("[data-cl]").forEach((b) => (b.onclick = () => { S.chatSel = b.dataset.cl; renderChat(); }));
  $("#ms-q").oninput = (e) => { S.chatQ = e.target.value; clearTimeout(S.chatQt); S.chatQt = setTimeout(() => { renderChat(); setTimeout(() => { const i = $("#ms-q"); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }); }, 200); };
  if (!cl) return;
  $("#ms-files").onclick = () => go("clients");
  document.querySelectorAll("[data-qk]").forEach((b) => (b.onclick = () => { $("#ms-body").value = QUICK[+b.dataset.qk]; $("#ms-body").focus(); }));
  const send = async () => {
    const v = $("#ms-body").value.trim(); if (!v) return $("#ms-body").focus();
    $("#ms-send").disabled = true;
    try { await api(`/api/chat/${cl.id}`, { json: { reviewer: reviewer(), body: v } }); $("#ms-body").value = ""; renderChat(); }
    catch (e) { toast(esc(e.message), true); $("#ms-send").disabled = false; }
  };
  $("#ms-send").onclick = send;
  $("#ms-body").onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } };
}

function newClientModal() {
  const m = document.createElement("div");
  m.className = "modal";
  m.innerHTML = `<form class="card ncf" autocomplete="off">
    <div class="nch"><span class="av lg">${ic("user")}</span><div><b>Nouveau client</b><div class="faint" style="font-size:13px">Il pourra tout de suite envoyer ses demandes et écrire au cabinet</div></div></div>
    <label class="full">Raison sociale<input class="in" name="name" required placeholder="Société Exemple SARL"></label>
    <label>Matricule fiscal<input class="in mono" name="mf" placeholder="1234567/A/A/M/000"></label>
    <label>Secteur<input class="in" name="sector" placeholder="Commerce, services…"></label>
    <label>Contact<input class="in" name="contact" placeholder="Nom et prénom"></label>
    <label>Langue des échanges<select class="in" name="lang"><option value="fr">Français</option><option value="ar">Arabe</option><option value="mixed">Français et arabe</option></select></label>
    <label>E-mail<input class="in" name="email" type="email" placeholder="contact@societe.tn"></label>
    <label>Téléphone<input class="in" name="phone" placeholder="+216 71 000 000"></label>
    <div class="ncerr full" id="nc-err"></div>
    <div class="full ncb"><span class="faint" style="font-size:12px">Créé à votre nom, inscrit au journal d’audit. Son nom sera masqué avant tout appel au modèle</span>
      <button type="button" class="btn" data-close>Annuler</button><button class="btn primary" type="submit">${ic("plus")}Créer le client</button></div>
  </form>`;
  m.onclick = (e) => { if (e.target === m || e.target.closest("[data-close]")) m.remove(); };
  m.querySelector("form").onsubmit = async (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target).entries());
    try {
      const r = await api("/api/clients", { json: { reviewer: reviewer(), ...data } });
      m.remove(); toast(`Client <span class="mono">${esc(r.id)}</span> créé · il apparaît dans l’espace client`);
      S.chatSel = r.id; if (S.page === "chat") renderChat(); else render();
    } catch (err) { $("#nc-err").textContent = err.message; }
  };
  document.body.appendChild(m);
  setTimeout(() => m.querySelector("[name=name]").focus());
}

/* ------------------------------------------------------------------ approval centre */
const DEC = { case_approved: ["Signé", "acc"], case_rejected: ["Rejeté", "red"], document_request_sent: ["Demande de documents signée", ""], client_reply_sent: ["Réponse envoyée", ""], package_exported: ["Dossier exporté", ""] };
async function renderApprovals() {
  const d = await api(`/api/approvals?reveal=${S.reveal ? 1 : 0}`);
  if (S.page !== "approvals") return;
  setTitle("Centre d’approbation", esc(d.rule));
  const k = d.counts;
  $("#view").innerHTML = `
    <div class="card totals">
      ${tot("En attente", d.pending.length, "votre signature est requise", d.pending.length > 0)}
      ${tot("Dossiers signés", k.case_approved, "approuvés par un comptable")}
      ${tot("Dossiers rejetés", k.case_rejected, "avec un motif écrit")}
      ${tot("Demandes de documents", k.document_request_sent, "signées avant envoi")}
      ${tot("Réponses envoyées", k.client_reply_sent, "toutes après signature")}
      ${tot("Exports", k.package_exported, "export simulé, rien n’est déposé")}
    </div>
    <div class="card pad" style="margin-top:16px"><div class="ch">À traiter en priorité<span class="meta">${d.triage.length} point(s) ouverts, du plus grave au moins grave</span></div>
      ${d.triage.length ? [1, 2, 3].filter((p) => d.triage.some((x) => x.priority === p)).map((p) => `
        <div class="triage-h"><span class="tag ${["", "red", "amb", ""][p]}">${["", "Priorité 1 · risque fiscal ou sécurité", "Priorité 2 · pièce ou preuve manquante", "Priorité 3 · forme"][p]}</span>
          <span class="faint">${esc(d.triage.find((x) => x.priority === p).role)}</span><span class="spacer"></span><span class="num faint">${d.triage.filter((x) => x.priority === p).length}</span></div>
        ${d.triage.filter((x) => x.priority === p).map((x) => `<div class="triage">
          <span class="name">${esc(RULES[x.rule] || ({ MISSING_DOC: "Pièce manquante", CLIENT_QUESTION: "Question du client" }[x.rule] || x.rule))}</span>
          <span style="min-width:0">${tok(x.message)}</span>
          <span class="mono faint" style="font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(x.doc || "")}</span>
          <button class="btn sm" data-case="${esc(x.case_id)}">${esc(x.case_id)}</button></div>`).join("")}`).join("")
        : `<div class="empty">Aucun point ouvert</div>`}</div>
    <div class="card pad" style="margin-top:16px"><div class="ch">En attente de votre signature<span class="meta">${d.pending.length}</span></div>
      ${d.pending.length ? `<table class="t"><tr><th>Dossier</th><th>Client</th><th>À signer</th><th>Niveau</th><th>Avis du conseil</th><th>Motifs</th><th></th></tr>
        ${d.pending.map((p) => `<tr><td class="mono" style="font-size:12px;white-space:nowrap">${esc(p.case_id)}</td><td class="mono" style="font-size:12px">${esc(p.client_id)}</td>
          <td>${p.kind === "decision" ? "Décision sur le dossier" : "Demande de documents au client"}</td><td>${tier(p.tier) || `<span class="faint">—</span>`}</td>
          <td>${p.council ? vote(p.council) : `<span class="faint">—</span>`}</td>
          <td class="muted" style="font-size:12px;max-width:360px">${tok((p.reasons || []).slice(0, 3).join(" · "))}</td>
          <td><button class="btn sm" data-case="${esc(p.case_id)}">Ouvrir</button></td></tr>`).join("")}</table>`
        : `<div class="empty">Rien n’attend votre signature</div>`}</div>
    <div class="card pad" style="margin-top:16px"><div class="ch">Historique des décisions<span class="meta">chaque ligne est un enregistrement chaîné du journal d’audit</span></div>
      ${d.history.length ? `<table class="t"><tr><th>Date</th><th>Dossier</th><th>Décision</th><th>Par</th><th>Niveau</th><th>Justification</th><th>Pièces examinées</th><th>Empreinte</th></tr>
        ${d.history.map((h) => { const [l, c] = DEC[h.action] || [act(h.action), ""]; return `<tr><td class="mono" style="font-size:12px;white-space:nowrap">${fmtD(h.ts)} ${fmtT(h.ts)}</td>
          <td class="mono click" style="font-size:12px;white-space:nowrap;cursor:pointer" data-case="${esc(h.case_id)}">${esc(h.case_id)}</td>
          <td><span class="tag ${c}">${esc(l)}</span></td><td>${visa(h.actor, h.ts)}</td><td>${tier(h.tier) || `<span class="faint">—</span>`}</td>
          <td style="font-size:13px;max-width:320px">${h.rationale ? tok(h.rationale) : `<span class="faint">—</span>`}</td><td style="font-size:12px;min-width:180px">${evidenceCell(h.evidence)}</td><td class="hash">${esc(h.hash.slice(0, 10))}</td></tr>`; }).join("")}</table>`
        : `<div class="empty">Aucune décision pour l’instant</div>`}</div>`;
  document.querySelectorAll("[data-case]").forEach((r) => (r.onclick = () => openCase(r.dataset.case)));
}

/* what the accountant had in front of them when signing, from the signed audit record */
function evidenceCell(e) {
  if (!e) return `<span class="faint">—</span>`;
  const k = e.checks || {}, cn = e.council || {};
  return `<div>${e.documents.length} pièce(s) · empreintes ${e.documents.map((x) => `<span class="mono" title="${esc(x.file)}">${esc(x.sha256.slice(0, 6))}</span>`).join(" ")}</div>
    <div class="faint">${k.pass || 0} contrôles conformes, ${k.fail || 0} échec(s)${e.failed_rules.length ? " : " + e.failed_rules.map((r) => esc(RULES[r] || r)).join(", ") : ""}</div>
    <div class="faint">${e.fields_flagged_for_review} champ(s) à revoir${cn.recommendation ? " · conseil : " + esc(VOTE_FR[cn.recommendation] || cn.recommendation) : ""}</div>`;
}
const VOTE_FR = { sign: "signer", sign_after_changes: "signer après corrections", do_not_sign: "ne pas signer", abstain: "abstention" };

/* ------------------------------------------------------------------ business impact */
const dur = (s) => (s == null ? "—" : s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`);
const PROJ = { clients: 200, docs: 12, review: 3, rate: 30 };
/* ------------------------------------------------------------------ charts (inline SVG, one accent, hover values) */
const fmtN = (n, d = 0) => Number(n).toLocaleString("fr-FR", { maximumFractionDigits: d });
function niceMax(v) { const p = Math.pow(10, Math.floor(Math.log10(Math.max(v, 1)))); return Math.ceil(v / p / (v / p > 5 ? 2 : 1)) * p * (v / p > 5 ? 2 : 1); }
/* main chart: cumulative hours saved, month by month */
function lineChart(el, vals, unit) {
  const W = el.clientWidth || 600, H = 240, L = 48, R = 16, T = 16, B = 28;
  const max = niceMax(vals.at(-1)), x = (i) => L + (i * (W - L - R)) / (vals.length - 1), y = (v) => T + (1 - v / max) * (H - T - B);
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * max);
  const pts = vals.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  el.innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}" width="100%" height="${H}" role="img" aria-label="Heures gagnées cumulées sur ${vals.length} mois">
    ${ticks.map((t) => `<line x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}" class="grid"/><text x="${L - 8}" y="${y(t) + 4}" text-anchor="end" class="axis">${fmtN(t)}</text>`).join("")}
    ${vals.map((_, i) => (i % 2 === 0 || i === vals.length - 1 ? `<text x="${x(i)}" y="${H - 8}" text-anchor="middle" class="axis">M${i + 1}</text>` : "")).join("")}
    <polygon points="${L},${y(0)} ${pts} ${x(vals.length - 1)},${y(0)}" class="area"/>
    <polyline points="${pts}" class="line"/>
    <circle cx="${x(vals.length - 1)}" cy="${y(vals.at(-1))}" r="4" class="dot"/>
    <text x="${x(vals.length - 1) - 8}" y="${y(vals.at(-1)) - 10}" text-anchor="end" class="lab">${fmtN(vals.at(-1))} ${unit}</text>
    <g class="hover" style="display:none"><line class="cross" y1="${T}" y2="${H - B}"/><circle r="5" class="dot"/></g>
    <rect x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}" fill="transparent" class="hit"/></svg><div class="tip" style="display:none"></div>`;
  const svg = el.querySelector("svg"), g = el.querySelector(".hover"), tip = el.querySelector(".tip");
  el.querySelector(".hit").onmousemove = (e) => {
    const r = svg.getBoundingClientRect(), px = ((e.clientX - r.left) * W) / r.width;
    const i = Math.max(0, Math.min(vals.length - 1, Math.round(((px - L) * (vals.length - 1)) / (W - L - R))));
    g.style.display = ""; g.querySelector("line").setAttribute("x1", x(i)); g.querySelector("line").setAttribute("x2", x(i));
    g.querySelector("circle").setAttribute("cx", x(i)); g.querySelector("circle").setAttribute("cy", y(vals[i]));
    tip.style.display = ""; tip.style.left = (x(i) * r.width) / W + "px"; tip.style.top = (y(vals[i]) * r.height) / H - 44 + "px";
    tip.innerHTML = `<b>Mois ${i + 1}</b><br>${fmtN(vals[i])} ${unit} gagnées au total`;
  };
  el.querySelector(".hit").onmouseleave = () => { g.style.display = "none"; tip.style.display = "none"; };
}
/* comparison: horizontal bars, the Vigil bar carries the accent */
function hbars(rows, unit) {
  const max = Math.max(...rows.map((r) => r[1]), 0.0001);
  return `<div class="hb">${rows.map(([l, v, cls, note]) => `<div class="hbr" title="${esc(l)} : ${fmtN(v, 1)} ${unit}"><span class="l">${esc(l)}</span>
    <span class="tr"><span class="f ${cls || ""}" style="width:${Math.max(1.5, (100 * v) / max)}%"></span></span><span class="v num">${fmtN(v, 1)} ${unit}</span>${note ? `<span class="faint n">${esc(note)}</span>` : ""}</div>`).join("")}</div>`;
}
/* share: one stacked bar with a 2px gap between segments, labelled below */
function share(parts) {
  const tot = parts.reduce((a, p) => a + p[1], 0) || 1;
  return `<div class="sb">${parts.filter((p) => p[1] > 0).map(([l, v, cls]) => `<span class="${cls}" style="flex:${v}" title="${esc(l)} : ${fmtN(v, 3)} (${Math.round((100 * v) / tot)} %)"></span>`).join("")}</div>
    <div class="sbl">${parts.map(([l, v, cls, fmt]) => `<span><i class="${cls}"></i>${esc(l)} <b class="num">${fmt ? fmt(v) : fmtN(v)}</b> <span class="faint">${Math.round((100 * v) / tot)} %</span></span>`).join("")}</div>`;
}

/* counted, not estimated: from this demo's records and the labelled test set */
function measuredHtml(m) {
  if (!m) return "";
  const e = m.eval || {}, on = e["Checker ON"] || {}, off = e["Checker OFF"] || {}, x = e["Extraction"] || {};
  const tot = m.fields_auto + m.fields_review;
  const rows = [
    ["Champs saisis par l’agent", `${m.fields_auto} sur ${tot}`, `${tot ? Math.round((100 * m.fields_auto) / tot) : 0} % préparés sans ressaisie, chacun relié à sa citation`],
    ["Champs envoyés en revue", `${m.fields_review}`, "confiance faible ou citation introuvable : le comptable tranche"],
    ["Demandes de pièces rédigées", `${m.doc_requests_drafted}`, `${m.doc_requests_sent} envoyée(s) après signature du comptable`],
    on["Seeded errors caught"] ? ["Erreurs volontaires détectées", on["Seeded errors caught"], `jeu de test étiqueté · sans contrôleur : ${off["Seeded errors caught"] || "—"}`] : null,
    on["Clean invoices wrongly flagged"] ? ["Fausses alertes", on["Clean invoices wrongly flagged"], "factures saines signalées à tort"] : null,
    x["Field accuracy (clean)"] ? ["Exactitude des champs", x["Field accuracy (clean)"], "sur les factures saines du jeu de test"] : null,
  ].filter(Boolean);
  return `<div class="card pad" style="margin-top:16px"><div class="ch">Mesuré sur cette démo<span class="meta">compté dans le journal et le jeu de test, pas estimé</span></div>
    <div class="measured">${rows.map(([l, v, d]) => `<div><div class="faint">${esc(l)}</div><div class="num big">${esc(v)}</div><div class="faint" style="font-size:12px">${esc(d)}</div></div>`).join("")}</div>
    <div class="grid" style="grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:32px;margin-top:20px">
      <div><div class="faint" style="margin-bottom:8px">Champs des documents</div>${share([["Préparés par l’agent", m.fields_auto, "acc"], ["Envoyés en revue", m.fields_review, "amb"]])}</div>
      <div><div class="faint" style="margin-bottom:8px">TVA déductible, TND</div>${share([["Vérifiée et retenue", m.vat_verified || 0, "acc", (v) => money(v)], ["Bloquée jusqu’à rectification", m.vat_disputed || 0, "red", (v) => money(v)]])}</div>
    </div></div>`;
}

async function renderAnalytics() {
  const a = await api("/api/analytics");
  if (S.page !== "analytics") return;
  setTitle("Analyse d’impact", "Ce que Vigil change pour le cabinet, mesuré sur les dossiers traités ici. Les projections reposent sur des hypothèses affichées et modifiables");
  const bars = (rows, unit = "") => { const max = Math.max(1, ...rows.map((r) => r[1])); return `<div class="bars">${rows.map(([l, v], i) => `<div class="bar ${i === 0 ? "lead" : ""}"><span>${esc(l)}</span><div class="track"><div class="fill" style="width:${(100 * v) / max}%"></div></div><span class="num">${esc(v)}${unit}</span></div>`).join("")}</div>`; };
  const ranks = Object.entries(a.rule_counts).sort((x, y) => y[1] - x[1]).map(([k, v]) => [RULES[k] || k, v]);
  $("#view").innerHTML = `
    <div class="card totals">
      ${tot("Temps gagné", (a.minutes_saved / 60).toLocaleString("fr-FR", { maximumFractionDigits: 1 }) + " h", `${a.documents} documents à ${a.minutes_per_doc} min`)}
      ${tot("TVA déductible retenue", money(a.vat_disputed), "TND bloqués jusqu’à facture rectificative", a.vat_disputed > 0)}
      ${tot("Erreurs détectées", a.errors, "avant d’atteindre un client")}
      ${tot("Injections bloquées", a.quarantined, `${a.sentinel_runs} textes examinés par la sentinelle`)}
      ${tot("Préparation par l’agent", dur(a.agent_seconds_avg), "en moyenne par demande")}
      ${tot("Revue du comptable", dur(a.review_seconds_avg), "de la transmission à la signature")}
    </div>
    ${measuredHtml(a.measured && { ...a.measured, vat_verified: a.vat_verified, vat_disputed: a.vat_disputed })}
    <div class="grid cols-a" style="margin-top:16px">
      <div class="card pad"><div class="ch">Projection pour un cabinet<span class="meta">hypothèses modifiables</span></div>
        <div class="proj">
          <label>Clients<input class="in" type="number" min="1" id="pj-clients" value="${PROJ.clients}"></label>
          <label>Documents par client et par mois<input class="in" type="number" min="1" id="pj-docs" value="${PROJ.docs}"></label>
          <label>Minutes de revue par document avec Vigil<input class="in" type="number" min="0" id="pj-review" value="${PROJ.review}"></label>
          <label>Coût horaire, TND<input class="in" type="number" min="0" id="pj-rate" value="${PROJ.rate}"></label>
        </div>
        <div id="pj-out"></div>
        <div class="faint" style="margin:20px 0 4px">Heures gagnées cumulées sur 12 mois</div><div id="pj-line" class="chartbox"></div>
        <div class="faint" style="margin:16px 0 8px">Temps par document</div><div id="pj-bars"></div>
        <div class="faint" style="margin-top:12px">Saisie manuelle estimée à ${a.minutes_per_doc} min par document, hypothèse du prototype. Le temps de revue reste à la charge du comptable : Vigil prépare, il ne signe pas</div></div>
      <div class="card pad"><div class="ch">Où va l’attention du comptable</div>
        ${bars([["Documents sans alerte", a.straight_through], ["Documents signalés", a.flagged_docs]])}
        <div class="faint" style="margin:16px 0 8px">Demandes par niveau de risque</div>
        ${bars([["Niveau 3, justification écrite", a.tiers["3"]], ["Niveau 2", a.tiers["2"]], ["Niveau 1", a.tiers["1"]]])}</div>
    </div>
    <div class="grid cols-a" style="margin-top:16px">
      <div class="card pad"><div class="ch">Erreurs détectées par règle</div>${ranks.length ? bars(ranks) : `<div class="empty">Rien de détecté pour l’instant</div>`}</div>
      <div class="card pad"><div class="ch">Confiance</div>
        <dl class="kvs">
          <dt>Messages envoyés aux clients</dt><dd>${a.messages_signed}, tous après une signature</dd>
          <dt>Décisions</dt><dd>${a.decisions.case_approved} signées · ${a.decisions.case_rejected} rejetées</dd>
          <dt>Événements de sécurité</dt><dd>${a.security_events}</dd>
          <dt>Textes examinés par la sentinelle</dt><dd>${a.sentinel_runs}</dd>
          <dt>TVA déductible vérifiée</dt><dd class="num">${money(a.vat_verified)} TND</dd>
        </dl></div>
    </div>`;
  const calc = () => {
    for (const k of Object.keys(PROJ)) PROJ[k] = Math.max(0, Number($("#pj-" + k).value) || 0);
    const docs = PROJ.clients * PROJ.docs;
    const saved = (docs * Math.max(0, a.minutes_per_doc - PROJ.review)) / 60;
    $("#pj-out").innerHTML = `<dl class="kvs">
      <dt>Documents par mois</dt><dd class="num">${docs.toLocaleString("fr-FR")}</dd>
      <dt>Heures gagnées par mois</dt><dd class="num">${saved.toLocaleString("fr-FR", { maximumFractionDigits: 0 })} h, soit ${(saved / 8).toLocaleString("fr-FR", { maximumFractionDigits: 0 })} jours de travail</dd>
      <dt>Valeur par mois</dt><dd class="num" style="color:var(--acc);font-weight:500">${(saved * PROJ.rate).toLocaleString("fr-FR", { maximumFractionDigits: 0 })} TND</dd></dl>`;
    lineChart($("#pj-line"), Array.from({ length: 12 }, (_, i) => saved * (i + 1)), "h");
    const agentMin = (a.agent_seconds_avg || 0) / 60 / Math.max(1, a.documents / Math.max(1, a.cases));
    $("#pj-bars").innerHTML = hbars([["Saisie manuelle", a.minutes_per_doc, "neutral", "hypothèse"], ["Avec Vigil", PROJ.review + agentMin, "acc", "revue du comptable + agent"]], "min");
  };
  document.querySelectorAll(".proj input").forEach((i) => (i.oninput = calc));
  calc();
}

/* ------------------------------------------------------------------ settings */
const ROLE = { intake: "Accueil", extractor: "Extraction", vision: "Lecture des photos", sentinel: "Sentinelle de sécurité", preparer: "Préparateur", checker: "Contrôleur" };
const kb = (b) => (b > 1048576 ? (b / 1048576).toLocaleString("fr-FR", { maximumFractionDigits: 1 }) + " Mo" : Math.round(b / 1024) + " Ko");
async function renderSettings() {
  const s = await api("/api/settings");
  if (S.page !== "settings") return;
  S.settings = s;
  setTitle("Paramètres", "Réglages du poste. Les modèles et les seuils se règlent dans le fichier .env, puis on redémarre Vigil");
  const c = s.cache;
  $("#view").innerHTML = `<div class="grid cols-a">
    <div class="stack">
      <div class="card pad"><div class="ch">Modèles par rôle<span class="meta">${s.local ? "sur cet ordinateur" : "modèle distant"}</span></div>
        <table class="t"><tr><th>Rôle</th><th>Modèle</th><th>Famille</th><th>État</th></tr>
        ${s.roles.map((r) => { const name = r.role.startsWith("council:") ? "Conseil · " + r.role.slice(8) : ROLE[r.role] || r.role;
          const used = r.used !== undefined ? r.used : r.installed ? r.model : null;
          return `<tr><td>${esc(name)}</td><td class="mono" style="font-size:12px">${esc(r.model)}</td><td>${chip(used || r.model)}</td>
          <td>${r.installed ? `<span class="tag acc">Installé</span>` : `<span class="tag amb">Manquant</span> <span class="faint" style="font-size:12px">${used ? "remplacé par " + esc(used) : "moteur de règles"}</span>`}</td></tr>`; }).join("")}</table>
        <div class="faint" style="margin-top:12px">Modèles installés : ${s.installed.map((m) => `<span class="mono">${esc(m)}</span>`).join(", ") || "aucun"}</div></div>
      <div class="card pad"><div class="ch">${ic("db")} Cache des réponses du modèle</div>
        <dl class="kvs">
          <dt>Réponses enregistrées</dt><dd class="num">${c.entries}</dd>
          <dt>Taille</dt><dd class="num">${kb(c.bytes)} · base complète ${kb(c.db_bytes)}</dd>
          <dt>Depuis le démarrage</dt><dd class="num">${c.hits} réutilisées · ${c.misses} calculées par le modèle</dd>
        </dl>
        <div class="muted" style="margin-top:12px">Chaque réponse est rangée sous l’empreinte SHA-256 du modèle, des instructions et du texte masqué. Le même document relu donne la même réponse, instantanément. Un mot changé, un autre modèle ou d’autres instructions donnent une autre empreinte : jamais de réponse périmée. Le cache reste dans la base locale du cabinet et ne contient que du texte masqué</div>
        <button class="btn danger" id="clear-cache" style="margin-top:12px">Vider le cache</button></div>
    </div>
    <div class="stack">
      <div class="card pad"><div class="ch">Langue de l’interface</div>
        <div class="langs" style="max-width:320px"><button data-lang="fr">Français</button><button data-lang="ar">العربية</button><button data-lang="en">English</button></div>
        <div class="faint" style="margin-top:12px">Les textes produits par les agents restent en français, langue de travail du cabinet. Les réponses aux clients suivent la langue du client</div></div>
      <div class="card pad"><div class="ch">Comptable</div>
        <label class="lbl" for="set-reviewer" style="margin-top:0">Nom affiché sur les visas</label>
        <input class="in" id="set-reviewer" value="${esc(reviewer())}">
        <div class="faint" style="margin-top:8px">Seul un comptable nommé peut signer, envoyer ou exporter. Le nom est inscrit dans le journal d’audit</div></div>
      <div class="card pad"><div class="ch">Sécurité</div>
        <dl class="kvs">
          <dt>Adresse du modèle</dt><dd class="mono" style="font-size:12px">${esc(s.endpoint)}</dd>
          <dt>Modèle</dt><dd>${s.online ? "en ligne" : "hors ligne"}${s.offline_mode ? " · mode hors ligne forcé" : ""}</dd>
          <dt>Code d’accès cabinet</dt><dd>${s.access_code ? "défini" : "non défini"}</dd>
          <dt>Code de l’espace client</dt><dd>${s.portal_code ? "défini" : "non défini"}</dd>
        </dl>
        <button class="btn sm" id="go-audit" style="margin-top:12px">${ic("shield")}Voir les contrôles de sécurité</button></div>
      <div class="card pad"><div class="ch">Seuils</div>
        <dl class="kvs">
          <dt>Montant significatif</dt><dd class="num">${Number(s.thresholds.material_amount).toLocaleString("fr-FR")} TND HT, niveau 3</dd>
          <dt>Confiance minimale</dt><dd class="num">${s.thresholds.confidence_min}</dd>
          <dt>Saisie manuelle estimée</dt><dd class="num">${s.thresholds.minutes_per_doc} min par document</dd>
        </dl></div>
    </div></div>`;
  bindLangs();
  $("#set-reviewer").oninput = (e) => { $("#reviewer").value = e.target.value; localStorage.setItem("reviewer", e.target.value); };
  if (S.login) {
    $("#set-reviewer").readOnly = true;
    const codes = await api("/api/access/codes").catch(() => null);
    if (codes && codes.login && S.page === "settings") {
      const card = document.createElement("div");
      card.className = "card pad";
      card.innerHTML = `<div class="ch">${ic("shield")} Connexion<span class="meta">un compte par espace</span></div>
        <div class="muted">Comptable : identifiant <span class="mono">${esc(codes.staff_user)}</span>, mot de passe dans le fichier .env. Chaque client se connecte à son seul espace avec son identifiant et son code personnel, à lui remettre</div>
        <table class="t" style="margin-top:12px"><tr><th>Client</th><th>Identifiant</th><th>Code d’accès</th></tr>
        ${codes.codes.map((c) => `<tr><td>${esc(S.reveal ? c.name : c.id)}</td><td class="mono">${esc(c.id)}</td><td class="mono">${esc(c.code)}</td></tr>`).join("")}</table>`;
      document.querySelectorAll("#view .stack")[1].prepend(card);
    }
  }
  $("#go-audit").onclick = () => go("audit");
  $("#clear-cache").onclick = async () => {
    if (!confirm("Vider le cache ? Les demandes de démonstration seront recalculées par le modèle : environ 13 minutes au prochain passage du script de préchauffage.")) return;
    const r = await api("/api/cache/clear", { method: "POST" });
    toast(`${r.cleared} réponses supprimées du cache`);
    renderSettings();
  };
}

/* ------------------------------------------------------------------ language */
function bindLangs() {
  document.querySelectorAll("[data-lang]").forEach((b) => {
    b.classList.toggle("on", b.dataset.lang === I18N.lang);
    b.onclick = () => { I18N.set(b.dataset.lang); document.querySelectorAll("[data-lang]").forEach((x) => x.classList.toggle("on", x.dataset.lang === I18N.lang)); render(); };
  });
}
bindLangs();
if (localStorage.getItem("reviewer")) $("#reviewer").value = localStorage.getItem("reviewer");
$("#reviewer").addEventListener("input", (e) => localStorage.setItem("reviewer", e.target.value));
// Login on: the name on every visa is the signed-in accountant's, set by the server, not typed here
api("/api/me").then((m) => {
  S.login = m.login ? m : null;
  if (!m.login || !m.name) return;
  const r = $("#reviewer"); r.value = m.name; r.readOnly = true; r.title = "Comptable connecté";
  const out = document.createElement("a");
  out.className = "navitem"; out.href = "/logout?space=cabinet"; out.style.textDecoration = "none";
  out.innerHTML = ic("arrowRight") + "Se déconnecter";
  $("#btn-reset").after(out);
}).catch(() => {});

/* ------------------------------------------------------------------ boot */
(async () => {
  await refreshStatus(); await refreshCases();
  const [p, id, doc, field] = location.hash.slice(1).split("/");
  if (id) S.sel = id;
  if (doc) S.doc = doc;
  if (field) { S.field = field; S.vmode = "text"; }
  if (p && p.includes("-tab-")) { const [pg, tb] = p.split("-tab-"); S.tab = tb; go(pg); return; }
  go(["dashboard", "inbox", "audit", "eval", "clients", "approvals", "analytics", "settings", "database", "chat"].includes(p) ? p : "dashboard");
})();
