# Guide d’utilisation — version d’essai

Ce guide s’adresse aux personnes qui testent l’application du **Centre Médical N’Dotré** : accueil, infirmiers, médecins, laboratoire, caisse et administration. Il ne demande aucune connaissance en informatique.

> **Données fictives uniquement.** La version d’essai contient des patients inventés. N’y saisissez jamais le nom, le téléphone ou les résultats d’un vrai patient, même « pour voir ». Les données d’essai sont effacées et recréées à chaque lancement.

---

## 0. Le plus simple : essayer en ligne, sans rien installer

Si l’on vous a envoyé un **lien du site d’essai**, ouvrez-le dans votre navigateur (Chrome, Edge, Firefox ou Safari récents, sur ordinateur ou téléphone) et passez directement à la **section 3**.

**Lien en `https://…vercel.app`** : l’application tourne entièrement dans votre navigateur.

- Un écran « Préparation de la version d’essai… » s’affiche d’abord : **jusqu’à une minute** la première fois (environ 10 Mo à télécharger), quelques secondes ensuite.
- Vos patients fictifs **ne sont qu’à vous** : les autres testeurs ne les voient pas, et rien n’est envoyé à un serveur.
- **Recharger la page efface tout** et recrée les patients fictifs de départ. Le badge en haut indique « Dans ce navigateur ».
- Pour imprimer une fiche, une ordonnance ou un reçu, **autorisez les fenêtres surgissantes** pour ce site si le navigateur le demande.
- L’administration fonctionne entièrement (scénario G), puisque personne d’autre n’est concerné.

**Lien en `https://…onrender.com`** : l’application tourne sur un serveur partagé.

- La première ouverture peut prendre **jusqu’à une minute** : le site gratuit se met en veille quand personne ne l’utilise.
- Le site est **partagé entre tous les testeurs** : vous voyez les patients fictifs créés par les autres. À chaque réveil du site, tout repart de zéro.
- Si un **code d’accès** est demandé, il vous a été donné avec le lien.
- En ligne, l’**administration est en lecture seule** : les comptes, les tarifs et les sauvegardes ne se modifient pas.

Les sections 1 et 2 ne servent que pour installer la version d’essai sur votre propre ordinateur.

## 1. Installer (une seule fois, 5 minutes)

