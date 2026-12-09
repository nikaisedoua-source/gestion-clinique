"""Sauvegardes automatiques et vérifiées de la base SQLite.

Chaque sauvegarde est une copie cohérente faite avec l'API de sauvegarde de
SQLite (sans arrêter le serveur), puis vérifiée par « PRAGMA integrity_check ».
Les plus anciennes sont supprimées au-delà de CLINIC_BACKUP_KEEP copies.

Restauration : arrêter le serveur, copier le fichier de sauvegarde choisi à la
place de la base (CLINIC_DB), puis relancer. Conserver aussi une copie hors de
cet ordinateur (disque externe chiffré) : une sauvegarde sur le même disque ne
protège pas contre la perte ou le vol de l'ordinateur.
"""
import datetime, os, sqlite3, threading
from pathlib import Path

PREFIX = 'clinique-'
LOCK = threading.Lock()


def backup(db_path, dest_dir, keep=60):
    """Crée une sauvegarde vérifiée; renvoie ses informations. Lève RuntimeError si elle est corrompue."""
    dest_dir = Path(dest_dir); dest_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(dest_dir, 0o700)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    target = dest_dir / f'{PREFIX}{stamp}.sqlite3'
    with LOCK:
        n = 1
        while target.exists():
            target = dest_dir / f'{PREFIX}{stamp}-{n}.sqlite3'; n += 1
        src = sqlite3.connect(db_path, timeout=30); dst = sqlite3.connect(target)
        try:
            src.backup(dst)
            dst.execute('PRAGMA journal_mode=DELETE')  # copie autonome en un seul fichier, facile à restaurer
        finally:
            dst.close(); src.close()
        os.chmod(target, 0o600)
        check = verify(target)
        if check != 'ok':
            target.rename(target.with_suffix('.corrompu'))
            raise RuntimeError(f'Sauvegarde corrompue : {check}')
        rotate(dest_dir, keep)
    return info(target)


def verify(path):
    c = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    try:
        return c.execute('PRAGMA integrity_check').fetchone()[0]
    finally:
        c.close()


def rotate(dest_dir, keep):
    files = sorted(Path(dest_dir).glob(PREFIX + '*.sqlite3'))
    for old in files[:-keep] if keep > 0 else []:
        old.unlink()


def info(path):
    st = path.stat()
    return {'name': path.name, 'size': st.st_size,
            'created_at': datetime.datetime.fromtimestamp(st.st_mtime, datetime.timezone.utc).isoformat(timespec='seconds')}


def listing(dest_dir):
    d = Path(dest_dir)
    return [info(p) for p in sorted(d.glob(PREFIX + '*.sqlite3'), reverse=True)] if d.exists() else []


def schedule(db_path, dest_dir, hours, keep, on_error=print):
    """Sauvegarde au démarrage puis toutes les `hours` heures, dans un fil d'exécution de fond."""
    def loop():
        stop = threading.Event()
        while True:
            try:
                backup(db_path, dest_dir, keep)
            except Exception as e:  # le serveur doit continuer même si une sauvegarde échoue
                on_error(f'Échec de la sauvegarde automatique : {e}')
            if stop.wait(hours * 3600):
                break
    t = threading.Thread(target=loop, name='sauvegarde', daemon=True); t.start()
    return t
