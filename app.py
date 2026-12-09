#!/usr/bin/env python3
"""Dossier patient partagé du Centre Médical N'Dotré — serveur local.

Application en préparation : ne pas utiliser avec des données réelles avant
validation complète (sécurité, conformité, sauvegardes testées).
"""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from http.cookies import SimpleCookie
from contextlib import contextmanager
import sqlite3, json, uuid, datetime, urllib.parse, base64, hashlib, struct, threading, os, hmac, ssl, sys, getpass, re, signal, traceback, socket

import referentiel as ref
import impression as pr
import sauvegarde

ROOT = Path(__file__).resolve().parent
DB = Path(os.getenv('CLINIC_DB') or ROOT / 'clinic-demo.sqlite3')
WEB = ROOT / 'static'
PORT = int(os.getenv('CLINIC_PORT', '8765'))
# Mode essai : connexion en un clic par profil, réservé à une base d'essai (nom contenant « essai »).
DEMO = os.getenv('CLINIC_DEMO') == '1'
# Site d'essai public : hébergeur qui termine l'HTTPS devant l'application (Render…). N'est permis
# qu'en mode essai sur une base d'essai ; l'administration y est en lecture seule.
PUBLIC = os.getenv('CLINIC_PUBLIC_ESSAI') == '1'
ESSAI_CODE = os.getenv('CLINIC_ESSAI_CODE', '')  # code d'accès facultatif, communiqué aux testeurs
BACKUP_DIR = Path(os.getenv('CLINIC_BACKUP_DIR') or ROOT / 'sauvegardes')
BACKUP_HOURS = float(os.getenv('CLINIC_BACKUP_HOURS', '6'))
BACKUP_KEEP = int(os.getenv('CLINIC_BACKUP_KEEP', '60'))
IDLE_MINUTES = int(os.getenv('CLINIC_IDLE_MINUTES', '30'))   # session fermée après cette inactivité côté serveur
ERROR_LOG = Path(os.getenv('CLINIC_ERROR_LOG') or ROOT / 'journal-erreurs.log')

ROLES = ('admin', 'reception', 'nurse', 'cashier', 'clinician', 'lab_technician', 'lab_verifier')
DEPT_ROLE = {'Accueil': {'admin', 'reception'}, 'Caisse': {'admin', 'cashier'},
             'Médecin': {'admin', 'clinician', 'nurse'}, 'Laboratoire': {'admin', 'lab_technician', 'lab_verifier'}}
FRONT = {'admin', 'reception', 'nurse', 'clinician'}   # créer ou modifier un patient, ouvrir ou clôturer une visite
CARE = {'admin', 'nurse', 'clinician'}                 # consultation, allergies, ordonnances, analyses, résultats validés
LAB = {'admin', 'lab_technician', 'lab_verifier'}      # liste de travail et saisie des résultats
LAB_VERIFY = {'admin', 'lab_verifier'}                 # validation (autre personne que la saisie) et rectification
BILLING = {'admin', 'cashier'}                         # factures, paiements, journal de caisse
BOARD = FRONT | BILLING                                # tableau du jour
ADMIN = {'admin'}
ALL_RECORDS = {'admin', 'clinician', 'nurse'}
ST_ORDERED, ST_ENTERED, ST_VALIDATED, ST_CANCELLED = 'Demandée', 'Saisie', 'Validée', 'Annulée'
INV_UNPAID, INV_PARTIAL, INV_PAID, INV_CANCELLED = 'Non payée', 'Partielle', 'Payée', 'Annulée'
PRIORITIES = ('Routine', 'Urgent')

WS_CLIENTS = set(); WS_LOCK = threading.Lock(); WS_SEND = threading.Lock(); LOG_LOCK = threading.Lock(); LOGIN_FAILS = {}; FAIL_LOCK = threading.Lock()
ITERATIONS = 310000; SESSION_HOURS = 8
USERNAME = re.compile(r'^[a-z0-9._-]{2,40}$')
CSP = ("default-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; "
       "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


@contextmanager
def db():
    c = sqlite3.connect(DB, timeout=10); c.row_factory = sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
    try:
        yield c; c.commit()
    except Exception:
        c.rollback(); raise
    finally:
        c.close()


def add_columns(c, table, spec):
    cols = {x['name'] for x in c.execute(f'PRAGMA table_info({table})')}
    for name, decl in spec.items():
        if name not in cols: c.execute(f'ALTER TABLE {table} ADD COLUMN {name} {decl}')


def init():
    os.umask(0o077)
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')  # lectures pendant les écritures, meilleure résistance aux coupures
        c.executescript('''
CREATE TABLE IF NOT EXISTS patients(id TEXT PRIMARY KEY,record_no TEXT UNIQUE NOT NULL,first_name TEXT NOT NULL,middle_name TEXT DEFAULT '',last_name TEXT NOT NULL,birth_date TEXT DEFAULT '',phone TEXT DEFAULT '',created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS visits(id TEXT PRIMARY KEY,patient_id TEXT NOT NULL REFERENCES patients(id),status TEXT NOT NULL DEFAULT 'Ouverte',reason TEXT DEFAULT '',created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,patient_id TEXT NOT NULL REFERENCES patients(id),visit_id TEXT REFERENCES visits(id),department TEXT NOT NULL,kind TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'Enregistré',created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit(id TEXT PRIMARY KEY,patient_id TEXT,action TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,username TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),csrf TEXT NOT NULL,expires_at TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS consultations(id TEXT PRIMARY KEY,patient_id TEXT NOT NULL REFERENCES patients(id),visit_id TEXT REFERENCES visits(id),data TEXT NOT NULL,author_id TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lab_orders(id TEXT PRIMARY KEY,order_no INTEGER UNIQUE NOT NULL,patient_id TEXT NOT NULL REFERENCES patients(id),visit_id TEXT REFERENCES visits(id),panels TEXT NOT NULL,prescriber TEXT NOT NULL DEFAULT '',clinical_info TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'Demandée',ordered_by TEXT NOT NULL REFERENCES users(id),ordered_at TEXT NOT NULL,sample_date TEXT DEFAULT '',results TEXT NOT NULL DEFAULT '{}',entered_by TEXT REFERENCES users(id),entered_at TEXT,verified_by TEXT REFERENCES users(id),verified_at TEXT);
CREATE TABLE IF NOT EXISTS allergies(id TEXT PRIMARY KEY,patient_id TEXT NOT NULL REFERENCES patients(id),substance TEXT NOT NULL,reaction TEXT NOT NULL DEFAULT '',severity TEXT NOT NULL DEFAULT '',active INTEGER NOT NULL DEFAULT 1,created_by TEXT REFERENCES users(id),created_at TEXT NOT NULL,removed_by TEXT REFERENCES users(id),removed_at TEXT);
CREATE TABLE IF NOT EXISTS prescriptions(id TEXT PRIMARY KEY,patient_id TEXT NOT NULL REFERENCES patients(id),visit_id TEXT REFERENCES visits(id),items TEXT NOT NULL,notes TEXT NOT NULL DEFAULT '',prescriber TEXT NOT NULL DEFAULT '',override_reason TEXT NOT NULL DEFAULT '',author_id TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invoices(id TEXT PRIMARY KEY,invoice_no INTEGER UNIQUE NOT NULL,patient_id TEXT NOT NULL REFERENCES patients(id),visit_id TEXT REFERENCES visits(id),items TEXT NOT NULL,total INTEGER NOT NULL,coverage_label TEXT NOT NULL DEFAULT '',coverage_pct INTEGER NOT NULL DEFAULT 0,patient_share INTEGER NOT NULL,paid INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'Non payée',cancel_reason TEXT NOT NULL DEFAULT '',created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS payments(id TEXT PRIMARY KEY,invoice_id TEXT NOT NULL REFERENCES invoices(id),amount INTEGER NOT NULL,method TEXT NOT NULL,reference TEXT NOT NULL DEFAULT '',cashier_id TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS lab_worklist ON lab_orders(status,ordered_at);
CREATE INDEX IF NOT EXISTS lab_patient ON lab_orders(patient_id);
CREATE INDEX IF NOT EXISTS cons_patient ON consultations(patient_id);
CREATE INDEX IF NOT EXISTS inv_patient ON invoices(patient_id);
CREATE INDEX IF NOT EXISTS pay_date ON payments(created_at);
CREATE INDEX IF NOT EXISTS audit_date ON audit(created_at);
CREATE INDEX IF NOT EXISTS audit_patient ON audit(patient_id);
CREATE INDEX IF NOT EXISTS visit_patient ON visits(patient_id,status);
CREATE INDEX IF NOT EXISTS rec_patient ON records(patient_id);
CREATE INDEX IF NOT EXISTS rx_patient ON prescriptions(patient_id);
CREATE INDEX IF NOT EXISTS allergy_patient ON allergies(patient_id);
CREATE INDEX IF NOT EXISTS pay_invoice ON payments(invoice_id);
CREATE INDEX IF NOT EXISTS patient_name ON patients(last_name,first_name);
''')
        add_columns(c, 'audit', {'actor_id': 'TEXT'})
        add_columns(c, 'sessions', {'last_seen': 'TEXT'})
        add_columns(c, 'users', {'full_name': "TEXT DEFAULT ''"})
        add_columns(c, 'patients', {**{k: "TEXT DEFAULT ''" for k in ref.PATIENT_FIELDS}, 'nka': 'INTEGER DEFAULT 0'})
        add_columns(c, 'lab_orders', {'priority': "TEXT DEFAULT 'Routine'", 'critical': 'INTEGER DEFAULT 0', 'critical_ack_by': 'TEXT',
                                      'critical_ack_at': 'TEXT', 'critical_ack_note': "TEXT DEFAULT ''", 'history': "TEXT DEFAULT '[]'",
                                      'cancel_reason': "TEXT DEFAULT ''", 'cancelled_by': 'TEXT', 'cancelled_at': 'TEXT'})
        add_columns(c, 'prescriptions', {'weight': "TEXT DEFAULT ''", 'alerts': "TEXT DEFAULT '[]'"})
        c.execute('DELETE FROM sessions WHERE expires_at<=?', (now(),))
        if not c.execute('SELECT 1 FROM patients LIMIT 1').fetchone():
            for no, fn, mn, ln, dob, sex in [('DEMO-000001', 'Amina', 'Démo', 'Exemple', '1990-04-12', 'F'),
                                             ('DEMO-000002', 'Jean', 'Patient', 'Fictif', '1984-09-22', 'M')]:
                pid = str(uuid.uuid4()); vid = str(uuid.uuid4())
                c.execute('INSERT INTO patients(id,record_no,first_name,middle_name,last_name,birth_date,phone,created_at,sex) VALUES(?,?,?,?,?,?,?,?,?)',
                          (pid, no, fn, mn, ln, dob, '000 000 000', now(), sex))
                c.execute('INSERT INTO visits(id,patient_id,reason,created_at) VALUES(?,?,?,?)', (vid, pid, 'Visite fictive', now()))
                c.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?)', (str(uuid.uuid4()), pid, vid, 'Accueil', 'Visite',
                          'Dossier de démonstration', 'Données entièrement fictives.', 'Enregistré', now()))
    if DB.exists(): os.chmod(DB, 0o600)


