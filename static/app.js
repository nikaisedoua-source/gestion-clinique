'use strict';
// Interface du dossier patient partagé — Centre Médical N'Dotré.
// Toutes les données affichées passent par esc() avant d'entrer dans le HTML.

const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const ROLE_LABEL = { admin: 'Administration', reception: 'Accueil', nurse: 'Infirmier', cashier: 'Caisse', clinician: 'Médecin', lab_technician: 'Technicien labo', lab_verifier: 'Biologiste' };
const FRONT = ['admin', 'reception', 'nurse', 'clinician'];
const CARE = ['admin', 'nurse', 'clinician'];
const LAB = ['admin', 'lab_technician', 'lab_verifier'];
const LAB_VERIFY = ['admin', 'lab_verifier'];
const BILLING = ['admin', 'cashier'];
const BOARD = [...FRONT, 'cashier'];
const ADMIN = ['admin'];
const NAV_ROLES = { board: BOARD, lab: LAB, billing: BILLING, admin: ADMIN };
const DEPT_ROLE = { 'Accueil': ['admin', 'reception'], 'Caisse': BILLING, 'Médecin': CARE, 'Laboratoire': LAB };
const PATIENT_LABELS = { sex: 'Sexe', birth_date: 'Date de naissance', phone: 'Téléphone 1', phone2: 'Téléphone 2', email: 'E-mail', contact_pref: 'Contact préféré', profession: 'Profession', nationality: 'Nationalité', residence: 'Résidence habituelle', current_residence: 'Résidence actuelle', marital_status: 'Statut conjugal', social_protection: 'Protection sociale' };
const STEP_CLASS = { 'En attente': 'wait', 'Consultation faite': 'seen', 'Au laboratoire': 'lab', 'Résultats disponibles': 'ready' };
const AUDIT_LABEL = {
  connexion: 'Connexion', deconnexion: 'Déconnexion', consultation_dossier: 'Ouverture du dossier', creation_patient: 'Création du dossier',
  modification_identite: "Modification de l'identité", ouverture_visite: 'Ouverture de visite', cloture_visite: 'Clôture de visite',
  fiche_consultation: 'Fiche de consultation', ajout_allergie: 'Ajout d\'allergie', retrait_allergie: 'Retrait d\'allergie',
  aucune_allergie_connue: 'Aucune allergie connue', ordonnance: 'Ordonnance', alerte_allergie_outrepassee: '⚠ Alerte allergie outrepassée',
  demande_analyses: "Demande d'analyses", saisie_resultats: 'Saisie de résultats', validation_resultats: 'Validation de résultats',
  valeur_critique: 'Valeur critique', rectification_resultats: 'Rectification de résultats', annulation_analyses: "Annulation d'analyses",
  prise_en_compte_valeur_critique: 'Prise en compte valeur critique', consultation_resultats: 'Lecture de résultats',
  impression_resultats: 'Impression des résultats', impression_consultation: 'Impression consultation', impression_ordonnance: 'Impression ordonnance',
  impression_recu: 'Impression reçu', facture: 'Facture', paiement: 'Paiement', annulation_facture: 'Annulation de facture',
  creation_compte: 'Création de compte', parametres: 'Paramètres', sauvegarde: 'Sauvegarde'
};

const state = { me: null, ref: null, view: 'dossiers', active: null, detail: null, labStatus: 'Demandée', labActive: null, labDirty: false,
  labAmend: false, billPid: null, billDirty: false, ws: null };
const can = roles => roles.includes(state.me?.role);

// Une écriture à la fois : pendant l'envoi, les boutons d'action sont neutralisés (pas de double facture ni double saisie).
let inflight = 0;
function busy(delta) { inflight = Math.max(0, inflight + delta); document.body.classList.toggle('busy', inflight > 0); }

async function api(url, data, attempt = 0, quiet = false) {
  const headers = { 'Content-Type': 'application/json' };
  if (data && url !== '/api/login') headers['X-CSRF-Token'] = state.me?.csrf || '';
  let r;
  if (data && !quiet) busy(1);
  try {
    r = await fetch(url, data ? { method: 'POST', headers, body: JSON.stringify(data) } : { headers, cache: 'no-store' });
  } catch (e) {
    if (!data && attempt < 2) { await new Promise(ok => setTimeout(ok, 700 * (attempt + 1))); return api(url, data, attempt + 1); }
    throw Error(data ? 'Serveur injoignable : rien n\'a été enregistré. Vérifiez le réseau puis réessayez.' : 'Serveur injoignable. Vérifiez le réseau.');
  } finally { if (data && !quiet) busy(-1); }
  if (r.status === 503 && !data && attempt < 2) { await new Promise(ok => setTimeout(ok, 600)); return api(url, data, attempt + 1); }
  const j = await r.json().catch(() => ({}));
  if (r.status === 401 && url !== '/api/login') { showLogin('Session expirée. Reconnectez-vous.'); throw Error('Session expirée.'); }
  if (!r.ok) { const e = Error(j.error || 'Erreur'); e.status = r.status; e.body = j; throw e; }
  return j;
}

let toastTimer;
function toast(message, kind = 'ok') {
  const t = $('#toast'); t.textContent = message; t.className = 'show ' + kind;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.className = ''; }, kind === 'err' ? 6000 : 3500);
}
const fail = e => toast(e.message, 'err');

function when(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return isNaN(d) ? iso : d.toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' });
}
function hour(iso) { const d = new Date(iso); return isNaN(d) ? '' : d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }); }
function waited(iso) {
  const m = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
  if (m < 60) return `${m} min`;
  if (m < 1440) return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}`;
  return `${Math.floor(m / 1440)} j`;
}
function dateFr(iso) { return iso ? iso.slice(0, 10).split('-').reverse().join('/') : ''; }
function today() { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); }
const money = n => Number(n || 0).toLocaleString('fr-FR') + ' F';
const ICONS = {
  consult: '<path d="M6 3v6a4 4 0 0 0 8 0V3"/><path d="M10 13v3a5 5 0 0 0 10 0v-2"/><circle cx="20" cy="12" r="2"/>',
  rx: '<rect x="5" y="3" width="14" height="18" rx="2.5"/><path d="M9 8h6M9 12h6M9 16h3"/>',
  lab: '<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3"/><path d="M7.5 15h9"/>',
  bill: '<rect x="3" y="6" width="18" height="13" rx="2.5"/><path d="M3 10h18M7 15h4"/>',
};
const icon = k => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[k]}</svg>`;
const actTile = (id, k, title, sub) => `<button id="${id}" class="act act-${k}"><span class="act-ic">${icon(k)}</span><span><b>${esc(title)}</b><small>${esc(sub)}</small></span></button>`;
const fullName = p => [p.last_name, p.first_name, p.middle_name].filter(Boolean).join(' ');
const initials = (...parts) => parts.filter(Boolean).map(x => String(x).trim()[0] || '').join('').slice(0, 2).toUpperCase();
const avatar = (p, cls = '') => `<span class="avatar ${cls} sex-${esc(p.sex || 'X')}" aria-hidden="true">${esc(initials(p.last_name, p.first_name))}</span>`;
const tag = (text, level = '') => `<span class="tag ${esc(level)}">${esc(text)}</span>`;
const openPrint = (kind, id) => window.open(`/print/${kind}/${id}`, '_blank', 'noopener');

// Mêmes règles que referentiel.flag / referentiel.critical côté serveur.
function num(value) {
  const m = /^\s*([<>]=?)?\s*(-?\d+(?:[.,]\d+)?)\s*$/.exec(String(value || ''));
  return !m || m[1] ? null : parseFloat(m[2].replace(',', '.'));
}
function flag(item, value) {
  if (item.kind !== 'num') return '';
  const v = num(value); if (v == null) return '';
  if (item.high != null && v > item.high) return 'H';
  if (item.low != null && v < item.low) return 'B';
  return '';
}
function critical(code, value) {
  const lim = state.ref.critical[code], v = num(value);
  if (!lim || v == null) return false;
  return (lim[0] != null && v < lim[0]) || (lim[1] != null && v > lim[1]);
}
const ARROW = { H: '↑', B: '↓' };

// Dialogue générique : question avec saisie (motif, mot de passe…) ou simple confirmation.
function ask({ title, text = '', label = '', type = 'textarea', required = true, ok = 'Confirmer', danger = false, value = '' }) {
  return new Promise(resolve => {
    const dlg = $('#askDialog'), form = $('#askForm');
    $('#askTitle').textContent = title; $('#askText').textContent = text; $('#askOk').textContent = ok;
    $('#askOk').className = danger ? 'danger' : '';
    const ta = form.elements.value, inp = form.elements.value2;
    $('#askLabel').hidden = type === 'none'; $('#askLabel span').textContent = label;
    ta.hidden = type !== 'textarea'; inp.hidden = type === 'textarea' || type === 'none';
    inp.type = type === 'password' ? 'text' : type; ta.value = value; inp.value = value;
    const field = type === 'textarea' ? ta : inp;
    ta.required = false; inp.required = false; field.required = required && type !== 'none';
    let done = false;
    form.onsubmit = e => { e.preventDefault(); done = true; dlg.close(); resolve(type === 'none' ? true : field.value.trim()); };
    dlg.onclose = () => { if (!done) resolve(null); };
    dlg.showModal(); if (type !== 'none') field.focus();
  });
}

// ---------------------------------------------------------------- Connexion
function showLogin(message = '') {
  $('#authGate')?.remove();
  const x = document.createElement('div'); x.id = 'authGate';
  x.innerHTML = `<section class="login-brand"><div class="login-logo"><img src="/logo.jpg" alt=""></div>
    <h2>Centre Médical N'Dotré</h2><p class="slogan">L'excellence au service de votre santé</p>
    <ul><li>Dossier patient partagé entre l'accueil, les soins, le laboratoire et la caisse</li><li>Alertes allergies et valeurs critiques</li><li>Chaque action est tracée au nom de son auteur</li></ul>
    <small>Pré-version — données fictives uniquement</small></section>
    <form class="login-card"><img class="login-mobile-logo" src="/logo.jpg" alt="Centre Médical N'Dotré"><small class="eyebrow">ACCÈS SÉCURISÉ</small><h1>Bon retour</h1><p>Connectez-vous avec votre compte nominatif.</p>
    <label>Identifiant<input name="username" autocomplete="username" required></label>
    <label>Mot de passe<input name="password" type="password" autocomplete="current-password" required></label>
    <p class="login-error">${esc(message)}</p><button>Se connecter</button>
    <small class="setup-hint">Premier compte à créer depuis le terminal avec <code>python3 app.py --create-user NOM admin</code>. Les autres comptes se créent ensuite dans Administration.</small></form>`;
  document.body.append(x);
  $('input', x).focus();
  demoPicker(x, message).catch(() => {});
  $('form', x).onsubmit = async e => {
    e.preventDefault(); const f = new FormData(e.target);
    try {
      state.me = await api('/api/login', { username: f.get('username'), password: f.get('password') });
      x.remove(); await start();
    } catch (err) { $('.login-error', x).textContent = err.message; }
  };
}

// Mode essai : un bouton par profil, sans mot de passe (base d'essai uniquement, voir lancer.py --essai).
const DEMO_HINT = { reception: 'Créer et retrouver les patients, ouvrir les visites', nurse: 'Constantes, consultation, ordonnance, analyses',
  clinician: 'Consultation, ordonnance, analyses, valeurs critiques', lab_technician: 'Saisir les résultats d\'analyses',
  lab_verifier: 'Valider les résultats (double contrôle)', cashier: 'Factures, paiements Mobile Money, reçus', admin: 'Comptes, tarifs, sauvegardes, journal d\'audit' };
