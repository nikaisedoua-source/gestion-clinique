"""Documents imprimables du Centre Médical N'Dotré : fiche de résultats du
laboratoire (modèles Word), fiche de consultation, ordonnance et reçu de caisse.

Toute donnée insérée dans le HTML passe par e() (échappement).
"""
import datetime, html, json

import referentiel as ref


def e(s):
    return html.escape(str(s if s is not None else ''))


def fmt_date(iso):
    try:
        return datetime.date.fromisoformat(str(iso)[:10]).strftime('%d/%m/%Y')
    except (TypeError, ValueError):
        return ''


def fmt_dt(iso):
    try:
        return datetime.datetime.fromisoformat(iso).astimezone().strftime('%d/%m/%Y à %H:%M')
    except (TypeError, ValueError):
        return ''


def money(n):
    return f'{int(n):,}'.replace(',', ' ') + ' F CFA'


def age_on(birth_date, day):
    try:
        b = datetime.date.fromisoformat(birth_date); d = datetime.date.fromisoformat(str(day)[:10])
        return d.year - b.year - ((d.month, d.day) < (b.month, b.day))
    except (TypeError, ValueError):
        return None


def full_name(p):
    return ' '.join(x for x in (p['last_name'], p['first_name'], p['middle_name']) if x)


def sex_label(p):
    return {'F': 'Féminin', 'M': 'Masculin'}.get(p['sex'] or '', '')


def header(clinic, title, subtitle=None, micro=False):
    m = '<img class="micro" src="/microscope.png" alt="">' if micro else ''
    return (f'<header><img src="/logo.jpg" alt="Logo {e(clinic["name"])}"><div><h1>{e(title).upper()}</h1>'
            f'<p>{e(subtitle or clinic["name"])}</p></div>{m}</header>')


def footer(clinic):
    return f'<footer><b>{e(clinic["name"]).upper()}</b> · {e(clinic["agrement"])} · {e(clinic["contact"])}</footer>'


def document(title, label, pages):
    return f'''<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{e(title)}</title>
<link rel="stylesheet" href="/print.css"></head><body><div class="toolbar"><button id="print">Imprimer</button>
<span>{e(label)}</span></div>{''.join(pages)}<script src="/print.js"></script></body></html>'''


