# Plan — version patient (portail patient)

**Statut : proposition.** Rien n’est développé. Aucune donnée de patient réel ne doit passer par un portail avant que les conditions de la section 2 soient remplies et que la revue de sécurité (étape 4) soit faite.

## 1. Ce que le patient pourra faire

| Phase | Pour le patient | Déjà fait ? |
| --- | --- | --- |
| **0. Messages** | Recevoir par WhatsApp, SMS ou e-mail « vos résultats sont disponibles », un rappel de contrôle ou une confirmation de paiement, sans aucun contenu médical | **Oui** (bouton « Contacter le patient ») |
| **1. Pilote « documents »** | Sur son téléphone : ses reçus et paiements, ses rendez-vous, et ses **résultats d’analyses validés et libérés par un médecin**, en PDF identique à la fiche imprimée | Non |
| **2. Services** | Demander un rendez-vous ou le renouvellement d’une ordonnance, payer par Mobile Money | Non |
| **3. Échanges** | Messagerie sécurisée avec la clinique (réponse par un agent identifié) | Non |

**Jamais dans le portail** : les notes de consultation, les résultats non validés, les données d’un autre membre de la famille sans délégation écrite.

Les patients sans smartphone ne sont pas oubliés. Les appels, les SMS et le retrait des résultats au guichet restent possibles.

## 2. Conditions préalables (cadre légal et organisation)

Le cadre est la **loi n° 2013-450 du 19 juin 2013** sur la protection des données à caractère personnel, contrôlée par l’**ARTCI**. Les points ci-dessous viennent d’une lecture secondaire de la loi (voir *Sources*). **Ils doivent être confirmés par un juriste ou directement auprès de l’ARTCI** avant tout engagement.

| Obligation | Ce que cela veut dire pour la clinique | Responsable |
| --- | --- | --- |
| **Données sensibles** | Les données de santé sont des données sensibles (art. 1). Leur traitement est interdit sauf exceptions prévues par la loi. Il faut obtenir de l’ARTCI la procédure exacte pour un portail : déclaration ou autorisation. | Direction de la clinique |
| **Formalité auprès de l’ARTCI** | Déclarer le traitement à l’ARTCI (art. 5), ou désigner un correspondant à la protection des données notifié à l’ARTCI (art. 5-6). Une autorisation préalable est exigée dans certains cas (art. 7). | Direction + correspondant |
| **Hébergement** | Héberger de préférence **en Côte d’Ivoire**. Un hébergement à l’étranger impose un niveau de protection au moins équivalent **et une autorisation préalable de l’ARTCI** (art. 26, décret 2015-79). | Direction |
| **Information et consentement** | Informer le patient (art. 28) : finalité, données concernées, durée de conservation, droits. Recueillir un **consentement écrit** à l’accès en ligne, révocable à tout moment. | Accueil |
| **Hébergeur = sous-traitant** | Signer un contrat qui impose la confidentialité, la sécurité, la localisation des données et la restitution en fin de contrat. | Direction |
| **Secret médical** | Recueillir l’avis du médecin responsable (et au besoin de l’Ordre des médecins) sur la mise en ligne des résultats, notamment pour le VIH, la grossesse et les mineurs. | Médecin responsable |
| **Incidents** | La loi ne semble pas imposer de notifier une fuite à l’ARTCI. Il faut quand même une procédure interne : qui décide, qui prévient les patients, sous quel délai. | Correspondant |
| **Sanctions** | L’ARTCI peut avertir, suspendre ou interdire un traitement et infliger des sanctions financières, et la loi prévoit des sanctions pénales (art. 49 et suivants). | — |

## 3. Architecture proposée

```
 Clinique (réseau local, jamais exposé à Internet)          Hébergeur en Côte d’Ivoire
 ┌───────────────────────────────┐   envoi chiffré     ┌──────────────────────────────┐
 │ Application actuelle (SQLite) │ ── sortant, signé ─▶│ Portail patient (HTTPS)      │◀── téléphone
 │ • « Publier au portail »      │   seulement ce qui  │ • copie minimale des docs    │    du patient
 │ • consentement, activation    │   est publié        │ • comptes patients, journal  │    (navigateur)
 └───────────────────────────────┘                     └──────────────────────────────┘
```

- **La base de la clinique ne s’ouvre jamais à Internet.** C’est le serveur de la clinique qui envoie au portail (connexion sortante). Le portail ne peut rien lire dans la clinique.
- **Minimisation.** Le portail ne contient que ce qui a été publié : PDF de résultats, reçus, rendez-vous, nom et numéro de téléphone. Le dossier médical complet n’y est jamais.
- **Publication explicite.** Un résultat n’est publié que s’il est **validé par le biologiste puis libéré par un médecin ou un infirmier**. Une **valeur critique n’est jamais publiée avant que le patient ait été appelé**. La libération est tracée au journal d’audit.
- **Application Web installable (PWA).** Le portail s’ouvre dans le navigateur du téléphone et s’installe sur l’écran d’accueil, sans passer par un magasin d’applications. Il doit rester léger pour la 3G et marcher sur Android d’entrée de gamme.
- **Technique.** Un service séparé de l’application actuelle, derrière un serveur Web éprouvé (Caddy ou nginx, certificat Let’s Encrypt), avec PostgreSQL et des fichiers PDF chiffrés au repos. Les sauvegardes sont chiffrées et leur restauration testée.

