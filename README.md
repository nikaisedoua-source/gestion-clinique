# Gestion clinique — prototype local

Prototype Web en français de dossier patient partagé pour le **Centre Médical N’Dotré** (Côte d’Ivoire). Il couvre l’accueil, le tableau du jour, la fiche de consultation infirmier, les allergies et l’ordonnance, le laboratoire (saisie, validation, valeurs critiques, antériorités), la caisse (factures, prise en charge CMU, paiements Mobile Money, reçus) et l’administration (comptes, tarifs, sauvegardes, journal d’audit). Il n’est pas prêt pour des dossiers médicaux réels.

L’ergonomie s’inspire des pratiques des grands dossiers patients hospitaliers : bandeau d’allergies toujours visible, alerte bloquante allergie/médicament avec motif tracé, valeurs critiques à prendre en compte nominativement, double contrôle au laboratoire, corrections par rectification motivée sans effacer l’original, tableau des patients présents et journal d’audit consultable.

## Parcours

1. **Accueil** : recherche par numéro de dossier, nom, prénom ou téléphone. À la création, les dossiers au nom et à la date de naissance proches sont proposés pour éviter les doublons; la création reste possible après confirmation. Les données administratives restent modifiables.
2. **Tableau « Aujourd’hui »** : patients présents, **les plus graves en premier** (étiquette *Urgent* ou *Prioritaire* calculée à partir des constantes, des valeurs critiques, des analyses urgentes et de l’âge), puis dans l’ordre d’arrivée; une notification signale l’arrivée d’un nouveau patient urgent. Le tableau montre aussi l’étape (attente, au laboratoire, résultats disponibles…), alertes (constantes anormales, valeurs critiques, allergies) et montant restant à encaisser.
3. **Infirmier ou médecin** : fiche de consultation (données administratives, antécédents, constantes, examens complémentaires, diagnostic, conduite à tenir). L’IMC, la tranche d’âge et les alertes sur les constantes sont calculés pendant la saisie. Les allergies du patient sont rappelées en tête de fiche.
4. **Allergies** : saisie par substance ou classe (pénicillines, sulfamides…), réaction et gravité, ou mention « Aucune allergie connue ». Le bandeau du dossier distingue allergies connues, aucune allergie et non renseignées.
5. **Ordonnance** : lignes de médicaments avec posologie et durée proposées. Les noms commerciaux courants (Augmentin, Doliprane, Coartem, Bactrim…) sont reconnus. Si un médicament appartient à une classe à laquelle le patient est allergique, l’enregistrement est bloqué. **Le poids est obligatoire chez l’enfant de moins de 12 ans** (prérempli depuis une consultation de moins de 30 jours) : pendant la saisie, la dose conseillée pour le poids s’affiche sous chaque ligne (en mg et en ml pour un sirop) et un surdosage par prise ou par jour bloque l’enregistrement. Toute alerte bloquante ne se contourne qu’avec un motif, inscrit au journal d’audit. L’ordonnance s’imprime au format A5.
6. **Demande d’analyses** : NFS, biochimie, GE/CRP/Widal, bilan prénatal, en *Routine* ou *Urgent* (les urgences passent en tête de la liste du laboratoire).
7. **Technicien de laboratoire** : saisit les résultats. Les valeurs hors normes (↑ ↓) et critiques (‼) sont signalées pendant la saisie, avec le résultat antérieur du patient (antériorité) à côté.
8. **Biologiste** : valide. La validation doit être faite par une autre personne que la saisie. Un résultat validé ne se modifie plus : il se *rectifie* avec un motif, l’ancienne version restant dans l’historique et sur la fiche. Une demande non validée peut être annulée avec un motif.
9. **Valeur critique** : un résultat validé comportant une valeur critique apparaît en rouge dans le dossier et sur le tableau du jour jusqu’à ce qu’un infirmier ou médecin indique l’avoir prise en compte (nom, heure et action notés).
10. **Caisse** : liste des actes non facturés (consultations, analyses) et des factures non soldées. La facture reprend les tarifs, les actes ajoutés, le taux de prise en charge (CMU 70 % par défaut) et la part patient. Paiements partiels en espèces, Orange Money, MTN MoMo, Moov Money, Wave, carte ou chèque, avec référence de transaction et monnaie à rendre. Le reçu A5 est pensé pour rassurer le patient : cachet *PAYÉ*, *ACOMPTE* ou *À RÉGLER*, détail des prestations, part prise en charge et part patient, montant reçu et reste à payer, montant en lettres, mode et référence de chaque paiement, nom de la personne qui a encaissé et case cachet/signature. Une facture s’annule avec un motif, jamais ne s’efface. Le journal de caisse du jour totalise par mode de paiement.
11. **Contacter le patient** : depuis le dossier, message prêt à envoyer par WhatsApp, SMS ou e-mail, ou appel, selon le canal préféré noté à l’accueil (« Refuse d’être contacté » désactive tout). Les modèles (résultats disponibles, rappel de contrôle, paiement reçu) ne contiennent **ni résultat ni diagnostic**. Le message s’ouvre dans l’application du poste (WhatsApp Web, téléphone, messagerie) et c’est l’agent qui l’envoie : aucun compte payant n’est nécessaire. Chaque contact est inscrit au journal d’audit. Un envoi automatique (WhatsApp Business, passerelle SMS) reste possible plus tard.
12. **Administration** : création, modification, réinitialisation du mot de passe et désactivation des comptes; coordonnées de la clinique imprimées en pied de page; tarifs; sauvegardes; journal d’audit filtrable.

