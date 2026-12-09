#!/bin/sh
# Construit dans dist/ le site statique « version d'essai dans le navigateur » (Vercel ou tout hébergeur statique).
# Aucune dépendance : un shell suffit. Données fictives uniquement, créées dans le navigateur du testeur.
set -eu
cd "$(dirname "$0")/.."
rm -rf dist
mkdir -p dist/py
cp static/* dist/
cp navigateur/essai-navigateur.js navigateur/essai-navigateur.css dist/
cp app.py referentiel.py impression.py sauvegarde.py demo.py navigateur/essai_navigateur.py dist/py/
sed -e 's#<script src="/app.js"></script>#<script src="https://cdn.jsdelivr.net/pyodide/v0.27.2/full/pyodide.js"></script><script src="/essai-navigateur.js"></script>#' \
    -e 's#<link rel="stylesheet" href="/style.css">#<link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="/essai-navigateur.css">#' \
    static/index.html > dist/index.html
grep -q 'essai-navigateur.js' dist/index.html && grep -q 'essai-navigateur.css' dist/index.html
echo "Site d'essai construit dans dist/ ($(ls dist | wc -l | tr -d ' ') fichiers)."