# ---------------------------------------------------------------- Laboratoire
def lab_report(o, p, names, clinic, previous):
    """previous : {code: {'value', 'date'}} — dernier résultat validé antérieur (antériorité)."""
    panels = json.loads(o['panels']); results = json.loads(o['results']); history = json.loads(o['history'] or '[]')
    validated = o['status'] == 'Validée'
    sample = o['sample_date'] or o['ordered_at'][:10]
    age = age_on(p['birth_date'], sample)
    who = e(full_name(p))
    pages = []
    for pk in panels:
        panel = ref.PANELS[pk]; rows = []; pending_heading = None
        for it in panel['items']:
            if it['kind'] == 'heading':
                pending_heading = f'<tr class="sub"><th colspan="5">{e(it["label"])}</th></tr>'; continue
            if it['kind'] == 'note':
                rows.append(f'<tr class="note"><td colspan="5">{e(it["label"])}</td></tr>'); continue
            key = f'{pk}.{it["code"]}'; val = results.get(key, '')
            if not val and not panel.get('print_all'): continue
            if pending_heading: rows.append(pending_heading); pending_heading = None
            fl = ref.flag(it, val); crit = ref.critical(key, val)
            mark = ' !!' if crit else {'H': ' ↑', 'B': ' ↓'}.get(fl, '')
            if it['kind'] == 'num': val = val.replace('.', ',')  # virgule décimale, comme sur les fiches papier
            prev = previous.get(it['code']); prev_txt = ''
            if prev:
                pv = prev['value'].replace('.', ',') if it['kind'] == 'num' else prev['value']
                prev_txt = f'{e(pv)} <small>({e(fmt_date(prev["date"]))})</small>'
            cls = 'crit' if crit else 'abn' if fl else ''
            rows.append(f'<tr class="{cls}"><td>{e(it["label"])}</td><td class="val">{e(val)}{mark}</td>'
                        f'<td>{e(it.get("unit"))}</td><td>{e(it.get("norm"))}</td><td class="prev">{prev_txt}</td></tr>')
        if not rows: rows.append('<tr><td colspan="5" class="empty">Aucun résultat saisi.</td></tr>')
        signature = f'<u>{e(panel["signature"])}</u>'
        if validated:
            signature += f'<small>Validé par {e(names.get(o["verified_by"], ""))} le {e(fmt_date(o["verified_at"]))}</small>'
        notes = ''
        if o['status'] == 'Annulée':
            notes += f'<p class="provisoire">DEMANDE ANNULÉE — {e(o["cancel_reason"])}</p>'
        elif not validated:
            notes += '<p class="provisoire">PROVISOIRE — résultat non validé par le biologiste</p>'
        crit_rows = any(ref.critical(f'{pk}.{it.get("code")}', results.get(f'{pk}.{it.get("code")}', '')) for it in panel['items'] if 'code' in it)
        legend = '<p class="instr">↑ ↓ : hors normes · !! : valeur critique, signalée au prescripteur.</p>' if crit_rows else ''
        amended = ''.join(f'<p class="amend">Compte rendu rectifié le {e(fmt_dt(h["at"]))} par {e(names.get(h["by"], ""))} : {e(h["reason"])}</p>' for h in history)
        age_txt = f'{age} ans' if age is not None else ''
        pages.append(f'''<section class="page">
{header(clinic, clinic["lab_title"], micro=True)}
{notes}
<table class="ident"><tr><td><b>Prélèvement du :</b> {e(fmt_date(sample))}</td><td><b>N° demande :</b> {e(o["order_no"])}{' · <b class="urg">URGENT</b>' if o["priority"] == 'Urgent' else ''}</td></tr>
<tr><td><b>Nom du patient :</b> {who}</td><td><b>N° dossier :</b> {e(p["record_no"])}</td></tr>
<tr><td><b>Âge :</b> {e(age_txt)} &nbsp; <b>Sexe :</b> {e(p["sex"])}</td><td><b>Prescripteur :</b> {e(o["prescriber"])}</td></tr>
<tr><td colspan="2"><b>Renseignements cliniques :</b> {e(o["clinical_info"])}</td></tr></table>
<h2>{e(panel["section"])}</h2>
<table class="res"><thead><tr><th>Paramètre</th><th>Résultat</th><th>Unité</th><th>Normes</th><th>Antériorité</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<p class="instr">{e(panel["instrument"])}</p>{legend}{amended}
<div class="sign">{signature}</div>
{footer(clinic)}
</section>''')
    return document(f'Résultats {o["order_no"]} — {full_name(p)}', f'Fiche de résultats n° {o["order_no"]} · {o["status"]}', pages)


# ---------------------------------------------------------------- Consultation
def consultation(cons, p, author, clinic, alerts):
    v = json.loads(cons['data']) if isinstance(cons['data'], str) else cons['data']
    blocks = []
    for s in ref.CONSULTATION_SECTIONS:
        items = [(f['label'], f'{v[f["code"]]} {f["unit"]}'.strip()) for f in s['fields'] if v.get(f['code'])]
        if s['title'].startswith('Données') and v.get('tranche_age'): items.append(("Tranche d'âge", v['tranche_age']))
        if s['title'].startswith('Examen clinique') and v.get('imc'): items.append(('IMC (calculé)', v['imc'] + ' kg/m²'))
        if items:
            cells = ''.join(f'<div><span>{e(k)}</span>{e(x)}</div>' for k, x in items)
            blocks.append(f'<h2>{e(s["title"])}</h2><div class="kv">{cells}</div>')
    ident = [('Sexe', sex_label(p)), ('Date de naissance', fmt_date(p['birth_date'])), ('Téléphone', p['phone']),
             ('Profession', p['profession']), ('Résidence', p['residence']), ('Protection sociale', p['social_protection'])]
    ident_html = ''.join(f'<div><span>{e(k)}</span>{e(x)}</div>' for k, x in ident if x)
    alert_html = ''.join(f'<span class="tag {e(a["level"])}">{e(a["text"])}</span>' for a in alerts)
    page = f'''<section class="page">
{header(clinic, 'Fiche de consultation')}
<table class="ident"><tr><td><b>Patient :</b> {e(full_name(p))}</td><td><b>N° dossier :</b> {e(p["record_no"])}</td></tr>
<tr><td><b>Date :</b> {e(fmt_dt(cons["created_at"]))}</td><td><b>Agent :</b> {e(author)}</td></tr></table>
<div class="kv">{ident_html}</div>
{f'<p class="alerts">{alert_html}</p>' if alert_html else ''}
{''.join(blocks)}
<div class="sign"><u>L'agent de santé</u><small>{e(author)}</small></div>
{footer(clinic)}
</section>'''
    return document(f'Consultation — {full_name(p)}', 'Fiche de consultation', [page])