async function demoPicker(x, message) {
  const d = await (await fetch('/api/demo', { cache: 'no-store' })).json();
  if (!d.demo) return;
  state.demo = true;
  const form = $('form', x);
  form.innerHTML = `<small class="eyebrow">MODE ESSAI · DONNÉES FICTIVES</small><h1>Choisissez un profil</h1>
    <p>Aucun mot de passe : chaque bouton ouvre l'application avec les droits de ce métier. Les patients sont inventés et repartent de zéro à chaque lancement.</p>
    ${d.public ? `<div class="demo-public"><b>Site d'essai public, partagé entre testeurs.</b> Tout le monde voit les mêmes patients fictifs ; ils sont recréés à chaque redémarrage. <b>N'entrez jamais de nom, téléphone ou résultat d'un vrai patient.</b></div>` : ''}
    ${d.code ? `<label>Code d'accès des testeurs<input id="demoCode" autocomplete="off" value="${esc(sessionStorage.getItem('essaiCode') || '')}"></label>` : ''}
    <div class="demo-roles">${d.accounts.map(a => `<button type="button" data-u="${esc(a.username)}" class="demo-role"><span class="avatar sm" aria-hidden="true">${esc((ROLE_LABEL[a.role] || a.role).slice(0, 2).toUpperCase())}</span>
      <span><b>${esc(ROLE_LABEL[a.role] || a.role)}</b><small>${esc(DEMO_HINT[a.role] || '')}</small></span></button>`).join('')}</div>
    <p class="login-error">${esc(message)}</p>
    <small class="setup-hint">Guide d'utilisation : <a href="https://github.com/nikaisedoua-source/gestion-clinique/blob/main/GUIDE.md" target="_blank" rel="noopener">GUIDE.md</a> (aussi dans le dossier de l'application).</small>`;
  $$('.demo-role', form).forEach(b => b.onclick = async () => {
    const code = $('#demoCode', form)?.value.trim() || '';
    try { state.me = await api('/api/login', { username: b.dataset.u, demo: true, code }); sessionStorage.setItem('essaiCode', code); x.remove(); await start(); }
    catch (err) { $('.login-error', form).textContent = err.message; }
  });
  $('.demo-role', form)?.focus();
}

// Contacter le patient : WhatsApp, SMS, appel ou e-mail depuis l'appareil de la clinique (aucun compte payant).
const CHANNELS = [
  { key: 'WhatsApp', label: 'WhatsApp', needs: 'phone' }, { key: 'SMS', label: 'SMS', needs: 'phone' },
  { key: 'Appel', label: 'Appeler', needs: 'phone' }, { key: 'E-mail', label: 'E-mail', needs: 'email' }];
// Numéro au format international ; les numéros ivoiriens à 10 chiffres reçoivent l'indicatif 225.
function intlPhone(raw) {
  let n = String(raw || '').replace(/[^\d+]/g, '');
  if (n.startsWith('+')) n = n.slice(1);
  else if (n.length === 10) n = '225' + n;          // 07 08 09 10 11 → 2250708091011
  else if (n.startsWith('00')) n = n.slice(2);      // 00225… → 225…
  return n.length >= 8 ? n : '';
}
function contactText(p) {
  const f = $('#contactForm'), t = state.ref.message_templates[f.elements.template.value];
  const date = f.elements.date.value ? dateFr(f.elements.date.value) : '……';
  return t.text.replace('{prenom}', p.first_name || '').replace('{clinique}', "le Centre Médical N'Dotré").replace('{date}', date).replace('{montant}', '……');
}
function openContact(p) {
  const f = $('#contactForm'); f.reset();
  $('#contactTitle').textContent = `Contacter ${fullName(p)}`;
  $('#contactTemplate').innerHTML = Object.entries(state.ref.message_templates).map(([k, t]) => `<option value="${esc(k)}">${esc(t.label)}</option>`).join('');
  const refuses = p.contact_pref === "Refuse d'être contacté";
  const phone = intlPhone(p.phone) || intlPhone(p.phone2);
  $('#contactWarn').innerHTML = refuses ? '<div class="allergy-strip">Le patient a refusé d\'être contacté.</div>'
    : (!phone && !p.email ? '<div class="allergy-strip unknown">Aucun téléphone ni e-mail dans le dossier : complétez l\'identité.</div>' : '');
  const sync = () => { $('#contactExtra').hidden = f.elements.template.value !== 'rappel'; f.elements.text.value = contactText(p); };
  f.elements.template.onchange = sync; f.elements.date.onchange = sync; sync();
  $('#contactChannels').innerHTML = CHANNELS.map(c => {
    const ok = !refuses && (c.needs === 'phone' ? phone : p.email);
    const pref = p.contact_pref === c.key;
    return `<button type="button" data-ch="${esc(c.key)}" class="${pref ? 'primary' : 'ghost'}" ${ok ? '' : 'disabled'}>${esc(c.label)}${pref ? ' · préféré' : ''}</button>`;
  }).join('');
  $$('#contactChannels button').forEach(b => b.onclick = async () => {
    const ch = b.dataset.ch, text = f.elements.text.value.trim(), tpl = ch === 'Appel' ? 'appel' : f.elements.template.value;
    const enc = encodeURIComponent(text);
    const url = { WhatsApp: `https://wa.me/${phone}?text=${enc}`, SMS: `sms:+${phone}?&body=${enc}`, Appel: `tel:+${phone}`,
      'E-mail': `mailto:${encodeURIComponent(p.email)}?subject=${encodeURIComponent("Centre Médical N'Dotré")}&body=${enc}` }[ch];
    try { await api('/api/patients/contact', { patient_id: p.id, channel: ch, template: tpl }); } catch (x) { return fail(x); }
    window.open(url, ch === 'WhatsApp' ? '_blank' : '_self', 'noopener');
    $('#contactDialog').close(); toast(`${ch === 'Appel' ? 'Appel' : 'Message'} préparé (${ch}) — tracé dans le journal.`);
  });
  $('#contactDialog').showModal();
}

async function start() {
  state.ref = await api('/api/referentiel');
  const who = state.me.full_name || state.me.username;
  $('#identity').innerHTML = `<span class="avatar sm me" aria-hidden="true">${esc(initials(...who.split(/\s+/)))}</span><span><b>${esc(who)}</b><small>${esc(ROLE_LABEL[state.me.role] || state.me.role)}</small></span>`;
  $('#logout').hidden = false;
  if (state.demo) { $('#logout').textContent = 'Changer de profil'; document.body.classList.add('demo-mode'); }
  $('#newPatient').hidden = !can(FRONT);
  $$('#nav [data-roles]').forEach(b => { b.hidden = !can(NAV_ROLES[b.dataset.roles]); });
  $('#noteDept').innerHTML = Object.keys(DEPT_ROLE).filter(d => can(DEPT_ROLE[d])).map(d => `<option>${esc(d)}</option>`).join('');
  $('#labPanels').innerHTML = Object.entries(state.ref.panels).map(([k, p]) => `<label><input type="checkbox" name="panels" value="${esc(k)}"> ${esc(p.title)}</label>`).join('');
  $('#drugList').innerHTML = state.ref.drugs.map(d => `<option value="${esc(d)}">`).join('');
  $('#allergyClasses').innerHTML = state.ref.allergy_classes.map(d => `<option value="${esc(d)}">`).join('');
  $('#allergySeverity').innerHTML = '<option value=""></option>' + state.ref.allergy_severity.map(d => `<option>${esc(d)}</option>`).join('');
  buildConsultForm(); buildPatientForm();
  const first = can(['lab_technician', 'lab_verifier']) ? 'labo' : state.me.role === 'cashier' ? 'caisse' : can(BOARD) ? 'board' : 'dossiers';
  await showView(first);
  await summary();
  connectWs();
}

$('#logout').onclick = async () => { try { await api('/api/logout', {}); } catch (e) { /* session déjà fermée */ } location.reload(); };

// ---------------------------------------------------------------- Vues
async function showView(name) {
  state.view = name;
  $$('#nav .tab').forEach(b => b.classList.toggle('on', b.dataset.view === name));
  for (const v of ['board', 'dossiers', 'labo', 'caisse', 'admin']) $('#view-' + v).hidden = v !== name;
  await loadView().catch(fail);
}
$$('#nav .tab').forEach(b => b.onclick = () => showView(b.dataset.view));

async function loadView(fromWs = false) {
  if (state.view === 'board') return loadBoard();
  if (state.view === 'dossiers') { await search($('#search').value); if (state.active) await openPatient(state.active, false); return; }
  if (state.view === 'labo') { await loadWorklist(); if (state.labActive && !state.labDirty) await openOrder(state.labActive); return; }
  if (state.view === 'caisse') { await loadJournal(); await loadCashQueue(); if (state.billPid && !state.billDirty) await openBilling(state.billPid); return; }
  if (state.view === 'admin' && !fromWs) return loadAdmin();
}

async function refreshAll() { await summary(); await loadView(true); }

async function summary() {
  const x = await api('/api/summary');
  $('#patientsCount').textContent = x.patients; $('#visitsCount').textContent = x.open_visits;
  $('#recordsCount').textContent = x.records_today; $('#labCount').textContent = x.lab_pending;
  const badge = (id, n, hot) => { const b = $(id); b.hidden = !n; b.textContent = n; b.classList.toggle('hot', !!hot); };
  badge('#labBadge', x.lab_pending, x.lab_urgent); badge('#boardBadge', x.open_visits, x.critical_unack);
  if (can(BILLING)) { const q = await api('/api/billing/queue'); badge('#cashBadge', q.length); }
}