Documents imprimables : fiche de résultats (`/print/lab/<id>`, mention *PROVISOIRE* avant validation), fiche de consultation, ordonnance A5 et reçu de caisse.

Le catalogue des analyses, les unités, les normes, les seuils critiques, les champs de la fiche de consultation, la liste de médicaments, les classes d’allergie, les tarifs par défaut et les modes de paiement sont dans `referentiel.py`. Les normes reprennent les modèles Word du laboratoire. **À faire confirmer par la clinique** : les normes et seuils critiques (remarques « À CONFIRMER »), les tarifs (indicatifs, modifiables dans *Administration*), le taux de prise en charge CMU et les coordonnées de la clinique.

Le code se trouve dans ce dépôt sur le disque de la clinique. Le dépôt GitHub associé est public : il ne contient que du code et des données fictives. La base SQLite, les sauvegardes et les secrets sont exclus de Git; les données restent sur cet ordinateur.

## Lancer sur cet ordinateur (macOS, Windows, Linux)

> **Pour tester sans difficulté** : double-cliquez sur `Essai.command` (macOS), `Essai.bat` (Windows) ou `essai.sh` (Linux). Une base séparée de patients fictifs est créée et chaque métier entre en un clic, sans mot de passe. Pas à pas et scénarios d’essai : **[GUIDE.md](GUIDE.md)**.

Python 3.10 ou plus récent suffit (aucun paquet à installer). Le plus simple est de double-cliquer sur le lanceur de votre système, dans le dossier du projet :

