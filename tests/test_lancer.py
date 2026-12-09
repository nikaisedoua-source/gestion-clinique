"""Lanceur multiplateforme : création guidée du premier administrateur (comptes fictifs)."""
import os, secrets, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

TMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.setdefault('CLINIC_DB', str(Path(TMP.name) / 'essai.sqlite3'))
os.environ.setdefault('CLINIC_ERROR_LOG', str(Path(TMP.name) / 'erreurs.log'))
os.environ.setdefault('CLINIC_BACKUP_DIR', str(Path(TMP.name) / 'sauvegardes'))
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import app  # noqa: E402
import lancer  # noqa: E402


class PremierLancement(unittest.TestCase):
    def test_cree_l_administrateur_une_seule_fois(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, mock.patch.object(app, 'DB', Path(d) / 'neuve.sqlite3'):
            app.init()
            pw = secrets.token_urlsafe(18)
            # 1re tentative : mots de passe différents → on redemande ; 2e : accepté
            answers = iter(['directeur', 'Directeur Fictif', 'directeur', 'Directeur Fictif'])
            secrets_typed = iter([pw, pw + 'x', pw, pw])
            with mock.patch('builtins.input', lambda *_: next(answers)), \
                 mock.patch('getpass.getpass', lambda *_: next(secrets_typed)), \
                 mock.patch('builtins.print'):
                lancer.first_admin()
            with app.db() as c:
                rows = c.execute('SELECT username, role FROM users').fetchall()
            self.assertEqual([(r['username'], r['role']) for r in rows], [('directeur', 'admin')])
            with mock.patch('builtins.input', side_effect=AssertionError('ne doit plus rien demander')):
                lancer.first_admin()

    def test_lanceurs_presents(self):
        for name in ('Lancer.command', 'lancer.sh', 'Lancer.bat'):
            text = (ROOT / name).read_text(encoding='utf-8')
            self.assertIn('lancer.py', text)
        if os.name != 'nt':
            self.assertTrue(os.access(ROOT / 'lancer.sh', os.X_OK))



class ModeEssai(unittest.TestCase):
    """Version d'essai : base séparée, patients fictifs, connexion en un clic par profil."""

    def run_essai(self, env_extra, args=('--essai',)):
        import socket, subprocess, time, json, urllib.request
        with socket.socket() as so:
            so.bind(('127.0.0.1', 0)); port = so.getsockname()[1]
        d = tempfile.mkdtemp()
        env = {**os.environ, 'CLINIC_NO_BROWSER': '1', 'CLINIC_PORT': str(port), 'PYTHONUTF8': '1', **env_extra}
        for k in ('CLINIC_DB', 'CLINIC_ERROR_LOG', 'CLINIC_BACKUP_DIR'): env.pop(k, None)
        env['CLINIC_DB'] = env_extra.get('CLINIC_DB', str(Path(d) / 'clinique.sqlite3'))
        proc = subprocess.Popen([sys.executable, str(ROOT / 'lancer.py'), *args], cwd=d, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8')
        return proc, port

    def test_connexion_en_un_clic(self):
        import json, time, urllib.request, http.cookiejar
        proc, port = self.run_essai({})
        try:
            base = f'http://127.0.0.1:{port}'
            deadline = time.time() + 120  # machines lentes : préparation des comptes et du scénario
            while True:
                try: urllib.request.urlopen(base + '/api/health', timeout=1); break
                except OSError:
                    if proc.poll() is not None: self.fail('Le serveur d\'essai s\'est arrêté :\n' + proc.stdout.read())
                    if time.time() > deadline: self.fail('Le serveur d\'essai ne répond pas après 120 s')
                    time.sleep(0.5)
            d = json.load(urllib.request.urlopen(base + '/api/demo'))
            self.assertTrue(d['demo'])
            self.assertEqual({a['role'] for a in d['accounts']}, set(app.ROLES))
            op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            req = urllib.request.Request(base + '/api/login', json.dumps({'username': 'infirmier', 'demo': True}).encode(),
                                         {'Content-Type': 'application/json', 'Origin': base})
            me = json.load(op.open(req))
            self.assertEqual(me['role'], 'nurse')
            board = json.load(op.open(base + '/api/board'))
            self.assertGreaterEqual(len(board), 3)
            self.assertEqual(board[0]['triage']['level'], 'Urgent')  # l'enfant fébrile du scénario
        finally:
            proc.terminate(); proc.wait(10)
        self.assertTrue((ROOT / 'essai' / 'essai.sqlite3').exists())

    def wait_ready(self, proc, port):
        import time, urllib.request
        deadline = time.time() + 120
        while True:
            try: urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=1); return
            except OSError:
                if proc.poll() is not None: self.fail('Le serveur d\'essai s\'est arrêté :\n' + proc.stdout.read())
                if time.time() > deadline: self.fail('Le serveur d\'essai ne répond pas après 120 s')
                time.sleep(0.5)

    def test_site_public_en_ligne(self):
        """Derrière l'HTTPS de l'hébergeur : origine https, cookie Secure, code d'accès, administration en lecture seule."""
        import http.client, json
        code = secrets.token_hex(4)
        with __import__('socket').socket() as so:
            so.bind(('127.0.0.1', 0)); port = so.getsockname()[1]
        proc, _ = self.run_essai({'PORT': str(port), 'CLINIC_ESSAI_CODE': code}, args=('--en-ligne',))
        try:
            self.wait_ready(proc, port)
            host = f'127.0.0.1:{port}'

            def call(method, path, data=None, cookie='', csrf='', origin=f'https://{host}'):
                c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
                h = {'Content-Type': 'application/json', 'Host': host, 'Origin': origin, 'X-Forwarded-For': '203.0.113.9'}
                if cookie: h['Cookie'] = cookie
                if csrf: h['X-CSRF-Token'] = csrf
                c.request(method, path, json.dumps(data) if data is not None else None, h)
                r = c.getresponse(); body = r.read().decode(); sc = r.getheader('Set-Cookie') or ''
                c.close(); return r.status, (json.loads(body) if body.startswith('{') or body.startswith('[') else body), sc

            st, d, _ = call('GET', '/api/demo')
            self.assertTrue(d['public']); self.assertTrue(d['code'])
            self.assertEqual(call('POST', '/api/login', {'username': 'admin', 'demo': True})[0], 401)  # sans code
            self.assertEqual(call('POST', '/api/login', {'username': 'admin', 'demo': True, 'code': code}, origin=f'http://{host}')[0], 403)
            st, me, sc = call('POST', '/api/login', {'username': 'admin', 'demo': True, 'code': code})
            self.assertEqual(st, 200, me); self.assertIn('Secure', sc)
            cookie = sc.split(';')[0]
            st, b, _ = call('POST', '/api/admin/users', {'username': 'intrus', 'role': 'admin', 'password': 'x' * 20}, cookie, me['csrf'])
            self.assertEqual(st, 403); self.assertIn('lecture seule', b['error'])
            self.assertEqual(call('GET', '/api/admin/audit', cookie=cookie)[0], 200)  # la lecture reste possible
            st, p, _ = call('POST', '/api/patients', {'first_name': 'Test', 'last_name': 'EnLigne', 'sex': 'F', 'birth_date': '1990-01-01'}, cookie, me['csrf'])
            self.assertEqual(st, 201, p)
        finally:
            proc.terminate(); proc.wait(10)

    def test_site_public_refuse_hors_essai(self):
        import subprocess
        env = {**os.environ, 'CLINIC_PUBLIC_ESSAI': '1', 'CLINIC_HOST': '0.0.0.0', 'CLINIC_DB': str(Path(tempfile.mkdtemp()) / 'clinique.sqlite3')}
        env.pop('CLINIC_DEMO', None)
        r = subprocess.run([sys.executable, '-c', 'import app; app.main()'], cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
        self.assertNotEqual(r.returncode, 0); self.assertIn('essai', r.stderr)

    def test_essai_refuse_sur_une_autre_base(self):
        import subprocess
        env = {**os.environ, 'CLINIC_DEMO': '1', 'CLINIC_NO_BROWSER': '1', 'CLINIC_DB': str(Path(tempfile.mkdtemp()) / 'clinique.sqlite3')}
        r = subprocess.run([sys.executable, '-c', 'import app; app.main()'], cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('essai', r.stderr)


if __name__ == '__main__':
    unittest.main()
