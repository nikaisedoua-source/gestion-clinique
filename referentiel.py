"""Référentiel du Centre Médical N'Dotré : identité de la clinique, fiches du
laboratoire et champs de la fiche de consultation infirmier.

Les analyses, unités et normes reprennent les modèles Word du laboratoire
(« MASK DE BASE » et « BPN LABO »). Les normes doivent être validées par le
biologiste avant tout usage réel; voir les remarques « À CONFIRMER ».
"""
import re

CLINIC = {
    'name': "Centre Médical N'Dotré",
    'slogan': "L'excellence au service de votre santé",
    'lab_title': "Laboratoire d'analyses médicales",
    'agrement': "Arrêté n° 00934/MSHPCMU/DEPPS du 03 déc. 2025",
    # Les modèles Word portent « XXXXXXX » à cet endroit : à compléter.
    'contact': "Adresse et téléphone à compléter",
}


def num(code, label, unit, low=None, high=None, norm=None):
    """Paramètre numérique. low/high servent à signaler les valeurs hors normes."""
    if norm is None:
        if low is not None and high is not None:
            norm = f'{low:g} – {high:g}'.replace('.', ',')
        elif high is not None:
            norm = f'< {high:g}'.replace('.', ',')
        else:
            norm = ''
    return {'code': code, 'label': label, 'kind': 'num', 'unit': unit, 'low': low, 'high': high, 'norm': norm}


def choice(code, label, options, unit='', norm=''):
    return {'code': code, 'label': label, 'kind': 'choice', 'options': list(options), 'unit': unit, 'norm': norm}


def text(code, label, unit='', norm='', long=False):
    return {'code': code, 'label': label, 'kind': 'text', 'unit': unit, 'norm': norm, 'long': long}


def heading(label):
    return {'kind': 'heading', 'label': label}


def note(content):
    return {'kind': 'note', 'label': content}


POS_NEG = ('Négatif', 'Positif')
POS_NEG_F = ('Négative', 'Positive')
WIDAL = ('Négatif', '1/40', '1/80', '1/160', '1/320', '1/640')

# Chaque fiche correspond à une page des modèles Word.
PANELS = {
    'NFS': {
        'title': 'Hémobiologie — Numération formule sanguine',
        'section': 'HÉMOBIOLOGIE',
        'instrument': 'Numération Formule Sanguine URIT – 3000Plus',
        'signature': 'Le Laboratoire',
        'print_all': True,
        'items': [
            num('wbc', 'Leucocytes (Globules blancs)', '10³/µL', 4, 10),
            num('rbc', 'Hématies (Globules rouges)', '10⁶/µL', 3.5, 5.7),
            num('hgb', 'Hémoglobine', 'g/dl', 12, 16),
            num('hct', 'Hématocrite', '%', 38, 54),
            num('vgm', 'Volume Globulaire Moyen', 'fl', 85, 95),
            num('tcmh', 'Teneur Corpusculaire Moyenne en Hémoglobine', 'pg', 27, 32),
            num('ccmh', 'Concentration Corpusculaire Moyenne en Hémoglobine', 'g/dl', 32, 36),
            num('plt', 'Plaquettes', '10³/µL', 150, 400),
            heading('Formule Leucocytaire'),
            num('neut_pct', 'Polynucléaires Neutrophiles (%)', '%', 40, 75),
            num('neut_abs', 'Polynucléaires Neutrophiles (≠)', '10³/µL', 2.5, 7.5),
            num('eos_pct', 'Polynucléaires Eosinophiles (%)', '%', 1, 5),
            num('eos_abs', 'Polynucléaires Eosinophiles (≠)', '10³/µL', 0.1, 0.5),
            num('baso_pct', 'Polynucléaires Basophiles (%)', '%', 0, 1),
            num('baso_abs', 'Polynucléaires Basophiles (≠)', '10³/µL', 0, 0.15),
            num('lymph_pct', 'Lymphocytes (%)', '%', 20, 45),
            num('lymph_abs', 'Lymphocytes (≠)', '10³/µL', 1.5, 4),
            num('mono_pct', 'Monocytes (%)', '%', 2, 8),
            num('mono_abs', 'Monocytes (≠)', '10³/µL', 0.2, 0.8),
        ],
    },
    'BIOCHIMIE': {
        'title': 'Biochimie',
        'section': 'BIOCHIMIE',
        'instrument': '*Automate de Biochimie utilisé (Snibe Biossays 240 Plus)',
        'signature': 'Le Biologiste',
        'items': [
            num('glycemie', 'Glycémie', 'g/l', 0.70, 1.10),
            num('uree', 'Urée', 'g/l', 0.10, 0.45),
            num('creat', 'Créatinine', 'mg/l', 6, 15),
            num('ac_urique', 'Acide urique', 'mg/l', 30, 75),
            # À CONFIRMER : le modèle Word ne donne pas l'unité de la colonne de droite
            # (urée, bilirubines, potassium, calcium, magnésium, GGT, PAL, cholestérols).
            num('bili_conj', 'Bilirubine conjuguée', 'mg/l', 1.0, 3.0),
            num('bili_tot', 'Bilirubine totale', 'mg/l', 3.0, 10.0),
            num('sodium', 'Sodium', 'mEq/l', 135, 145),
            num('potassium', 'Potassium', 'mEq/l', 3.5, 5.5),
            num('chlorures', 'Chlorures', 'mEq/l', 98, 108),
            num('calcium', 'Calcium', 'mg/l', 88, 108),
            num('magnesium', 'Magnésium', 'mg/l', 17, 25),
            num('afp', 'AFP', 'ng/ml', None, 10),
            num('tgo', 'TGO (ASAT)', 'UI/L', 0, 55),
            num('tgp', 'TGP (ALAT)', 'UI/L', 0, 41),
            num('ggt', 'Gamma GT', 'UI/L', 7, 35),
            num('pal', 'PAL', 'UI/L', 40, 110),
            num('tg', 'Triglycérides', 'g/l', 0.40, 1.60),
            num('chol_tot', 'Cholestérol total', 'g/l', 1.50, 2.60),
            num('hdl', 'HDL – Cholestérol', 'g/l', 0.35, 0.75),
            num('ldl', 'LDL – Cholestérol', 'g/l', 1, 1.60),
        ],
    },
    'PARASITO_IMMUNO': {
        'title': 'Parasitologie et immunologie (GE, CRP, Widal)',
        'section': 'PARASITOLOGIE — IMMUNOLOGIE',
        'instrument': '',
        'signature': 'Le Biologiste',
        'items': [
            heading('Parasitologie — Goutte épaisse'),
            choice('ge', 'Goutte épaisse (GE)', POS_NEG_F),
            num('densite', 'Densité parasitaire', 'trophozoïtes/mm³ de sang', norm=''),
            heading('Immunologie — Protéine C-réactive'),
            choice('crp', 'CRP', POS_NEG_F),
            num('crp_titre', 'Titre CRP', 'mg/l', None, 6),
            heading('Sérologie de Widal et Félix'),
            choice('to', 'TO', WIDAL), choice('th', 'TH', WIDAL),
            choice('ao', 'AO', WIDAL), choice('ah', 'AH', WIDAL),
            choice('bo', 'BO', WIDAL), choice('bh', 'BH', WIDAL),
            choice('co', 'CO', WIDAL), choice('ch', 'CH', WIDAL),
            text('conclusion', 'Conclusion', long=True),
        ],
    },
    'BPN': {
        'title': 'Bilan prénatal (BPN)',
        'section': 'BILAN PRÉNATAL',
        'instrument': '*Automate de Biochimie utilisé (Snibe Biossays 240 Plus)',
        'signature': 'Le Biologiste',
        'items': [
            heading('Biochimie sanguine'),
            num('glycemie', 'Glycémie', 'g/l', 0.70, 1.10),
            num('uree', 'Urée', 'g/l', 0.10, 0.45),
            # À CONFIRMER : 6 – 14 sur la fiche BPN, 6 – 15 sur la fiche de base.
            num('creat', 'Créatinine', 'mg/l', 6, 14),
            heading("Marqueurs de l'hépatite B"),
            choice('aghbs', 'AgHBs', POS_NEG),
            text('aghbs_comment', 'Commentaire', long=True),
            heading('Sérologie du VIH'),
            choice('vih', 'VIH', ('Négatif', 'Positif', 'Indéterminé')),
            heading('Sérologie de la syphilis'),
            choice('tpha', 'TPHA', POS_NEG),
            choice('vdrl', 'VDRL', POS_NEG),
            text('syphilis_conclusion', 'Conclusion', long=True),
            heading('Sérologie de la toxoplasmose'),
            choice('toxo_igm', 'IgM', POS_NEG),
            num('toxo_igm_titre', 'Titre IgM', 'UI/mL', norm=''),
            choice('toxo_igg', 'IgG', POS_NEG),
            num('toxo_igg_titre', 'Titre IgG', 'UI/mL', norm=''),
            text('toxo_cat', 'Conduite à tenir', long=True),
            note("Interprétation (Toxo IgG+) : titre < 8 UI/ml : absence d'immunité contre la toxoplasmose; "
                 "8 à 150 UI/ml : immunité ancienne ou début de séroconversion; "
                 "> 150 UI/ml : séroconversion récente ou taux élevé persistant."),
            heading('Sérologie de la rubéole'),
            choice('rub_igm', 'IgM', POS_NEG),
            num('rub_igm_titre', 'Titre IgM', 'UI/mL', norm=''),
            choice('rub_igg', 'IgG', POS_NEG),
            num('rub_igg_titre', 'Titre IgG', 'UI/mL', norm=''),
            note("Interprétation (Rubéole IgG+) : titre < 10 UI/ml : absence d'immunité contre la rubéole; "
                 "10 à 15 UI/ml : infection primaire probable, à contrôler dans 15 jours; "
                 "15 à 200 UI/ml : cicatrice sérologique ou début de séroconversion; "
                 "> 200 UI/ml : séroconversion récente ou taux résiduel élevé."),
            heading('Groupe sanguin et rhésus'),
            choice('groupe', 'Groupe sanguin', ('A', 'B', 'AB', 'O')),
            choice('rhesus', 'Rhésus', ('Positif', 'Négatif')),
            heading("Hématologie — Électrophorèse de l'hémoglobine"),
            text('electro', 'Profil électrophorétique'),
            text('electro_conclusion', 'Conclusion', long=True),
        ],
    },
}

