"""Version d'essai entièrement dans le navigateur (Pyodide), pour un hébergement statique (Vercel).

Le serveur de l'application tourne dans l'onglet du testeur : chaque requête /api/… ou /print/… est
passée au gestionnaire HTTP habituel (app.H) à travers une fausse connexion en mémoire, sans réseau.
La base d'essai vit dans la mémoire de l'onglet : chaque testeur a ses propres patients fictifs, rien
n'est envoyé à un serveur, et tout repart de zéro au rechargement de la page.
"""
import io
import os
import sys

DOSSIER = os.getenv('CLINIC_ESSAI_DIR', '/essai')
os.environ.update({'CLINIC_DEMO': '1', 'CLINIC_DB': f'{DOSSIER}/essai.sqlite3', 'CLINIC_BACKUP_HOURS': '0',
                   'CLINIC_ERROR_LOG': f'{DOSSIER}/journal-erreurs.log', 'CLINIC_BACKUP_DIR': f'{DOSSIER}/sauvegardes'})
os.environ.pop('CLINIC_PUBLIC_ESSAI', None); os.environ.pop('CLINIC_ESSAI_CODE', None)

import app  # noqa: E402
import demo  # noqa: E402

HOST = 'essai.local'
app.broadcast_later = lambda: None  # un seul onglet : pas d'autres postes à prévenir, et pas de fils d'exécution
app.ITERATIONS = 20000  # mots de passe aléatoires jamais utilisés en essai : inutile de ralentir le chargement


class _Connexion:
    """Fausse connexion : la requête brute se lit en mémoire, la réponse s'accumule en mémoire."""
    def __init__(self, brut): self.brut, self.sortie = brut, bytearray()
    def makefile(self, mode, *a, **k): return io.BytesIO(self.brut if 'r' in mode else b'')
    def sendall(self, data): self.sortie += data
    def settimeout(self, *a): pass
    def setsockopt(self, *a): pass
    def getsockname(self): return (HOST, 80)
    def close(self): pass


class _Serveur:
    is_tls = False


def requete(methode, chemin, entetes=None, corps=b''):
    """Une requête HTTP traitée en mémoire → (statut, [(en-tête, valeur)…], corps en octets)."""
    if isinstance(corps, str): corps = corps.encode()
    corps = bytes(corps or b'')
    h = {'Host': HOST, 'Connection': 'close', **dict(entetes or {})}
    if corps: h['Content-Length'] = str(len(corps))
    brut = f'{methode} {chemin} HTTP/1.1\r\n'.encode() + ''.join(f'{k}: {v}\r\n' for k, v in h.items()).encode('latin-1', 'replace') + b'\r\n' + corps
    c = _Connexion(brut)
    app.H(c, ('127.0.0.1', 0), _Serveur())
    tete, _, reponse = bytes(c.sortie).partition(b'\r\n\r\n')
    lignes = tete.decode('latin-1').split('\r\n')
    statut = int(lignes[0].split()[1])
    return statut, [tuple(l.split(': ', 1)) for l in lignes[1:] if ': ' in l], reponse


def _transport(methode, chemin, corps, entetes):
    statut, h, reponse = requete(methode, chemin, entetes, corps or b'')
    return statut, dict(h).get('Set-Cookie', ''), reponse.decode('utf-8', 'replace')


def demarrer():
    """Crée la base d'essai en mémoire, les comptes de démonstration et les patients fictifs."""
    os.makedirs(DOSSIER, exist_ok=True)
    demo.prepare((_transport, HOST))
    return HOST


if __name__ == '__main__':  # essai rapide hors navigateur : python3 navigateur/essai_navigateur.py
    sys.exit(print(demarrer(), requete('GET', '/api/demo')[0]))