// ---------------------------------------------------------------- Tableau du jour
async function loadBoard() {
  const rows = await api('/api/board');
  const count = s => rows.filter(r => r.step === s).length;
  $('#bWait').textContent = count('En attente'); $('#bLab').textContent = count('Au laboratoire');
  $('#bReady').textContent = count('Résultats disponibles');
  $('#bCash').textContent = rows.filter(r => r.to_bill || r.due).length;
  $('#bCrit').textContent = can(CARE) ? rows.reduce((n, r) => n + (r.critical || 0), 0) : '—';
  $('#boardRows').innerHTML = rows.length ? rows.map(r => {
    const p = r.patient;
    const alerts = [
      ...r.allergies.map(a => tag('Allergie : ' + a, 'high')),
      ...(r.critical ? [tag(`${r.critical} valeur(s) critique(s)`, 'high blink')] : []),
      ...(r.alerts || []).map(a => tag(a.text, a.level))
    ].join('');
    const cash = r.to_bill == null ? '' : (r.to_bill ? `<span class="due">À facturer ${esc(money(r.to_bill))}</span>` : '') +
      (r.due ? `<span class="due">Reste dû ${esc(money(r.due))}</span>` : '') || (r.to_bill === 0 ? '<span class="paid">Réglé</span>' : '');
    const tri = r.triage || { level: 'Standard' };
    return `<tr data-pid="${esc(r.patient_id)}" class="tri-${esc(tri.level.toLowerCase())} ${r.critical ? 'crit-row' : ''}">
      <td class="n"><span class="tri-pill" title="Priorité ${esc(tri.level)} · arrivé n° ${esc(r.n)}">${esc(tri.level === 'Standard' ? r.n : tri.level)}</span></td>
      <td><b>${esc(fullName(p))}</b><small>${esc(p.record_no)} · ${esc(p.sex || '—')} · ${r.age != null ? esc(r.age) + ' ans' : 'âge ?'}${r.reason ? ' · ' + esc(r.reason) : ''}</small></td>
      <td>${esc(hour(r.since))}<small>depuis ${esc(waited(r.since))}</small></td>
      <td><span class="step ${STEP_CLASS[r.step] || ''}">${esc(r.step)}</span>${r.urgent ? tag('URGENT', 'high') : ''}</td>
      <td class="alerts">${alerts || '<span class="hint">—</span>'}</td>
      <td>${cash}</td></tr>`;
  }).join('') : '<tr><td colspan="6" class="empty">Aucune visite ouverte. Ouvrez une visite depuis le dossier du patient.</td></tr>';
  const urgent = rows.filter(r => r.triage?.level === 'Urgent').map(r => r.visit_id);
  if (state.seenUrgent) urgent.filter(v => !state.seenUrgent.has(v)).forEach(v => {
    const r = rows.find(x => x.visit_id === v); toast(`Patient en priorité URGENTE : ${fullName(r.patient)}`, 'err');
  });
  state.seenUrgent = new Set(urgent);
  $$('#boardRows tr[data-pid]').forEach(tr => tr.onclick = async () => { await showView('dossiers'); await openPatient(tr.dataset.pid); });
}

// ---------------------------------------------------------------- Recherche
async function search(q = '') {
  const a = await api('/api/patients?q=' + encodeURIComponent(q));
  $('#results').innerHTML = a.length ? a.map(p => `<div class="patient-result ${p.id === state.active ? 'sel' : ''}" data-id="${esc(p.id)}">
      <div><b>${esc(fullName(p))}</b>
      <small>${esc(p.sex || '—')} · ${esc(p.birth_date ? dateFr(p.birth_date) : 'Naissance non renseignée')} · ${esc(p.phone || 'Téléphone non renseigné')}</small></div>
      <span class="mrn">${esc(p.record_no)}</span></div>`).join('') : '<div class="empty">Aucun dossier trouvé.</div>';
  $$('.patient-result').forEach(x => x.onclick = () => openPatient(x.dataset.id).catch(fail));
}
let searchTimer;
$('#search').oninput = e => { clearTimeout(searchTimer); searchTimer = setTimeout(() => search(e.target.value).catch(fail), 200); };

// ---------------------------------------------------------------- Dossier patient
async function openPatient(id, highlight = true) {
  state.active = id;
  const d = await api('/api/patient/' + id); state.detail = d;
  renderPatient(d);
  if (highlight) $$('.patient-result').forEach(x => x.classList.toggle('sel', x.dataset.id === id));
}

function allergyBanner(d) {
  if (d.allergies.length) return `<div class="allergy-strip">⚠ ALLERGIES : ${d.allergies.map(a => `<b>${esc(a.substance)}</b>${a.severity ? ` (${esc(a.severity)})` : ''}${a.reaction ? ' — ' + esc(a.reaction) : ''}`).join(' · ')}</div>`;
  if (d.patient.nka) return '<div class="allergy-strip none">Aucune allergie connue</div>';
  return '<div class="allergy-strip unknown">Allergies non renseignées — à demander au patient</div>';
}

function renderConsultation(c) {
  const v = c.data, line = [];
  if (v.poids) line.push(`Poids ${v.poids} kg`); if (v.taille) line.push(`Taille ${v.taille} m`); if (v.imc) line.push(`IMC ${v.imc}`);
  if (v.temperature) line.push(`T° ${v.temperature} °C`); if (v.ta_sys || v.ta_dia) line.push(`TA ${v.ta_sys || '?'}/${v.ta_dia || '?'} mmHg`);
  if (v.pouls) line.push(`Pouls ${v.pouls}/mn`); if (v.fr) line.push(`FR ${v.fr}/mn`);
  const all = state.ref.consultation.map(s => {
    const items = s.fields.filter(f => v[f.code]).map(f => `<div><span>${esc(f.label)}</span>${esc(v[f.code])} ${esc(f.unit)}</div>`);
    if (s.title.startsWith('Examen clinique') && v.imc) items.push(`<div><span>IMC (calculé)</span>${esc(v.imc)} kg/m²</div>`);
    if (s.title.startsWith('Données') && v.tranche_age) items.push(`<div><span>Tranche d'âge</span>${esc(v.tranche_age)}</div>`);
    return items.length ? `<b>${esc(s.title)}</b><div class="kv">${items.join('')}</div>` : '';
  }).join('');
  return `<div class="event"><span class="when">${esc(when(c.created_at))}</span><b>Fiche de consultation</b> <span class="pill">${esc(c.author)}</span>
    ${v.motifs ? `<p><b>Motifs :</b> ${esc(v.motifs)}</p>` : ''}
    ${line.length ? `<p>${esc(line.join(' · '))}</p>` : ''}
    ${v.diagnostic ? `<p><b>Diagnostic :</b> ${esc(v.diagnostic)}</p>` : ''}
    ${v.conduite ? `<p><b>Conduite à tenir :</b> ${esc(v.conduite)}</p>` : ''}
    <details><summary>Voir toute la fiche</summary>${all}</details>
    <button class="small ghost" data-printdoc="consultation:${esc(c.id)}">Imprimer la fiche</button></div>`;
}

function itemOf(key) { const [pk, code] = key.split('.'); return state.ref.panels[pk]?.items.find(i => i.code === code); }

function renderOrder(o) {
  const titles = o.panels.map(k => state.ref.panels[k]?.title || k).join(', ');
  const hasResults = Object.keys(o.results || {}).length > 0;
  let body = '';
  if (hasResults) {
    const rows = Object.entries(o.results).map(([key, val]) => {
      const it = itemOf(key); if (!it) return '';
      const fl = o.flags[key] || '', crit = o.critical_keys.includes(key);
      return `<tr class="${crit ? 'crit' : ''}"><td>${esc(it.label)}</td><td class="${fl || crit ? 'abn' : ''}">${esc(val)} ${crit ? '!!' : esc(ARROW[fl] || '')}</td><td>${esc(it.unit)}</td><td>${esc(it.norm)}</td></tr>`;
    }).join('');
    const abn = Object.values(o.flags).filter(Boolean).length;
    body = `<details ${o.critical ? 'open' : ''}><summary>${Object.keys(o.results).length} résultat(s)${abn ? ` dont ${abn} hors normes` : ''}</summary>
      <table class="mini"><tr><th>Paramètre</th><th>Résultat</th><th>Unité</th><th>Normes</th></tr>${rows}</table></details>`;
  } else if (o.status === 'Annulée') body = `<p>Annulée par ${esc(o.cancelled_by_name)} : ${esc(o.cancel_reason)}</p>`;
  else if (o.status !== 'Validée') body = '<p>En attente du laboratoire.</p>';
  const hist = (o.history || []).map(h => `<p class="amend">Rectifié le ${esc(when(h.at))} par ${esc(h.by_name)} : ${esc(h.reason)}</p>`).join('');
  let crit = '';
  if (o.critical && o.status === 'Validée') {
    crit = o.critical_ack_at ? `<p class="ack">Valeur critique prise en compte par ${esc(o.critical_ack_by_name)} le ${esc(when(o.critical_ack_at))}${o.critical_ack_note ? ' — ' + esc(o.critical_ack_note) : ''}</p>`
      : `<div class="crit-box">!! Valeur critique — à signaler sans délai au médecin. ${can(CARE) ? `<button class="small danger" data-ack="${esc(o.id)}">Prendre en compte</button>` : ''}</div>`;
  }
  const printable = (can(LAB) || o.status === 'Validée') && o.status !== 'Annulée';
  return `<div class="event ${o.critical && !o.critical_ack_at ? 'critical' : ''}"><span class="when">${esc(when(o.ordered_at))}</span><b>Analyses n° ${esc(o.order_no)}</b>
    <span class="pill st-${esc(o.status)}">${esc(o.status)}</span>${o.priority === 'Urgent' ? ' ' + tag('URGENT', 'high') : ''}
    <p>${esc(titles)}${o.prescriber ? ' · Prescripteur : ' + esc(o.prescriber) : ''}</p>${crit}${body}${hist}
    ${printable ? `<button class="small ghost" data-printdoc="lab:${esc(o.id)}">Fiche de résultats</button>` : ''}
    ${o.status === 'Demandée' && can(CARE) ? `<button class="small ghost" data-cancel="${esc(o.id)}">Annuler la demande</button>` : ''}</div>`;
}

function renderPrescription(x) {
  return `<div class="event"><span class="when">${esc(when(x.created_at))}</span><b>Ordonnance</b> <span class="pill">${esc(x.prescriber)}</span>
    <ol class="rx-mini">${x.items.map(i => `<li><b>${esc(i.drug)}</b> — ${esc(i.dosage)}${i.duration ? ' · ' + esc(i.duration) : ''}${i.quantity ? ' · Qté ' + esc(i.quantity) : ''}</li>`).join('')}</ol>
    ${x.notes ? `<p>${esc(x.notes)}</p>` : ''}${x.override_reason ? `<p class="amend">Alerte allergie outrepassée : ${esc(x.override_reason)}</p>` : ''}
    <button class="small ghost" data-printdoc="prescription:${esc(x.id)}">Imprimer l'ordonnance</button></div>`;
}

function renderInvoice(x) {
  return `<div class="event"><span class="when">${esc(when(x.created_at))}</span><b>Facture n° ${esc(String(x.invoice_no).padStart(6, '0'))}</b>
    <span class="pill inv-${esc(x.status.replace(' ', '-'))}">${esc(x.status)}</span>
    <p>${esc(x.items.map(i => i.label).join(' · '))}</p><p>Total ${esc(money(x.total))} · Part patient ${esc(money(x.patient_share))} · Payé ${esc(money(x.paid))}</p>
    <button class="small ghost" data-printdoc="invoice:${esc(x.id)}">Reçu</button></div>`;
}

function renderRecord(r) {
  return `<div class="event"><span class="when">${esc(when(r.created_at))}</span><b>${esc(r.title)}</b>${r.body ? `<p>${esc(r.body)}</p>` : ''}
    <span class="pill">${esc(r.department)} · ${esc(r.kind)}</span></div>`;
}

function vitalsTrend(cons) {
  const rows = cons.filter(c => ['poids', 'temperature', 'ta_sys', 'pouls', 'imc'].some(k => c.data[k])).slice(0, 6);
  if (rows.length < 1) return '';
  return `<details class="trend" open><summary>Évolution des constantes</summary><table class="mini"><tr><th>Date</th><th>Poids</th><th>IMC</th><th>T°</th><th>TA</th><th>Pouls</th><th>FR</th></tr>
    ${rows.map(c => { const v = c.data; return `<tr><td>${esc(dateFr(c.created_at))}</td><td>${esc(v.poids || '')}</td><td>${esc(v.imc || '')}</td><td class="${num(v.temperature) >= 38.5 ? 'abn' : ''}">${esc(v.temperature || '')}</td>
      <td class="${num(v.ta_sys) >= 140 || num(v.ta_dia) >= 90 ? 'abn' : ''}">${v.ta_sys || v.ta_dia ? esc(`${v.ta_sys || '?'}/${v.ta_dia || '?'}`) : ''}</td><td>${esc(v.pouls || '')}</td><td>${esc(v.fr || '')}</td></tr>`; }).join('')}</table></details>`;
}