# Codes de saisie autorisés : « FICHE.code ».
RESULT_ITEMS = {f'{pk}.{it["code"]}': it for pk, p in PANELS.items() for it in p['items'] if 'code' in it}

_NUM = re.compile(r'^\s*([<>]=?)?\s*(-?\d+(?:[.,]\d+)?)\s*$')


def to_float(value):
    """Convertit « 4,7 » ou « 4.7 » en nombre; None si la saisie n'est pas un nombre simple."""
    m = _NUM.match(str(value or ''))
    return float(m.group(2).replace(',', '.')) if m and not m.group(1) else None


def flag(item, value):
    """« H » au-dessus de la norme, « B » en dessous, « » sinon ou si non numérique."""
    if item.get('kind') != 'num':
        return ''
    v = to_float(value)
    if v is None:
        return ''
    if item.get('high') is not None and v > item['high']:
        return 'H'
    if item.get('low') is not None and v < item['low']:
        return 'B'
    return ''


def clean_result(key, value):
    """Valide une valeur saisie par le laboratoire. Lève ValueError si elle est refusée."""
    item = RESULT_ITEMS.get(key)
    if not item:
        raise ValueError(f'Paramètre inconnu : {key}')
    value = str(value if value is not None else '').strip()
    if not value:
        return ''
    if item['kind'] == 'choice' and value not in item['options']:
        raise ValueError(f'Valeur non prévue pour {item["label"]}')
    if item['kind'] == 'num':
        if len(value) > 20 or not _NUM.match(value):
            raise ValueError(f'Nombre invalide pour {item["label"]}')
    if len(value) > (1000 if item.get('long') else 120):
        raise ValueError(f'Texte trop long pour {item["label"]}')
    return value


# ---------------------------------------------------------------------------
# Fiche de consultation (registre infirmier)
# ---------------------------------------------------------------------------
OUI_NON = ('Oui', 'Non')
OUI_NON_NA = ('Oui', 'Non', 'NA')
TEST = ('Positif', 'Négatif', 'Non réalisé')


def f(code, label, kind, options=(), lo=None, hi=None, unit=''):
    return {'code': code, 'label': label, 'kind': kind, 'options': list(options), 'min': lo, 'max': hi, 'unit': unit}