# ---------------------------------------------------------------- Ordonnance
def prescription(rx, p, clinic, allergies, weight):
    items = json.loads(rx['items'])
    age = age_on(p['birth_date'], rx['created_at'])
    lines = ''.join(f'''<li><b>{e(x["drug"])}</b>{f' — Qté : {e(x["quantity"])}' if x.get("quantity") else ''}
<div>{e(x.get("dosage"))}{f' · pendant {e(x["duration"])}' if x.get("duration") else ''}</div></li>''' for x in items)
    allergy = ', '.join(a['substance'] for a in allergies) or ('Aucune allergie connue' if p['nka'] else 'Non renseignées')
    facts = ' · '.join(x for x in (f'{age} ans' if age is not None else '', sex_label(p), f'{weight} kg' if weight else '') if x)
    page = f'''<section class="page a5">
{header(clinic, 'Ordonnance')}
<p class="rx-date">N'Dotré, le {e(fmt_date(rx["created_at"]))}</p>
<p class="rx-patient"><b>{e(full_name(p))}</b> <span>({e(facts)})</span><br><small>Dossier {e(p["record_no"])} · <span class="{'allergy' if allergies else ''}">Allergies : {e(allergy)}</span></small></p>
<ol class="rx">{lines}</ol>
{f'<p class="rx-notes">{e(rx["notes"])}</p>' if rx['notes'] else ''}
<div class="sign"><u>Le prescripteur</u><small>{e(rx["prescriber"])}</small></div>
{footer(clinic)}
</section>'''
    return document(f'Ordonnance — {full_name(p)}', 'Ordonnance', [page])


