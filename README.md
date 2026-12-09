# Gestion clinique — démonstration locale

Prototype de dossier patient central avec recherche, visites, entrées par service et actualisation WebSocket. Le code reste sur ce disque; aucune synchronisation Manus n’est configurée.

## Démarrer sur cette machine

Depuis ce dossier : `python3 app.py`, puis ouvrir `http://127.0.0.1:8765`. Le serveur utilise Python et SQLite intégrés, sans paquet externe.

## Démonstration sur plusieurs postes du même réseau

Arrêter le serveur, puis le relancer avec `CLINIC_HOST=0.0.0.0 python3 app.py`. Trouver l’adresse IP locale de cet ordinateur et ouvrir `http://ADRESSE-IP:8765` sur les autres postes. Le navigateur se connecte au WebSocket `/ws`; les créations de patients, visites et entrées sont diffusées automatiquement, puis les dossiers affichés se rechargent.

**Sécurité : cette démo n’a ni connexion utilisateur ni contrôle d’accès et son trafic n’est pas chiffré.** N’activez pas l’accès réseau avec des données réelles. Utilisez seulement les fiches fictives. Avant tout pilote, ajouter HTTPS/WSS, authentification, autorisations côté serveur, gestion des sessions, audit protégé, sauvegardes et contrôles réseau adaptés.

## Fichiers

- `app.py` : serveur HTTP, API, SQLite et WebSocket.
- `static/` : interface Web et reconnexion temps réel.
- `clinic-demo.sqlite3` : base locale générée au démarrage, contenant des dossiers fictifs.
- `schema.sql` : première ébauche du modèle relationnel PostgreSQL visé à terme.
- `ARCHITECTURE.md` : rôles, flux et exigences de sécurité.

La démo est une base fonctionnelle, pas un logiciel médical prêt à traiter de vrais dossiers. Les développeurs peuvent modifier localement le code avec l’éditeur de leur choix, y compris Claude Code. Ne partagez pas de base réelle, export de patient ou secret dans un dépôt partagé ou un outil externe.