CONSULTATION_SECTIONS = [
    {'title': 'Données administratives', 'fields': [
        f('mode_entree', "Mode d'entrée", 'choice', ('Venu de lui-même', "Référé d'un centre de santé",
                                                     'Référé par un tradipraticien', 'Autres')),
        f('mode_entree_autre', "Mode d'entrée : autre (préciser)", 'text'),
        f('age', 'Âge (ans)', 'num', lo=0, hi=130),
        f('scolarisation', 'En cours de scolarisation', 'choice', OUI_NON_NA),
        f('population', 'Type de population', 'choice', ('Population générale', 'TS', 'UD', 'HSH', 'PC',
                                                         'Autre population à haut risque')),
        f('population_autre', 'Autre population : préciser', 'text'),
    ]},
    {'title': 'Antécédents et autres informations', 'fields': [
        f('traitement_en_cours', 'Traitement médicamenteux antérieur / en cours', 'textarea'),
        f('hta', 'HTA', 'choice', OUI_NON),
        f('diabete', 'Diabète', 'choice', OUI_NON),
        f('atcd_medicaux', 'Antécédents médicaux : autres', 'textarea'),
        f('atcd_chirurgicaux', 'Antécédents chirurgicaux', 'textarea'),
        f('ddr', 'Date des dernières règles (DDR)', 'date'),
        f('grossesse', 'Grossesse en cours', 'choice', OUI_NON_NA),
        f('tabac', 'Tabac', 'choice', OUI_NON),
        f('alcool', 'Alcool', 'choice', OUI_NON),
        f('type_visite', 'Type de visite', 'choice', ('Consultant', 'Contrôle', 'Soins')),
    ]},
    {'title': 'Examen clinique et constantes physiques', 'fields': [
        f('motifs', 'Motifs de consultation', 'textarea'),
        f('poids', 'Poids', 'num', lo=0.3, hi=400, unit='kg'),
        f('taille', 'Taille', 'num', lo=0.2, hi=2.6, unit='m'),
        f('zscore', 'Z-score', 'text'),
        f('temperature', 'Température', 'num', lo=25, hi=45, unit='°C'),
        f('fr', 'Fréquence respiratoire', 'num', lo=0, hi=150, unit='cycles/mn'),
        f('ta_sys', 'TA systolique', 'num', lo=30, hi=300, unit='mmHg'),
        f('ta_dia', 'TA diastolique', 'num', lo=10, hi=200, unit='mmHg'),
        f('pouls', 'Pouls', 'num', lo=0, hi=300, unit='batt/mn'),
        f('pb', 'Périmètre brachial', 'num', lo=0, hi=80, unit='cm'),
        f('pc', 'Périmètre crânien', 'num', lo=0, hi=80, unit='cm'),
        f('tb', 'Recherche active de la tuberculose', 'choice', OUI_NON_NA),
        f('examen_physique', 'Examen physique', 'textarea'),
        f('diagnostic', 'Diagnostic retenu', 'textarea'),
        f('pathologies', 'Autres pathologies associées', 'textarea'),
    ]},
    {'title': 'Examens complémentaires', 'fields': [
        f('tdr_palu', 'TDR paludisme', 'choice', TEST),
        f('ge', 'Goutte épaisse', 'choice', TEST),
        f('milda_eligible', 'MILDA enfant 12–59 mois : éligible', 'choice', OUI_NON),
        f('milda_remise', 'MILDA enfant 12–59 mois : remise', 'choice', OUI_NON),
        f('cdip_propose', 'CDIP proposé', 'choice', OUI_NON),
        f('cdip_realise', 'CDIP réalisé', 'choice', OUI_NON),
        f('code_depistage', 'Code dépistage client', 'text'),
        f('glycemie_jeun', 'Glycémie à jeun', 'num', lo=0, hi=10, unit='g/l'),
        f('glycemie_non_jeun', 'Glycémie non à jeun', 'num', lo=0, hi=10, unit='g/l'),
        f('autres_examens', 'Autres examens', 'textarea'),
    ]},
    {'title': 'Conduite à tenir', 'fields': [
        f('conduite', 'Traitement : médicaments, posologie, voie d\'administration, durée; conseils', 'textarea'),
    ]},
]
CONSULTATION_FIELDS = {x['code']: x for s in CONSULTATION_SECTIONS for x in s['fields']}

# Données d'identité tenues au niveau du patient (mises à jour depuis la fiche).
# Moyen préféré pour joindre le patient (rappels, résultats disponibles, reçu)
CONTACT_CHANNELS = ('WhatsApp', 'SMS', 'Appel', 'E-mail', 'Refuse d\'être contacté')
# Messages courts au patient, volontairement sans résultat ni diagnostic : WhatsApp, SMS et
# e-mail ne sont pas des canaux sûrs pour des données de santé. {prenom}, {date}, {montant}
# et {clinique} sont remplacés au moment de l'envoi.
MESSAGE_TEMPLATES = {
    'resultats': ('Résultats disponibles',
                  "Bonjour {prenom}, ici {clinique}. Vos résultats d'analyses sont disponibles. Merci de passer à la clinique "
                  "ou de nous appeler pour les récupérer. Pour votre confidentialité, aucun résultat n'est envoyé par message."),
    'rappel': ('Rappel de contrôle',
               "Bonjour {prenom}, ici {clinique}. Nous vous rappelons votre visite de contrôle prévue le {date}. "
               "En cas d'empêchement, merci de nous prévenir."),
    'paiement': ('Paiement reçu',
                 "Bonjour {prenom}, {clinique} confirme la réception de votre paiement de {montant} F CFA. "
                 "Votre reçu est disponible à la caisse. Merci de votre confiance."),
    'libre': ('Message libre', "Bonjour {prenom}, ici {clinique}. "),
}

PATIENT_FIELDS = {
    'sex': ('choice', ('F', 'M')),
    'birth_date': ('date', ()),
    'phone': ('text', ()),
    'phone2': ('text', ()),
    'email': ('text', ()),
    'contact_pref': ('choice', CONTACT_CHANNELS),
    'profession': ('text', ()),
    'nationality': ('text', ()),
    'residence': ('text', ()),
    'current_residence': ('text', ()),
    'marital_status': ('choice', ('Marié(e)', 'Concubinage', 'Célibataire', 'Autre', 'NA')),
    'social_protection': ('choice', ('Non assuré', 'Indigent', 'CMU', 'Assurance privée', 'CMU + assurance privée')),
}

_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def clean_field(kind, options, value, label, lo=None, hi=None):
    value = str(value if value is not None else '').strip()
    if not value:
        return ''
    if kind == 'choice' and value not in options:
        raise ValueError(f'Valeur non prévue pour {label}')
    if kind == 'date' and not _DATE.match(value):
        raise ValueError(f'Date invalide pour {label}')
    if kind == 'num':
        v = to_float(value)
        if v is None or (lo is not None and v < lo) or (hi is not None and v > hi):
            raise ValueError(f'Valeur hors limites pour {label}')
        value = f'{v:g}'
    if len(value) > (4000 if kind == 'textarea' else 200):
        raise ValueError(f'Texte trop long pour {label}')
    return value


