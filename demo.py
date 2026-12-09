"""Base d'essai : comptes de démonstration (un par profil) et patients fictifs.

Utilisé par « lancer.py --essai » (lanceurs Essai.command, Essai.bat, essai.sh).
Toutes les données sont inventées. Le scénario passe par l'API réelle de
l'application, comme le ferait un utilisateur, pour rester cohérent avec ses règles.
"""
import datetime
import http.client
import json
import secrets
import threading

import app

ACCOUNTS = [  # identifiant, rôle, nom affiché
    ('accueil', 'reception', 'Accueil Démo'),
    ('infirmier', 'nurse', 'IDE Démo'),
    ('medecin', 'clinician', 'Dr Démo'),
    ('technicien', 'lab_technician', 'Technicien Démo'),
    ('biologiste', 'lab_verifier', 'Biologiste Démo'),
    ('caisse', 'cashier', 'Caissière Démo'),
    ('admin', 'admin', 'Administrateur Démo'),
]


def http_transport(port):
    """Envoi par le réseau local vers un serveur temporaire : (méthode, chemin, corps, en-têtes) → (statut, Set-Cookie, corps)."""
    def send(method, path, body, headers):
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
        c.request(method, path, body, headers)
        r = c.getresponse(); out = r.read().decode(); sc = r.getheader('Set-Cookie') or ''
        c.close(); return r.status, sc, out
    return send, f'127.0.0.1:{port}'


class _Client:
    def __init__(self, transport, username):
        (self.send, self.host), self.cookie, self.csrf = transport, '', ''
        st, me = self.call('POST', '/api/login', {'username': username, 'demo': True, 'code': app.ESSAI_CODE})
        if st != 200: raise RuntimeError(f'Connexion essai impossible ({username}) : {me}')
        self.csrf = me['csrf']

    def call(self, method, path, data=None):
        h = {'Content-Type': 'application/json', 'Host': self.host, 'Origin': f'http://{self.host}'}
        if self.cookie: h['Cookie'] = self.cookie
        if self.csrf: h['X-CSRF-Token'] = self.csrf
        status, sc, body = self.send(method, path, json.dumps(data) if data is not None else None, h)
        if sc.startswith('clinic_session='): self.cookie = sc.split(';')[0]
        try: return status, json.loads(body)
        except ValueError: return status, body

    def post(self, path, data):
        st, b = self.call('POST', path, data)
        if st >= 300: raise RuntimeError(f'{path} : {b}')
        return b


