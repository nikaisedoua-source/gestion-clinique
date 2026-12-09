#!/bin/sh
# Linux : ./essai.sh pour la version d'ESSAI (patients fictifs, connexion en un clic).
exec "$(dirname "$0")/lancer.sh" --essai "$@"