def clean_consultation(data):
    out = {}
    for code, value in (data or {}).items():
        spec = CONSULTATION_FIELDS.get(code)
        if not spec:
            raise ValueError(f'Champ inconnu : {code}')
        v = clean_field(spec['kind'], spec['options'], value, spec['label'], spec['min'], spec['max'])
        if v:
            out[code] = v
    # Calculs : IMC et tranche d'âge du registre.
    poids, taille = to_float(out.get('poids')), to_float(out.get('taille'))
    if poids and taille:
        out['imc'] = f'{poids / (taille * taille):.1f}'
    age = to_float(out.get('age'))
    if age is not None:
        out['tranche_age'] = age_band(age)
    return out


def clean_patient(data):
    out = {}
    for code, value in (data or {}).items():
        spec = PATIENT_FIELDS.get(code)
        if not spec:
            raise ValueError(f'Champ patient inconnu : {code}')
        out[code] = clean_field(spec[0], spec[1], value, code)
        if code == 'email' and out[code] and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', out[code]):
            raise ValueError('Adresse e-mail invalide')
    return out


def age_band(age):
    for limit, label in ((5, '0-4 ans'), (10, '5-9 ans'), (15, '10-14 ans'), (20, '15-19 ans'),
                         (25, '20-24 ans'), (50, '25-49 ans')):
        if age < limit:
            return label
    return '50 ans et plus'


# ---------------------------------------------------------------------------
# Valeurs critiques du laboratoire (à signaler sans délai au prescripteur)
# ---------------------------------------------------------------------------
# Seuils inspirés des listes de valeurs critiques des laboratoires hospitaliers.
# À CONFIRMER par le biologiste avant tout usage réel. La clé est le code du
# paramètre : elle s'applique à toutes les fiches qui le contiennent.
CRITICAL = {
    'hgb': (7, 20),           # g/dl
    'plt': (50, 1000),        # 10³/µL
    'wbc': (2, 30),           # 10³/µL
    'neut_abs': (0.5, None),  # 10³/µL
    'glycemie': (0.50, 4.00), # g/l
    'sodium': (120, 160),     # mEq/l
    'potassium': (2.8, 6.2),  # mEq/l
    'calcium': (65, 130),     # mg/l
    'creat': (None, 50),      # mg/l
    'densite': (None, 250000),  # trophozoïtes/mm³ (hyperparasitémie)
}


def critical(key, value):
    """Vrai si la valeur dépasse un seuil critique."""
    code = key.split('.', 1)[-1]
    limits = CRITICAL.get(code)
    v = to_float(value)
    if not limits or v is None:
        return False
    low, high = limits
    return (low is not None and v < low) or (high is not None and v > high)


def critical_text(key, value):
    lo, hi = CRITICAL.get(key.split('.', 1)[-1], (None, None))
    v = to_float(value)
    if v is None:
        return ''
    return f'< {lo:g}' if lo is not None and v < lo else f'> {hi:g}' if hi is not None else ''


# ---------------------------------------------------------------------------
# Alertes sur les constantes (inspirées des scores d'alerte précoce et de la PCIME)
# ---------------------------------------------------------------------------
def vital_alerts(d):
    """Liste d'alertes {level, text} calculées à partir d'une fiche de consultation."""
    out = []
    add = lambda level, txt: out.append({'level': level, 'text': txt})
    age = to_float(d.get('age'))
    t = to_float(d.get('temperature'))
    if t is not None:
        if t >= 40: add('high', f'Hyperthermie {t:g} °C')
        elif t >= 38.5: add('warn', f'Fièvre {t:g} °C')
        elif t < 35.5: add('high', f'Hypothermie {t:g} °C')
    s, di = to_float(d.get('ta_sys')), to_float(d.get('ta_dia'))
    if s is not None or di is not None:
        ta = f'{s or 0:g}/{di or 0:g}'
        if (s or 0) >= 180 or (di or 0) >= 110: add('high', f'HTA sévère {ta} mmHg')
        elif (s or 0) >= 140 or (di or 0) >= 90: add('warn', f'TA élevée {ta} mmHg')
        elif s is not None and s < 90: add('high', f'Hypotension {ta} mmHg')
    p = to_float(d.get('pouls'))
    if p is not None and (age is None or age >= 12):
        if p > 120 or p < 50: add('high', f'Pouls {p:g}/mn')
        elif p > 100: add('warn', f'Tachycardie {p:g}/mn')
    fr = to_float(d.get('fr'))
    if fr is not None:
        limit = 50 if age is not None and age < 1 else 40 if age is not None and age < 5 else 25
        if fr >= limit: add('high' if age is not None and age < 5 else 'warn', f'Respiration rapide {fr:g}/mn')
    pb = to_float(d.get('pb'))
    if pb is not None and age is not None and age < 5:
        if pb < 11.5: add('high', f'Malnutrition aiguë sévère (PB {pb:g} cm)')
        elif pb < 12.5: add('warn', f'Malnutrition aiguë modérée (PB {pb:g} cm)')
    imc = to_float(d.get('imc'))
    if imc is not None and (age is None or age >= 18):
        if imc < 16: add('high', f'Dénutrition sévère (IMC {imc:g})')
        elif imc < 18.5: add('warn', f'Maigreur (IMC {imc:g})')
        elif imc >= 30: add('warn', f'Obésité (IMC {imc:g})')
    gj, gn = to_float(d.get('glycemie_jeun')), to_float(d.get('glycemie_non_jeun'))
    if gj is not None and gj >= 1.26: add('warn', f'Hyperglycémie à jeun {gj:g} g/l')
    if gn is not None and gn >= 2: add('warn', f'Hyperglycémie {gn:g} g/l')
    for g in (gj, gn):
        if g is not None and g < 0.6: add('high', f'Hypoglycémie {g:g} g/l'); break
    if d.get('tdr_palu') == 'Positif' or d.get('ge') == 'Positif': add('warn', 'Paludisme confirmé (TDR/GE)')
    return out