def _scenario(transport):
    today = datetime.date.today().isoformat()
    n, t, b, k = (_Client(transport, u) for u in ('infirmier', 'technicien', 'biologiste', 'caisse'))
    # 1. Adulte : paludisme, allergie aux pénicillines, ordonnance, facture avec acompte
    awa = n.post('/api/patients', {'first_name': 'Awa', 'middle_name': 'Démo', 'last_name': 'Koné', 'sex': 'F', 'birth_date': '1997-03-02',
                                   'phone': '00 00 00 00 01', 'social_protection': 'CMU', 'contact_pref': 'WhatsApp'})['id']
    n.post('/api/visits', {'patient_id': awa, 'reason': 'Fièvre (cas fictif)'})
    n.post('/api/consultations', {'patient_id': awa, 'data': {
        'mode_entree': 'Venu de lui-même', 'age': '29', 'type_visite': 'Consultant', 'motifs': 'Fièvre, céphalées, asthénie (cas fictif)',
        'poids': '58', 'taille': '1.65', 'temperature': '38.6', 'ta_sys': '110', 'ta_dia': '70', 'pouls': '92', 'tdr_palu': 'Positif',
        'diagnostic': 'Paludisme simple (fictif)', 'conduite': 'Exemple fictif de traitement'}})
    n.post('/api/allergies', {'patient_id': awa, 'substance': 'Pénicillines', 'reaction': 'Urticaire (fictif)', 'severity': 'Modérée'})
    o1 = n.post('/api/lab-orders', {'patient_id': awa, 'panels': ['NFS', 'PARASITO_IMMUNO'], 'prescriber': 'IDE Démo', 'clinical_info': 'Fièvre'})['id']
    t.post('/api/lab-orders/results', {'id': o1, 'sample_date': today, 'results': {
        'NFS.wbc': '11.2', 'NFS.rbc': '4.1', 'NFS.hgb': '11.4', 'NFS.hct': '36', 'NFS.plt': '120',
        'PARASITO_IMMUNO.ge': 'Positive', 'PARASITO_IMMUNO.densite': '850', 'PARASITO_IMMUNO.crp': 'Positive', 'PARASITO_IMMUNO.crp_titre': '24'}})
    b.post('/api/lab-orders/validate', {'id': o1})
    n.post('/api/prescriptions', {'patient_id': awa, 'weight': '58', 'items': [
        {'drug': 'Artéméther + Luméfantrine 20/120 mg cp', 'dosage': '4 cp × 2/jour', 'duration': '3 jours', 'quantity': '1 boîte'},
        {'drug': 'Paracétamol 500 mg cp', 'dosage': '2 cp × 3/jour si fièvre', 'duration': '3 jours', 'quantity': '1 boîte'}],
        'notes': 'Revenir si la fièvre persiste après 48 h (exemple fictif).'})
    lines = k.call('GET', f'/api/billing/patient/{awa}')[1]['lines']
    inv = k.post('/api/invoices', {'patient_id': awa, 'sources': [x['source'] for x in lines], 'coverage_label': 'CMU', 'coverage_pct': 70})
    k.post('/api/invoices/pay', {'invoice_id': inv['id'], 'amount': 2000, 'method': 'Orange Money', 'reference': 'ESSAI-0001'})
    # 2. Enfant de 3 ans fébrile : urgent sur le tableau, valeur critique, poids pour les doses
    yao = n.post('/api/patients', {'first_name': 'Yao', 'last_name': 'Essai', 'sex': 'M', 'birth_date': f'{datetime.date.today().year - 3}-01-20',
                                   'phone': '00 00 00 00 02', 'social_protection': 'Non assuré', 'contact_pref': 'SMS'})['id']
    n.post('/api/visits', {'patient_id': yao, 'reason': 'Fièvre et vomissements (fictif)'})
    n.post('/api/consultations', {'patient_id': yao, 'data': {'age': '3', 'poids': '12', 'temperature': '40.1', 'fr': '46', 'tdr_palu': 'Positif',
                                                               'motifs': 'Fièvre, vomissements (fictif)'}})
    o2 = n.post('/api/lab-orders', {'patient_id': yao, 'panels': ['NFS'], 'priority': 'Urgent', 'prescriber': 'IDE Démo', 'clinical_info': 'Pâleur, fièvre'})['id']
    t.post('/api/lab-orders/results', {'id': o2, 'sample_date': today, 'results': {'NFS.hgb': '5.9', 'NFS.wbc': '14.2', 'NFS.plt': '95'}})
    b.post('/api/lab-orders/validate', {'id': o2})
    # 3. Bilan prénatal en attente au laboratoire, 4. patient simplement en salle d'attente
    fatou = n.post('/api/patients', {'first_name': 'Fatou', 'last_name': 'Exemple', 'sex': 'F', 'birth_date': '1993-06-10', 'email': 'fatou.exemple@example.com',
                                     'contact_pref': 'E-mail'})['id']
    n.post('/api/visits', {'patient_id': fatou, 'reason': 'Suivi de grossesse (fictif)'})
    n.post('/api/lab-orders', {'patient_id': fatou, 'panels': ['BPN'], 'prescriber': 'Maternité', 'clinical_info': 'Bilan prénatal'})
    kouassi = n.post('/api/patients', {'first_name': 'Kouassi', 'last_name': 'Essai', 'sex': 'M', 'birth_date': '1979-11-05', 'phone': '00 00 00 00 03'})['id']
    n.post('/api/visits', {'patient_id': kouassi, 'reason': 'Consultation (fictif)'})


def prepare(transport=None):
    """(Re)crée la base d'essai : comptes de démonstration puis scénario fictif.

    Sans transport, le scénario passe par un serveur temporaire sur le réseau local ; la version
    « dans le navigateur » (navigateur/essai_navigateur.py) fournit son propre transport, sans réseau.
    """
    if not app.DEMO or 'essai' not in app.DB.name.lower():
        raise SystemExit("demo.prepare() n'est permis que sur une base d'essai en mode essai.")
    app.DB.parent.mkdir(parents=True, exist_ok=True)
    for f in app.DB.parent.glob(app.DB.name + '*'): f.unlink()
    app.init()
    for username, role, full in ACCOUNTS:  # mot de passe aléatoire jamais affiché : on entre en un clic
        app.create_user(username, role, secrets.token_urlsafe(24), full)
    if transport is not None: return _scenario(transport)
    srv = app.ThreadingHTTPServer(('127.0.0.1', 0), app.H); srv.is_tls = False
    th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
    try: _scenario(http_transport(srv.server_address[1]))
    finally: srv.shutdown(); srv.server_close()