# --- Comptes -------------------------------------------------------------------------------
def password_hash(pw, salt=None):
    salt = salt or os.urandom(16); dk = hashlib.pbkdf2_hmac('sha256', pw.encode(), salt, ITERATIONS)
    return f'pbkdf2_sha256${ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}'


def password_ok(pw, stored):
    try:
        _, r, s, d = stored.split('$'); got = hashlib.pbkdf2_hmac('sha256', pw.encode(), base64.b64decode(s), int(r))
        return hmac.compare_digest(got, base64.b64decode(d))
    except Exception:
        return False


def check_password(pw):
    if len(pw) < 16: raise ValueError('Mot de passe trop court (16 caractères minimum).')


def create_user(username, role, password, full_name=''):
    username = username.strip().lower()
    if role not in ROLES: raise ValueError('Rôle inconnu: ' + ', '.join(ROLES))
    if not USERNAME.match(username): raise ValueError('Identifiant : 2 à 40 caractères parmi a-z, 0-9, point, tiret, souligné.')
    check_password(password)
    uid = str(uuid.uuid4())
    with db() as c:
        if c.execute('SELECT 1 FROM users WHERE username=?', (username,)).fetchone(): raise ValueError('Cet identifiant existe déjà.')
        c.execute('INSERT INTO users(id,username,password_hash,role,created_at,full_name) VALUES(?,?,?,?,?,?)',
                  (uid, username, password_hash(password), role, now(), full_name.strip()[:80]))
    return uid


def create_user_cli(username, role):
    if role not in ROLES: raise SystemExit('Rôle inconnu: ' + ', '.join(ROLES))
    full = input('Nom affiché sur les documents (ex. IDE Kouassi Marie) : ')
    p = getpass.getpass('Mot de passe (16 caractères minimum) : '); q = getpass.getpass('Confirmer : ')
    if p != q: raise SystemExit('Confirmation différente.')
    try:
        create_user(username, role, p, full)
    except (ValueError, sqlite3.IntegrityError) as e:
        raise SystemExit(str(e))
    print(f'Compte {username} créé avec le rôle {role}.')


def log_error(where, exc):
    """Erreur inattendue : trace dans journal-erreurs.log (sans corps de requête), renvoie une référence courte."""
    ref_id = uuid.uuid4().hex[:8]
    line = f'{now()} [{ref_id}] {where}\n' + ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__)) + '\n'
    try:
        with LOG_LOCK, open(ERROR_LOG, 'a', encoding='utf-8') as f: f.write(line)
        os.chmod(ERROR_LOG, 0o600)
    except OSError:
        pass
    print(line, file=sys.stderr, end='')
    return ref_id


def audit(c, pid, action, actor):
    c.execute('INSERT INTO audit(id,patient_id,action,created_at,actor_id) VALUES(?,?,?,?,?)', (str(uuid.uuid4()), pid, action, now(), actor))


def session_for(handler):
    try:
        jar = SimpleCookie(); jar.load(handler.headers.get('Cookie', '')); raw = jar['clinic_session'].value
        token = hashlib.sha256(raw.encode()).hexdigest(); t = now()
        idle = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=IDLE_MINUTES)).isoformat(timespec='seconds')
        with db() as c:
            row = c.execute('SELECT s.*,u.username,u.role,u.active,u.full_name FROM sessions s JOIN users u ON u.id=s.user_id '
                            'WHERE s.token_hash=? AND s.expires_at>? AND u.active=1 AND COALESCE(s.last_seen,s.created_at)>?',
                            (token, t, idle)).fetchone()
            if row and (row['last_seen'] or row['created_at'])[:16] != t[:16]:  # au plus une écriture par minute
                c.execute('UPDATE sessions SET last_seen=? WHERE token_hash=?', (t, token))
            return row
    except Exception:
        return None


def client_ip(h):
    if PUBLIC:  # derrière le relais de l'hébergeur, l'adresse du visiteur est dans X-Forwarded-For
        fwd = h.headers.get('X-Forwarded-For', '').split(',')[0].strip()
        if fwd: return fwd
    return h.client_address[0]


def same_origin(h):
    origin = h.headers.get('Origin')
    if not origin: return False
    scheme = 'https' if getattr(h.server, 'is_tls', False) else 'http'
    return origin == f'{scheme}://{h.headers.get("Host", "")}'


# --- Aides ---------------------------------------------------------------------------------
def age_of(birth_date, on=None):
    try:
        b = datetime.date.fromisoformat(birth_date); d = on or datetime.date.today()
        return d.year - b.year - ((d.month, d.day) < (b.month, b.day))
    except (TypeError, ValueError):
        return None


def age_years(birth_date):
    """Âge exact en années (fraction comprise), utile pour les nourrissons."""
    try: return round((datetime.date.today() - datetime.date.fromisoformat(birth_date)).days / 365.25, 2)
    except (TypeError, ValueError): return None


def recent_weight(c, pid, days=30):
    """Dernier poids noté en consultation dans les 30 derniers jours (kg), sinon None."""
    since = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat(timespec='seconds')
    for r in c.execute('SELECT data FROM consultations WHERE patient_id=? AND created_at>=? ORDER BY created_at DESC', (pid, since)):
        w = ref.to_float(json.loads(r['data']).get('poids'))
        if w and 0.3 <= w <= 300: return w
    return None


def txt(d, key, n=200):
    return str(d.get(key) or '').strip()[:n]


def integer(value, lo, hi, label):
    try:
        v = int(str(value).replace(' ', '').replace(' ', ''))
    except (TypeError, ValueError):
        raise ValueError(f'{label} : nombre entier attendu')
    if not lo <= v <= hi: raise ValueError(f'{label} : valeur hors limites')
    return v


def open_visit(c, pid):
    v = c.execute("SELECT id FROM visits WHERE patient_id=? AND status='Ouverte' ORDER BY created_at DESC LIMIT 1", (pid,)).fetchone()
    return v['id'] if v else None


def usernames(c):
    return {r['id']: r['full_name'] or r['username'] for r in c.execute('SELECT id,username,full_name FROM users')}


def setting(c, key, default):
    r = c.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
    return json.loads(r['value']) if r else default


def put_setting(c, key, value):
    c.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
              (key, json.dumps(value, ensure_ascii=False)))


def clinic(c):
    x = dict(ref.CLINIC); info = setting(c, 'clinic', {})
    for k in ('address', 'phone', 'email'): x[k] = info.get(k, '')
    parts = [x['address'], 'Tél. ' + x['phone'] if x['phone'] else '', x['email']]
    x['contact'] = ' · '.join(p for p in parts if p) or ref.CLINIC['contact']
    return x


def tarifs(c):
    t = {k: {'label': lbl, 'price': price} for k, (lbl, price) in ref.TARIFS.items()}
    t.update(setting(c, 'tarifs', {}))
    return t


def cmu_pct(c): return int(setting(c, 'cmu_pct', ref.CMU_DEFAULT_PCT))


def allergies_of(c, pid):
    return [dict(a) for a in c.execute('SELECT id,substance,reaction,severity,created_at FROM allergies WHERE patient_id=? AND active=1 ORDER BY created_at', (pid,))]


def order_view(o, names, with_results=True):
    d = dict(o); d['panels'] = json.loads(o['panels'])
    d['results'] = json.loads(o['results']) if with_results else {}
    d['history'] = json.loads(o['history'] or '[]') if with_results else []
    for h in d['history']: h['by_name'] = names.get(h.get('by'), '')
    for k in ('ordered_by', 'entered_by', 'verified_by', 'cancelled_by', 'critical_ack_by'):
        d[k + '_name'] = names.get(o[k], '') if o[k] else ''
    d['flags'] = {k: ref.flag(ref.RESULT_ITEMS[k], v) for k, v in d['results'].items() if k in ref.RESULT_ITEMS}
    d['critical_keys'] = [k for k, v in d['results'].items() if ref.critical(k, v)]
    if not with_results: d['critical'] = 0
    return d


def previous_values(c, order):
    """Dernier résultat validé de chaque paramètre dans les demandes antérieures du patient (antériorité)."""
    out = {}
    for o in c.execute('SELECT results,sample_date,ordered_at FROM lab_orders WHERE patient_id=? AND status=? AND order_no<? '
                       'ORDER BY order_no DESC', (order['patient_id'], ST_VALIDATED, order['order_no'])):
        date = o['sample_date'] or o['ordered_at'][:10]
        for k, v in json.loads(o['results']).items():
            out.setdefault(k.split('.', 1)[-1], {'value': v, 'date': date})
    return out


# --- Facturation ---------------------------------------------------------------------------
def billed_sources(c, pid=None):
    """{source: statut de la facture} pour les factures non annulées."""
    out = {}
    q = 'SELECT items,status FROM invoices WHERE status!=?' + (' AND patient_id=?' if pid else '')
    for inv in c.execute(q, (INV_CANCELLED, pid) if pid else (INV_CANCELLED,)):
        for x in json.loads(inv['items']):
            if x.get('source'): out[x['source']] = inv['status']
    return out


def unbilled_lines(c, pid, tf):
    billed = billed_sources(c, pid); lines = []
    for x in c.execute('SELECT id,data,created_at FROM consultations WHERE patient_id=? ORDER BY created_at', (pid,)):
        src = 'consult:' + x['id']
        if src in billed: continue
        kind = json.loads(x['data']).get('type_visite') or 'Consultant'
        code = ref.VISIT_TARIF.get(kind, 'CONSULTATION'); t = tf.get(code, {'label': kind, 'price': 0})
        lines.append({'source': src, 'code': code, 'label': f'{t["label"]} du {pr.fmt_date(x["created_at"])}', 'qty': 1, 'price': t['price'], 'date': x['created_at']})
    for o in c.execute('SELECT id,order_no,panels,ordered_at FROM lab_orders WHERE patient_id=? AND status!=? ORDER BY ordered_at', (pid, ST_CANCELLED)):
        for pk in json.loads(o['panels']):
            src = f'lab:{o["id"]}:{pk}'
            if src in billed: continue
            code = 'LAB_' + pk; t = tf.get(code, {'label': ref.PANELS[pk]['title'], 'price': 0})
            lines.append({'source': src, 'code': code, 'label': f'{t["label"]} (demande n° {o["order_no"]})', 'qty': 1, 'price': t['price'], 'date': o['ordered_at']})
    return lines


