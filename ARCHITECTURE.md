# Architecture de gestion des dossiers patients

## État du projet

Le dépôt contient un prototype Python avec interface Web, SQLite, comptes nominatifs et notifications WebSocket. Les données de démonstration sont fictives. Le code et la base restent sur l’ordinateur de la clinique; seul le code est suivi dans le dépôt Git privé.

La version actuelle n’est pas un dossier médical électronique prêt à être utilisé en soins. Les rôles réduisent l’accès à certaines fonctions et catégories de notes, mais ces règles n’ont pas fait l’objet d’une validation clinique, légale ou indépendante. La loi applicable n’est pas déterminée, car le pays d’exercice n’a pas été communiqué.

## Fonctionnement actuel

Le navigateur communique avec une API HTTP locale sur `127.0.0.1:8765`. Cette écoute locale est le réglage par défaut. Une écoute sur une autre interface réseau est refusée sans certificat TLS et clé privée configurés. Les notifications WebSocket demandent une session valide et la même origine. Elles transmettent un signal de rafraîchissement, pas le contenu des dossiers.

SQLite est le stockage réel du prototype. `schema.sql` est une ébauche PostgreSQL distincte et n’est pas exécutée par l’application. Les utilisateurs sont ajoutés depuis le terminal. Les mots de passe sont dérivés par PBKDF2-HMAC-SHA-256. Les sessions sont conservées sous forme de condensat du jeton, avec expiration prévue après huit heures. Les écritures nécessitent une origine conforme et un jeton CSRF. Les contrôles de rôle sont appliqués par l’API.

Les rôles implémentés sont `admin`, `reception`, `cashier`, `clinician`, `lab_technician` et `lab_verifier`. L’accueil peut créer des patients et ouvrir des visites. La caisse peut ajouter des entrées de caisse. Le médecin voit toutes les entrées et peut ajouter au dossier. Les rôles de laboratoire voient les entrées de leur service. Ces droits décrivent le prototype et ne constituent pas une politique d’accès validée.

Le journal actuel enregistre certaines connexions, déconnexions, consultations de dossier et écritures. Il n’est pas immuable et ne doit pas être considéré comme une preuve d’audit réglementaire. Il n’existe pas encore de gestion complète des factures, paiements, prescriptions, ordres d’analyse ni validation à deux personnes des résultats.

## Modèle de dossier visé

Chaque patient possède un UUID interne stable et un numéro lisible attribué par la clinique. Le numéro lisible ne doit jamais servir de clé technique ni de preuve d’identité. Avant une création, l’accueil doit vérifier les doublons et confirmer l’identité selon la procédure de la clinique.

Un dossier contient plusieurs visites datées. Les notes cliniques, prescriptions, demandes d’analyse, résultats, factures et paiements doivent être associés au patient, à la visite, au service et à l’auteur. L’historique doit conserver les anciennes versions. Une note signée ou un résultat validé doit être corrigé par un addendum motivé, sans effacer l’original.

Le laboratoire doit séparer la saisie d’un résultat de son approbation. Les paiements doivent être conservés avec montant, devise, reçu et auteur. Toute correction financière doit être traçable et ne doit pas supprimer l’opération d’origine. Ces règles sont des objectifs de conception; elles ne sont pas encore toutes présentes dans le code.

## Cible technique avant un pilote

Une mise en service multi-postes devra s’appuyer sur un serveur administré, une base centrale supportant les accès concurrents, un canal TLS validé et un stockage privé pour les documents. L’architecture devra préciser les sauvegardes, la restauration, la continuité en cas de panne et la gestion des mises à jour. SQLite convient au prototype local, pas à une exploitation clinique multi-utilisateur sans évaluation spécialisée.

Les comptes devront être nominatifs et révocables. Les droits devront suivre le moindre privilège et être testés côté serveur. Le journal devra être protégé contre la modification et faire l’objet d’une politique de conservation. Les sauvegardes devront être chiffrées et leur restauration testée. Le chiffrement du disque protège le fichier SQLite au repos lorsque l’ordinateur est éteint, mais ne remplace pas la sécurité d’un service de production.

## Parcours à terminer

- **Accueil :** recherche par numéro, contrôle d’identité, détection des doublons et ouverture de visite.
- **Caisse :** facture par visite, paiements partiels, reçus et annulations traçables.
- **Médecin :** notes signées, diagnostics, prescriptions et demandes d’analyse; corrections par addendum.
- **Laboratoire :** ordres en attente, prélèvements, valeurs avec unités et références, vérification indépendante et publication du résultat.
- **Historique :** accès longitudinal selon une politique validée, sans écrasement des visites antérieures.

## Conditions avant les données réelles

La clinique doit préciser le pays, les règles de confidentialité, la conservation et les obligations de signalement. Il faut ensuite faire réaliser une revue indépendante de sécurité et de conformité, formaliser les responsabilités d’accès, activer le chiffrement du disque et du réseau, configurer des sauvegardes chiffrées et effectuer un exercice de restauration.

Les essais doivent couvrir les rôles autorisés et refusés, les sessions expirées, les doublons, les écritures concurrentes, les interruptions réseau, la traçabilité et la restauration. Aucun dossier réel ne doit être utilisé dans le développement, les démonstrations ou les outils d’assistance.