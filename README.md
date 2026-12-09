# Gestion clinique — prototype local

Prototype Web en français pour explorer un dossier patient partagé. Il comprend une recherche, des visites, des entrées par service, des comptes nominatifs et une actualisation par WebSocket. Il n’est pas prêt pour des dossiers médicaux réels.

Le code se trouve dans ce dépôt sur le disque de la clinique. Le dépôt GitHub associé est privé. La base SQLite et les secrets sont exclus de Git; les données restent sur cet ordinateur.

## Lancer sur cet ordinateur

Depuis le dossier du projet, exécuter :

```sh
python3 app.py
```

Ouvrir ensuite `http://127.0.0.1:8765`. L’application écoute uniquement sur l’ordinateur par défaut. Elle utilise la bibliothèque standard de Python et ne nécessite pas d’installation de paquet.

Créer un compte nominatif dans un autre terminal avant la première connexion :

```sh
python3 app.py --create-user NOM admin
```

Le terminal demande deux fois un mot de passe d’au moins 16 caractères. Conserver le mot de passe dans un gestionnaire sécurisé. Les rôles disponibles sont `admin`, `reception`, `cashier`, `clinician`, `lab_technician` et `lab_verifier`. Les comptes supplémentaires se créent avec la même commande et le rôle approprié. Il n’existe pas encore d’écran d’administration des comptes.

## Accès depuis d’autres postes

Ne pas lancer le serveur sur le réseau en HTTP. Le serveur refuse ce démarrage si les deux variables TLS ne sont pas définies. Un déploiement réseau exige un certificat de confiance correspondant au nom utilisé par les postes, une clé privée protégée et un pare-feu limité aux appareils autorisés.

Exemple de configuration TLS directe, à adapter aux chemins réels du certificat :

```sh
export CLINIC_HOST=0.0.0.0
export CLINIC_TLS_CERT=/chemin/protege/certificat.pem
export CLINIC_TLS_KEY=/chemin/protege/cle-privee.pem
python3 app.py
```

Les postes utilisent alors `https://NOM-DU-SERVEUR:8765`. Ne pas contourner un avertissement de certificat et ne pas transmettre la clé privée dans Git, par courriel ou dans un outil d’assistance. Cet exemple active le chiffrement du transport; il ne transforme pas le prototype en système prêt pour les soins.

## Tests de base

Vérifier la syntaxe avec `python3 -m py_compile app.py` et, si Node.js est installé, `node --check static/app.js`. Les essais d’intégration doivent utiliser une base temporaire et des comptes et dossiers synthétiques. Ne pas tester sur une base contenant des patients.

## Limites avant tout usage clinique

La version actuelle utilise un fichier SQLite local et n’a pas de sauvegarde chiffrée ni de restauration testée. Le chiffrement au repos dépend du chiffrement du disque, par exemple FileVault sur ce Mac. La gestion des comptes, la révocation centralisée, l’authentification multifacteur, les procédures d’incident et la surveillance ne sont pas achevées.

Les parcours métier de caisse, prescriptions et laboratoire ne sont que des entrées génériques. La validation indépendante des résultats, les corrections par addendum et les paiements traçables ne sont pas encore implémentés. Les autorisations ont besoin d’une revue clinique et de sécurité. La conformité locale n’a pas été évaluée, car le pays de la clinique n’est pas encore indiqué.

Utiliser uniquement les deux dossiers de démonstration fictifs et des tests synthétiques. Ne saisir, importer ou partager aucun renseignement de patient. Avant un pilote réel, faire examiner le logiciel par un professionnel de la sécurité et de la santé numérique, préciser le pays d’exercice et tester les sauvegardes et la restauration.

## Fichiers du projet

- `app.py` : serveur Python, API, SQLite, authentification, permissions et WebSocket.
- `static/` : interface Web.
- `clinic-demo.sqlite3` : base locale créée au démarrage; elle ne doit jamais être commitée.
- `schema.sql` : ébauche de schéma PostgreSQL pour une évolution future; elle n’est pas utilisée par l’application actuelle.
- `ARCHITECTURE.md` : état actuel et pistes de conception.

Les développeurs peuvent travailler sur le code local avec leur éditeur, y compris Claude Code. Ne pas lui fournir de données médicales réelles ni de secrets.