def payment_state(order, billed):
    states = [billed.get(f'lab:{order["id"]}:{pk}') for pk in json.loads(order['panels'])]
    if states and all(s == INV_PAID for s in states): return 'Payé'
    if any(s is None for s in states): return 'Non facturé'
    return 'Facturé'


def invoice_view(c, inv, names):
    d = dict(inv); d['items'] = json.loads(inv['items']); d['created_by_name'] = names.get(inv['created_by'], '')
    d['remaining'] = max(inv['patient_share'] - inv['paid'], 0) if inv['status'] != INV_CANCELLED else 0
    d['payments'] = [{**dict(p), 'cashier': names.get(p['cashier_id'], '')} for p in
                     c.execute('SELECT * FROM payments WHERE invoice_id=? ORDER BY created_at', (inv['id'],))]
    return d


def default_coverage(c, protection):
    if protection and protection.startswith('CMU'): return 'CMU', cmu_pct(c)
    if protection == 'Assurance privée': return 'Assurance', 0
    return '', 0


# --- WebSocket minimal (signal de rafraîchissement seulement) ------------------------------
def frame(payload, opcode=1):
    n = len(payload); head = bytes([0x80 | opcode])
    if n < 126: head += bytes([n])
    elif n < 65536: head += bytes([126]) + struct.pack('!H', n)
    else: head += bytes([127]) + struct.pack('!Q', n)
    return head + payload


def send_ws(sock, text): sock.sendall(frame(text.encode()))
def broadcast_later(): threading.Timer(.1, broadcast).start()


def broadcast(payload=None):
    payload = payload or frame(json.dumps({'type': 'refresh'}).encode())
    with WS_LOCK: clients = list(WS_CLIENTS)
    with WS_SEND:  # une trame à la fois : deux envois simultanés pourraient s'entremêler
        for s in clients:
            try: s.sendall(payload)
            except OSError:
                with WS_LOCK: WS_CLIENTS.discard(s)


def heartbeat(interval=30):
    """Ping régulier : les postes débranchés sont détectés (pas de réponse → délai dépassé → fermeture)."""
    def loop():
        while True:
            threading.Event().wait(interval); broadcast(frame(b'', 9))
    threading.Thread(target=loop, daemon=True, name='ws-heartbeat').start()


