#!/bin/sh
# Linux : ./lancer.sh pour démarrer l'application (Python 3.10+ requis).
cd "$(dirname "$0")" || exit 1
for py in python3 python3.13 python3.12 python3.11 python3.10 python; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    exec "$py" lancer.py "$@"
  fi
done
echo "Python 3.10 ou plus récent est introuvable."
echo "Installez-le : sudo apt install python3   (Debian/Ubuntu)   ou   sudo dnf install python3   (Fedora)"
exit 1