1. **Installer Python** (gratuit), version 3.10 ou plus récente :
   - **Windows** : [python.org/downloads/windows](https://www.python.org/downloads/windows/). Pendant l’installation, **cochez « Add python.exe to PATH »**.
   - **macOS** : [python.org/downloads/macos](https://www.python.org/downloads/macos/).
   - **Linux** : Python est déjà installé en général (sinon `sudo apt install python3`).
2. **Télécharger l’application** : ouvrez [github.com/nikaisedoua-source/gestion-clinique](https://github.com/nikaisedoua-source/gestion-clinique), bouton vert **Code** → **Download ZIP**, puis décompressez le fichier (double-clic).

## 2. Lancer la version d’essai

Dans le dossier décompressé, double-cliquez sur :

| Système | Fichier à ouvrir |
| --- | --- |
| Windows | **`Essai.bat`** (si Windows affiche « Windows a protégé votre ordinateur » : *Informations complémentaires* → *Exécuter quand même*) |
| macOS | **`Essai.command`** (la première fois : clic droit → *Ouvrir* → *Ouvrir*) |
| Linux | **`essai.sh`** (ou, dans un terminal : `./essai.sh`) |

Une fenêtre noire s’ouvre (c’est le serveur : **ne la fermez pas** pendant l’essai), puis le navigateur affiche l’application à l’adresse `http://127.0.0.1:8766`. Si le navigateur ne s’ouvre pas, tapez cette adresse vous-même.

Pour arrêter : fermez la fenêtre noire. Au prochain lancement, tout repart de zéro.

## 3. Se connecter : un clic, sans mot de passe

L’écran **« Choisissez un profil »** propose un bouton par métier. Cliquez sur le vôtre : vous entrez directement avec les droits de ce métier.

| Profil | Ce qu’il peut faire |
| --- | --- |
| **Accueil** | Créer et retrouver les patients, ouvrir les visites, contacter le patient |
| **Infirmier** | Constantes, fiche de consultation, allergies, ordonnance, demande d’analyses |
| **Médecin** | Comme l’infirmier, avec la prise en compte des valeurs critiques |
| **Technicien labo** | Saisir les résultats d’analyses |
| **Biologiste** | Valider les résultats saisis par le technicien (double contrôle) |
| **Caisse** | Factures, prise en charge CMU, paiements Mobile Money, reçus |
| **Administration** | Comptes, tarifs, coordonnées de la clinique, sauvegardes, journal d’audit |

Pour essayer un autre métier : bouton **« Changer de profil »** en haut à droite. Chaque profil ne voit que les boutons de son métier : c’est voulu.

## 4. Les patients fictifs déjà présents

| Patient | Situation préparée | Idéal pour tester |
| --- | --- | --- |
| **Koné Awa Démo**, 29 ans | Paludisme, **allergique aux pénicillines**, analyses validées, ordonnance, facture avec acompte de 2 000 F (Orange Money) | Alerte allergie, reçu, paiement du reste, contact WhatsApp |
| **Essai Yao**, 3 ans, 12 kg | Fièvre à 40,1 °C, **hémoglobine critique à 5,9 g/dl** | Tri *Urgent* en tête du tableau, valeur critique, dose enfant |
| **Exemple Fatou** | Bilan prénatal **en attente au laboratoire**, préfère l’e-mail | Saisie et validation au labo, contact par e-mail |
| **Essai Kouassi** | Simplement en salle d’attente | Fiche de consultation complète |

## 5. Scénarios d’essai (10 à 15 minutes chacun)

### A. Accueil — nouveau patient
1. Profil **Accueil** → **+ Nouveau patient**.
2. Retapez un patient existant (ex. *Awa Koné*, née le 02/03/1997) : l’application signale le **doublon possible**.
3. Créez un patient inventé, choisissez son **contact préféré** (WhatsApp, SMS, appel, e-mail) puis **ouvrez une visite** : il apparaît sur le tableau *Aujourd’hui*.

### B. Infirmier / médecin — sécurité de l’ordonnance
1. Profil **Infirmier** ou **Médecin** → ouvrez **Koné Awa**. Le bandeau rouge rappelle l’allergie.
2. **Ordonnance** → ajoutez **Augmentin** : l’enregistrement est **bloqué** (Augmentin contient de l’amoxicilline, une pénicilline). Notez qu’un nom commercial est bien reconnu.
3. Ouvrez **Essai Yao** (3 ans) → **Ordonnance** → *Paracétamol sirop* : la dose conseillée pour 12 kg s’affiche sous la ligne. Essayez une dose trop forte (ex. *20 ml × 4/jour*) : **blocage pour surdosage**. Il ne se contourne qu’avec un motif, inscrit au journal.

### C. Tableau du jour et valeur critique
1. Onglet **Aujourd’hui** : Yao est **en tête, étiqueté Urgent**, même s’il est arrivé après d’autres patients.
2. Ouvrez Yao : le résultat critique (Hb 5,9) est en rouge. Cliquez **« Prendre en compte »** et indiquez l’action : votre nom et l’heure sont enregistrés, l’alerte disparaît du tableau.

### D. Laboratoire — double contrôle
1. Profil **Technicien labo** → liste des demandes → **Exemple Fatou (bilan prénatal)** → saisissez des valeurs. Les valeurs anormales sont marquées ↑ ↓ et les critiques ‼ pendant la saisie.
2. Le technicien n’a pas de bouton **Valider** : la validation revient au biologiste, et jamais à la personne qui a saisi.
3. **Changer de profil** → **Biologiste** → **Valider (biologiste)**. Imprimez la **fiche de résultats**.
4. Un résultat validé ne s’efface pas : en biologiste, essayez **Rectifier** (un motif est demandé, l’ancienne valeur reste visible).

### E. Caisse — reçu
1. Profil **Caisse** → **Koné Awa** : la facture montre la part CMU (70 %), la part patient et l’acompte déjà versé.
2. Encaissez le reste en **Wave** ou **MTN MoMo** avec une référence inventée.
3. Imprimez le **reçu** : cachet *PAYÉ*, montant en lettres, détail des paiements, nom de la caissière.
4. Essayez d’**annuler** une facture : un motif est obligatoire, la facture reste visible avec le cachet *ANNULÉ*.

### F. Contacter le patient (WhatsApp, SMS, appel, e-mail)
1. Dans un dossier, bouton **« Contacter le patient »**.
2. Choisissez un message : *Résultats disponibles*, *Rappel de contrôle* (avec la date), *Paiement reçu* ou *Message libre*. Le texte reste modifiable.
3. Cliquez le canal : **WhatsApp** ouvre WhatsApp (Web ou application) avec le message prêt, **SMS** et **Appeler** ouvrent le téléphone (sur un smartphone ou un PC relié au téléphone), **E-mail** ouvre la messagerie. Le canal préféré du patient est mis en avant.
4. Le message **n’est jamais envoyé automatiquement** : c’est vous qui appuyez sur *Envoyer* dans WhatsApp ou la messagerie. Chaque contact est inscrit au journal d’audit (qui, quand, quel canal).
5. **Règle de confidentialité** : ne mettez ni résultat ni diagnostic dans un message. WhatsApp, SMS et e-mail ne sont pas des canaux sécurisés pour des données de santé. Les modèles invitent le patient à venir ou à appeler.
6. Si le patient a choisi **« Refuse d’être contacté »**, tous les boutons sont désactivés.

Les numéros ivoiriens à 10 chiffres reçoivent automatiquement l’indicatif **+225**. Les patients fictifs ont des numéros en `00 00 00 00 0x` qui n’appartiennent à personne : WhatsApp indiquera que le numéro n’existe pas, c’est normal.

### G. Administration
*Sur le site en `…onrender.com`, seule l’étape 1 est possible (administration en lecture seule). Sur le site en `…vercel.app`, tout fonctionne mais la sauvegarde reste dans l’onglet.*

1. Profil **Administration** → **Journal d’audit** : retrouvez les actions des scénarios précédents (alerte contournée, contact patient, validation…).
2. Modifiez un **tarif**, puis vérifiez qu’il apparaît sur une nouvelle facture.
3. Lancez une sauvegarde avec **Sauvegarder maintenant**.

## 6. Signaler un problème ou une idée

Pour chaque remarque, notez :
- le **profil** utilisé et le **patient** concerné ;
- ce que vous avez **fait**, ce que vous **attendiez**, ce qui s’est **passé** ;
- une **capture d’écran** si possible (sans données réelles).

Envoyez-la sur [github.com/nikaisedoua-source/gestion-clinique/issues](https://github.com/nikaisedoua-source/gestion-clinique/issues) (*New issue*, compte GitHub gratuit) ou directement à la personne qui vous a invité à tester.

## 7. Questions fréquentes

- **La page ne s’ouvre pas** : la fenêtre noire est-elle toujours ouverte ? Sinon relancez `Essai`. Si elle affiche une erreur « port déjà utilisé », une autre version d’essai tourne déjà : fermez-la.
- **« Python n’est pas installé »** : reprenez l’étape 1 (sous Windows, cochez bien *Add python.exe to PATH*).
- **J’ai perdu mes saisies** : normal, la version d’essai repart de zéro à chaque lancement.
- **Plusieurs testeurs en même temps** : chacun lance sa propre version d’essai sur son ordinateur. Les données ne sont pas partagées entre ordinateurs.
- **Et la vraie version ?** Elle se lance avec `Lancer` (et non `Essai`), demande un mot de passe personnel par agent et garde les données. Elle n’est pas encore autorisée pour de vrais patients (voir *Limites* dans le [README](README.md)).