class H(SimpleHTTPRequestHandler):
    timeout = 60  # une connexion muette ne bloque pas un fil indéfiniment
    def __init__(self, *a, **kw): super().__init__(*a, directory=str(WEB), **kw)
    def log_message(self, *a): pass

    def end_headers(self):
        self.send_header('Content-Security-Policy', CSP)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=()')
        if getattr(self.server, 'is_tls', False): self.send_header('Strict-Transport-Security', 'max-age=31536000')
        if not self.path.startswith(('/api/', '/print/')):
            self.send_header('Cache-Control', 'no-cache')  # chaque poste revérifie app.js et les styles après une mise à jour
        super().end_headers()

    def js(self, obj, status=200, extra=None):
        b = json.dumps(obj, ensure_ascii=False).encode(); self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8'); self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(b)))
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)

    def page(self, text, status=200):
        b = text.encode(); self.send_response(status); self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def err(self, message, status): return self.js({'error': message}, status)

    def body(self):
        length = int(self.headers.get('Content-Length', 0))
        if length < 0 or length > 1048576: raise ValueError('Requête trop volumineuse')
        return json.loads(self.rfile.read(length) or b'{}')

    def auth(self, write=False):
        s = session_for(self)
        if not s: self.js({'error': 'Connexion requise'}, 401); return None
        if write:
            if not same_origin(self): self.js({'error': 'Origine refusée'}, 403); return None
            if not hmac.compare_digest(self.headers.get('X-CSRF-Token', ''), s['csrf']): self.js({'error': 'Jeton CSRF invalide'}, 403); return None
        return s

    def permitted(self, s, roles):
        if s['role'] not in roles: self.js({'error': 'Action non autorisée pour ce rôle'}, 403); return False
        return True

    def ws(self):
        s = session_for(self)
        if not s or not same_origin(self): return self.send_error(403, 'Session or origin refused')
        key = self.headers.get('Sec-WebSocket-Key')
        if not key: return self.send_error(400, 'WebSocket key missing')
        accept = base64.b64encode(hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
        self.send_response(101, 'Switching Protocols'); self.send_header('Upgrade', 'websocket'); self.send_header('Connection', 'Upgrade')
        self.send_header('Sec-WebSocket-Accept', accept); self.end_headers(); self.wfile.flush(); sock = self.connection
        sock.settimeout(95)  # trois pings sans réponse : poste considéré comme déconnecté
        with WS_LOCK: WS_CLIENTS.add(sock)
        try:
            with WS_SEND: send_ws(sock, json.dumps({'type': 'connected'}))
            while True:
                h = self.rfile.read(2)
                if len(h) < 2: break
                n = h[1] & 127
                if n == 126:
                    b = self.rfile.read(2)
                    if len(b) < 2: break
                    n = struct.unpack('!H', b)[0]
                elif n == 127:
                    b = self.rfile.read(8)
                    if len(b) < 8: break
                    n = struct.unpack('!Q', b)[0]
                if n > 65536: break
                mask = self.rfile.read(4) if h[1] & 128 else b''; data = self.rfile.read(n)
                if len(data) < n: break
                if mask: data = bytes(v ^ mask[i % 4] for i, v in enumerate(data))
                op = h[0] & 15
                if op == 8: break
                if op == 9:
                    with WS_SEND: sock.sendall(frame(data, 10))
        except (OSError, ConnectionError):
            pass
        finally:
            with WS_LOCK: WS_CLIENTS.discard(sock)

    # =========================================================================== Lecture
    def guarded(self, fn):
        try:
            return fn()
        except (BrokenPipeError, ConnectionResetError, socket.timeout):
            return None
        except sqlite3.OperationalError as e:
            if 'locked' in str(e) or 'busy' in str(e):
                return self.safe_err('Base momentanément occupée : réessayez dans un instant.', 503)
            return self.safe_err(f'Erreur interne (référence {log_error(self.command + " " + self.path.split("?")[0], e)}).', 500)
        except Exception as e:
            return self.safe_err(f'Erreur interne (référence {log_error(self.command + " " + self.path.split("?")[0], e)}).', 500)

    def safe_err(self, message, status):
        try: return self.err(message, status)
        except Exception: return None  # en-têtes déjà partis : rien de plus à envoyer

    def do_GET(self): return self.guarded(self._get)
    def do_POST(self): return self.guarded(self._post)
    def do_PUT(self): return self.err('Méthode non autorisée', 405)
    do_DELETE = do_PATCH = do_PUT

    def _get(self):
        u = urllib.parse.urlparse(self.path); path = u.path
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if path == '/api/health':
            with db() as c: c.execute('SELECT 1').fetchone()
            return self.js({'ok': True, 'time': now()})
        if path == '/ws' and self.headers.get('Upgrade', '').lower() == 'websocket': return self.ws()
        if path == '/api/demo':
            if not DEMO: return self.js({'demo': False})
            with db() as c:
                rows = c.execute('SELECT username, full_name, role FROM users WHERE active=1 ORDER BY created_at').fetchall()
            return self.js({'demo': True, 'public': PUBLIC, 'code': bool(ESSAI_CODE), 'accounts': [dict(r) for r in rows]})
        if path == '/api/me':
            s = session_for(self)
            if not s: return self.err('Connexion requise', 401)
            return self.js({'username': s['username'], 'full_name': s['full_name'] or s['username'], 'role': s['role'], 'csrf': s['csrf']})
        if path.startswith('/print/'): return self.print_doc(path)
        if not path.startswith('/api/'):
            if any(part.startswith('.') for part in path.split('/')): return self.send_error(404)  # fichiers cachés macOS
            return super().do_GET()
        s = self.auth()
        if not s: return
        routes = {'/api/referentiel': self.g_referentiel, '/api/summary': self.g_summary, '/api/patients': self.g_patients,
                  '/api/board': self.g_board, '/api/lab-orders': self.g_worklist, '/api/billing/queue': self.g_billing_queue,
                  '/api/cash-journal': self.g_cash_journal, '/api/admin/users': self.g_users, '/api/admin/audit': self.g_audit,
                  '/api/admin/settings': self.g_settings, '/api/admin/backups': self.g_backups}
        if path in routes: return routes[path](s, q)
        for prefix, fn in (('/api/patient/', self.g_patient), ('/api/lab-orders/', self.g_order), ('/api/billing/patient/', self.g_billing_patient)):
            if path.startswith(prefix): return fn(s, path[len(prefix):])
        return self.err('Route inconnue', 404)

    def g_referentiel(self, s, q):
        with db() as c: cl = clinic(c)
        return self.js({'clinic': cl, 'panels': ref.PANELS, 'consultation': ref.CONSULTATION_SECTIONS,
                        'patient_fields': {k: list(v[1]) for k, v in ref.PATIENT_FIELDS.items()},
                        'message_templates': {k: {'label': v[0], 'text': v[1]} for k, v in ref.MESSAGE_TEMPLATES.items()},
                        'drugs': ref.DRUGS, 'allergy_classes': list(ref.ALLERGY_CLASSES), 'allergy_severity': ref.ALLERGY_SEVERITY,
                        'payment_methods': ref.PAYMENT_METHODS, 'critical': ref.CRITICAL, 'roles': ROLES})

    def g_summary(self, s, q):
        with db() as c:
            out = {'patients': c.execute('SELECT count(*) FROM patients').fetchone()[0],
                   'open_visits': c.execute("SELECT count(*) FROM visits WHERE status='Ouverte'").fetchone()[0],
                   'records_today': c.execute("SELECT count(*) FROM records WHERE date(created_at)=date('now')").fetchone()[0]
                   + c.execute("SELECT count(*) FROM consultations WHERE date(created_at)=date('now')").fetchone()[0],
                   'lab_pending': c.execute('SELECT count(*) FROM lab_orders WHERE status IN (?,?)', (ST_ORDERED, ST_ENTERED)).fetchone()[0],
                   'lab_urgent': c.execute("SELECT count(*) FROM lab_orders WHERE status IN (?,?) AND priority='Urgent'", (ST_ORDERED, ST_ENTERED)).fetchone()[0],
                   'critical_unack': c.execute('SELECT count(*) FROM lab_orders WHERE critical=1 AND critical_ack_at IS NULL AND status=?', (ST_VALIDATED,)).fetchone()[0]
                   if s['role'] in CARE | LAB else 0}
        return self.js(out)

    def g_patients(self, s, q):
        term = q.get('q', '').strip()
        with db() as c:
            r = c.execute('SELECT * FROM patients WHERE record_no LIKE ? OR first_name LIKE ? OR last_name LIKE ? OR phone LIKE ? '
                          "OR (last_name || ' ' || first_name) LIKE ? ORDER BY last_name,first_name LIMIT 50", (f'%{term}%',) * 5).fetchall()
        return self.js([dict(x) for x in r])

    def g_patient(self, s, pid):
        role = s['role']
        with db() as c:
            p = c.execute('SELECT * FROM patients WHERE id=?', (pid,)).fetchone()
            if not p: return self.err('Patient introuvable', 404)
            names = usernames(c)
            v = c.execute('SELECT * FROM visits WHERE patient_id=? ORDER BY created_at DESC', (pid,)).fetchall()
            r = c.execute('SELECT * FROM records WHERE patient_id=? ORDER BY created_at DESC', (pid,)).fetchall()
            cons = c.execute('SELECT * FROM consultations WHERE patient_id=? ORDER BY created_at DESC', (pid,)).fetchall() if role in CARE else []
            orders = c.execute('SELECT * FROM lab_orders WHERE patient_id=? ORDER BY ordered_at DESC', (pid,)).fetchall() if role in CARE | LAB else []
            rx = c.execute('SELECT * FROM prescriptions WHERE patient_id=? ORDER BY created_at DESC', (pid,)).fetchall() if role in CARE else []
            invoices = [invoice_view(c, x, names) for x in c.execute('SELECT * FROM invoices WHERE patient_id=? ORDER BY created_at DESC', (pid,))] if role in BILLING else []
            allergies = allergies_of(c, pid)
            audit(c, pid, 'consultation_dossier', s['user_id'])
        visible = [dict(x) for x in r if role in ALL_RECORDS or role in DEPT_ROLE.get(x['department'], set())]
        lab = [order_view(o, names, role in LAB or o['status'] == ST_VALIDATED) for o in orders]
        consultations = [{**dict(x), 'data': json.loads(x['data']), 'author': names.get(x['author_id'], '')} for x in cons]
        # Bandeau : groupe sanguin, alertes cliniques et antécédents (problèmes connus)
        blood = ''
        for o in lab:
            if o['status'] == ST_VALIDATED and o['results'].get('BPN.groupe'):
                blood = o['results']['BPN.groupe'] + {'Positif': '+', 'Négatif': '−'}.get(o['results'].get('BPN.rhesus', ''), ''); break
        alerts = []
        if consultations:
            last = consultations[0]['data']
            alerts = [{**a, 'source': 'Constantes du ' + pr.fmt_date(consultations[0]['created_at'])} for a in ref.vital_alerts(last)]
            if last.get('grossesse') == 'Oui':
                alerts.append({'level': 'info', 'text': 'Grossesse en cours' + (f' (DDR {pr.fmt_date(last["ddr"])})' if last.get('ddr') else '')})
        problems = []
        if any(x['data'].get('hta') == 'Oui' for x in consultations): problems.append('HTA')
        if any(x['data'].get('diabete') == 'Oui' for x in consultations): problems.append('Diabète')
        for o in lab:
            if o['critical'] and not o['critical_ack_at'] and o['status'] == ST_VALIDATED:
                alerts.insert(0, {'level': 'high', 'text': f'Valeur critique non prise en compte (analyses n° {o["order_no"]})', 'order_id': o['id']})
        return self.js({'patient': dict(p), 'age': age_of(p['birth_date']), 'visits': [dict(x) for x in v], 'records': visible,
                        'consultations': consultations, 'lab_orders': lab, 'allergies': allergies, 'blood_group': blood if role in CARE | LAB else '',
                        'alerts': alerts if role in CARE else [], 'problems': problems,
                        'prescriptions': [{**dict(x), 'items': json.loads(x['items']), 'author': names.get(x['author_id'], '')} for x in rx],
                        'invoices': invoices})

    def g_board(self, s, q):
        if not self.permitted(s, BOARD): return
        clinical = s['role'] in CARE; money = s['role'] in BILLING | FRONT
        with db() as c:
            tf = tarifs(c); out = []
            visits = c.execute("SELECT v.*,p.first_name,p.middle_name,p.last_name,p.record_no,p.sex,p.birth_date,p.social_protection "
                               "FROM visits v JOIN patients p ON p.id=v.patient_id WHERE v.status='Ouverte' ORDER BY v.created_at").fetchall()
            for n, v in enumerate(visits, 1):
                pid = v['patient_id']
                cons = c.execute('SELECT data,created_at FROM consultations WHERE visit_id=? ORDER BY created_at DESC', (v['id'],)).fetchall()
                orders = c.execute('SELECT status,priority,critical,critical_ack_at,verified_at FROM lab_orders WHERE visit_id=? AND status!=?',
                                   (v['id'], ST_CANCELLED)).fetchall()
                pending = [o for o in orders if o['status'] in (ST_ORDERED, ST_ENTERED)]
                done = [o for o in orders if o['status'] == ST_VALIDATED]
                last_cons = cons[0]['created_at'] if cons else ''
                if pending: step = 'Au laboratoire'
                elif done and max(o['verified_at'] for o in done) >= last_cons: step = 'Résultats disponibles'
                elif cons: step = 'Consultation faite'
                else: step = 'En attente'
                item = {'n': n, 'visit_id': v['id'], 'patient_id': pid, 'reason': v['reason'], 'since': v['created_at'], 'step': step,
                        'patient': {k: v[k] for k in ('first_name', 'middle_name', 'last_name', 'record_no', 'sex', 'social_protection')},
                        'age': age_of(v['birth_date']), 'urgent': any(o['priority'] == 'Urgent' for o in pending),
                        'lab': {'pending': len(pending), 'done': len(done)},
                        'allergies': [a['substance'] for a in allergies_of(c, pid)]}
                alerts = ref.vital_alerts(json.loads(cons[0]['data'])) if cons else []
                crit = sum(1 for o in done if o['critical'] and not o['critical_ack_at'])
                item['triage'] = ref.triage(alerts, crit, item['urgent'], age_years(v['birth_date']))
                if clinical:
                    item['alerts'] = alerts; item['critical'] = crit
                if money:
                    item['to_bill'] = sum(x['price'] * x['qty'] for x in unbilled_lines(c, pid, tf))
                    item['due'] = sum(x['patient_share'] - x['paid'] for x in c.execute('SELECT patient_share,paid FROM invoices WHERE patient_id=? AND status IN (?,?)', (pid, INV_UNPAID, INV_PARTIAL)))
                out.append(item)
        out.sort(key=lambda x: (-x['triage']['score'], x['since']))  # le plus grave d'abord, puis par ordre d'arrivée
        return self.js(out)

    def g_worklist(self, s, q):
        if not self.permitted(s, LAB): return
        status = q.get('status', '')
        with db() as c:
            names = usernames(c); billed = billed_sources(c)
            sql = ('SELECT o.*,p.record_no,p.first_name,p.middle_name,p.last_name,p.sex,p.birth_date FROM lab_orders o '
                   'JOIN patients p ON p.id=o.patient_id ')
            order = " ORDER BY (o.priority='Urgent' AND o.status IN ('Demandée','Saisie')) DESC, o.ordered_at DESC LIMIT 200"
            rows = (c.execute(sql + 'WHERE o.status=?' + order, (status,)) if status else c.execute(sql + order)).fetchall()
        return self.js([{**order_view(o, names, False), 'critical': o['critical'], 'payment': payment_state(o, billed),
                         'patient': {k: o[k] for k in ('record_no', 'first_name', 'middle_name', 'last_name', 'sex', 'birth_date')},
                         'age': age_of(o['birth_date'])} for o in rows])

    def g_order(self, s, oid):
        with db() as c:
            o = c.execute('SELECT * FROM lab_orders WHERE id=?', (oid,)).fetchone()
            if not o: return self.err('Demande introuvable', 404)
            if s['role'] not in LAB and not (s['role'] in CARE and o['status'] == ST_VALIDATED):
                return self.err('Action non autorisée pour ce rôle', 403)
            p = c.execute('SELECT * FROM patients WHERE id=?', (o['patient_id'],)).fetchone()
            prev = previous_values(c, o)
            audit(c, o['patient_id'], 'consultation_resultats', s['user_id'])
            return self.js({**order_view(o, usernames(c)), 'patient': dict(p), 'age': age_of(p['birth_date']), 'previous': prev,
                            'allergies': allergies_of(c, o['patient_id'])})

    def g_billing_queue(self, s, q):
        if not self.permitted(s, BILLING): return
        with db() as c:
            tf = tarifs(c); since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=14)).isoformat()
            pids = {r[0] for r in c.execute("SELECT patient_id FROM visits WHERE status='Ouverte'")}
            pids |= {r[0] for r in c.execute('SELECT patient_id FROM invoices WHERE status IN (?,?)', (INV_UNPAID, INV_PARTIAL))}
            pids |= {r[0] for r in c.execute('SELECT patient_id FROM consultations WHERE created_at>=?', (since,))}
            pids |= {r[0] for r in c.execute('SELECT patient_id FROM lab_orders WHERE ordered_at>=?', (since,))}
            out = []
            for pid in pids:
                p = c.execute('SELECT id,record_no,first_name,middle_name,last_name,social_protection FROM patients WHERE id=?', (pid,)).fetchone()
                lines = unbilled_lines(c, pid, tf)
                due = sum(x['patient_share'] - x['paid'] for x in c.execute('SELECT patient_share,paid FROM invoices WHERE patient_id=? AND status IN (?,?)', (pid, INV_UNPAID, INV_PARTIAL)))
                if lines or due:
                    out.append({'patient': dict(p), 'to_bill': sum(x['price'] * x['qty'] for x in lines), 'lines': len(lines), 'due': due,
                                'since': min([x['date'] for x in lines] or [''])})
        out.sort(key=lambda x: (x['since'] or '9', x['patient']['last_name']))
        return self.js(out)

    def g_billing_patient(self, s, pid):
        if not self.permitted(s, BILLING): return
        with db() as c:
            p = c.execute('SELECT * FROM patients WHERE id=?', (pid,)).fetchone()
            if not p: return self.err('Patient introuvable', 404)
            names = usernames(c); tf = tarifs(c); label, pct = default_coverage(c, p['social_protection'])
            invoices = [invoice_view(c, x, names) for x in c.execute('SELECT * FROM invoices WHERE patient_id=? ORDER BY created_at DESC', (pid,))]
            return self.js({'patient': dict(p), 'lines': unbilled_lines(c, pid, tf), 'invoices': invoices,
                            'tarifs': [{'code': k, **v} for k, v in tf.items()], 'coverage': {'label': label, 'pct': pct}})

    def g_cash_journal(self, s, q):
        if not self.permitted(s, BILLING): return
        day = q.get('date') or datetime.date.today().isoformat()
        if not re.match(r'^\d{4}-\d{2}-\d{2}$', day): return self.err('Date invalide', 400)
        with db() as c:
            names = usernames(c)
            rows = c.execute('SELECT y.*,i.invoice_no,p.first_name,p.last_name,p.record_no FROM payments y JOIN invoices i ON i.id=y.invoice_id '
                             'JOIN patients p ON p.id=i.patient_id WHERE date(y.created_at)=? ORDER BY y.created_at', (day,)).fetchall()
            billed = c.execute('SELECT count(*),coalesce(sum(total),0),coalesce(sum(total-patient_share),0) FROM invoices WHERE date(created_at)=? AND status!=?',
                               (day, INV_CANCELLED)).fetchone()
        by_method = {}
        for r in rows: by_method[r['method']] = by_method.get(r['method'], 0) + r['amount']
        return self.js({'date': day, 'payments': [{**dict(r), 'cashier': names.get(r['cashier_id'], '')} for r in rows],
                        'by_method': by_method, 'total': sum(by_method.values()),
                        'invoices': billed[0], 'invoiced': billed[1], 'covered': billed[2]})

    # --- Administration
    def g_users(self, s, q):
        if not self.permitted(s, ADMIN): return
        with db() as c:
            rows = c.execute("SELECT u.id,u.username,u.full_name,u.role,u.active,u.created_at,"
                             "(SELECT max(created_at) FROM audit a WHERE a.actor_id=u.id AND a.action='connexion') AS last_login "
                             'FROM users u ORDER BY u.active DESC,u.username').fetchall()
        return self.js([dict(r) for r in rows])

    def g_audit(self, s, q):
        if not self.permitted(s, ADMIN): return
        term = q.get('q', '').strip()
        with db() as c:
            rows = c.execute("SELECT a.created_at,a.action,u.username,u.full_name,p.record_no,p.last_name,p.first_name FROM audit a "
                             'LEFT JOIN users u ON u.id=a.actor_id LEFT JOIN patients p ON p.id=a.patient_id '
                             "WHERE ?='' OR u.username LIKE ? OR p.record_no LIKE ? OR p.last_name LIKE ? OR a.action LIKE ? "
                             "ORDER BY a.created_at DESC LIMIT 300", (term,) + (f'%{term}%',) * 4).fetchall()
        return self.js([dict(r) for r in rows])

    def g_settings(self, s, q):
        if not self.permitted(s, ADMIN): return
        with db() as c:
            cl = clinic(c)
            return self.js({'clinic': {k: cl[k] for k in ('address', 'phone', 'email')}, 'cmu_pct': cmu_pct(c),
                            'tarifs': [{'code': k, **v, 'builtin': k in ref.TARIFS} for k, v in tarifs(c).items()],
                            'tarifs_indicatifs': setting(c, 'tarifs', None) is None})

    def g_backups(self, s, q):
        if not self.permitted(s, ADMIN): return
        return self.js({'dir': str(BACKUP_DIR), 'every_hours': BACKUP_HOURS, 'keep': BACKUP_KEEP, 'files': sauvegarde.listing(BACKUP_DIR)})

    # --- Documents imprimables
    def print_doc(self, path):
        parts = path.strip('/').split('/')
        if len(parts) != 3: return self.send_error(404)
        kind, oid = parts[1], parts[2]
        s = session_for(self)
        if not s: return self.page('<!doctype html><meta charset="utf-8"><p>Connexion requise.</p>', 401)
        deny = lambda: self.page('<!doctype html><meta charset="utf-8"><p>Action non autorisée pour ce rôle.</p>', 403)
        missing = lambda: self.page('<!doctype html><meta charset="utf-8"><p>Document introuvable.</p>', 404)
        with db() as c:
            names = usernames(c); cl = clinic(c)
            if kind == 'lab':
                o = c.execute('SELECT * FROM lab_orders WHERE id=?', (oid,)).fetchone()
                if not o: return missing()
                if s['role'] not in LAB and not (s['role'] in CARE and o['status'] == ST_VALIDATED): return deny()
                p = c.execute('SELECT * FROM patients WHERE id=?', (o['patient_id'],)).fetchone()
                audit(c, o['patient_id'], 'impression_resultats', s['user_id'])
                return self.page(pr.lab_report(o, p, names, cl, previous_values(c, o)))
            if kind == 'consultation':
                if s['role'] not in CARE: return deny()
                x = c.execute('SELECT * FROM consultations WHERE id=?', (oid,)).fetchone()
                if not x: return missing()
                p = c.execute('SELECT * FROM patients WHERE id=?', (x['patient_id'],)).fetchone()
                audit(c, x['patient_id'], 'impression_consultation', s['user_id'])
                return self.page(pr.consultation(x, p, names.get(x['author_id'], ''), cl, ref.vital_alerts(json.loads(x['data']))))
            if kind == 'prescription':
                if s['role'] not in CARE: return deny()
                x = c.execute('SELECT * FROM prescriptions WHERE id=?', (oid,)).fetchone()
                if not x: return missing()
                p = c.execute('SELECT * FROM patients WHERE id=?', (x['patient_id'],)).fetchone()
                last = c.execute('SELECT data FROM consultations WHERE patient_id=? ORDER BY created_at DESC LIMIT 1', (x['patient_id'],)).fetchone()
                weight = x['weight'] or (json.loads(last['data']).get('poids') if last else '')
                audit(c, x['patient_id'], 'impression_ordonnance', s['user_id'])
                return self.page(pr.prescription(x, p, cl, allergies_of(c, x['patient_id']), weight))
            if kind == 'invoice':
                if s['role'] not in BILLING: return deny()
                x = c.execute('SELECT * FROM invoices WHERE id=?', (oid,)).fetchone()
                if not x: return missing()
                p = c.execute('SELECT * FROM patients WHERE id=?', (x['patient_id'],)).fetchone()
                pays = c.execute('SELECT * FROM payments WHERE invoice_id=? ORDER BY created_at', (oid,)).fetchall()
                audit(c, x['patient_id'], 'impression_recu', s['user_id'])
                return self.page(pr.invoice(x, p, pays, names, cl))
        return missing()

    # =========================================================================== Écriture
    def _post(self):
        try: d = self.body()
        except Exception: return self.err('JSON invalide', 400)
        if not isinstance(d, dict): return self.err('JSON invalide', 400)
        if self.path == '/api/login': return self.login(d)
        s = self.auth(write=True)
        if not s: return
        routes = {
            '/api/logout': self.w_logout, '/api/patients': self.w_patient_create, '/api/patients/update': self.w_patient_update, '/api/patients/contact': self.w_patient_contact,
            '/api/visits': self.w_visit, '/api/visits/close': self.w_visit_close, '/api/consultations': self.w_consultation,
            '/api/allergies': self.w_allergy, '/api/allergies/remove': self.w_allergy_remove, '/api/prescriptions': self.w_prescription, '/api/prescriptions/check': self.w_prescription_check,
            '/api/lab-orders': self.w_lab_order, '/api/lab-orders/results': self.w_lab_results, '/api/lab-orders/validate': self.w_lab_validate,
            '/api/lab-orders/amend': self.w_lab_amend, '/api/lab-orders/cancel': self.w_lab_cancel, '/api/lab-orders/ack': self.w_lab_ack,
            '/api/records': self.w_record, '/api/invoices': self.w_invoice, '/api/invoices/pay': self.w_pay, '/api/invoices/cancel': self.w_invoice_cancel,
            '/api/admin/users': self.w_user_create, '/api/admin/users/update': self.w_user_update, '/api/admin/settings': self.w_settings,
            '/api/admin/backups': self.w_backup,
        }
        fn = routes.get(self.path)
        if not fn: return self.err('Route inconnue', 404)
        if PUBLIC and self.path.startswith('/api/admin/'):
            return self.err("Administration en lecture seule sur le site d'essai public", 403)
        try:
            return fn(s, d)
        except ValueError as e:
            return self.err(str(e), 400)

    def login(self, d):
        if not same_origin(self): return self.err('Origine refusée', 403)
        ip = client_ip(self); t = datetime.datetime.now().timestamp()
        with FAIL_LOCK:
            count, until = LOGIN_FAILS.get(ip, (0, 0))
            if until > t: return self.err('Trop de tentatives; réessayez plus tard.', 429)
        username = str(d.get('username', '')).strip().lower(); pw = str(d.get('password', ''))
        with db() as c: u = c.execute('SELECT * FROM users WHERE username=? AND active=1', (username,)).fetchone()
        demo_ok = DEMO and d.get('demo') is True and (not ESSAI_CODE or hmac.compare_digest(str(d.get('code', '')), ESSAI_CODE))
        if not u or not (demo_ok or password_ok(pw, u['password_hash'])):
            with FAIL_LOCK:
                count, until = LOGIN_FAILS.get(ip, (0, 0)); count += 1
                LOGIN_FAILS[ip] = (0, t + 900) if count >= 5 else (count, 0)
            return self.err('Identifiants invalides', 401)
        with FAIL_LOCK: LOGIN_FAILS.pop(ip, None)
        raw = base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip('='); csrf = base64.urlsafe_b64encode(os.urandom(24)).decode().rstrip('=')
        expires = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=SESSION_HOURS)).isoformat(timespec='seconds')
        with db() as c:
            c.execute('DELETE FROM sessions WHERE expires_at<=?', (now(),))
            c.execute('INSERT INTO sessions(token_hash,user_id,csrf,expires_at,created_at,last_seen) VALUES(?,?,?,?,?,?)',
                      (hashlib.sha256(raw.encode()).hexdigest(), u['id'], csrf, expires, now(), now()))
            audit(c, None, 'connexion', u['id'])
        secure = '; Secure' if getattr(self.server, 'is_tls', False) else ''
        return self.js({'username': u['username'], 'full_name': u['full_name'] or u['username'], 'role': u['role'], 'csrf': csrf}, 200,
                       {'Set-Cookie': f'clinic_session={raw}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_HOURS * 3600}{secure}'})

    def w_logout(self, s, d):
        jar = SimpleCookie(); jar.load(self.headers.get('Cookie', '')); raw = jar['clinic_session'].value if 'clinic_session' in jar else ''
        with db() as c:
            c.execute('DELETE FROM sessions WHERE token_hash=?', (hashlib.sha256(raw.encode()).hexdigest(),)); audit(c, None, 'deconnexion', s['user_id'])
        return self.js({'ok': True}, 200, {'Set-Cookie': 'clinic_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'})

    def patient_or_404(self, c, d):
        p = c.execute('SELECT * FROM patients WHERE id=?', (str(d.get('patient_id', '')),)).fetchone()
        if not p: self.err('Patient introuvable', 404)
        return p

    # --- Patients et visites
    def w_patient_create(self, s, d):
        if not self.permitted(s, FRONT): return
        fn, ln, mn = txt(d, 'first_name', 100), txt(d, 'last_name', 100), txt(d, 'middle_name', 100)
        if not fn or not ln: return self.err('Prénom et nom obligatoires', 400)
        extra = ref.clean_patient({k: d.get(k, '') for k in ref.PATIENT_FIELDS if k in d})
        with db() as c:
            # Détection des doublons (même nom et prénom, même date de naissance ou même téléphone)
            dups = c.execute('SELECT id,record_no,first_name,middle_name,last_name,birth_date,phone FROM patients WHERE '
                             "(lower(last_name)=lower(?) AND lower(first_name)=lower(?) AND (birth_date=? OR birth_date='' OR ?='')) "
                             "OR (phone!='' AND phone=?) LIMIT 5", (ln, fn, extra.get('birth_date', ''), extra.get('birth_date', ''),
                                                                    extra.get('phone') or '\x00')).fetchall()
            if dups and not d.get('confirm_duplicate'):
                return self.js({'error': 'Un dossier semblable existe déjà', 'duplicates': [dict(x) for x in dups]}, 409)
            c.execute('BEGIN IMMEDIATE'); n = c.execute('SELECT count(*) FROM patients').fetchone()[0] + 1
            ini = ''.join(x[0] for x in (fn + ' ' + ln).split()).upper()[:2]; no = f'{n:06d}{ini}'; pid = str(uuid.uuid4())
            while c.execute('SELECT 1 FROM patients WHERE record_no=?', (no,)).fetchone(): n += 1; no = f'{n:06d}{ini}'
            c.execute('INSERT INTO patients(id,record_no,first_name,middle_name,last_name,created_at) VALUES(?,?,?,?,?,?)', (pid, no, fn, mn, ln, now()))
            if extra: c.execute('UPDATE patients SET ' + ','.join(f'{k}=?' for k in extra) + ' WHERE id=?', (*extra.values(), pid))
            audit(c, pid, 'creation_patient', s['user_id'])
        broadcast_later(); return self.js({'id': pid, 'record_no': no}, 201)

    def w_patient_update(self, s, d):
        if not self.permitted(s, FRONT): return
        fields = {k: txt(d, k, 100) for k in ('first_name', 'middle_name', 'last_name') if k in d}
        if ('first_name' in fields and not fields['first_name']) or ('last_name' in fields and not fields['last_name']):
            return self.err('Prénom et nom obligatoires', 400)
        fields.update(ref.clean_patient({k: d[k] for k in ref.PATIENT_FIELDS if k in d}))
        if not fields: return self.err('Aucune modification', 400)
        with db() as c:
            p = self.patient_or_404(c, d)
            if not p: return
            c.execute('UPDATE patients SET ' + ','.join(f'{k}=?' for k in fields) + ' WHERE id=?', (*fields.values(), p['id']))
            audit(c, p['id'], 'modification_identite', s['user_id'])
        broadcast_later(); return self.js({'ok': True})

    def w_visit(self, s, d):
        if not self.permitted(s, FRONT): return
        with db() as c:
            p = self.patient_or_404(c, d)
            if not p: return
            if open_visit(c, p['id']): return self.err('Une visite est déjà ouverte pour ce patient', 409)
            vid = str(uuid.uuid4())
            c.execute('INSERT INTO visits(id,patient_id,reason,created_at) VALUES(?,?,?,?)', (vid, p['id'], txt(d, 'reason', 500), now()))
            audit(c, p['id'], 'ouverture_visite', s['user_id'])
        broadcast_later(); return self.js({'id': vid}, 201)

    def w_patient_contact(self, s, d):
        """Le message part du téléphone ou de la messagerie de la clinique ; on trace qui, quand, par quel canal."""
        if not self.permitted(s, FRONT | BILLING): return
        channel = str(d.get('channel', '')); template = str(d.get('template', ''))
        if channel not in ref.CONTACT_CHANNELS[:4]: raise ValueError('Canal inconnu')
        if template not in ref.MESSAGE_TEMPLATES and template != 'appel': raise ValueError('Modèle de message inconnu')
        with db() as c:
            p = c.execute('SELECT id, contact_pref FROM patients WHERE id=?', (str(d.get('patient_id', '')),)).fetchone()
            if not p: return self.err('Patient introuvable', 404)
            if p['contact_pref'] == ref.CONTACT_CHANNELS[4]: return self.err("Le patient a refusé d'être contacté", 409)
            audit(c, p['id'], f'contact_patient:{channel}:{template}', s['user_id'])
        return self.js({'ok': True}, 201)

    def w_visit_close(self, s, d):
        if not self.permitted(s, FRONT): return
        with db() as c:
            v = c.execute("SELECT * FROM visits WHERE id=? AND status='Ouverte'", (str(d.get('visit_id', '')),)).fetchone()
            if not v: return self.err('Visite ouverte introuvable', 404)
            c.execute("UPDATE visits SET status='Clôturée' WHERE id=?", (v['id'],)); audit(c, v['patient_id'], 'cloture_visite', s['user_id'])
        broadcast_later(); return self.js({'ok': True})

    def w_record(self, s, d):
        dep = str(d.get('department', '')); title = txt(d, 'title', 200)
        if dep not in DEPT_ROLE: return self.err('Service invalide', 400)
        if not self.permitted(s, DEPT_ROLE[dep]): return
        if not title: return self.err('Titre obligatoire', 400)
        with db() as c:
            p = self.patient_or_404(c, d)
            if not p: return
            rid = str(uuid.uuid4())
            c.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?)', (rid, p['id'], open_visit(c, p['id']), dep, txt(d, 'kind', 60) or 'Note', title,
                      str(d.get('body', ''))[:8000], 'Enregistré', now()))
            audit(c, p['id'], 'ajout_' + dep.lower(), s['user_id'])
        broadcast_later(); return self.js({'id': rid}, 201)

    # --- Soins
    def w_consultation(self, s, d):
        if not self.permitted(s, CARE): return
        data = ref.clean_consultation(d.get('data')); pat = ref.clean_patient(d.get('patient'))
        if not data: return self.err('La fiche est vide', 400)
        with db() as c:
            p = self.patient_or_404(c, d)
            if not p: return
            if pat: c.execute('UPDATE patients SET ' + ','.join(f'{k}=?' for k in pat) + ' WHERE id=?', (*pat.values(), p['id']))
            cid = str(uuid.uuid4())
            c.execute('INSERT INTO consultations VALUES(?,?,?,?,?,?)', (cid, p['id'], open_visit(c, p['id']), json.dumps(data, ensure_ascii=False), s['user_id'], now()))
            audit(c, p['id'], 'fiche_consultation', s['user_id'])
        broadcast_later(); return self.js({'id': cid, 'alerts': ref.vital_alerts(data)}, 201)

    def w_allergy(self, s, d):
        if not self.permitted(s, CARE): return
        with db() as c:
            p = self.patient_or_404(c, d)
            if not p: return
            if d.get('none'):
                if allergies_of(c, p['id']): return self.err('Retirez d\'abord les allergies enregistrées', 409)
                c.execute('UPDATE patients SET nka=1 WHERE id=?', (p['id'],)); audit(c, p['id'], 'aucune_allergie_connue', s['user_id'])
            else:
                sub = txt(d, 'substance', 80); sev = txt(d, 'severity', 40)
                if not sub: return self.err('Substance obligatoire', 400)
                if sev and sev not in ref.ALLERGY_SEVERITY: return self.err('Gravité non prévue', 400)
                c.execute('INSERT INTO allergies(id,patient_id,substance,reaction,severity,created_by,created_at) VALUES(?,?,?,?,?,?,?)',
                          (str(uuid.uuid4()), p['id'], sub, txt(d, 'reaction', 200), sev, s['user_id'], now()))
                c.execute('UPDATE patients SET nka=0 WHERE id=?', (p['id'],)); audit(c, p['id'], 'ajout_allergie', s['user_id'])
        broadcast_later(); return self.js({'ok': True}, 201)

    def w_allergy_remove(self, s, d):
        if not self.permitted(s, CARE): return
        with db() as c:
            a = c.execute('SELECT * FROM allergies WHERE id=? AND active=1', (str(d.get('id', '')),)).fetchone()
            if not a: return self.err('Allergie introuvable', 404)
            c.execute('UPDATE allergies SET active=0,removed_by=?,removed_at=? WHERE id=?', (s['user_id'], now(), a['id']))
            audit(c, a['patient_id'], 'retrait_allergie', s['user_id'])
        broadcast_later(); return self.js({'ok': True})

    def rx_items(self, d, strict=True):
        raw = d.get('items')
        if not isinstance(raw, list) or len(raw) > 20 or (strict and not raw): raise ValueError('Ajoutez de 1 à 20 médicaments')
        items = []
        for x in raw:
            if not isinstance(x, dict): raise ValueError('Ligne invalide')
            line = {'drug': txt(x, 'drug', 120), 'dosage': txt(x, 'dosage', 200), 'duration': txt(x, 'duration', 60), 'quantity': txt(x, 'quantity', 40)}
            if not line['drug']: continue
            if strict and not line['dosage']: raise ValueError(f'Posologie manquante pour {line["drug"]}')
            items.append(line)
        if strict and not items: raise ValueError('Ajoutez au moins un médicament')
        return items

    def rx_weight(self, c, d, pid):
        """Poids saisi sur l'ordonnance, sinon dernier poids de consultation récent."""
        raw = str(d.get('weight', '') or '').strip()
        if raw:
            w = ref.to_float(raw)
            if w is None or not 0.3 <= w <= 300: raise ValueError('Poids invalide (entre 0,3 et 300 kg)')
            return w
        return recent_weight(c, pid)

    def w_prescription_check(self, s, d):
        """Contrôle à blanc pendant la saisie : rien n'est enregistré."""
        if not self.permitted(s, CARE): return
        items = self.rx_items(d, strict=False)
        with db() as c:
            p = self.patient_or_404(c, d)
            if not p: return
            w = self.rx_weight(c, d, p['id'])
            r = ref.rx_check(items, allergies_of(c, p['id']), w, age_years(p['birth_date']))
        return self.js({**r, 'weight': w})

    def w_prescription(self, s, d):
        if not self.permitted(s, CARE): return
        items = self.rx_items(d)
        with db() as c:
            p = self.patient_or_404(c, d)
            if not p: return
            w = self.rx_weight(c, d, p['id'])
            check = ref.rx_check(items, allergies_of(c, p['id']), w, age_years(p['birth_date']))
            override = txt(d, 'override_reason', 300)
            if check['blocking'] and not override:
                return self.js({'error': 'Alerte de sécurité : confirmation motivée nécessaire', **check, 'weight': w}, 409)
            rid = str(uuid.uuid4())
            c.execute('INSERT INTO prescriptions(id,patient_id,visit_id,items,notes,prescriber,override_reason,author_id,created_at,weight,alerts) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                      (rid, p['id'], open_visit(c, p['id']), json.dumps(items, ensure_ascii=False), txt(d, 'notes', 1000),
                       txt(d, 'prescriber', 120) or s['full_name'] or s['username'], override if check['blocking'] else '', s['user_id'], now(),
                       f'{w:g}' if w else '', json.dumps([a['text'] for a in check['alerts'] if a['level'] == 'high'], ensure_ascii=False)))
            audit(c, p['id'], 'ordonnance', s['user_id'])
            if check['conflicts']: audit(c, p['id'], 'alerte_allergie_outrepassee', s['user_id'])
            if any(a['level'] == 'high' for a in check['alerts']): audit(c, p['id'], 'alerte_dose_outrepassee', s['user_id'])
        broadcast_later(); return self.js({'id': rid}, 201)

    # --- Laboratoire
    def w_lab_order(self, s, d):
        if not self.permitted(s, CARE): return
        panels = d.get('panels')
        if not isinstance(panels, list) or not panels or any(x not in ref.PANELS for x in panels):
            return self.err('Choisissez au moins une fiche d\'analyses', 400)
        panels = [x for x in ref.PANELS if x in panels]
        priority = d.get('priority') or 'Routine'
        if priority not in PRIORITIES: return self.err('Priorité invalide', 400)
        with db() as c:
            p = self.patient_or_404(c, d)
            if not p: return
            c.execute('BEGIN IMMEDIATE')
            no = (c.execute('SELECT max(order_no) FROM lab_orders').fetchone()[0] or 0) + 1; oid = str(uuid.uuid4())
            c.execute('INSERT INTO lab_orders(id,order_no,patient_id,visit_id,panels,prescriber,clinical_info,ordered_by,ordered_at,priority) VALUES(?,?,?,?,?,?,?,?,?,?)',
                      (oid, no, p['id'], open_visit(c, p['id']), json.dumps(panels), txt(d, 'prescriber', 120) or s['full_name'] or s['username'],
                       txt(d, 'clinical_info', 1000), s['user_id'], now(), priority))
            audit(c, p['id'], 'demande_analyses', s['user_id'])
        broadcast_later(); return self.js({'id': oid, 'order_no': no}, 201)

    def lab_order(self, c, d):
        o = c.execute('SELECT * FROM lab_orders WHERE id=?', (str(d.get('id', '')),)).fetchone()
        if not o: self.err('Demande introuvable', 404)
        return o

    @staticmethod
    def clean_results(o, raw):
        panels = json.loads(o['panels'])
        if not isinstance(raw, dict): raise ValueError('Résultats invalides')
        results = {}
        for k, v in raw.items():
            if k.split('.', 1)[0] not in panels: raise ValueError(f'Paramètre hors demande : {k}')
            v = ref.clean_result(k, v)
            if v: results[k] = v
        return results

    def w_lab_results(self, s, d):
        if not self.permitted(s, LAB): return
        with db() as c:
            c.execute('BEGIN IMMEDIATE'); o = self.lab_order(c, d)
            if not o: return
            if o['status'] == ST_VALIDATED: return self.err('Résultat déjà validé : utilisez la rectification', 409)
            if o['status'] == ST_CANCELLED: return self.err('Demande annulée', 409)
            if 'base' in d and (o['entered_at'] or '') != (d.get('base') or ''):
                return self.err('Ces résultats viennent d\'être modifiés sur un autre poste. Rechargez la demande avant d\'enregistrer.', 409)
            results = self.clean_results(o, d.get('results') or {})
            sample = ref.clean_field('date', (), d.get('sample_date', ''), 'Date de prélèvement')
            c.execute('UPDATE lab_orders SET results=?,sample_date=?,status=?,entered_by=?,entered_at=? WHERE id=?',
                      (json.dumps(results, ensure_ascii=False), sample, ST_ENTERED if results else ST_ORDERED, s['user_id'], now(), o['id']))
            audit(c, o['patient_id'], 'saisie_resultats', s['user_id'])
        broadcast_later(); return self.js({'ok': True, 'critical': [k for k, v in results.items() if ref.critical(k, v)]})

    def w_lab_validate(self, s, d):
        if not self.permitted(s, LAB_VERIFY): return
        with db() as c:
            c.execute('BEGIN IMMEDIATE'); o = self.lab_order(c, d)
            if not o: return
            if o['status'] != ST_ENTERED: return self.err('Aucun résultat saisi à valider', 409)
            if o['entered_by'] == s['user_id']: return self.err('La validation doit être faite par une autre personne que celle qui a saisi', 403)
            crit = int(any(ref.critical(k, v) for k, v in json.loads(o['results']).items()))
            c.execute('UPDATE lab_orders SET status=?,verified_by=?,verified_at=?,critical=? WHERE id=?', (ST_VALIDATED, s['user_id'], now(), crit, o['id']))
            audit(c, o['patient_id'], 'validation_resultats', s['user_id'])
            if crit: audit(c, o['patient_id'], 'valeur_critique', s['user_id'])
        broadcast_later(); return self.js({'ok': True, 'critical': bool(crit)})

    def w_lab_amend(self, s, d):
        """Rectification d'un résultat validé : motif obligatoire, ancienne version conservée."""
        if not self.permitted(s, LAB_VERIFY): return
        reason = txt(d, 'reason', 300)
        if not reason: return self.err('Motif de rectification obligatoire', 400)
        with db() as c:
            c.execute('BEGIN IMMEDIATE'); o = self.lab_order(c, d)
            if not o: return
            if o['status'] != ST_VALIDATED: return self.err('Seul un résultat validé peut être rectifié', 409)
            results = self.clean_results(o, d.get('results') or {})
            if results == json.loads(o['results']): return self.err('Aucune modification', 400)
            history = json.loads(o['history'] or '[]')
            history.append({'at': now(), 'by': s['user_id'], 'reason': reason, 'previous': json.loads(o['results']),
                            'previous_verified_by': o['verified_by'], 'previous_verified_at': o['verified_at']})
            crit = int(any(ref.critical(k, v) for k, v in results.items()))
            c.execute("UPDATE lab_orders SET results=?,history=?,verified_by=?,verified_at=?,critical=?,critical_ack_by=NULL,critical_ack_at=NULL,critical_ack_note='' WHERE id=?",
                      (json.dumps(results, ensure_ascii=False), json.dumps(history, ensure_ascii=False), s['user_id'], now(), crit, o['id']))
            audit(c, o['patient_id'], 'rectification_resultats', s['user_id'])
        broadcast_later(); return self.js({'ok': True})

    def w_lab_cancel(self, s, d):
        if not self.permitted(s, CARE | LAB): return
        reason = txt(d, 'reason', 300)
        if not reason: return self.err('Motif d\'annulation obligatoire', 400)
        with db() as c:
            o = self.lab_order(c, d)
            if not o: return
            if o['status'] != ST_ORDERED: return self.err('Seule une demande sans résultat peut être annulée', 409)
            c.execute('UPDATE lab_orders SET status=?,cancel_reason=?,cancelled_by=?,cancelled_at=? WHERE id=?', (ST_CANCELLED, reason, s['user_id'], now(), o['id']))
            audit(c, o['patient_id'], 'annulation_analyses', s['user_id'])
        broadcast_later(); return self.js({'ok': True})

    def w_lab_ack(self, s, d):
        """Prise en compte d'une valeur critique par l'équipe soignante (traçabilité)."""
        if not self.permitted(s, CARE): return
        with db() as c:
            o = self.lab_order(c, d)
            if not o: return
            if o['status'] != ST_VALIDATED or not o['critical']: return self.err('Aucune valeur critique à prendre en compte', 409)
            if o['critical_ack_at']: return self.err('Déjà prise en compte', 409)
            c.execute('UPDATE lab_orders SET critical_ack_by=?,critical_ack_at=?,critical_ack_note=? WHERE id=?', (s['user_id'], now(), txt(d, 'note', 300), o['id']))
            audit(c, o['patient_id'], 'prise_en_compte_valeur_critique', s['user_id'])
        broadcast_later(); return self.js({'ok': True})

    # --- Caisse
    def w_invoice(self, s, d):
        if not self.permitted(s, BILLING): return
        with db() as c:
            p = self.patient_or_404(c, d)
            if not p: return
            tf = tarifs(c); available = {x['source']: x for x in unbilled_lines(c, p['id'], tf)}
            sources = d.get('sources') or []
            if not isinstance(sources, list): raise ValueError('Lignes invalides')
            lines = []
            for src in sources:
                if src not in available: return self.err('Une ligne a déjà été facturée ou n\'existe plus', 409)
                x = available[src]; lines.append({k: x[k] for k in ('source', 'code', 'label', 'qty', 'price')})
            extra = d.get('extra') or []
            if not isinstance(extra, list) or len(extra) > 30: raise ValueError('Lignes invalides')
            for x in extra:
                if not isinstance(x, dict): raise ValueError('Ligne invalide')
                qty = integer(x.get('qty', 1), 1, 100, 'Quantité')
                if x.get('code') in tf:
                    t = tf[x['code']]; lines.append({'source': '', 'code': x['code'], 'label': t['label'], 'qty': qty, 'price': t['price']})
                else:
                    label = txt(x, 'label', 120)
                    if not label: raise ValueError('Désignation obligatoire')
                    lines.append({'source': '', 'code': '', 'label': label, 'qty': qty, 'price': integer(x.get('price'), 0, 10_000_000, 'Prix')})
            if not lines: return self.err('Sélectionnez au moins une ligne', 400)
            pct = integer(d.get('coverage_pct', 0), 0, 100, 'Prise en charge')
            label = txt(d, 'coverage_label', 60) if pct else ''
            total = sum(x['price'] * x['qty'] for x in lines); share = total - round(total * pct / 100)
            c.execute('BEGIN IMMEDIATE')
            no = (c.execute('SELECT max(invoice_no) FROM invoices').fetchone()[0] or 0) + 1; iid = str(uuid.uuid4())
            c.execute('INSERT INTO invoices(id,invoice_no,patient_id,visit_id,items,total,coverage_label,coverage_pct,patient_share,paid,status,created_by,created_at) '
                      'VALUES(?,?,?,?,?,?,?,?,?,0,?,?,?)', (iid, no, p['id'], open_visit(c, p['id']), json.dumps(lines, ensure_ascii=False), total, label, pct,
                                                          share, INV_PAID if share == 0 else INV_UNPAID, s['user_id'], now()))
            audit(c, p['id'], 'facture', s['user_id'])
        broadcast_later(); return self.js({'id': iid, 'invoice_no': no, 'patient_share': share}, 201)

    def w_pay(self, s, d):
        if not self.permitted(s, BILLING): return
        method = txt(d, 'method', 40)
        if method not in ref.PAYMENT_METHODS: return self.err('Mode de paiement non prévu', 400)
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            inv = c.execute('SELECT * FROM invoices WHERE id=?', (str(d.get('invoice_id', '')),)).fetchone()
            if not inv: return self.err('Facture introuvable', 404)
            if inv['status'] in (INV_PAID, INV_CANCELLED): return self.err(f'Facture {inv["status"].lower()}', 409)
            remaining = inv['patient_share'] - inv['paid']
            amount = integer(d.get('amount'), 1, remaining, 'Montant')
            c.execute('INSERT INTO payments VALUES(?,?,?,?,?,?,?)', (str(uuid.uuid4()), inv['id'], amount, method, txt(d, 'reference', 60), s['user_id'], now()))
            paid = inv['paid'] + amount
            c.execute('UPDATE invoices SET paid=?,status=? WHERE id=?', (paid, INV_PAID if paid >= inv['patient_share'] else INV_PARTIAL, inv['id']))
            audit(c, inv['patient_id'], 'paiement', s['user_id'])
        broadcast_later(); return self.js({'ok': True, 'remaining': remaining - amount})

    def w_invoice_cancel(self, s, d):
        if not self.permitted(s, BILLING): return
        reason = txt(d, 'reason', 300)
        if not reason: return self.err('Motif d\'annulation obligatoire', 400)
        with db() as c:
            inv = c.execute('SELECT * FROM invoices WHERE id=?', (str(d.get('invoice_id', '')),)).fetchone()
            if not inv: return self.err('Facture introuvable', 404)
            if inv['paid'] or inv['status'] == INV_CANCELLED: return self.err('Une facture encaissée ou déjà annulée ne peut pas être annulée', 409)
            c.execute('UPDATE invoices SET status=?,cancel_reason=? WHERE id=?', (INV_CANCELLED, reason, inv['id']))
            audit(c, inv['patient_id'], 'annulation_facture', s['user_id'])
        broadcast_later(); return self.js({'ok': True})

    # --- Administration
    def w_user_create(self, s, d):
        if not self.permitted(s, ADMIN): return
        uid = create_user(txt(d, 'username', 40), txt(d, 'role', 30), str(d.get('password') or ''), txt(d, 'full_name', 80))
        with db() as c: audit(c, None, 'creation_compte', s['user_id'])
        return self.js({'id': uid}, 201)

    def w_user_update(self, s, d):
        if not self.permitted(s, ADMIN): return
        with db() as c:
            u = c.execute('SELECT * FROM users WHERE id=?', (str(d.get('id', '')),)).fetchone()
            if not u: return self.err('Compte introuvable', 404)
            own = u['id'] == s['user_id']; changes = {}
            if 'role' in d and d['role'] != u['role']:
                if own: return self.err('Vous ne pouvez pas changer votre propre rôle', 403)
                if d['role'] not in ROLES: return self.err('Rôle inconnu', 400)
                changes['role'] = d['role']
            if 'active' in d and bool(d['active']) != bool(u['active']):
                if own: return self.err('Vous ne pouvez pas désactiver votre propre compte', 403)
                changes['active'] = 1 if d['active'] else 0
            if 'full_name' in d: changes['full_name'] = txt(d, 'full_name', 80)
            if d.get('password'):
                check_password(str(d['password'])); changes['password_hash'] = password_hash(str(d['password']))
            if not changes: return self.err('Aucune modification', 400)
            c.execute('UPDATE users SET ' + ','.join(f'{k}=?' for k in changes) + ' WHERE id=?', (*changes.values(), u['id']))
            if {'role', 'active', 'password_hash'} & changes.keys() and not own:
                c.execute('DELETE FROM sessions WHERE user_id=?', (u['id'],))  # reconnexion obligatoire
            audit(c, None, 'modification_compte:' + u['username'], s['user_id'])
        return self.js({'ok': True})

    def w_settings(self, s, d):
        if not self.permitted(s, ADMIN): return
        with db() as c:
            if 'clinic' in d:
                info = d['clinic'] if isinstance(d['clinic'], dict) else {}
                put_setting(c, 'clinic', {k: txt(info, k, 160) for k in ('address', 'phone', 'email')})
            if 'cmu_pct' in d: put_setting(c, 'cmu_pct', integer(d['cmu_pct'], 0, 100, 'Prise en charge CMU'))
            if 'tarifs' in d:
                rows = d['tarifs']
                if not isinstance(rows, list) or len(rows) > 200: raise ValueError('Tarifs invalides')
                out = {}
                for r in rows:
                    if not isinstance(r, dict): raise ValueError('Tarif invalide')
                    label = txt(r, 'label', 80)
                    if not label: raise ValueError('Libellé de tarif obligatoire')
                    code = txt(r, 'code', 40) or 'ACTE_' + uuid.uuid4().hex[:8].upper()
                    if not re.match(r'^[A-Z0-9_]{2,40}$', code): raise ValueError('Code de tarif invalide')
                    out[code] = {'label': label, 'price': integer(r.get('price'), 0, 10_000_000, 'Prix')}
                put_setting(c, 'tarifs', out)
            audit(c, None, 'parametres', s['user_id'])
        broadcast_later(); return self.js({'ok': True})

    def w_backup(self, s, d):
        if not self.permitted(s, ADMIN): return
        try:
            info = sauvegarde.backup(DB, BACKUP_DIR, BACKUP_KEEP)
        except (OSError, RuntimeError, sqlite3.Error) as e:
            return self.err(f'Échec de la sauvegarde : {e}', 500)
        with db() as c: audit(c, None, 'sauvegarde', s['user_id'])
        return self.js(info, 201)