function renderPatient(d) {
  const p = d.patient, lastAge = d.consultations.find(c => c.data.age)?.data.age;
  const age = d.age ?? lastAge;
  const visitOpen = d.visits.find(v => v.status === 'Ouverte');
  const groups = new Map(d.visits.map(v => [v.id, { visit: v, items: [] }]));
  const loose = { visit: null, items: [] };
  const add = (vid, at, html) => (groups.get(vid) || loose).items.push({ at, html });
  d.consultations.forEach(c => add(c.visit_id, c.created_at, renderConsultation(c)));
  d.lab_orders.forEach(o => add(o.visit_id, o.ordered_at, renderOrder(o)));
  d.prescriptions.forEach(x => add(x.visit_id, x.created_at, renderPrescription(x)));
  d.invoices.forEach(x => add(x.visit_id, x.created_at, renderInvoice(x)));
  d.records.forEach(r => add(r.visit_id, r.created_at, renderRecord(r)));
  const block = g => {
    g.items.sort((a, b) => b.at.localeCompare(a.at));
    const head = g.visit ? `<b>Visite du ${esc(when(g.visit.created_at))}</b>${g.visit.reason ? ' · ' + esc(g.visit.reason) : ''} <span class="pill st-${esc(g.visit.status)}">${esc(g.visit.status)}</span>` : '<b>Hors visite</b>';
    return `<div class="visit"><header><span>${head}</span></header>${g.items.map(i => i.html).join('') || '<div class="empty">Aucune entrée visible pour ce rôle.</div>'}</div>`;
  };
  const blocks = [...groups.values()].map(block).join('') + (loose.items.length ? block(loose) : '');
  const facts = [p.sex === 'F' ? 'Féminin' : p.sex === 'M' ? 'Masculin' : 'Sexe non renseigné', age != null ? age + ' ans' : 'Âge inconnu',
    p.birth_date ? 'né(e) le ' + dateFr(p.birth_date) : '', p.phone, p.social_protection].filter(Boolean);
  const chips = [
    d.blood_group ? tag('Groupe ' + d.blood_group, 'info') : '',
    ...d.problems.map(x => tag(x + ' connu(e)', 'warn')),
    ...d.alerts.map(a => a.order_id ? `<span class="tag high blink">${esc(a.text)}</span>` : tag(a.text, a.level))
  ].join('');
  const noteRoles = Object.values(DEPT_ROLE).flat();
  $('#patient').innerHTML = `<div class="banner"><div class="pt-id">${avatar(p)}<div><h3>${esc(fullName(p))}</h3><div class="meta">${esc(facts.join(' · '))}</div></div></div>
      <span class="mrn big">${esc(p.record_no)}</span></div>
    ${allergyBanner(d)}
    ${chips ? `<div class="chips-line">${chips}</div>` : ''}
    <div class="toolbar">
      <div class="act-main">
        ${can(CARE) ? actTile('btnConsult', 'consult', 'Fiche de consultation', 'Constantes, examen, conduite') : ''}
        ${can(CARE) ? actTile('btnRx', 'rx', 'Ordonnance', 'Doses vérifiées au poids') : ''}
        ${can(CARE) ? actTile('btnLab', 'lab', 'Analyses', 'Demande au laboratoire') : ''}
        ${can(BILLING) ? actTile('btnBill', 'bill', 'Facturer', 'Prestations et paiement') : ''}
      </div>
      <div class="act-more">
        ${can(FRONT) && !visitOpen ? '<button id="btnVisit" class="small">＋ Ouvrir une visite</button>' : ''}
        ${can(CARE) ? '<button id="btnAllergy" class="small ghost">Allergies</button>' : ''}
        ${can([...FRONT, ...BILLING]) ? '<button id="btnContact" class="small ghost">Contacter le patient</button>' : ''}
        ${can(noteRoles) ? '<button id="btnNote" class="small ghost">Note</button>' : ''}
        ${can(FRONT) ? '<button id="btnEdit" class="small ghost">Modifier l\'identité</button>' : ''}
        ${can(FRONT) && visitOpen ? '<button id="btnClose" class="small ghost">Clôturer la visite</button>' : ''}
      </div>
    </div>
    ${visitOpen ? '' : '<p class="hint">Aucune visite ouverte : les nouvelles entrées seront classées « Hors visite ».</p>'}
    ${can(CARE) ? vitalsTrend(d.consultations) : ''}
    ${blocks || '<div class="empty">Aucune visite.</div>'}`;
  const on = (sel, fn) => { const b = $(sel); if (b) b.onclick = fn; };
  on('#btnVisit', async () => {
    const reason = await ask({ title: 'Ouvrir une visite', label: 'Motif de la venue', type: 'text', required: false, ok: 'Ouvrir', value: 'Consultation' });
    if (reason !== null) api('/api/visits', { patient_id: p.id, reason }).then(refreshAll).catch(fail);
  });
  on('#btnClose', async () => { if (await ask({ title: 'Clôturer la visite ?', text: 'Le patient sortira du tableau du jour.', type: 'none', ok: 'Clôturer' })) api('/api/visits/close', { visit_id: visitOpen.id }).then(refreshAll).catch(fail); });
  on('#btnEdit', () => openPatientDialog(p));
  on('#btnAllergy', openAllergyDialog);
  on('#btnConsult', openConsultDialog);
  on('#btnRx', openRxDialog);
  on('#btnLab', openLabDialog);
  on('#btnBill', async () => { state.billPid = p.id; state.billDirty = false; await showView('caisse'); });
  on('#btnContact', () => openContact(d.patient));
  on('#btnNote', () => { $('#noteForm').reset(); $('#noteDialog').showModal(); });
  bindDocButtons($('#patient'));
}

function bindDocButtons(root) {
  $$('[data-printdoc]', root).forEach(b => b.onclick = () => { const [k, id] = b.dataset.printdoc.split(':'); openPrint(k, id); });
  $$('[data-ack]', root).forEach(b => b.onclick = async () => {
    const note = await ask({ title: 'Prise en compte de la valeur critique', text: 'Confirmez que le médecin ou le patient a été informé.', label: 'Action menée (facultatif)', required: false, ok: 'Je prends en compte' });
    if (note !== null) api('/api/lab-orders/ack', { id: b.dataset.ack, note }).then(() => { toast('Prise en compte enregistrée.'); return refreshAll(); }).catch(fail);
  });
  $$('[data-cancel]', root).forEach(b => b.onclick = async () => {
    const reason = await ask({ title: 'Annuler la demande d\'analyses', label: 'Motif (obligatoire)', ok: 'Annuler la demande', danger: true });
    if (reason) api('/api/lab-orders/cancel', { id: b.dataset.cancel, reason }).then(() => { toast('Demande annulée.'); return refreshAll(); }).catch(fail);
  });
}

// ---------------------------------------------------------------- Dialogues
// Les dialogues de saisie demandent confirmation avant d'abandonner une saisie commencée.
const GUARDED = ['patientDialog', 'consultDialog', 'rxDialog', 'labDialog', 'noteDialog'];
const dirty = new Set();
GUARDED.forEach(id => {
  const dlg = $('#' + id);
  $('form', dlg).addEventListener('input', () => dirty.add(id));
  dlg.addEventListener('close', () => dirty.delete(id));
  dlg.addEventListener('cancel', e => { if (dirty.has(id)) { e.preventDefault(); closeGuarded(dlg); } });
});
async function closeGuarded(dlg) {
  if (dirty.has(dlg.id) && !await ask({ title: 'Abandonner la saisie ?', text: 'Les informations saisies dans ce formulaire seront perdues.', type: 'none', ok: 'Abandonner', danger: true })) return;
  dirty.delete(dlg.id); dlg.close();
}
$$('[data-close]').forEach(b => b.onclick = () => { const dlg = b.closest('dialog'); return GUARDED.includes(dlg.id) ? closeGuarded(dlg) : dlg.close(); });
window.addEventListener('beforeunload', e => { if (state.me && (dirty.size || state.labDirty || state.billDirty)) { e.preventDefault(); e.returnValue = ''; } });

function fieldHtml(f, name) {
  const full = f.kind === 'textarea' ? ' class="full"' : '';
  const label = esc(f.label) + (f.unit ? ` (${esc(f.unit)})` : '');
  let input;
  if (f.kind === 'choice') input = `<select name="${name}"><option value=""></option>${f.options.map(o => `<option>${esc(o)}</option>`).join('')}</select>`;
  else if (f.kind === 'textarea') input = `<textarea name="${name}" rows="2"></textarea>`;
  else if (f.kind === 'date') input = `<input type="date" name="${name}">`;
  else if (f.kind === 'num') input = `<input name="${name}" inputmode="decimal" autocomplete="off">`;
  else input = `<input name="${name}" autocomplete="off">`;
  return `<label${full}>${label}${input}</label>`;
}
const patientFieldSpec = k => { const pf = state.ref.patient_fields; return { label: PATIENT_LABELS[k], kind: k === 'birth_date' ? 'date' : pf[k].length ? 'choice' : 'text', options: pf[k] }; };

// Patient : création et modification, avec détection des doublons
function buildPatientForm() {
  $('#patientFields').innerHTML = `<label>Nom *<input name="last_name" required></label><label>Prénom *<input name="first_name" required></label>
    <label>Deuxième prénom<input name="middle_name"></label>` + Object.keys(PATIENT_LABELS).map(k => fieldHtml(patientFieldSpec(k), k)).join('');
}
$('#newPatient').onclick = () => openPatientDialog(null);
function openPatientDialog(p) {
  const form = $('#patientForm'); form.reset(); form.dataset.id = p?.id || ''; form.dataset.confirm = '';
  $('#dupBox').hidden = true;
  $('#patientEyebrow').textContent = p ? 'DOSSIER ' + p.record_no : 'NOUVEAU DOSSIER';
  $('#patientTitle').textContent = p ? "Modifier l'identité" : 'Enregistrer un patient';
  $('#patientSubmit').textContent = p ? 'Enregistrer' : 'Créer le dossier';
  if (p) for (const el of form.elements) if (el.name && p[el.name] != null) el.value = p[el.name];
  form.elements.sex.required = true;
  $('#patientDialog').showModal();
}
$('#patientForm').onsubmit = async e => {
  e.preventDefault(); const form = e.target;
  const data = Object.fromEntries(new FormData(form));
  try {
    if (form.dataset.id) {
      await api('/api/patients/update', { patient_id: form.dataset.id, ...data });
      $('#patientDialog').close(); toast('Identité mise à jour.'); return refreshAll();
    }
    const p = await api('/api/patients', { ...data, confirm_duplicate: form.dataset.confirm === '1' });
    $('#patientDialog').close(); toast(`Dossier ${p.record_no} créé.`);
    await showView('dossiers'); $('#search').value = p.record_no; await search(p.record_no); await openPatient(p.id); await summary();
  } catch (x) {
    if (x.status !== 409 || !x.body.duplicates) return fail(x);
    const box = $('#dupBox'); box.hidden = false; form.dataset.confirm = '1';
    box.innerHTML = `<b>⚠ Un dossier semblable existe déjà.</b> Vérifiez avant de créer un doublon :` + x.body.duplicates.map(d =>
      `<div class="dup-row"><span>${esc(fullName(d))} · ${esc(dateFr(d.birth_date) || 'naissance ?')} · ${esc(d.phone || '')} <span class="mrn">${esc(d.record_no)}</span></span>
       <button type="button" class="small" data-open="${esc(d.id)}">C'est ce patient</button></div>`).join('') +
      '<p class="hint">Si c\'est une autre personne, cliquez à nouveau sur « Créer le dossier ».</p>';
    $$('[data-open]', box).forEach(b => b.onclick = async () => { $('#patientDialog').close(); await showView('dossiers'); await openPatient(b.dataset.open); });
  }
};