## 4. Identité et accès du patient

1. **Activation à l’accueil uniquement.** L’agent vérifie une pièce d’identité (CNI, carte CMU), fait signer le consentement et confirme le numéro de téléphone par un code SMS. Il imprime ensuite un **code d’activation à usage unique**, valable 72 h.
2. **Connexion** avec le numéro de téléphone et un code personnel choisi par le patient. Un nouvel appareil doit être confirmé par code SMS.
3. **Anti-intrusion** : blocage temporaire après 5 essais, sessions courtes, déconnexion à distance.
4. **Mineurs** : le compte est ouvert par le parent ou le tuteur et rattaché par l’accueil. L’âge à partir duquel l’adolescent a son propre accès confidentiel est à décider par la clinique.
5. **Délégation** à un proche seulement avec un consentement écrit, révocable à l’accueil.
6. **Perte du téléphone** : l’accueil révoque l’accès en un clic.
7. **Transparence** : le patient voit la liste des accès à son espace (date, appareil).

## 5. Exigences de sécurité (testées avant ouverture)

- HTTPS obligatoire avec en-têtes de sécurité stricts (CSP, HSTS). Aucune donnée de santé dans les adresses, les notifications ou les messages.
- Limitation de débit et blocage sur la connexion et l’activation. Codes d’activation aléatoires, à usage unique et expirants.
- Chaque requête vérifie que le document demandé appartient bien au patient connecté. Des essais automatiques couvrent aussi l’accès au document d’un autre patient.
- Journal d’audit des accès patients, protégé contre la modification.
- Mises à jour de sécurité mensuelles et surveillance de disponibilité.
- **Revue de sécurité indépendante et test d’intrusion** avant toute donnée réelle.

## 6. Étapes et calendrier indicatif

| Étape | Contenu | Durée indicative | Données |
| --- | --- | --- | --- |
| 1. Cadrage | Décisions de la section 8, budget, avis médical | 2 semaines | — |
| 2. Démarches | ARTCI, choix et contrat de l’hébergeur, correspondant | 1 à 3 mois, en parallèle de l’étape 3 | — |
| 3. Prototype d’essai | Portail et publication côté clinique, version « Essai » avec patients fictifs comme aujourd’hui | 3 à 4 semaines | Fictives |
| 4. Vérification | Revue de sécurité, test d’intrusion, essais avec des personnes jouant des patients fictifs | 2 à 3 semaines | Fictives |
| 5. Pilote | 30 à 50 patients volontaires, phase 1 seulement | 2 mois | Réelles, si les étapes 2 et 4 sont validées |
| 6. Bilan | Retours des patients et des agents, incidents, décision d’ouverture plus large | 2 semaines | — |

## 7. Coûts à prévoir (à chiffrer par devis)

- **Hébergement** sécurisé en Côte d’Ivoire, avec sauvegardes : abonnement mensuel.
- **Nom de domaine** : abonnement annuel. Le certificat HTTPS est gratuit (Let’s Encrypt).
- **SMS** de confirmation via un agrégateur, payés au message (activation et nouvel appareil seulement).
- **Revue de sécurité** par un prestataire indépendant : souvent le poste le plus important, mais indispensable.
- **Accompagnement juridique** pour le dossier ARTCI.
- **Temps de l’accueil** pour les activations : environ 3 à 5 minutes par patient.

## 8. Décisions attendues de la clinique

- [ ] Qui est responsable du traitement, et qui est le correspondant à la protection des données ?
- [ ] Quels documents publier en phase 1 ? Lesquels exclure (VIH, grossesse…) ?
- [ ] Qui libère les résultats : le médecin seulement, ou aussi l’infirmier ?
- [ ] Âge de l’accès autonome des adolescents.
- [ ] Hébergeur et budget.
- [ ] Durée de conservation des documents sur le portail (par exemple 12 mois, puis retrait).

## 9. Travail prévu dans le code (étape 3, données fictives)

- **Application actuelle** :
  - bouton « Libérer au portail » sur un résultat validé, interdit tant qu’une valeur critique n’a pas été prise en compte et que le patient n’a pas été appelé ;
  - consentement et activation à l’accueil ;
  - file d’envoi signée ;
  - journal d’audit.
- **Nouveau dossier `portail/`** :
  - service séparé : activation, connexion, liste des documents, PDF, journal des accès ;
  - interface mobile en français ;
  - mode essai avec patients fictifs.
- **Essais automatiques** :
  - cloisonnement entre patients ;
  - activation expirée ;
  - blocage après échecs ;
  - aucune donnée sensible dans les adresses ;
  - envoi refusé sans signature valide.

## Sources

- Loi n° 2013-450 du 19 juin 2013, texte publié au Journal officiel : [copie PDF](https://cms21.anac.ci/uploads/748534/LOI_2013-450.pdf).
- Synthèse de la loi par DLA Piper (articles 1, 5-7, 13, 26, 28, 49) : [dlapiperdataprotection.com](https://www.dlapiperdataprotection.com/?c=CI&t=law). Source secondaire, à vérifier sur le texte officiel.
- Communiqué de l’ARTCI sur la déclaration ou l’autorisation préalable : [cio-mag.com](https://cio-mag.com/cote-divoire-artci-le-traitement-des-donnees-personnelles-desormais-soumis-a-une-autorisation-prealable).