def main():
    args = sys.argv[1:]
    if args:
        if len(args) == 3 and args[0] == '--create-user': init(); return create_user_cli(args[1], args[2])
        if args == ['--backup']:
            init(); i = sauvegarde.backup(DB, BACKUP_DIR, BACKUP_KEEP); return print(f'Sauvegarde vérifiée : {BACKUP_DIR / i["name"]}')
        raise SystemExit('Usage: python3 app.py [--create-user NOM ' + '|'.join(ROLES) + '] [--backup]')
    if DB.exists():
        with db() as c: ok = c.execute('PRAGMA quick_check').fetchone()[0]
        if ok != 'ok':
            raise SystemExit(f'Base endommagée ({ok}). Arrêtez-vous et restaurez la dernière sauvegarde de {BACKUP_DIR} (voir README).')
    if PUBLIC and not DEMO:
        raise SystemExit('Site public refusé : il ne fonctionne qu\'en mode essai (CLINIC_DEMO=1).')
    if DEMO and 'essai' not in DB.name.lower():
        raise SystemExit('Mode essai refusé : il ne fonctionne que sur une base d\'essai (fichier dont le nom contient « essai »).')
    init()
    host = os.getenv('CLINIC_HOST', '127.0.0.1'); cert = os.getenv('CLINIC_TLS_CERT'); key = os.getenv('CLINIC_TLS_KEY'); tls = bool(cert and key)
    if host not in ('127.0.0.1', 'localhost', '::1') and not tls and not PUBLIC:
        raise SystemExit('Refus de démarrer sur le réseau sans TLS. Configurez CLINIC_TLS_CERT et CLINIC_TLS_KEY.')
    s = ThreadingHTTPServer((host, PORT), H); s.is_tls = tls or PUBLIC  # en public, le navigateur voit https://
    if tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version = ssl.TLSVersion.TLSv1_2; ctx.load_cert_chain(cert, key)
        s.socket = ctx.wrap_socket(s.socket, server_side=True)
    if BACKUP_HOURS > 0: sauvegarde.schedule(DB, BACKUP_DIR, BACKUP_HOURS, BACKUP_KEEP)
    heartbeat()
    def stop(*_): raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)  # arrêt du service : on termine proprement
    print(f'Application clinique locale sur {host}:{PORT}; TLS={tls}; sauvegardes toutes les {BACKUP_HOURS:g} h dans {BACKUP_DIR}.')
    try: s.serve_forever()
    except KeyboardInterrupt: print('Arrêt demandé.')
    s.server_close()
    with db() as c: c.execute('PRAGMA wal_checkpoint(TRUNCATE)')  # tout le journal WAL reversé dans la base


if __name__ == '__main__': main()