# ---------------------------------------------------------------------------
# Médicaments (suggestions d'ordonnance) et classes d'allergies
# ---------------------------------------------------------------------------
# Liste indicative de médicaments essentiels courants en Côte d'Ivoire (DCI).
# Le prescripteur reste libre d'écrire un autre médicament.
DRUGS = [
    'Artéméther + Luméfantrine 20/120 mg cp', 'Artésunate + Amodiaquine cp', 'Artésunate injectable 60 mg',
    'Quinine 300 mg cp', 'Sulfadoxine + Pyriméthamine cp (TPI)',
    'Paracétamol 500 mg cp', 'Paracétamol 1 g cp', 'Paracétamol sirop 120 mg/5 ml', 'Paracétamol injectable 1 g',
    'Ibuprofène 400 mg cp', 'Diclofénac 50 mg cp', 'Acide acétylsalicylique 500 mg cp',
    'Amoxicilline 500 mg gél', 'Amoxicilline sirop 250 mg/5 ml', 'Amoxicilline + Acide clavulanique 1 g cp',
    'Benzathine benzylpénicilline 2,4 MUI inj', 'Ceftriaxone 1 g injectable', 'Céfixime 200 mg cp',
    'Cotrimoxazole 480 mg cp', 'Cotrimoxazole 960 mg cp', 'Métronidazole 250 mg cp', 'Métronidazole 500 mg cp',
    'Ciprofloxacine 500 mg cp', 'Azithromycine 500 mg cp', 'Doxycycline 100 mg cp', 'Érythromycine 500 mg cp',
    'Albendazole 400 mg cp', 'Mébendazole 100 mg cp', 'Praziquantel 600 mg cp',
    'Fer + Acide folique cp', 'Acide folique 5 mg cp', 'Sels de réhydratation orale (SRO)', 'Zinc 20 mg cp',
    'Oméprazole 20 mg gél', 'Hydroxyde d\'aluminium + magnésium susp.', 'Métoclopramide 10 mg cp', 'Butylscopolamine 10 mg cp',
    'Amlodipine 5 mg cp', 'Amlodipine 10 mg cp', 'Hydrochlorothiazide 25 mg cp', 'Énalapril 10 mg cp', 'Nifédipine LP 20 mg cp',
    'Metformine 500 mg cp', 'Metformine 850 mg cp', 'Glibenclamide 5 mg cp', 'Insuline humaine NPH',
    'Salbutamol aérosol 100 µg', 'Prednisolone 5 mg cp', 'Dexaméthasone 4 mg inj',
    'Loratadine 10 mg cp', 'Chlorphéniramine 4 mg cp', 'Fluconazole 150 mg gél', 'Clotrimazole crème',
    'Vitamine C 500 mg cp', 'Multivitamines cp', 'Sérum glucosé 5 % 500 ml', 'Ringer lactate 500 ml',
]

# Une allergie à une classe s'applique à tous les médicaments qui en contiennent un des mots-clés.
ALLERGY_CLASSES = {
    'Pénicillines': ('amoxicilline', 'ampicilline', 'pénicilline', 'penicilline', 'cloxacilline', 'oxacilline'),
    'Céphalosporines': ('ceftriaxone', 'céfixime', 'cefixime', 'céfalexine', 'cefalexine', 'céfuroxime', 'cefuroxime', 'céf', 'cef'),
    'Sulfamides': ('cotrimoxazole', 'sulfaméthoxazole', 'sulfamethoxazole', 'sulfadoxine', 'sulfadiazine'),
    'AINS / Aspirine': ('ibuprofène', 'ibuprofene', 'diclofénac', 'diclofenac', 'acétylsalicylique', 'acetylsalicylique', 'aspirine', 'kétoprofène', 'ketoprofene'),
    'Quinine': ('quinine',),
    'Artémisinine et dérivés': ('artéméther', 'artemether', 'artésunate', 'artesunate', 'dihydroartémisinine'),
    'Métronidazole / nitro-imidazolés': ('métronidazole', 'metronidazole', 'tinidazole', 'secnidazole'),
    'Fluoroquinolones': ('ciprofloxacine', 'lévofloxacine', 'levofloxacine', 'ofloxacine', 'norfloxacine'),
    'Macrolides': ('azithromycine', 'érythromycine', 'erythromycine', 'clarithromycine'),
    'Paracétamol': ('paracétamol', 'paracetamol'),
    'Iode / produits de contraste': ('iode', 'povidone', 'bétadine', 'betadine'),
    'Latex': ('latex',),
}
ALLERGY_SEVERITY = ('Légère', 'Modérée', 'Sévère (anaphylaxie)')


def _norm(s):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFD', str(s).lower()) if unicodedata.category(c) != 'Mn')


# Noms commerciaux courants -> DCI : l'alerte allergie et le contrôle des doses
# reconnaissent ainsi « Augmentin », « Bactrim »… Liste indicative, à compléter
# par la pharmacie avec les spécialités réellement délivrées à la clinique.
BRANDS = {
    'augmentin': 'amoxicilline acide clavulanique', 'amoxiclav': 'amoxicilline acide clavulanique',
    'clamoxyl': 'amoxicilline', 'hiconcil': 'amoxicilline', 'amoxil': 'amoxicilline', 'flemoxin': 'amoxicilline',
    'totapen': 'ampicilline', 'extencilline': 'benzathine benzylpenicilline', 'oracilline': 'phenoxymethylpenicilline',
    'orbenine': 'cloxacilline', 'bristopen': 'oxacilline',
    'rocephine': 'ceftriaxone', 'oroken': 'cefixime', 'zinnat': 'cefuroxime', 'keforal': 'cefalexine',
    'bactrim': 'cotrimoxazole', 'eusaprim': 'cotrimoxazole', 'fansidar': 'sulfadoxine pyrimethamine',
    'advil': 'ibuprofene', 'nurofen': 'ibuprofene', 'brufen': 'ibuprofene', 'voltarene': 'diclofenac', 'profenid': 'ketoprofene',
    'aspegic': 'acetylsalicylique', 'kardegic': 'acetylsalicylique',
    'doliprane': 'paracetamol', 'efferalgan': 'paracetamol', 'dafalgan': 'paracetamol', 'perfalgan': 'paracetamol',
    'panadol': 'paracetamol',
    'coartem': 'artemether lumefantrine', 'lonart': 'artemether lumefantrine', 'coarsucam': 'artesunate amodiaquine',
    'asaq': 'artesunate amodiaquine', 'quinimax': 'quinine',
    'flagyl': 'metronidazole', 'fasigyne': 'tinidazole', 'secnol': 'secnidazole',
    'ciflox': 'ciprofloxacine', 'tavanic': 'levofloxacine', 'oflocet': 'ofloxacine',
    'zithromax': 'azithromycine', 'erythrocine': 'erythromycine', 'zeclar': 'clarithromycine',
    'vibramycine': 'doxycycline', 'primperan': 'metoclopramide', 'zentel': 'albendazole', 'vermox': 'mebendazole',
}


def drug_key(drug):
    """Texte normalisé du médicament, complété par la DCI des noms commerciaux reconnus."""
    d = _norm(drug)
    return ' '.join([d, *(dci for brand, dci in BRANDS.items() if re.search(r'\b' + brand, d))])


# Molécules connues de l'application (pour signaler un médicament non reconnu chez un patient allergique)
KNOWN = sorted({_n for keys in ALLERGY_CLASSES.values() for _n in map(lambda k: _norm(k), keys) if len(_n) >= 5}
               | {w for dci in BRANDS.values() for w in dci.split() if len(w) >= 5}
               | {w for d in DRUGS for w in re.findall(r'[a-z]{5,}', _norm(re.split(r'\d', d)[0]))
                  if w not in ('acide', 'orale', 'injectable', 'sirop', 'serum', 'glucose', 'lactate', 'humaine', 'creme')})


