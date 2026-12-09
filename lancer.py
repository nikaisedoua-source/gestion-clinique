"""Lanceur multiplateforme (macOS, Windows, Linux) : vérifie Python, crée le premier
compte administrateur s'il n'existe encore aucun compte, démarre l'application et ouvre
le navigateur. Les fichiers Lancer.command (macOS), Lancer.bat (Windows) et lancer.sh
(Linux) appellent simplement ce script.
"""
import os
import sys
import threading
import webbrowser

if sys.version_info < (3, 10):
    raise SystemExit('Python 3.10 ou plus récent est nécessaire : https://www.python.org/downloads/')

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())
for stream in (sys.stdout, sys.stderr):  # accents lisibles dans la console Windows
    try: stream.reconfigure(encoding='utf-8')
    except (AttributeError, ValueError): pass

EN_LIGNE = '--en-ligne' in sys.argv  # site d'essai public chez un hébergeur (voir Dockerfile, render.yaml)
ESSAI = '--essai' in sys.argv or EN_LIGNE
if EN_LIGNE:  # l'hébergeur fournit l'HTTPS et le port ($PORT) ; aucun navigateur à ouvrir sur le serveur
    os.environ.update({'CLINIC_PUBLIC_ESSAI': '1', 'CLINIC_HOST': '0.0.0.0', 'CLINIC_NO_BROWSER': '1'})
    if os.getenv('PORT'): os.environ['CLINIC_PORT'] = os.environ['PORT']
if ESSAI:  # base séparée, recréée à chaque lancement, jamais la base de la clinique
    os.environ.update({'CLINIC_DEMO': '1', 'CLINIC_DB': os.path.join(os.getcwd(), 'essai', 'essai.sqlite3'),
                       'CLINIC_BACKUP_HOURS': '0', 'CLINIC_ERROR_LOG': os.path.join(os.getcwd(), 'essai', 'journal-erreurs.log'),
                       'CLINIC_BACKUP_DIR': os.path.join(os.getcwd(), 'essai', 'sauvegardes')})
    os.environ.setdefault('CLINIC_PORT', '8766')

import app  # noqa: E402


def first_admin():
    """Premier lancement : aucune personne ne peut encore se connecter, on crée l'administrateur."""
    with app.db() as c:
        if c.execute('SELECT COUNT(*) FROM users').fetchone()[0]: return
    print('\nPremier lancement : création du compte administrateur.')
    print('Ce compte crée ensuite les comptes des autres agents (menu Administration).\n')
    while True:
        name = input('Identifiant de connexion (ex. admin) : ').strip() or 'admin'
        try:
            app.create_user_cli(name, 'admin'); return
        except SystemExit as e:
            print(f'  {e} — recommencez.\n')


def main():
    if ESSAI:
        import demo
        print('Mode ESSAI : préparation de patients fictifs (les données repartent de zéro à chaque lancement)…')
        demo.prepare()
    else:
        app.init()
        if os.getenv('CLINIC_HOST', '127.0.0.1') in ('127.0.0.1', 'localhost', '::1'): first_admin()
    tls = bool(os.getenv('CLINIC_TLS_CERT') and os.getenv('CLINIC_TLS_KEY'))
    url = f"{'https' if tls else 'http'}://127.0.0.1:{app.PORT}/"
    if not os.getenv('CLINIC_NO_BROWSER'):
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    print(f'\nOuvrez {url} dans le navigateur. Pour arrêter : fermez cette fenêtre ou Ctrl+C.\n')
    sys.argv = sys.argv[:1]
    app.main()


if __name__ == '__main__':
    main()
