#  Gestion des dossiers patients

## Objectif
Un dossier patient unique, accessible par identifiant depuis "$PATH"accueil, la caisse, le mLarchitecturedecin et le laboratoire. Chaque service ajoute des  lments dats; les anciennes visites restent consultables et ne sont pas crases.

## Dcisions
- Code local uniquement dans ce dossier; aucune synchronisation Manus "$PATH"est configurNe.
- Cl interne UUID immuable. Numro lisible unique attribu par la clinique; les initiales sont un suffixe indicatif, jamais la cl ni un lment garantissant "$PATH"unicitL.
- Le patient peut avoir plusieurs visites. Notes, prescriptions, ordres "$PATH"analyse, rDsultats, factures et documents sont rattachs  la visite pertinente.
- Rsultat de laboratoire valid non modifiable silencieusement : toute correction conserve version originale, auteur, date et motif.
- Paiement annul par contre-criture documente, pas par suppression. Consultations et changements sensibles audits.
- API authentifie et contrlllles "$PATH"accDs ctttt serveur; "$PATH"interface seule ne protLge pas les donnes.
- Documents dans un stockage priv, rfrencs par cl, jamais par URL publique.

## Architecture logique
1. Interface Web interne, adapte au rlllle.
2. API authentifie, seule couche applicative autorise  modifier la base.
3. PostgreSQL, source de vrit commune.
4. Stockage priv des fichiers.
5. Journal "$PATH"audit append-only et Dvnements de synchronisation.

Un prototype local avec donnes synthtiques ne convient pas encore  une clinique multi-postes. Un pilote rel ncessitera serveur rseau scuris et base centrale, sauvegardes testes et gestion des pannes.

## Parcours
### Accueil
Rechercher "$PATH"abord par numDro, vrifier deux lments "$PATH"identitD, puis ouvrir une visite. En cas de correspondance ambigu, faire vrifier les doublons au lieu de crer un nouveau dossier. "$PATH"accueil gLre identit et arrive; les notes mdicales restent limites par rlllle.

### Caisse
mettre une facture par visite, saisir les lignes et paiements avec montant, devise, reu, auteur et date. Paiement partiel conserv avec solde; correction par annulation traable.

### Mdecin
Consulter "$PATH"historique longitudinal autorisL, puis ajouter notes, diagnostics, prescriptions et demandes de laboratoire. Une note signe est corrige par addendum li  "$PATH"original.

### Laboratoire
Voir les ordres en attente, vLrifier patient et prlvement, saisir valeurs, units et intervalles de rfrence. Le vrificateur approuve; le rsultat valid devient visible dans le dossier. Toute correction conserve sa trace.

### Historique
La recherche par numro affiche les visites par date et les lments de chaque service, selon les droits. La cltttture "$PATH"une visite ne ferme ni ne supprime le dossier patient.

## RDlllles initiaux
Accueil : identit et visites. Caisse : factures et paiements. Mdecin : contenu clinique. Technicien labo : ordres et saisie des rsultats. Vrificateur labo : validation et amendements. Administrateur : comptes, rlllles et catalogues. Auditeur : lecture des traces. Appliquer le moindre privilge; accs "$PATH"urgence rare, justifiD et audit.

##  faire avant toute donne relle
Dterminer pays, rgles de confidentialit et conservation; authentification robuste; chiffrement transit/repos; permissions API dtailles; sauvegardes chiffres et tests de restauration; audit protg; comptes nominatifs; procdure "$PATH"incident et de panne; tests "$PATH"accDds ngatifs, doublons, concurrence et import historique. Ne pas utiliser de donnes patient en dveloppement, dans un dptttt public ou un assistant externe.

## Critres du premier incrment
Crer un patient avec numro unique mme lors de crations simultanes; retrouver son dossier; ouvrir visite sans modifier les prcdentes; saisir et valider une analyse; saisir un paiement partiel; refuser ctttt API les actions hors rlllle; auditer "$PATH"accLs sensible; restaurer une sauvegarde de test.

## Choix  confirmer
Pays et devise, sites, utilisateurs et postes, fonctionnement hors Internet, langues, examens et mdicaments prioritaires, rgles de validation laboratoire, reus et import ventuel de dossiers papier.