def known_drug(drug):
    k = drug_key(drug)
    return any(w in k for w in KNOWN)


def allergy_conflicts(drug, allergies):
    """Allergies (substances) en conflit avec un médicament prescrit (DCI ou nom commercial)."""
    d = drug_key(drug); hits = []
    for a in allergies:
        sub = a['substance']; keys = ALLERGY_CLASSES.get(sub, ())
        words = [_norm(k) for k in keys] or [_norm(sub)]
        if any(w and w in d for w in words if len(w) >= 3):
            hits.append(sub)
    return hits


# ---------------------------------------------------------------------------
# Contrôle des doses (surtout pédiatriques)
# ---------------------------------------------------------------------------
# Seuils d'ALERTE indicatifs, inspirés des posologies usuelles (OMS, PCIME,
# PNLP) : À FAIRE VALIDER par un médecin et le pharmacien avant usage réel.
# mg/kg : par prise (dose_kg) et par jour (day_kg) ; plafonds absolus en mg
# (dose_max, day_max). Une marge de 10 % absorbe l'arrondi aux comprimés/ml.
TOLERANCE = 1.10
DOSING = [
    {'key': 'paracetamol', 'label': 'Paracétamol', 'hint_kg': 15, 'per_day': 4, 'dose_kg': 17, 'day_kg': 60, 'dose_max': 1000, 'day_max': 4000},
    {'key': 'ibuprofene', 'label': 'Ibuprofène', 'hint_kg': 10, 'per_day': 3, 'dose_kg': 10, 'day_kg': 30, 'dose_max': 800, 'day_max': 2400,
     'min_age': 0.25, 'age_text': "Ibuprofène déconseillé avant 3 mois"},
    {'key': 'acetylsalicylique|aspirine', 'label': 'Aspirine', 'dose_max': 1000, 'day_max': 4000,
     'min_age': 16, 'age_text': "Aspirine contre-indiquée avant 16 ans (syndrome de Reye) sauf indication spécialisée"},
    {'key': 'amoxicilline', 'label': 'Amoxicilline', 'hint_kg': 40, 'per_day': 2, 'day_kg': 100, 'day_max': 3000,
     'hint_more': "soit 80 mg/kg/j, jusqu'à 100 mg/kg/j"},
    {'key': 'cotrimoxazole|sulfamethoxazole', 'label': 'Cotrimoxazole', 'hint_kg': 24, 'per_day': 2, 'day_kg': 60, 'day_max': 1920,
     'hint_more': 'soit 4 mg/kg de triméthoprime par prise'},
    {'key': 'metronidazole', 'label': 'Métronidazole', 'hint_kg': 10, 'per_day': 3, 'day_kg': 50, 'dose_max': 2000, 'day_max': 2250},
    {'key': 'ceftriaxone', 'label': 'Ceftriaxone', 'hint_kg': 50, 'per_day': 1, 'day_kg': 100, 'day_max': 4000,
     'hint_more': "jusqu'à 100 mg/kg/j dans les infections sévères"},
    {'key': 'azithromycine', 'label': 'Azithromycine', 'hint_kg': 10, 'per_day': 1, 'day_kg': 20, 'day_max': 2000, 'hint_more': 'pendant 3 jours'},
    {'key': 'quinine', 'label': 'Quinine', 'hint_kg': 10, 'per_day': 3, 'dose_kg': 10, 'day_kg': 30, 'dose_max': 600, 'day_max': 1800,
     'hint_more': 'toutes les 8 heures'},
    {'key': 'artesunate', 'only': 'inj', 'label': 'Artésunate injectable', 'dose_kg': 3, 'hint_text': 'artesunate'},
    {'key': 'artemether', 'label': 'Artéméther + Luméfantrine', 'bands': ((5, 1), (15, 2), (25, 3), (35, 4)), 'per_day': 2},
    {'key': 'doxycycline', 'label': 'Doxycycline', 'day_max': 200, 'min_age': 8, 'age_text': 'Doxycycline contre-indiquée avant 8 ans (coloration des dents)'},
    {'key': 'ciprofloxacine|levofloxacine|ofloxacine', 'label': 'Fluoroquinolone', 'dose_max': 750, 'day_max': 1500,
     'min_age': 15, 'age_level': 'warn', 'age_text': "Fluoroquinolone déconseillée chez l'enfant en croissance sauf nécessité"},
    {'key': 'metoclopramide', 'label': 'Métoclopramide', 'day_kg': 0.5, 'dose_max': 10, 'day_max': 30,
     'min_age': 1, 'age_text': 'Métoclopramide contre-indiqué avant 1 an'},
]
_SPOON = (('cuillere a soupe', 15), ('c a s', 15), ('cas', 15), ('cuillere a cafe', 5), ('c a c', 5), ('cac', 5),
          ('cuillere', 5), ('mesure', 5))


def _clean(text):
    t = _norm(text).replace('×', 'x').replace('½', '0.5').replace('¼', '0.25').replace('¾', '0.75')
    t = re.sub(r'(\d),(\d)', r'\1.\2', t)
    t = re.sub(r'\b1\s*/\s*2\b', '0.5', t); t = re.sub(r'\b1\s*/\s*4\b', '0.25', t); t = re.sub(r'\b3\s*/\s*4\b', '0.75', t)
    return re.sub(r'[.](?!\d)', ' ', t)


def strength(drug):
    """Teneur lue dans le nom : ('ml', mg par ml) ou ('unit', mg par comprimé/gélule/flacon), sinon None."""
    t = _clean(drug)
    m = re.search(r'(\d+(?:\.\d+)?)\s*(mg|g)\s*/\s*(\d+(?:\.\d+)?)?\s*ml', t)
    if m: return 'ml', float(m[1]) * (1000 if m[2] == 'g' else 1) / float(m[3] or 1)
    if re.search(r'\d+\s*/\s*\d+', t): return None  # association (ex. 20/120 mg) : pas de teneur unique
    m = re.search(r'(\d+(?:\.\d+)?)\s*(mg|g)\b', t)
    if m: return 'unit', float(m[1]) * (1000 if m[2] == 'g' else 1)
    m = re.search(r'\b(\d{2,4})\b', t)
    if m and not re.search(r'\b(ui|mui|%)', t) and float(m[1]) >= 50: return 'unit', float(m[1])
    return None


