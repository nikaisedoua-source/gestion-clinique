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


if __name__ == '__main__':
    unittest.main()
