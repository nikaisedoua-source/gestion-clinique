#!/bin/sh
# macOS : double-cliquer pour démarrer l'application (Python 3.10+ requis).
cd "$(dirname "$0")" || exit 1
for py in python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    "$py" lancer.py "$@"; status=$?
    [ $status -ne 0 ] && { echo; echo "L'application s'est arrêtée (code $status). Appuyez sur Entrée pour fermer."; read _; }
    exit $status
  fi
done
echo "Python 3.10 ou plus récent est introuvable."
echo "Installez-le depuis https://www.python.org/downloads/ puis double-cliquez à nouveau sur Lancer.command."
open "https://www.python.org/downloads/macos/" 2>/dev/null
read _