def parse_dosage(text):
    """Lit « 1 cp × 3/jour », « 5 ml 3 fois par jour », « 1-0-1 », « 250 mg toutes les 8 h »…
    Renvoie (quantité par prise, unité 'mg' | 'ml' | 'unit', prises par jour) ; None quand illisible."""
    t = _clean(text)
    qty = unit = per_day = None
    m = re.search(r'\b(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)(?:\s*-\s*(\d+(?:\.\d+)?))?\b', t)
    if m:
        parts = [float(x) for x in m.groups() if x is not None]
        qty, per_day = max(parts), sum(1 for x in parts if x)
        unit = 'ml' if re.search(r'\bml\b', t) else 'unit'
        if parts.count(qty) != per_day: per_day = sum(parts) / qty  # prises inégales : total ramené à la plus forte
        return qty, unit, per_day
    m = re.search(r'(\d+(?:\.\d+)?)\s*(mg|g|ml|cuilleres?(?:[\s-]*(?:a\s*soupe|a\s*cafe|mesures?))?|mesures?|c a s|c a c|cas|cac|'
                  r'cp|comprimes?|gel(?:ules?)?|sachets?|amp(?:oules?)?|flacons?|inj(?:ections?)?|suppositoires?|supp|doses?|pipettes?)\b', t)
    if not m: return None
    qty, u = float(m[1]), m[2]
    if u == 'mg': unit = 'mg'
    elif u == 'g': qty, unit = qty * 1000, 'mg'
    elif u == 'ml': unit = 'ml'
    elif u.startswith(('cuiller', 'mesure', 'c a', 'cas', 'cac')):
        unit = 'ml'; qty *= next(v for k, v in _SPOON if k in u)
    else: unit = 'unit'
    for pat in (r'(?:x|fois)\s*(\d+)\s*(?:/|par|fois\s*par)\s*(?:j|jour|24)', r'(\d+)\s*(?:fois|prises?)\s*(?:/|par)\s*(?:j\b|jour)',
                r'\bx\s*(\d+)\b(?!\s*(?:jours?|j\b|semaines?|mois))'):
        f = re.search(pat, t)
        if f: per_day = float(f[1]); break
    if per_day is None:
        f = re.search(r'(?:toutes\s+les|/)\s*(\d+)\s*h\b', t)
        if f and float(f[1]) > 0: per_day = 24 / float(f[1])
        elif re.search(r'matin\W+midi\W+(?:et\s+)?soir', t): per_day = 3
        elif re.search(r'matin\s+et\s+soir', t): per_day = 2
        elif re.search(r'(?:/|par)\s*(?:j\b|jour)|\ble matin\b|\ble soir\b|au coucher|unique|une fois', t): per_day = 1
    return (qty, unit, per_day) if per_day else (qty, unit, None)


def _mg(n):
    return f'{n:,.0f}'.replace(',', ' ') if n >= 10 else f'{n:.2g}'.replace('.', ',')


def _amount(mg, st):
    """Conversion d'une dose en mg vers la forme prescrite (ml de sirop, nombre de comprimés)."""
    if not st: return ''
    kind, per = st
    if kind == 'ml': return f' = {round(mg / per * 2) / 2:g} ml'.replace('.', ',')
    n = round(mg / per * 4) / 4
    if n < 0.5: return ' (forme sirop ou dosage enfant préférable)'
    return f' ≈ {n:g} unité(s) de {_mg(per)} mg'.replace('.', ',')


def dose_check(drug, dosage, weight=None, age=None):
    """Contrôle d'une ligne d'ordonnance. Renvoie (alertes [{level, text}], conseil de dose ou '').
    level 'high' : bloquant sans motif tracé ; 'warn' : signalé."""
    key = drug_key(drug)
    rule = next((r for r in DOSING if re.search(r['key'], key) and (not r.get('only') or r['only'] in key)), None)
    if not rule: return [], ''
    out = []; hint = ''
    add = lambda level, text: out.append({'level': level, 'text': text})
    child = (age is not None and age < 15) or (weight is not None and weight < 40)
    if rule.get('min_age') and age is not None and age < rule['min_age']:
        add(rule.get('age_level', 'high'), rule['age_text'])
    st = strength(drug); dose = parse_dosage(dosage)
    # Conseil de dose (enfants)
    if weight and child:
        if rule.get('bands'):
            n = next((c for lim, c in reversed(rule['bands']) if weight >= lim), 0)
            hint = f'Pour {weight:g} kg : {n} cp de 20/120 mg × 2/jour pendant 3 jours (6 prises)' if n else ''
        elif rule.get('hint_text') == 'artesunate':
            mgkg = 3 if weight < 20 else 2.4
            hint = f'Pour {weight:g} kg : {_mg(mgkg * weight)} mg par injection ({mgkg:g} mg/kg) à H0, H12, H24 puis toutes les 24 h'
        elif rule.get('hint_kg'):
            mg = rule['hint_kg'] * weight
            caps = [c for c in (rule.get('dose_max'), rule.get('day_max') and rule['day_max'] / rule['per_day']) if c]
            mg = min([mg, *caps])
            hint = (f'Pour {weight:g} kg : {_mg(mg)} mg par prise ({rule["hint_kg"]:g} mg/kg){_amount(mg, st)}, '
                    f'{rule["per_day"]} fois par jour' + (f' ; {rule["hint_more"]}' if rule.get('hint_more') else ''))
    # Artéméther-luméfantrine : nombre de comprimés selon la tranche de poids (PNLP / OMS)
    if rule.get('bands'):
        if weight is None: return out, hint
        if weight < 5:
            add('high', 'Artéméther-luméfantrine : non recommandé sous 5 kg, avis médical nécessaire'); return out, hint
        if not dose or dose[1] != 'unit': return out, hint
        m = re.search(r'(\d+)\s*/\s*(\d+)', _clean(drug)); factor = float(m[1]) / 20 if m and float(m[1]) else 1
        expected = next(c for lim, c in reversed(rule['bands']) if weight >= lim) / factor
        if dose[0] > expected: add('high', f'Surdosage : {dose[0]:g} cp par prise au lieu de {expected:g} pour {weight:g} kg')
        elif dose[0] < expected: add('high', f"Sous-dosage : {dose[0]:g} cp par prise au lieu de {expected:g} pour {weight:g} kg (risque d'échec et de résistance)")
        if dose[2] and dose[2] > 2: add('high', f'{dose[2]:g} prises par jour au lieu de 2')
        return out, hint
    # Dose en mg par prise et par jour
    if not dose:
        if child: add('warn', 'Posologie non interprétable : dose non vérifiée (écrire par ex. « 5 ml × 3/jour »)')
        return out, hint
    qty, unit, per_day = dose
    mg = qty if unit == 'mg' else qty * st[1] if st and st[0] == unit else None
    if mg is None:
        if child: add('warn', 'Teneur du médicament inconnue : préciser le dosage (ex. « sirop 120 mg/5 ml ») pour vérifier la dose')
        return out, hint
    day = mg * per_day if per_day else None
    def over(value, limit, text):
        if limit and value is not None and value > limit * TOLERANCE: add('high', text); return True
    if weight:
        over(mg, rule.get('dose_kg') and rule['dose_kg'] * weight,
             f'Surdosage : {_mg(mg)} mg par prise = {mg / weight:.1f} mg/kg (maximum {rule.get("dose_kg", 0):g} mg/kg)'.replace('.', ','))
        over(day, rule.get('day_kg') and rule['day_kg'] * weight,
             f'Surdosage : {_mg(day or 0)} mg par jour = {(day or 0) / weight:.0f} mg/kg/j (maximum {rule.get("day_kg", 0):g} mg/kg/j)')
    over(mg, rule.get('dose_max'), f'Dose par prise {_mg(mg)} mg supérieure au maximum de {_mg(rule.get("dose_max") or 0)} mg')
    over(day, rule.get('day_max'), f'Dose journalière {_mg(day or 0)} mg supérieure au maximum de {_mg(rule.get("day_max") or 0)} mg')
    if per_day is None and child: add('warn', 'Nombre de prises par jour non précisé : dose journalière non vérifiée')
    return out, hint