// Consultation
function buildConsultForm() {
  const identity = Object.keys(PATIENT_LABELS).map(k => fieldHtml(patientFieldSpec(k), 'p.' + k)).join('');
  $('#consultFields').innerHTML = `<fieldset><legend>Identité du patient</legend><div class="cols">${identity}</div></fieldset>` +
    state.ref.consultation.map(s => `<fieldset><legend>${esc(s.title)}</legend><div class="cols">${s.fields.map(f => fieldHtml(f, 'c.' + f.code)).join('')}</div></fieldset>`).join('');
}
function openConsultDialog() {
  const form = $('#consultForm'), d = state.detail; form.reset();
  for (const k of Object.keys(PATIENT_LABELS)) form.elements['p.' + k].value = d.patient[k] || '';
  if (d.age != null) form.elements['c.age'].value = d.age;
  form.elements['c.type_visite'].value = 'Consultant';
  $('#consultAllergies').innerHTML = allergyBanner(d);
  $('#liveAlerts').textContent = '';
  $('#consultDialog').showModal();
}
$('#consultForm').oninput = e => {
  if (!['c.poids', 'c.taille'].includes(e.target.name)) return;
  const f = e.currentTarget.elements, w = num(f['c.poids'].value), h = num(f['c.taille'].value);
  $('#liveAlerts').textContent = w && h ? `IMC calculé : ${(w / (h * h)).toFixed(1).replace('.', ',')} kg/m²` : '';
};
$('#consultForm').onsubmit = async e => {
  e.preventDefault();
  const data = {}, patient = {};
  for (const [k, v] of new FormData(e.target)) (k.startsWith('p.') ? patient : data)[k.slice(2)] = v;
  try {
    const r = await api('/api/consultations', { patient_id: state.active, data, patient });
    $('#consultDialog').close();
    toast(r.alerts.length ? 'Fiche enregistrée — alertes : ' + r.alerts.map(a => a.text).join(', ') : 'Fiche enregistrée.', r.alerts.some(a => a.level === 'high') ? 'err' : 'ok');
    await refreshAll();
  } catch (x) { fail(x); }
};

// Allergies
function openAllergyDialog() {
  renderAllergyList(); $('#allergyForm').reset(); $('#allergyDialog').showModal();
}
function renderAllergyList() {
  const d = state.detail;
  $('#allergyList').innerHTML = (d.allergies.length ? d.allergies.map(a => `<div class="allergy-row"><span><b>${esc(a.substance)}</b> ${a.severity ? tag(a.severity, a.severity.startsWith('Sévère') ? 'high' : 'warn') : ''} ${esc(a.reaction)}</span>
      <button type="button" class="small ghost" data-rm="${esc(a.id)}">Retirer</button></div>`).join('') : allergyBanner(d));
  $$('[data-rm]', $('#allergyList')).forEach(b => b.onclick = async () => {
    const ok = await ask({ title: 'Retirer cette allergie ?', text: 'Le retrait est tracé dans le journal.', type: 'none', ok: 'Retirer', danger: true });
    if (ok) { await api('/api/allergies/remove', { id: b.dataset.rm }).catch(fail); await openPatient(state.active, false); $('#allergyDialog').open || $('#allergyDialog').showModal(); renderAllergyList(); }
  });
}
$('#allergyForm').onsubmit = async e => {
  e.preventDefault(); const f = Object.fromEntries(new FormData(e.target));
  if (!f.substance) return toast('Indiquez la substance ou la classe.', 'err');
  try { await api('/api/allergies', { patient_id: state.active, ...f }); e.target.reset(); await openPatient(state.active, false); renderAllergyList(); toast('Allergie ajoutée.'); } catch (x) { fail(x); }
};
$('#nkaBtn').onclick = async () => {
  try { await api('/api/allergies', { patient_id: state.active, none: true }); await openPatient(state.active, false); renderAllergyList(); toast('« Aucune allergie connue » enregistré.'); } catch (x) { fail(x); }
};

// Ordonnance (avec contrôle des allergies côté serveur)
const DOSAGES = ['1 cp × 3/jour', '1 cp × 2/jour', '1 cp/jour', '2 cp × 2/jour', '4 cp × 2/jour pendant 3 jours', '1 cuillère-mesure × 3/jour', '1 injection/jour', '1 sachet après chaque selle liquide'];
const DURATIONS = ['1 jour', '3 jours', '5 jours', '7 jours', '10 jours', '14 jours', '1 mois', '3 mois'];
document.body.insertAdjacentHTML('beforeend', `<datalist id="dosageList">${DOSAGES.map(x => `<option value="${esc(x)}">`).join('')}</datalist><datalist id="durationList">${DURATIONS.map(x => `<option value="${esc(x)}">`).join('')}</datalist>`);
function rxLine() {
  const tr = document.createElement('tr'); tr.className = 'rx-line';
  tr.innerHTML = `<td><input name="drug" list="drugList" placeholder="Médicament (DCI ou nom commercial, dosage, forme)"></td><td><input name="dosage" list="dosageList" placeholder="Ex. 1 cp × 3/jour"></td>
    <td><input name="duration" list="durationList" placeholder="Ex. 5 jours"></td><td><input name="quantity" placeholder="Ex. 1 boîte"></td><td><button type="button" class="small ghost" title="Retirer">×</button></td>`;
  const note = document.createElement('tr'); note.className = 'rx-note'; note.hidden = true; note.innerHTML = '<td colspan="5"></td>';
  tr.note = note;
  $('button', tr).onclick = () => { tr.remove(); note.remove(); rxCheckSoon(); };
  $('#rxLines').append(tr, note); return tr;
}
const rxItems = () => $$('#rxLines tr.rx-line').map(tr => ({ tr, ...Object.fromEntries($$('input', tr).map(i => [i.name, i.value.trim()])) })).filter(x => x.drug);
let rxTimer, rxSeq = 0;
function rxCheckSoon() { clearTimeout(rxTimer); rxTimer = setTimeout(() => rxCheck().catch(() => {}), 450); }
async function rxCheck() {
  const lines = rxItems(), seq = ++rxSeq;
  const r = await api('/api/prescriptions/check', { patient_id: state.active, weight: $('#rxForm').elements.weight.value, items: lines.map(({ tr, ...x }) => x) }, 0, true);
  if (seq === rxSeq) renderRxCheck(r, lines);
}
// Sous chaque ligne : dose conseillée pour le poids, alertes allergie et dose, en direct pendant la saisie.
function renderRxCheck(r, lines = rxItems()) {
  $$('#rxLines tr.rx-note').forEach(n => { n.hidden = true; });
  lines.forEach((l, i) => {
    const parts = [
      r.hints[i] ? `<span class="dose-hint"><b>Dose conseillée</b> ${esc(r.hints[i])}</span>` : '',
      ...r.conflicts.filter(c => c.drug === l.drug).map(c => tag('Allergie : ' + c.allergies.join(', '), 'high')),
      ...r.alerts.filter(x => x.line === i).map(x => tag(x.text, x.level))];
    if (parts.join('')) { l.tr.note.hidden = false; $('td', l.tr.note).innerHTML = parts.join(''); }
  });
  $('#rxGeneral').innerHTML = r.alerts.filter(x => x.line == null).map(x => tag(x.text, x.level)).join('');
  const w = $('#rxForm').elements.weight;
  w.placeholder = r.weight && !w.value ? `${String(r.weight).replace('.', ',')} kg (consultation)` : 'Ex. 12,5';
}
$('#rxAdd').onclick = () => $('input', rxLine()).focus();
$('#rxForm').addEventListener('input', e => { if (e.target.name !== 'override_reason') rxCheckSoon(); });
function openRxDialog() {
  const form = $('#rxForm'); form.reset(); $('#rxLines').innerHTML = ''; rxLine(); rxLine();
  form.elements.prescriber.value = state.me.full_name || state.me.username;
  const last = state.detail.consultations.find(c => c.data.poids);
  if (last && Date.now() - new Date(last.created_at) < 30 * 864e5) form.elements.weight.value = last.data.poids;
  $('#rxAllergies').innerHTML = allergyBanner(state.detail); $('#rxGeneral').innerHTML = '';
  $('#rxConflict').hidden = true; $('#rxConflict').innerHTML = '';
  $('#rxDialog').showModal(); rxCheck().catch(() => {});
}
$('#rxForm').onsubmit = async e => {
  e.preventDefault(); const form = e.target;
  const items = rxItems().map(({ tr, ...x }) => x);
  const override = form.elements.override_reason?.value.trim() || '';
  try {
    const r = await api('/api/prescriptions', { patient_id: state.active, items, weight: form.elements.weight.value, prescriber: form.elements.prescriber.value, notes: form.elements.notes.value, override_reason: override });
    dirty.delete('rxDialog'); $('#rxDialog').close(); toast('Ordonnance enregistrée.'); openPrint('prescription', r.id); await refreshAll();
  } catch (x) {
    if (x.status !== 409 || !('blocking' in x.body)) return fail(x);
    renderRxCheck(x.body);
    const box = $('#rxConflict'); box.hidden = false;
    const lines = [...x.body.conflicts.map(c => `<p><b>${esc(c.drug)}</b> : le patient est allergique à <b>${esc(c.allergies.join(', '))}</b>.</p>`),
      ...x.body.alerts.filter(y => y.level === 'high').map(y => `<p>${y.drug ? `<b>${esc(y.drug)}</b> : ` : ''}${esc(y.text)}</p>`)];
    box.innerHTML = `<b>⚠ ALERTE DE SÉCURITÉ</b>${lines.join('')}
      <label>Pour prescrire quand même, indiquez le motif (tracé dans le journal)<textarea name="override_reason" rows="2" required></textarea></label>`;
    box.querySelector('textarea').focus();
  }
};

// Analyses
function openLabDialog() {
  const form = $('#labForm'), d = state.detail; form.reset();
  form.elements.prescriber.value = state.me.full_name || state.me.username;
  const open = d.visits.find(v => v.status === 'Ouverte');
  const last = d.consultations.find(c => open && c.visit_id === open.id);
  if (last?.data.motifs) form.elements.clinical_info.value = last.data.motifs;
  $('#labDialog').showModal();
}
$('#labForm').onsubmit = async e => {
  e.preventDefault(); const f = new FormData(e.target);
  try {
    const r = await api('/api/lab-orders', { patient_id: state.active, panels: f.getAll('panels'), priority: f.get('priority'), prescriber: f.get('prescriber'), clinical_info: f.get('clinical_info') });
    $('#labDialog').close(); toast(`Demande n° ${r.order_no} envoyée au laboratoire.`); await refreshAll();
  } catch (x) { fail(x); }
};