| Système | Lanceur | Python |
| --- | --- | --- |
| macOS | `Lancer.command` (clic droit → *Ouvrir* la première fois) | [python.org](https://www.python.org/downloads/macos/) ou Homebrew |
| Windows 10/11 | `Lancer.bat` | [python.org](https://www.python.org/downloads/windows/), cocher *Add python.exe to PATH* |
| Linux | `./lancer.sh` | `sudo apt install python3` (Debian/Ubuntu) ou `sudo dnf install python3` (Fedora) |

Au premier lancement, le lanceur demande l’identifiant et le mot de passe du compte administrateur, puis ouvre le navigateur sur l’application. Fermer la fenêtre du lanceur (ou Ctrl+C) arrête le serveur proprement. Les essais automatiques tournent à chaque envoi sur GitHub sous Ubuntu, Windows et macOS (Python 3.10 et 3.13), voir `.github/workflows/tests.yml`.

Sans lanceur, depuis le dossier du projet :

```sh
python3 app.py
```

Ouvrir ensuite `http://127.0.0.1:8765`. L’application écoute uniquement sur l’ordinateur par défaut. Elle utilise la bibliothèque standard de Python et ne nécessite pas d’installation de paquet.

Créer un compte nominatif dans un autre terminal avant la première connexion :

```sh
python3 app.py --create-user NOM admin
```

Le terminal demande le nom affiché sur les documents puis deux fois un mot de passe d’au moins 16 caractères. Conserver le mot de passe dans un gestionnaire sécurisé. Les rôles disponibles sont `admin`, `reception` (accueil), `nurse` (infirmier), `cashier` (caisse), `clinician` (médecin), `lab_technician` (technicien de laboratoire) et `lab_verifier` (biologiste). Les autres comptes se créent ensuite dans l’onglet *Administration*. Un administrateur ne peut ni changer son propre rôle ni désactiver son propre compte; désactiver un compte ou changer son mot de passe ferme ses sessions ouvertes.

## Site d’essai en ligne (testeurs sans installation)

Deux façons de publier la version d’essai, au choix.

### Version dans le navigateur (Vercel ou tout hébergeur statique) — recommandée

L’application entière, serveur Python compris, tourne **dans le navigateur du testeur** grâce à [Pyodide](https://pyodide.org) (Python compilé en WebAssembly). Le site publié est purement statique : aucun serveur, aucune base partagée. Chaque testeur a **ses propres patients fictifs**, rien n’est envoyé à un serveur, et tout repart de zéro au rechargement de la page. La première ouverture télécharge environ 10 Mo (le moteur Python, chargé depuis cdn.jsdelivr.net), puis le navigateur le garde en cache.

Mise en ligne sur Vercel (offre gratuite) :

1. Créer un compte sur [vercel.com](https://vercel.com) avec *Continue with GitHub*.
2. **Add New… → Project**, importer le dépôt `gestion-clinique`, puis **Deploy** sans rien changer : `vercel.json` indique la commande de construction (`sh navigateur/construire.sh`) et le dossier publié (`dist/`).
3. Vercel donne une adresse `https://gestion-clinique-….vercel.app` à envoyer aux testeurs. Chaque envoi sur GitHub republie le site.

Pour essayer en local exactement comme sur Vercel (mêmes en-têtes de sécurité) :

```bash
sh navigateur/construire.sh && python3 navigateur/servir_local.py
```

puis ouvrir http://127.0.0.1:8790. Limites de cette version : un seul poste (pas de temps réel entre postes), pas de sauvegarde, et les documents imprimables s’ouvrent dans une fenêtre que le navigateur doit autoriser.

### Serveur Python hébergé (Render)

Le dépôt contient de quoi publier la **version d’essai** (patients fictifs, un clic par profil) sur un hébergeur qui fournit l’HTTPS : `Dockerfile` et `render.yaml`. Le site démarre avec `python lancer.py --en-ligne`, qui force le mode essai sur la base `essai/` et refuse toute autre base. Derrière l’HTTPS de l’hébergeur, l’origine `https://` est exigée, le cookie de session est `Secure` et l’administration est en lecture seule.

Mise en ligne sur Render (offre gratuite) :

1. Créer un compte sur [render.com](https://render.com) avec *Sign in with GitHub*.
2. **New → Blueprint**, choisir le dépôt `gestion-clinique`, puis **Apply**. Render construit l’image et donne une adresse `https://clinique-ndotre-essai….onrender.com`.
3. Facultatif : dans *Environment*, ajouter `CLINIC_ESSAI_CODE` avec un code à donner aux testeurs. Sans ce code, n’importe qui disposant du lien peut entrer.

L’offre gratuite met le site en veille après environ 15 minutes sans visite. Le réveil prend environ une minute et recrée les patients fictifs : rien n’est conservé. **Ce site ne doit jamais recevoir de données réelles.** Chaque envoi sur GitHub redéploie le site, et un essai automatique construit et démarre l’image Docker.

## Sauvegardes et restauration

Pendant que le serveur tourne, une copie cohérente de la base est faite toutes les 6 heures, vérifiée (`PRAGMA integrity_check`) et protégée en lecture (droits 600). Les 60 dernières copies sont gardées. Une sauvegarde immédiate se lance depuis *Administration* ou avec :

```sh
python3 app.py --backup
```

Restauration : arrêter le serveur, supprimer les fichiers `clinic-demo.sqlite3-wal` et `clinic-demo.sqlite3-shm` s’ils existent, copier le fichier de sauvegarde choisi (`sauvegardes/clinique-AAAAMMJJ-HHMMSS.sqlite3`) à la place de la base, puis relancer. Tester cette restauration sur un autre ordinateur avant tout usage réel. Les copies sur le même disque ne protègent pas contre le vol, la panne ou un rançongiciel : copier régulièrement le dossier `sauvegardes/` sur un disque externe chiffré conservé hors de la clinique.

Variables utiles : `CLINIC_DB` (fichier de base), `CLINIC_PORT`, `CLINIC_HOST`, `CLINIC_TLS_CERT`, `CLINIC_TLS_KEY`, `CLINIC_BACKUP_DIR` (dossier des sauvegardes, par défaut `sauvegardes/`), `CLINIC_BACKUP_HOURS` (intervalle, `0` pour désactiver), `CLINIC_BACKUP_KEEP` (nombre de copies gardées), `CLINIC_IDLE_MINUTES` (fermeture d’une session inactive côté serveur, 30 par défaut) et `CLINIC_ERROR_LOG` (journal des erreurs).

## Robustesse

- **Base de données** : SQLite en mode WAL (lectures pendant les écritures), transactions immédiates pour les opérations sensibles, contrôle d’intégrité au démarrage (le serveur refuse de démarrer sur une base endommagée et indique de restaurer une sauvegarde).
- **Erreurs** : une erreur inattendue renvoie un message avec une référence courte et sa trace est écrite dans `journal-erreurs.log` (droits 600), sans le contenu des formulaires. Une base momentanément occupée renvoie « réessayez » au lieu d’échouer.
- **Saisies concurrentes** : si deux postes modifient la même demande d’analyses, le second est prévenu et doit recharger au lieu d’écraser le premier. Une facture ou un paiement ne peut pas partir deux fois par double clic.
- **Réseau** : reconnexion automatique du temps réel (avec rattrapage des changements manqués), détection des postes débranchés, nouvel essai des lectures en cas de coupure brève, avertissement quand le réseau tombe.
- **Postes partagés** : verrouillage automatique après 15 minutes sans activité (30 si une saisie est en cours) et confirmation avant d’abandonner un formulaire commencé.
- **Sécurité HTTP** : CSP stricte, protection contre l’intégration en cadre, HSTS sous TLS, délai maximal par connexion, arrêt propre du service (SIGTERM).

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

Lancer les essais d’intégration (base temporaire, comptes et patients fictifs créés puis effacés) :

```sh
python3 -m unittest discover -s tests -v
```

Vérifier aussi la syntaxe avec `python3 -m py_compile app.py referentiel.py impression.py sauvegarde.py` et, si Node.js est installé, `node --check static/app.js`. Ne jamais tester sur une base contenant des patients. Les variables `CLINIC_DB` et `CLINIC_PORT` permettent de lancer le serveur sur une autre base ou un autre port.

## Limites avant tout usage clinique

La version actuelle utilise un fichier SQLite local. Les sauvegardes sont automatiques et vérifiées, mais ni chiffrées par l’application ni copiées hors site : le chiffrement au repos dépend du chiffrement du disque (FileVault sur ce Mac) et la copie externe reste à organiser. L’authentification multifacteur, la révocation centralisée, les procédures d’incident et la surveillance ne sont pas faites.

Le contrôle allergie/médicament repose sur une liste courte de classes et de médicaments courants; il ne remplace ni une base médicamenteuse validée ni le jugement du prescripteur. Le contrôle des doses ne couvre qu’une quinzaine de molécules courantes (règles de `referentiel.py`, à faire valider par un pharmacien ou un pédiatre) et ne vérifie ni les interactions, ni l’insuffisance rénale ou hépatique. Les fiches de consultation ne sont pas modifiables après enregistrement (une nouvelle fiche s’ajoute). Le journal d’audit n’est pas immuable. Les autorisations ont besoin d’une revue clinique et de sécurité. La conformité au droit ivoirien (protection des données de santé) n’a pas été évaluée.

Utiliser uniquement des dossiers fictifs et des tests synthétiques. Ne saisir, importer ou partager aucun renseignement de patient. Avant un pilote réel, faire examiner le logiciel par un professionnel de la sécurité et de la santé numérique et tester les sauvegardes et la restauration.

## Fichiers du projet

- `app.py` : serveur Python, API, SQLite, authentification, permissions et WebSocket.
- `referentiel.py` : identité de la clinique, catalogue des analyses (unités, normes, seuils critiques), champs de la fiche de consultation, médicaments, allergies, tarifs et modes de paiement.
- `impression.py` : fiches de résultats et de consultation, ordonnance et reçu imprimables.
- `sauvegarde.py` : sauvegardes vérifiées et rotation.
- `static/` : interface Web, logo de la clinique et feuille de style d’impression.
- `lancer.py`, `Lancer.command`, `Lancer.bat`, `lancer.sh` : lanceurs macOS, Windows et Linux (premier administrateur, ouverture du navigateur).
- `Essai.command`, `Essai.bat`, `essai.sh` et `demo.py` : version d’essai (base `essai/` recréée à chaque lancement, patients fictifs, connexion en un clic par profil, port 8766).
- `navigateur/` et `vercel.json` : version d’essai qui tourne entièrement dans le navigateur (Pyodide), publiée comme site statique sur Vercel; `dist/` est produit par `navigateur/construire.sh` et n’est pas commité.
- `Dockerfile`, `.dockerignore`, `render.yaml` : site d’essai public chez un hébergeur (voir *Site d’essai en ligne*).
- `GUIDE.md` : guide d’utilisation et scénarios d’essai pour les testeurs.
- `PLAN-VERSION-PATIENT.md` : plan d’un futur portail patient (cadre légal ARTCI, architecture, étapes); rien n’est encore développé.
- `tests/` : essais d’intégration sur base temporaire.
- `.github/workflows/tests.yml` : essais automatiques sous Ubuntu, Windows et macOS.
- `clinic-demo.sqlite3` et `sauvegardes/` : base locale créée au démarrage et ses copies; elles ne doivent jamais être commitées.
- `schema.sql` : ébauche de schéma PostgreSQL pour une évolution future; elle n’est pas utilisée par l’application actuelle.
- `ARCHITECTURE.md` : état actuel et pistes de conception.

Les développeurs peuvent travailler sur le code local avec leur éditeur, y compris Claude Code. Ne pas lui fournir de données médicales réelles ni de secrets.