def rx_check(items, allergies, weight=None, age=None):
    """Contrôle complet d'une ordonnance : allergies, doses, poids manquant.
    Renvoie {conflicts, alerts: [{line, drug, level, text}], hints: {line: texte}, blocking}."""
    conflicts, alerts, hints = [], [], {}
    for i, x in enumerate(items):
        if hits := allergy_conflicts(x['drug'], allergies):
            conflicts.append({'drug': x['drug'], 'allergies': hits})
        elif allergies and not known_drug(x['drug']):
            alerts.append({'line': i, 'drug': x['drug'], 'level': 'warn',
                           'text': 'Médicament non reconnu : vérifiez vous-même qu\'il ne contient pas ' + ', '.join(a['substance'] for a in allergies)})
        found, hint = dose_check(x['drug'], x.get('dosage', ''), weight, age)
        alerts += [{'line': i, 'drug': x['drug'], **a} for a in found]
        if hint: hints[i] = hint
    if weight is None and items:
        if age is not None and age < 15:
            label = f'{int(age * 12)} mois' if age < 2 else f'{int(age)} ans'
            alerts.insert(0, {'line': None, 'drug': '', 'level': 'high', 'text': f'Poids obligatoire chez un enfant de {label} pour vérifier les doses'})
        elif age is None:
            alerts.insert(0, {'line': None, 'drug': '', 'level': 'warn', 'text': 'Âge et poids inconnus : doses non vérifiées'})
    return {'conflicts': conflicts, 'alerts': alerts, 'hints': hints,
            'blocking': bool(conflicts) or any(a['level'] == 'high' for a in alerts)}


# ---------------------------------------------------------------------------
# Tri des patients présents par gravité (et non plus par heure d'arrivée)
# ---------------------------------------------------------------------------
def triage(alerts, critical_count=0, urgent_lab=False, age=None):
    """Score de priorité : alerte forte = 3, alerte = 1, valeur critique non prise en compte = 3,
    analyse urgente = 2, +1 si enfant de moins de 5 ans déjà en alerte."""
    score = sum(3 if a['level'] == 'high' else 1 for a in alerts) + 3 * (critical_count or 0) + (2 if urgent_lab else 0)
    if score and age is not None and age < 5: score += 1
    return {'score': score, 'level': 'Urgent' if score >= 3 else 'Prioritaire' if score else 'Standard'}


# ---------------------------------------------------------------------------
# Facturation
# ---------------------------------------------------------------------------
# Tarifs INDICATIFS en francs CFA : la direction les remplace depuis l'écran
# Administration par la grille officielle de la clinique.
TARIFS = {
    'CONSULTATION': ('Consultation', 2000),
    'CONTROLE': ('Consultation de contrôle', 1000),
    'SOINS': ('Soins infirmiers', 1500),
    'LAB_NFS': ('Analyse : NFS', 3000),
    'LAB_BIOCHIMIE': ('Analyse : biochimie', 8000),
    'LAB_PARASITO_IMMUNO': ('Analyse : GE / CRP / Widal', 4000),
    'LAB_BPN': ('Analyse : bilan prénatal', 15000),
}
VISIT_TARIF = {'Consultant': 'CONSULTATION', 'Contrôle': 'CONTROLE', 'Soins': 'SOINS'}
PAYMENT_METHODS = ('Espèces', 'Orange Money', 'MTN MoMo', 'Moov Money', 'Wave', 'Carte bancaire', 'Chèque')
CMU_DEFAULT_PCT = 70  # part prise en charge par la CMU (à confirmer selon les actes couverts)

_UNITS = ('zéro', 'un', 'deux', 'trois', 'quatre', 'cinq', 'six', 'sept', 'huit', 'neuf', 'dix', 'onze', 'douze',
          'treize', 'quatorze', 'quinze', 'seize')
_TENS = {2: 'vingt', 3: 'trente', 4: 'quarante', 5: 'cinquante', 6: 'soixante'}


def _below_100(n):
    if n <= 16: return _UNITS[n]
    if n < 20: return 'dix-' + _UNITS[n - 10]
    t, u = divmod(n, 10)
    if t in (7, 9): return ('soixante' if t == 7 else 'quatre-vingt') + ('-et-' if n == 71 else '-') + _below_100(10 + u)
    if t == 8: return 'quatre-vingts' if u == 0 else 'quatre-vingt-' + _UNITS[u]
    return _TENS[t] + ('' if u == 0 else '-et-un' if u == 1 else '-' + _UNITS[u])


def _below_1000(n):
    h, r = divmod(n, 100)
    if not h: return _below_100(r)
    head = 'cent' if h == 1 else _UNITS[h] + '-cent' + ('s' if r == 0 else '')
    return head if r == 0 else head + '-' + _below_100(r)


def en_lettres(n):
    """Montant entier en toutes lettres (orthographe rectifiée de 1990), ex. 2500 → deux-mille-cinq-cents."""
    n = int(n)
    if n == 0: return 'zéro'
    parts = []
    for value, word in ((10 ** 9, 'milliard'), (10 ** 6, 'million'), (1000, 'mille')):
        q, n = divmod(n, value)
        if q:
            if word == 'mille': parts.append('mille' if q == 1 else _below_1000(q).removesuffix('s') + '-mille')
            else: parts.append(_below_1000(q) + '-' + word + ('s' if q > 1 else ''))
    if n: parts.append(_below_1000(n))
    return '-'.join(parts)