$('#noteForm').onsubmit = async e => {
  e.preventDefault();
  try { await api('/api/records', { patient_id: state.active, ...Object.fromEntries(new FormData(e.target)) }); $('#noteDialog').close(); await refreshAll(); } catch (x) { fail(x); }
};

// ---------------------------------------------------------------- Laboratoire
$$('#labFilter .chip').forEach(b => b.onclick = () => {
  state.labStatus = b.dataset.status;
  $$('#labFilter .chip').forEach(x => x.classList.toggle('on', x === b));
  loadWorklist().catch(fail);
});

async function loadWorklist() {
  const list = await api('/api/lab-orders?status=' + encodeURIComponent(state.labStatus));
  $('#worklist').innerHTML = list.length ? list.map(o => {
    const pending = ['Demandée', 'Saisie'].includes(o.status);
    return `<div class="order ${o.id === state.labActive ? 'sel' : ''} ${o.priority === 'Urgent' && pending ? 'urgent' : ''}" data-id="${esc(o.id)}">
      <b>N° ${esc(o.order_no)} · ${esc(o.patient.last_name)} ${esc(o.patient.first_name)}</b> <span class="pill st-${esc(o.status)}">${esc(o.status)}</span>
      ${o.priority === 'Urgent' && pending ? tag('URGENT', 'high') : ''}${o.critical ? tag('!! critique', 'high') : ''}
      <small>${esc(o.patient.record_no)} · ${esc(o.panels.map(k => state.ref.panels[k]?.title || k).join(', '))}</small>
      <small>Demandé le ${esc(when(o.ordered_at))} par ${esc(o.prescriber)}${pending ? ` · <b>attente ${esc(waited(o.ordered_at))}</b>` : ''}
      · <span class="pay pay-${esc(o.payment.replace(' ', '-'))}">${esc(o.payment)}</span></small></div>`;
  }).join('') : '<div class="empty">Aucune demande.</div>';
  $$('.order').forEach(x => x.onclick = async () => {
    if (state.labDirty && x.dataset.id !== state.labActive && !await ask({ title: 'Abandonner la saisie ?', text: 'Des résultats non enregistrés seront perdus.', type: 'none', ok: 'Continuer', danger: true })) return;
    state.labAmend = false; openOrder(x.dataset.id).catch(fail);
  });
}