# ---------------------------------------------------------------- Reçu de caisse
def invoice(inv, p, payments, names, clinic):
    """Reçu de paiement (ou facture tant que rien n'est payé), format A5.
    Pensé pour rassurer le patient : statut lisible d'un coup d'œil, part prise en
    charge détaillée, mode et référence du paiement, montant en lettres, bande de sécurité."""
    items = json.loads(inv['items'])
    covered = inv['total'] - inv['patient_share']
    remaining = max(inv['patient_share'] - inv['paid'], 0)
    cancelled = inv['status'] == 'Annulée'
    paid_full = not cancelled and inv['paid'] and not remaining
    kind = 'void' if cancelled else 'paid' if paid_full else 'part' if inv['paid'] else 'due'
    seal = {'void': ('ANNULÉ', 'Document sans valeur'), 'paid': ('PAYÉ', 'Merci'),
            'part': ('ACOMPTE', 'Solde à régler'), 'due': ('À RÉGLER', 'En attente')}[kind]
    title = 'Reçu de paiement' if inv['paid'] else 'Facture'
    rows = ''.join(f'<tr><td>{e(x["label"])}</td><td class="num">{e(x["qty"])}</td><td class="num">{e(money(x["price"]))}</td>'
                   f'<td class="num">{e(money(x["price"] * x["qty"]))}</td></tr>' for x in items)
    pays = ''.join(f'<li><span class="m">{e(x["method"])}</span><b>{e(money(x["amount"]))}</b>'
                   f'<small>{e(fmt_dt(x["created_at"]))}{" · Réf. " + e(x["reference"]) if x["reference"] else ""}'
                   f' · encaissé par {e(names.get(x["cashier_id"], "") or "la caisse")}</small></li>'
                   for x in payments)
    words_amount = inv['paid'] if inv['paid'] else inv['patient_share']
    words = (f'Reçu la somme de <b>{e(ref.en_lettres(words_amount))} francs CFA</b>.' if inv['paid'] else
             f'Arrêtée la présente facture à la somme de <b>{e(ref.en_lettres(words_amount))} francs CFA</b>.')
    guilloche = ' · '.join([f'{clinic["name"].upper()} · REÇU N° {inv["invoice_no"]:06d}'] * 4)
    page = f'''<section class="page a5 receipt rc-{kind}">
<div class="rc-band" aria-hidden="true">{e(guilloche)}</div>
<div class="rc-head"><img src="/logo.jpg" alt="Logo {e(clinic["name"])}">
  <div><b>{e(clinic["name"])}</b><i>{e(clinic.get("slogan", ""))}</i><small>{e(clinic["agrement"])}</small></div></div>
<div class="rc-title"><div><small>{e(title)}</small><h1>N° {inv["invoice_no"]:06d}</h1><span>Émis le {e(fmt_dt(inv["created_at"]))}</span></div>
  <div class="rc-seal"><b>{e(seal[0])}</b><span>{e(seal[1])}</span></div></div>
<div class="rc-who">
  <div><span>Patient</span><b>{e(full_name(p))}</b></div>
  <div><span>N° de dossier</span><b>{e(p["record_no"])}</b></div>
  <div><span>Prise en charge</span><b>{e(inv["coverage_label"] or "Aucune")}{f" · {inv['coverage_pct']} %" if covered else ""}</b></div>
  <div><span>Établi par</span><b>{e(names.get(inv["created_by"], "") or "La caisse")}</b></div></div>
<table class="rc-lines"><thead><tr><th>Prestation</th><th class="num">Qté</th><th class="num">Prix unitaire</th><th class="num">Montant</th></tr></thead><tbody>{rows}</tbody></table>
<div class="rc-bottom"><div class="rc-left">
<p class="rc-words">{words}</p>
{f'<ul class="rc-pay">{pays}</ul>' if payments else ''}
{f'<p class="rc-cancel">Annulé : {e(inv["cancel_reason"])}</p>' if cancelled else ''}
</div>
<div class="rc-sum">
  <div><span>Total des prestations</span><b>{e(money(inv["total"]))}</b></div>
  {f'<div class="cov"><span>Part {e(inv["coverage_label"])} ({inv["coverage_pct"]} %)</span><b>− {e(money(covered))}</b></div>' if covered else ''}
  <div class="net"><span>Part du patient</span><b>{e(money(inv["patient_share"]))}</b></div>
  {f'<div class="got"><span>Montant reçu</span><b>{e(money(inv["paid"]))}</b></div>' if inv["paid"] else ''}
  {f'<div class="left"><span>Reste à payer</span><b>{e(money(remaining))}</b></div>' if remaining and not cancelled else ''}
</div></div>
<div class="rc-foot">
  <div class="rc-thanks"><b>Merci de votre confiance.</b> Conservez ce reçu : il justifie votre paiement et vous sera demandé pour toute réclamation ou prise en charge. <i>Nous vous souhaitons un prompt rétablissement.</i></div>
  <div class="rc-sign"><span>Cachet et signature</span></div></div>
<footer><b>{e(clinic["name"]).upper()}</b> · {e(clinic["contact"])}</footer>
</section>'''
    return document(f'{title} {inv["invoice_no"]:06d} — {full_name(p)}', f'{title} n° {inv["invoice_no"]:06d} · {inv["status"]}', [page])
