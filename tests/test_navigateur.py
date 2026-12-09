"""Version d'essai « dans le navigateur » (Vercel) : la couche sans réseau et la construction du site statique.

Pyodide lui-même n'est pas lancé ici ; on vérifie la même couche Python sous un Python ordinaire,
dans un processus à part (elle règle des variables d'environnement à l'import). Données fictives uniquement.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCENARIO = r'''
import json, re
import essai_navigateur as n
n.demarrer()
st, h, b = n.requete('GET', '/api/demo'); d = json.loads(b)
assert st == 200 and d['demo'] and not d['public'] and len(d['accounts']) == 7, d
st, h, b = n.requete('POST', '/api/login', {'Content-Type': 'application/json', 'Origin': 'http://essai.local'},
                     json.dumps({'username': 'medecin', 'demo': True}))
assert st == 200, b
me = json.loads(b); ck = {'Cookie': dict(h)['Set-Cookie'].split(';')[0]}
st, h, b = n.requete('GET', '/api/board', ck); board = json.loads(b)
assert st == 200 and board[0]['triage']['level'] == 'Urgent', board[0]
pts = json.loads(n.requete('GET', '/api/patients?q=Awa', ck)[2]); pts = pts if isinstance(pts, list) else pts['patients']
post = {**ck, 'Content-Type': 'application/json', 'Origin': 'http://essai.local', 'X-CSRF-Token': me['csrf']}
st, h, b = n.requete('POST', '/api/prescriptions/check', post,
                     json.dumps({'patient_id': pts[0]['id'], 'weight': '58', 'items': [{'drug': 'Augmentin 1 g cp', 'dosage': '1 cp'}]}))
assert st == 200 and json.loads(b)['blocking'], b
st, h, b = n.requete('POST', '/api/prescriptions/check', {**post, 'Origin': 'https://ailleurs.example'}, '{}')
assert st == 403, st
d = json.loads(n.requete('GET', '/api/patient/' + pts[0]['id'], ck)[2])
st, h, b = n.requete('GET', '/print/lab/' + d['lab_orders'][0]['id'], ck)
assert st == 200 and b'/print.css' in b and b'<style' not in b, st
st, h, b = n.requete('GET', '/api/me')
assert st == 401, st
print('OK')
'''


class VersionNavigateur(unittest.TestCase):
    def test_serveur_en_memoire(self):
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, 'CLINIC_ESSAI_DIR': d, 'PYTHONPATH': os.pathsep.join([str(ROOT), str(ROOT / 'navigateur')])}
            r = subprocess.run([sys.executable, '-c', SCENARIO], cwd=d, env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('OK', r.stdout)

    @unittest.skipUnless(shutil.which('sh') and shutil.which('sed') and os.name != 'nt', 'shell POSIX requis')
    def test_construction_du_site_statique(self):
        with tempfile.TemporaryDirectory() as d:
            copie = Path(d) / 'site'
            shutil.copytree(ROOT, copie, ignore=shutil.ignore_patterns('.git', 'dist', 'essai', '*.sqlite3*', '__pycache__'))
            r = subprocess.run(['sh', 'navigateur/construire.sh'], cwd=copie, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            dist = copie / 'dist'
            index = (dist / 'index.html').read_text(encoding='utf-8')
            self.assertIn('/essai-navigateur.js', index)
            self.assertNotIn('<script src="/app.js">', index)  # app.js n'est chargé qu'une fois le serveur Python prêt
            for f in ('app.py', 'referentiel.py', 'impression.py', 'sauvegarde.py', 'demo.py', 'essai_navigateur.py'):
                self.assertTrue((dist / 'py' / f).is_file(), f)
            js = (ROOT / 'navigateur' / 'essai-navigateur.js').read_text(encoding='utf-8')
            for f in js.split("FICHIERS = [")[1].split(']')[0].replace("'", '').split(','):
                self.assertTrue((dist / 'py' / f.strip()).is_file(), f)
            self.assertFalse(list(dist.rglob('*.sqlite3*')), 'aucune base dans le site publié')


if __name__ == '__main__':
    unittest.main()