async function openOrder(id) {
  const o = await api('/api/lab-orders/' + id);
  if (state.labActive !== id) state.labAmend = false;
  state.labActive = id; state.labDirty = false;
  $$('.order').forEach(x => x.classList.toggle('sel', x.dataset.id === id));
  const p = o.patient, amend = state.labAmend && o.status === 'Validée';
  const locked = (o.status === 'Validée' && !amend) || o.status === 'Annulée';
  const panels = o.panels.map(pk => {
    const panel = state.ref.panels[pk];
    const rows = panel.items.map(it => {
      if (it.kind === 'heading') return `<tr class="sub"><td colspan="6">${esc(it.label)}</td></tr>`;
      if (it.kind === 'note') return `<tr class="note"><td colspan="6">${esc(it.label)}</td></tr>`;
      const key = `${pk}.${it.code}`, val = o.results[key] || '', fl = flag(it, val), crit = critical(it.code, val);
      const prev = o.previous[it.code];
      let input;
      if (it.kind === 'choice') input = `<select name="${esc(key)}"><option value=""></option>${it.options.map(x => `<option ${x === val ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select>`;
      else if (it.long) input = `<textarea name="${esc(key)}" rows="2">${esc(val)}</textarea>`;
      else input = `<input name="${esc(key)}" value="${esc(val)}" class="${crit ? 'crit' : fl ? 'flag-' + fl : ''}" ${it.kind === 'num' ? 'inputmode="decimal"' : ''} autocomplete="off">`;
      return `<tr><td>${esc(it.label)}</td><td>${input}</td><td class="arrow">${crit ? '!!' : esc(ARROW[fl] || '')}</td><td class="unit">${esc(it.unit)}</td><td class="norm">${esc(it.norm)}</td>
        <td class="prev">${prev ? `${esc(prev.value)} <small>${esc(dateFr(prev.date))}</small>` : ''}</td></tr>`;
    }).join('');
    return `<div class="panel"><h4>${esc(panel.section)}</h4><table class="entry"><tr class="cols-head"><td></td><td></td><td></td><td>Unité</td><td>Normes</td><td>Antériorité</td></tr>${rows}</table>${panel.instrument ? `<p class="hint">${esc(panel.instrument)}</p>` : ''}</div>`;
  }).join('');
  const mine = o.entered_by_name === (state.me.full_name || state.me.username);
  const canValidate = can(LAB_VERIFY) && o.status === 'Saisie' && !mine;
  const hist = o.history.map(h => `<p class="amend">Rectifié le ${esc(when(h.at))} par ${esc(h.by_name)} : ${esc(h.reason)}</p>`).join('');
  $('#labEditor').innerHTML = `<form id="resultForm">
    <div class="lab-head"><div><h3>${esc(fullName(p))} ${o.priority === 'Urgent' ? tag('URGENT', 'high') : ''}</h3>
      <div class="hint">${esc(p.record_no)} · ${esc(p.sex || '—')} · ${o.age != null ? esc(o.age) + ' ans' : 'âge inconnu'} · Demande n° ${esc(o.order_no)} · Prescripteur : ${esc(o.prescriber)}</div>
      ${o.clinical_info ? `<div class="hint">Renseignements cliniques : ${esc(o.clinical_info)}</div>` : ''}
      <div class="hint">${o.entered_by_name ? `Saisi par ${esc(o.entered_by_name)} le ${esc(when(o.entered_at))}` : 'Pas encore saisi'}${o.verified_by_name ? ` · Validé par ${esc(o.verified_by_name)} le ${esc(when(o.verified_at))}` : ''}</div>
      ${o.status === 'Annulée' ? `<div class="hint">Annulée par ${esc(o.cancelled_by_name)} : ${esc(o.cancel_reason)}</div>` : ''}${hist}</div>
      <span class="pill st-${esc(o.status)}">${esc(o.status)}</span></div>
    ${amend ? '<div class="crit-box info">Mode rectification : modifiez les valeurs puis enregistrez avec un motif. L\'ancienne version reste conservée.</div>' : ''}
    <fieldset ${locked ? 'disabled' : ''}><label>Date du prélèvement<input type="date" name="sample_date" value="${esc(o.sample_date || today())}"></label>${panels}</fieldset>
    <div class="lab-actions">
      <span class="hint" id="critHint"></span>
      ${o.status === 'Demandée' ? '<button type="button" id="btnCancelOrder" class="ghost">Annuler la demande</button>' : ''}
      ${!locked ? `<button type="submit">${amend ? 'Enregistrer la rectification' : 'Enregistrer les résultats'}</button>` : ''}
      ${amend ? '<button type="button" id="btnAmendStop" class="ghost">Abandonner</button>' : ''}
      ${o.status === 'Validée' && !amend && can(LAB_VERIFY) ? '<button type="button" id="btnAmend" class="ghost">Rectifier</button>' : ''}
      ${can(LAB_VERIFY) && o.status === 'Saisie' && mine ? '<span class="hint">La validation doit être faite par une autre personne.</span>' : ''}
      ${canValidate ? '<button type="button" id="btnValidate" class="danger">Valider (biologiste)</button>' : ''}
      ${o.status !== 'Annulée' ? '<button type="button" id="btnPrint" class="ghost">Fiche de résultats</button>' : ''}
    </div></form>`;
  const form = $('#resultForm');
  const countCrit = () => { const n = $$('input.crit', form).length; $('#critHint').innerHTML = n ? `<b class="abn">${n} valeur(s) critique(s) !!</b> — prévenir le prescripteur` : ''; };
  countCrit();
  form.oninput = e => {
    state.labDirty = true;
    const key = e.target.name, [pk, code] = (key || '').split('.');
    const it = state.ref.panels[pk]?.items.find(i => i.code === code);
    if (it?.kind === 'num') {
      const fl = flag(it, e.target.value), crit = critical(code, e.target.value);
      e.target.className = crit ? 'crit' : fl ? 'flag-' + fl : '';
      e.target.closest('tr').querySelector('.arrow').textContent = crit ? '!!' : ARROW[fl] || '';
      countCrit();
    }
  };
  form.onsubmit = async e => {
    e.preventDefault(); const results = {};
    for (const [k, v] of new FormData(form)) if (k !== 'sample_date') results[k] = v;
    try {
      if (amend) {
        const reason = await ask({ title: 'Motif de la rectification', text: 'Le compte rendu indiquera la date, l\'auteur et le motif.', label: 'Motif (obligatoire)', ok: 'Rectifier' });
        if (!reason) return;
        await api('/api/lab-orders/amend', { id, results, reason }); state.labAmend = false; toast('Résultat rectifié.');
      } else {
        const r = await api('/api/lab-orders/results', { id, sample_date: form.elements.sample_date.value, results, base: o.entered_at || '' });
        toast(r.critical.length ? `Enregistré — ${r.critical.length} valeur(s) critique(s) : prévenir le prescripteur` : 'Résultats enregistrés.', r.critical.length ? 'err' : 'ok');
      }
      state.labDirty = false; await openOrder(id); await loadWorklist(); await summary();
    } catch (x) { fail(x); }
  };
  const on = (sel, fn) => { const b = $(sel); if (b) b.onclick = fn; };
  on('#btnValidate', async () => {
    if (state.labDirty) return toast('Enregistrez d\'abord les modifications avant de valider.', 'err');
    if (!await ask({ title: 'Valider ces résultats ?', text: 'Après validation, toute modification passera par une rectification motivée.', type: 'none', ok: 'Valider', danger: true })) return;
    try { const r = await api('/api/lab-orders/validate', { id }); toast(r.critical ? 'Validé — VALEUR CRITIQUE : appeler le prescripteur' : 'Résultats validés.', r.critical ? 'err' : 'ok'); await openOrder(id); await loadWorklist(); await summary(); } catch (x) { fail(x); }
  });
  on('#btnAmend', () => { state.labAmend = true; openOrder(id).catch(fail); });
  on('#btnAmendStop', () => { state.labAmend = false; openOrder(id).catch(fail); });
  on('#btnCancelOrder', async () => {
    const reason = await ask({ title: 'Annuler la demande', label: 'Motif (obligatoire)', ok: 'Annuler la demande', danger: true });
    if (reason) try { await api('/api/lab-orders/cancel', { id, reason }); toast('Demande annulée.'); await openOrder(id); await loadWorklist(); await summary(); } catch (x) { fail(x); }
  });
  on('#btnPrint', () => openPrint('lab', id));
}

// ---------------------------------------------------------------- Caisse
async function loadJournal() {
  const day = $('#journalDate')?.value || today();
  const j = await api('/api/cash-journal?date=' + day);
  $('#journal').innerHTML = `<div class="journal-head"><h2>Journal de caisse</h2><input type="date" id="journalDate" value="${esc(j.date)}">
    <button class="small ghost" id="journalPrint">Imprimer</button></div>
    <div class="journal-grid"><div><small>Encaissé</small><b>${esc(money(j.total))}</b></div>
    ${Object.entries(j.by_method).map(([m, v]) => `<div><small>${esc(m)}</small><b>${esc(money(v))}</b></div>`).join('')}
    <div><small>Factures émises</small><b>${esc(j.invoices)}</b></div><div><small>Pris en charge (CMU, assurances)</small><b>${esc(money(j.covered))}</b></div></div>
    ${j.payments.length ? `<details><summary>${j.payments.length} paiement(s)</summary><table class="mini"><tr><th>Heure</th><th>Reçu</th><th>Patient</th><th>Mode</th><th>Caissier</th><th>Montant</th></tr>
      ${j.payments.map(x => `<tr><td>${esc(hour(x.created_at))}</td><td>${esc(String(x.invoice_no).padStart(6, '0'))}</td><td>${esc(x.last_name)} ${esc(x.first_name)}</td><td>${esc(x.method)}${x.reference ? ' · ' + esc(x.reference) : ''}</td><td>${esc(x.cashier)}</td><td>${esc(money(x.amount))}</td></tr>`).join('')}</table></details>` : '<p class="hint">Aucun paiement ce jour.</p>'}`;
  $('#journalDate').onchange = () => loadJournal().catch(fail);
  $('#journalPrint').onclick = () => { $('#journal details')?.setAttribute('open', ''); window.print(); };
}

async function loadCashQueue() {
  const q = await api('/api/billing/queue');
  $('#cashQueue').innerHTML = q.length ? q.map(x => `<div class="patient-result ${x.patient.id === state.billPid ? 'sel' : ''}" data-id="${esc(x.patient.id)}">
    <div><b>${esc(fullName(x.patient))}</b><small>${esc(x.patient.social_protection || 'Protection non renseignée')}</small>
    <small>${x.to_bill ? `À facturer : <b>${esc(money(x.to_bill))}</b> (${x.lines} acte(s))` : ''}${x.to_bill && x.due ? ' · ' : ''}${x.due ? `Reste dû : <b>${esc(money(x.due))}</b>` : ''}</small></div>
    <span class="mrn">${esc(x.patient.record_no)}</span></div>`).join('') : '<div class="empty">Rien à encaisser.</div>';
  $$('#cashQueue .patient-result').forEach(x => x.onclick = () => { state.billDirty = false; openBilling(x.dataset.id).catch(fail); });
}

async function openBilling(pid) {
  state.billPid = pid; state.billDirty = false;
  const b = await api('/api/billing/patient/' + pid), p = b.patient;
  $$('#cashQueue .patient-result').forEach(x => x.classList.toggle('sel', x.dataset.id === pid));
  const tarifOptions = b.tarifs.map(t => `<option value="${esc(t.code)}">${esc(t.label)} — ${esc(money(t.price))}</option>`).join('');
  const invoices = b.invoices.map(inv => `<div class="invoice ${inv.status === 'Annulée' ? 'void' : ''}">
      <div class="inv-head"><b>N° ${esc(String(inv.invoice_no).padStart(6, '0'))}</b> <span class="pill inv-${esc(inv.status.replace(' ', '-'))}">${esc(inv.status)}</span>
      <span class="hint">${esc(when(inv.created_at))} · ${esc(inv.created_by_name)}</span></div>
      <p>${esc(inv.items.map(i => i.label + (i.qty > 1 ? ' × ' + i.qty : '')).join(' · '))}</p>
      <p>Total ${esc(money(inv.total))}${inv.coverage_pct ? ` · ${esc(inv.coverage_label)} ${esc(inv.coverage_pct)} %` : ''} · <b>Part patient ${esc(money(inv.patient_share))}</b> · Payé ${esc(money(inv.paid))}
      ${inv.remaining ? ` · <b class="abn">Reste ${esc(money(inv.remaining))}</b>` : ''}</p>
      ${inv.payments.map(x => `<small class="payline">${esc(when(x.created_at))} — ${esc(money(x.amount))} · ${esc(x.method)}${x.reference ? ' · ' + esc(x.reference) : ''} · ${esc(x.cashier)}</small>`).join('')}
      ${inv.remaining ? `<form class="payform" data-inv="${esc(inv.id)}" data-rem="${esc(inv.remaining)}">
        <select name="method">${state.ref.payment_methods.map(m => `<option>${esc(m)}</option>`).join('')}</select>
        <input name="received" inputmode="numeric" value="${esc(inv.remaining)}" title="Montant reçu">
        <input name="reference" placeholder="Réf. transaction (mobile money)">
        <button>Encaisser</button><span class="change hint"></span></form>` : ''}
      <div class="inv-actions"><button type="button" class="small ghost" data-printdoc="invoice:${esc(inv.id)}">${inv.paid ? 'Reçu' : 'Facture'}</button>
      ${!inv.paid && inv.status !== 'Annulée' ? `<button type="button" class="small ghost" data-void="${esc(inv.id)}">Annuler</button>` : ''}</div></div>`).join('');
  $('#billing').innerHTML = `<div class="banner small"><div class="pt-id">${avatar(p, 'sm')}<div><h3>${esc(fullName(p))}</h3><div class="meta">${esc(p.social_protection || 'Protection sociale non renseignée')}</div></div></div><span class="mrn big">${esc(p.record_no)}</span></div>
    <form id="billForm">
      <h4 class="sec">Actes à facturer</h4>
      ${b.lines.length ? `<table class="mini bill">${b.lines.map(l => `<tr><td><input type="checkbox" name="src" value="${esc(l.source)}" data-price="${esc(l.price)}" checked></td><td>${esc(l.label)}</td><td class="num">${esc(money(l.price))}</td></tr>`).join('')}</table>` : '<p class="hint">Aucun acte en attente de facturation.</p>'}
      <div id="extraLines"></div>
      <div class="extra-add"><select id="extraCode"><option value="">＋ Ajouter un acte du tarif…</option>${tarifOptions}<option value="__libre">＋ Acte libre (désignation et prix)…</option></select></div>
      <div class="cover"><label>Prise en charge<input name="coverage_label" value="${esc(b.coverage.label)}" placeholder="CMU, assurance…"></label>
        <label>Taux (%)<input name="coverage_pct" inputmode="numeric" value="${esc(b.coverage.pct)}"></label></div>
      <div class="totals" id="billTotals"></div>
      <div class="actions inline"><button>Établir la facture</button></div>
    </form>
    ${invoices ? `<h4 class="sec">Factures</h4>${invoices}` : ''}`;
  const form = $('#billForm'), tf = Object.fromEntries(b.tarifs.map(t => [t.code, t]));
  const recompute = () => {
    let total = 0;
    $$('input[name=src]:checked', form).forEach(i => { total += +i.dataset.price; });
    $$('#extraLines .xline', form).forEach(r => { total += (num(r.querySelector('[name=price]').value) || 0) * (num(r.querySelector('[name=qty]').value) || 1); });
    const pct = Math.min(100, Math.max(0, num(form.elements.coverage_pct.value) || 0)), share = total - Math.round(total * pct / 100);
    $('#billTotals').innerHTML = `<span>Total <b>${esc(money(total))}</b></span>${pct ? `<span>Pris en charge −${esc(money(total - share))}</span>` : ''}<span class="big">Part patient <b>${esc(money(share))}</b></span>`;
  };
  form.oninput = () => { state.billDirty = true; recompute(); };
  $('#extraCode').onchange = e => {
    const code = e.target.value; e.target.value = ''; if (!code) return;
    const t = tf[code], free = code === '__libre', row = document.createElement('div'); row.className = 'xline';
    row.dataset.code = free ? '' : code;
    row.innerHTML = `<input name="label" placeholder="Désignation" value="${free ? '' : esc(t.label)}" ${free ? '' : 'readonly'}>
      <input name="price" inputmode="numeric" placeholder="Prix" value="${free ? '' : esc(t.price)}" ${free ? '' : 'readonly'}><input name="qty" inputmode="numeric" value="1" title="Quantité">
      <button type="button" class="small ghost">×</button>`;
    $('button', row).onclick = () => { row.remove(); recompute(); };
    $('#extraLines').append(row); state.billDirty = true; recompute(); if (free) $('input', row).focus();
  };
  recompute();
  form.onsubmit = async e => {
    e.preventDefault();
    const sources = $$('input[name=src]:checked', form).map(i => i.value);
    const extra = $$('#extraLines .xline', form).map(r => r.dataset.code ? { code: r.dataset.code, qty: r.querySelector('[name=qty]').value }
      : { label: r.querySelector('[name=label]').value, price: r.querySelector('[name=price]').value, qty: r.querySelector('[name=qty]').value });
    try {
      const r = await api('/api/invoices', { patient_id: pid, sources, extra, coverage_label: form.elements.coverage_label.value, coverage_pct: form.elements.coverage_pct.value || 0 });
      toast(`Facture n° ${String(r.invoice_no).padStart(6, '0')} établie — part patient ${money(r.patient_share)}.`);
      state.billDirty = false; await openBilling(pid); await loadCashQueue(); await summary();
    } catch (x) { fail(x); }
  };
  $$('.payform').forEach(f => {
    const rem = +f.dataset.rem;
    const change = () => { const got = num(f.elements.received.value) || 0; f.querySelector('.change').textContent = got > rem ? `Monnaie à rendre : ${money(got - rem)}` : got < rem ? `Paiement partiel, reste ${money(rem - got)}` : ''; };
    f.oninput = () => { state.billDirty = true; change(); };
    f.onsubmit = async e => {
      e.preventDefault(); const got = num(f.elements.received.value) || 0;
      if (got <= 0) return toast('Montant invalide.', 'err');
      try {
        const r = await api('/api/invoices/pay', { invoice_id: f.dataset.inv, amount: Math.min(got, rem), method: f.elements.method.value, reference: f.elements.reference.value });
        toast(r.remaining ? `Paiement enregistré, reste ${money(r.remaining)}.` : 'Facture soldée.' + (got > rem ? ` Rendre ${money(got - rem)}.` : ''));
        state.billDirty = false; await openBilling(pid); await loadCashQueue(); await loadJournal(); await summary();
        if (!r.remaining) openPrint('invoice', f.dataset.inv);
      } catch (x) { fail(x); }
    };
  });
  $$('[data-void]', $('#billing')).forEach(btn => btn.onclick = async () => {
    const reason = await ask({ title: 'Annuler la facture', text: 'Les actes redeviendront facturables.', label: 'Motif (obligatoire)', ok: 'Annuler la facture', danger: true });
    if (reason) try { await api('/api/invoices/cancel', { invoice_id: btn.dataset.void, reason }); toast('Facture annulée.'); await openBilling(pid); await loadCashQueue(); } catch (x) { fail(x); }
  });
  bindDocButtons($('#billing'));
}

// ---------------------------------------------------------------- Administration
function strongPassword() {
  const a = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789', v = crypto.getRandomValues(new Uint32Array(20));
  return [...v].map(x => a[x % a.length]).join('').replace(/(.{5})(?!$)/g, '$1-');
}

async function loadAdmin() {
  const [users, settings, backups] = await Promise.all([api('/api/admin/users'), api('/api/admin/settings'), api('/api/admin/backups')]);
  const roleOpts = sel => state.ref.roles.map(r => `<option value="${esc(r)}" ${r === sel ? 'selected' : ''}>${esc(ROLE_LABEL[r])}</option>`).join('');
  $('#users').innerHTML = `<div class="table-wrap"><table class="mini users"><tr><th>Identifiant</th><th>Nom affiché sur les documents</th><th>Rôle</th><th>Dernière connexion</th><th>État</th><th></th></tr>
    ${users.map(u => `<tr class="${u.active ? '' : 'off'}" data-id="${esc(u.id)}"><td><b>${esc(u.username)}</b></td>
      <td><input name="full_name" value="${esc(u.full_name)}" placeholder="Ex. IDE Kouassi Marie"></td>
      <td><select name="role" ${u.username === state.me.username ? 'disabled' : ''}>${roleOpts(u.role)}</select></td>
      <td>${esc(when(u.last_login) || 'jamais')}</td><td>${u.active ? '<span class="paid">Actif</span>' : '<span class="due">Désactivé</span>'}</td>
      <td class="nowrap"><button class="small ghost" data-act="save">Enregistrer</button> <button class="small ghost" data-act="pw">Mot de passe</button>
      ${u.username === state.me.username ? '' : `<button class="small ${u.active ? 'danger' : 'ghost'}" data-act="toggle">${u.active ? 'Désactiver' : 'Réactiver'}</button>`}</td></tr>`).join('')}</table></div>
    <form id="userForm" class="inline-form"><input name="username" placeholder="Identifiant (ex. m.kouassi)" required><input name="full_name" placeholder="Nom affiché (ex. IDE Kouassi Marie)">
      <select name="role">${roleOpts('nurse')}</select><input name="password" placeholder="Mot de passe (16 caractères min.)" required minlength="16">
      <button type="button" class="ghost" id="genPw">Générer</button><button>Créer le compte</button></form>
    <p class="hint">Remettez le mot de passe en main propre ; ne l'envoyez pas par message.</p>`;
  $('#genPw').onclick = () => { $('#userForm').elements.password.value = strongPassword(); };
  $('#userForm').onsubmit = async e => {
    e.preventDefault();
    try { await api('/api/admin/users', Object.fromEntries(new FormData(e.target))); toast('Compte créé.'); await loadAdmin(); } catch (x) { fail(x); }
  };
  $$('#users tr[data-id]').forEach(tr => {
    const id = tr.dataset.id, u = users.find(x => x.id === id);
    $$('[data-act]', tr).forEach(b => b.onclick = async () => {
      try {
        if (b.dataset.act === 'save') await api('/api/admin/users/update', { id, full_name: tr.querySelector('[name=full_name]').value, ...(u.username !== state.me.username ? { role: tr.querySelector('[name=role]').value } : {}) });
        if (b.dataset.act === 'toggle') {
          if (!await ask({ title: (u.active ? 'Désactiver' : 'Réactiver') + ' le compte ' + u.username + ' ?', text: u.active ? 'La personne sera déconnectée immédiatement.' : '', type: 'none', ok: 'Confirmer', danger: u.active })) return;
          await api('/api/admin/users/update', { id, active: !u.active });
        }
        if (b.dataset.act === 'pw') {
          const pw = await ask({ title: 'Nouveau mot de passe pour ' + u.username, text: 'Mot de passe proposé, modifiable. La personne sera déconnectée.', label: 'Mot de passe (16 caractères minimum)', type: 'text', value: strongPassword(), ok: 'Changer' });
          if (!pw) return;
          await api('/api/admin/users/update', { id, password: pw });
        }
        toast('Compte mis à jour.'); await loadAdmin();
      } catch (x) { fail(x); }
    });
  });

  const c = settings.clinic;
  $('#clinicForm').innerHTML = `<label>Adresse<input name="address" value="${esc(c.address)}" placeholder="Ex. N'Dotré, Abobo, Abidjan"></label>
    <label>Téléphone<input name="phone" value="${esc(c.phone)}" placeholder="Ex. 27 00 00 00 00"></label>
    <label>Courriel<input name="email" value="${esc(c.email)}"></label><div class="actions inline"><button>Enregistrer</button></div>`;
  $('#clinicForm').onsubmit = async e => {
    e.preventDefault();
    try { await api('/api/admin/settings', { clinic: Object.fromEntries(new FormData(e.target)) }); state.ref = await api('/api/referentiel'); toast('Coordonnées enregistrées.'); } catch (x) { fail(x); }
  };

  $('#tarifs').innerHTML = `${settings.tarifs_indicatifs ? '<div class="crit-box warn">Tarifs <b>indicatifs</b> : remplacez-les par la grille officielle de la clinique, puis enregistrez.</div>' : ''}
    <form id="tarifForm"><table class="mini tarifs"><tr><th>Acte</th><th>Prix (F CFA)</th><th></th></tr>
    ${settings.tarifs.map(t => `<tr data-code="${esc(t.code)}"><td><input name="label" value="${esc(t.label)}"></td><td><input name="price" inputmode="numeric" value="${esc(t.price)}"></td>
      <td>${t.builtin ? '<span class="hint">automatique</span>' : '<button type="button" class="small ghost" data-del>×</button>'}</td></tr>`).join('')}</table>
    <button type="button" class="small ghost" id="addTarif">＋ Ajouter un acte (pansement, injection, échographie…)</button>
    <label class="narrow">Prise en charge CMU par défaut (%)<input name="cmu_pct" inputmode="numeric" value="${esc(settings.cmu_pct)}"></label>
    <div class="actions inline"><button>Enregistrer les tarifs</button></div></form>`;
  const bindDel = () => $$('#tarifForm [data-del]').forEach(b => b.onclick = () => b.closest('tr').remove());
  bindDel();
  $('#addTarif').onclick = () => {
    $('#tarifForm table').insertAdjacentHTML('beforeend', '<tr data-code=""><td><input name="label" placeholder="Désignation"></td><td><input name="price" inputmode="numeric"></td><td><button type="button" class="small ghost" data-del>×</button></td></tr>');
    bindDel();
  };
  $('#tarifForm').onsubmit = async e => {
    e.preventDefault();
    const tarifs = $$('#tarifForm tr[data-code]').map(tr => ({ code: tr.dataset.code, label: tr.querySelector('[name=label]').value, price: tr.querySelector('[name=price]').value }));
    try { await api('/api/admin/settings', { tarifs, cmu_pct: e.target.elements.cmu_pct.value }); toast('Tarifs enregistrés.'); await loadAdmin(); } catch (x) { fail(x); }
  };

  const last = backups.files[0];
  const ageH = last ? (Date.now() - new Date(last.created_at)) / 3600000 : Infinity;
  $('#backups').innerHTML = `<p class="${ageH > backups.every_hours * 2 ? 'abn' : 'hint'}">${last ? `Dernière sauvegarde vérifiée : ${esc(when(last.created_at))}` : 'Aucune sauvegarde pour le moment.'}</p>
    <p class="hint">Automatique toutes les ${esc(backups.every_hours)} h, ${esc(backups.keep)} copies conservées, dans <code>${esc(backups.dir)}</code>. Copiez régulièrement ce dossier sur un disque externe chiffré.</p>
    <button id="backupNow">Sauvegarder maintenant</button>
    ${backups.files.length ? `<details><summary>${backups.files.length} sauvegarde(s)</summary><table class="mini">${backups.files.slice(0, 30).map(f => `<tr><td>${esc(f.name)}</td><td>${esc(when(f.created_at))}</td><td>${esc((f.size / 1024).toFixed(0))} Ko</td></tr>`).join('')}</table></details>` : ''}`;
  $('#backupNow').onclick = async () => { try { const r = await api('/api/admin/backups', {}); toast('Sauvegarde vérifiée : ' + r.name); await loadAdmin(); } catch (x) { fail(x); } };
  await loadAudit();
}

async function loadAudit() {
  const rows = await api('/api/admin/audit?q=' + encodeURIComponent($('#auditSearch').value));
  $('#audit').innerHTML = `<div class="table-wrap"><table class="mini"><tr><th>Date</th><th>Compte</th><th>Action</th><th>Dossier</th></tr>
    ${rows.map(r => { const [code, extra] = r.action.split(':'); return `<tr class="${code.includes('outrepassee') ? 'abn' : ''}"><td>${esc(when(r.created_at))}</td><td>${esc(r.full_name || r.username || '')}</td>
      <td>${esc(AUDIT_LABEL[code] || code)}${extra ? ' : ' + esc(extra) : ''}</td><td>${r.record_no ? esc(r.record_no + ' · ' + r.last_name + ' ' + r.first_name) : ''}</td></tr>`; }).join('')}</table></div>`;
}
let auditTimer;
$('#auditSearch').oninput = () => { clearTimeout(auditTimer); auditTimer = setTimeout(() => loadAudit().catch(fail), 250); };

// ---------------------------------------------------------------- Temps réel
function connectWs() {
  if (state.ws && state.ws.readyState < 2) state.ws.close();
  const badge = $('#live'), ws = new WebSocket((location.protocol === 'https:' ? 'wss:' : 'ws:') + '//' + location.host + '/ws');
  state.ws = ws;
  ws.onopen = () => {
    badge.textContent = 'Temps réel'; badge.className = 'local ok'; badge.title = 'Les autres postes voient vos modifications immédiatement.';
    if (state.wsRetry) refreshAll().catch(console.error);  // rattraper ce qui a changé pendant la coupure
    state.wsRetry = 0;
  };
  ws.onclose = () => {
    badge.textContent = 'Reconnexion…'; badge.className = 'local wait'; badge.title = 'Connexion au serveur interrompue : nouvel essai automatique.';
    if (!state.me || state.ws !== ws) return;
    state.wsRetry = (state.wsRetry || 0) + 1;
    setTimeout(() => { if (state.ws === ws) connectWs(); }, Math.min(30000, 1500 * 2 ** Math.min(state.wsRetry, 5)));
  };
  ws.onerror = () => ws.close();
  let pending;
  ws.onmessage = e => {
    try {
      if (JSON.parse(e.data).type !== 'refresh') return;
      clearTimeout(pending); pending = setTimeout(() => { if (!$('dialog[open]')) refreshAll().catch(console.error); else summary().catch(console.error); }, 150);
    } catch (err) { console.error(err); }
  };
}

window.addEventListener('online', () => { if (state.me) { toast('Réseau rétabli.'); connectWs(); } });
window.addEventListener('offline', () => toast('Réseau perdu : les enregistrements échoueront jusqu\'au retour du réseau.', 'err'));

// Verrouillage automatique après inactivité (poste partagé) : la session est fermée, il faut se reconnecter.
const IDLE_LOCK_MIN = 15;
let lastActivity = Date.now();
['pointerdown', 'keydown', 'wheel', 'touchstart'].forEach(ev => window.addEventListener(ev, () => { lastActivity = Date.now(); }, { passive: true }));
setInterval(async () => {
  if (!state.me) return;
  const idle = Date.now() - lastActivity, unsaved = dirty.size || state.labDirty || state.billDirty;
  if (idle < (unsaved ? IDLE_LOCK_MIN + 15 : IDLE_LOCK_MIN) * 60000) return;  // 15 min de plus si une saisie est en cours
  const me = state.me; state.me = null;
  try { await fetch('/api/logout', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': me.csrf }, body: '{}' }); } catch (e) { /* hors ligne */ }
  $$('dialog[open]').forEach(d => d.close()); dirty.clear(); state.labDirty = state.billDirty = false;
  if (state.ws) state.ws.close();
  showLogin(`Session verrouillée après ${IDLE_LOCK_MIN} minutes d'inactivité.`);
}, 30000);

async function boot() {
  try {
    const r = await fetch('/api/me', { cache: 'no-store' });
    if (!r.ok) throw Error();
    state.me = await r.json(); await start();
  } catch (e) { showLogin(); }
}
boot();
