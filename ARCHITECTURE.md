# Architecture de gestion des dossiers patients

## État du projet

Le dépôt contient un prototype Python avec interface Web, SQLite, comptes nominatifs et notifications WebSocket. Les données de démonstration sont fictives. Le code et la base restent sur l’ordinateur de la clinique; seul le code est suivi dans le dépôt Git, public, qui ne contient que du code et des données fictives.

La version actuelle n’est pas un dossier médical électronique prêt à être utilisé en soins. Les rôles réduisent l’accès à certaines fonctions et catégories de notes, mais ces règles n’ont pas fait l’objet d’une validation clinique, légale ou indépendante. La clinique est le Centre Médical N’Dotré, en Côte d’Ivoire (arrêté n° 00934/MSHPCMU/DEPPS); la conformité au droit ivoirien n’a pas encore été évaluée.

## Fonctionnement actuel

Le navigateur communique avec une API HTTP locale sur `127.0.0.1:8765`. Cette écoute locale est le réglage par défaut. Une écoute sur une autre interface réseau est refusée sans certificat TLS et clé privée configurés. Les notifications WebSocket demandent une session valide et la même origine. Elles transmettent un signal de rafraîchissement, pas le contenu des dossiers.

SQLite est le stockage réel du prototype. `schema.sql` est une ébauche PostgreSQL distincte et n’est pas exécutée par l’application. Les utilisateurs sont ajoutés depuis le terminal. Les mots de passe sont dérivés par PBKDF2-HMAC-SHA-256. Les sessions sont conservées sous forme de condensat du jeton, avec expiration prévue après huit heures. Les écritures nécessitent une origine conforme et un jeton CSRF. Les contrôles de rôle sont appliqués par l’API.

Les rôles implémentés sont `admin`, `reception`, `nurse`, `cashier`, `clinician`, `lab_technician` et `lab_verifier`. L’accueil crée des patients et ouvre des visites. L’infirmier et le médecin remplissent la fiche de consultation, demandent des analyses et voient les résultats une fois validés. La caisse établit les factures et enregistre les paiements; elle ne voit pas les fiches de consultation ni les résultats. Le technicien saisit les résultats; le biologiste les valide, à condition de ne pas les avoir saisis lui-même. Les rôles de laboratoire ne voient pas les fiches de consultation. Seuls l’infirmier, le médecin et l’administrateur prennent en compte une valeur critique et prescrivent; seul l’administrateur gère les comptes, les tarifs et les sauvegardes. Ces droits décrivent le prototype et ne constituent pas une politique d’accès validée.

Le journal actuel enregistre certaines connexions, déconnexions, consultations de dossier et écritures. Il n’est pas immuable et ne doit pas être considéré comme une preuve d’audit réglementaire. Les demandes d’analyses suivent les états Demandée → Saisie → Validée, avec validation par une seconde personne et verrouillage après validation. Un résultat validé se corrige par rectification motivée qui conserve la version précédente; une demande non validée s’annule avec un motif. Les valeurs critiques restent signalées jusqu’à leur prise en compte nominative. Les factures sont liées aux actes sources (consultation, panel d’analyses), qui ne peuvent être facturés deux fois; les paiements gardent montant, mode, référence et auteur, et une facture s’annule sans être supprimée. Les prescriptions conservent les éventuels motifs de passer outre une alerte allergie, également inscrits au journal.

## Modèle de dossier visé

Chaque patient possède un UUID interne stable et un numéro lisible attribué par la clinique. Le numéro lisible ne doit jamais servir de clé technique ni de preuve d’identité. Avant une création, l’accueil doit vérifier les doublons et confirmer l’identité selon la procédure de la clinique.

Un dossier contient plusieurs visites datées. Les notes cliniques, prescriptions, demandes d’analyse, résultats, factures et paiements doivent être associés au patient, à la visite, au service et à l’auteur. L’historique doit conserver les anciennes versions. Une note signée ou un résultat validé doit être corrigé par un addendum motivé, sans effacer l’original.

Le laboratoire doit séparer la saisie d’un résultat de son approbation. Les paiements doivent être conservés avec montant, devise, reçu et auteur. Toute correction financière doit être traçable et ne doit pas supprimer l’opération d’origine. La plupart de ces règles sont présentes dans le prototype; les fiches de consultation n’ont pas encore d’addendum et le journal n’est pas protégé contre la modification.

## Cible technique avant un pilote

Une mise en service multi-postes devra s’appuyer sur un serveur administré, une base centrale supportant les accès concurrents, un canal TLS validé et un stockage privé pour les documents. L’architecture devra préciser les sauvegardes, la restauration, la continuité en cas de panne et la gestion des mises à jour. SQLite convient au prototype local, pas à une exploitation clinique multi-utilisateur sans évaluation spécialisée.

Les comptes devront être nominatifs et révocables. Les droits devront suivre le moindre privilège et être testés côté serveur. Le journal devra être protégé contre la modification et faire l’objet d’une politique de conservation. Les sauvegardes devront être chiffrées et leur restauration testée. Le chiffrement du disque protège le fichier SQLite au repos lorsque l’ordinateur est éteint, mais ne remplace pas la sécurité d’un service de production.

## Parcours à terminer

- **Accueil :** contrôle d’identité selon la procédure de la clinique, fusion de dossiers en doublon.
- **Médecin :** notes signées avec addendum, diagnostics codés (CIM-10), interactions et doses médicamenteuses à partir d’une base validée.
- **Laboratoire :** étiquettes et suivi des prélèvements, contrôle qualité, connexion éventuelle des automates.
- **Caisse :** clôture de caisse signée, avoirs et remboursements, relevés pour la CMU et les assurances.
- **Exploitation :** copie chiffrée hors site des sauvegardes, exercice de restauration, authentification multifacteur.

## Version patient

Un accès des patients à leurs documents est envisagé, sans être développé. Le plan, avec les conditions légales préalables, figure dans `PLAN-VERSION-PATIENT.md`.

## Conditions avant les données réelles

La clinique doit préciser les règles de confidentialité, la conservation et les obligations de signalement. Il faut ensuite faire réaliser une revue indépendante de sécurité et de conformité, formaliser les responsabilités d’accès, activer le chiffrement du disque et du réseau, configurer des sauvegardes chiffrées et effectuer un exercice de restauration.

Les essais doivent couvrir les rôles autorisés et refusés, les sessions expirées, les doublons, les écritures concurrentes, les interruptions réseau, la traçabilité et la restauration. Aucun dossier réel ne doit être utilisé dans le développement, les démonstrations ou les outils d’assistance.