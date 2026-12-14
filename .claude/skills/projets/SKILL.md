---
name: projets
description: Créer ou modifier un projet GitHub (statuts, champs, options, vues, dépôts liés, README) à partir de sa configuration dans projets/, puis vérifier qu'il la suit, avec « python projets.py etat », « appliquer --essai » et « appliquer ». À charger pour créer un projet, ajouter ou renommer un champ, une option, une vue ou un statut, lier un dépôt, ou contrôler un projet existant.
---

# Projets

**La configuration fait foi, GitHub la suit.** Un projet se modifie dans `projets/<nom>.toml` (et son README
dans `projets/<nom>.md`), jamais par des appels à la main : sans quoi la configuration ment, et le contrôle des
tickets avec elle.

**Les configurations restent sur le poste.** Git ignore `projets/`, sauf l'exemple : ne jamais forcer l'ajout
d'un projet réel, ni écrire le nom d'une organisation, d'un dépôt ou d'un projet réels dans un fichier suivi.

## Créer un projet

1. Demander à la personne : le propriétaire (organisation), le titre, les dépôts à lier (un ou plusieurs).
   Ne rien inventer.
2. Copier `projets/exemple.toml` et `projets/exemple.md` sous le nouveau nom, puis adapter : `owner`,
   `title`, `description`, `readme`, un `[[repositories]]` par dépôt, les champs propres au projet (Domaine,
   Parties dans l'exemple), `[tickets] required_fields`, le README.
3. `python projets.py appliquer <nom> --essai`, montrer le plan à la personne. Tant que le projet n'existe pas,
   c'est une prévision, d'après ce que GitHub met dans un projet neuf.
4. Sur son accord : `python projets.py appliquer <nom>`. L'outil crée le projet (ou le retrouve par son titre),
   l'aligne, le relit, et donne le numéro : l'écrire en `number` dans le `.toml`.
5. Lui donner les réglages à faire dans le navigateur (plus bas).

## Modifier un projet

1. Modifier le `.toml` ou le `.md`.
2. `python projets.py appliquer <nom> --essai`, montrer le plan.
3. Sur accord : `python projets.py appliquer <nom>`. La sortie doit finir par « Relu sur GitHub : le projet
   correspond à sa configuration. »

Pour un simple contrôle : `python projets.py etat <nom>` (ce qui est sur GitHub) et `appliquer <nom> --essai`
(les écarts). Sur un projet à jour, `--essai` répond « Le projet correspond déjà à sa configuration. »

## Les règles de l'outil

- **Rien ne se supprime.** Un champ, une option, une vue ou un dépôt lié absents de la configuration sont
  gardés et signalés en « Remarque ». Une suppression se fait par la personne, dans le navigateur.
- **Renommer, c'est `replaces`** : `{ name = "À faire", …, replaces = "Todo" }`. L'option garde son
  identifiant, donc les valeurs des tâches et les automatismes qui la visent. Changer simplement le nom
  créerait une option neuve et vide à côté de l'ancienne, qui garderait les tâches.
- **Un champ dont le type change arrête l'outil** : c'est à trancher avec la personne.
- Le champ `Status` existe dans tout projet : le décrire dans `[[fields]]` règle ses options.

## Écrire une option

- Un nom court, en français, lisible sur une carte (« En cours », « Haute »).
- Une description qui dit quand la choisir (« Bloque la production ou les utilisateurs : à traiter tout de
  suite ») : c'est elle qui guide le choix des champs d'un ticket (skill `tickets`).
- Des couleurs qui portent un sens, et le même dans tous les projets : `RED` pour l'urgent ou le trop gros,
  `GREEN` pour le terminé, `GRAY` pour le neutre ou le bas de liste.

## Ce qui se règle dans le navigateur

L'API ne le permet pas ; le dire à la personne, avec le chemin :

- le regroupement, le tri et les colonnes d'une vue (*Group by*, *Sort by*, *Column by*) ;
- les champs de dates d'une frise (vue Planning, *Date fields*) ;
- les automatismes (menu *Workflows*) : statut posé à l'ajout, à la liaison d'une pull request, à la
  fermeture ; ajout automatique des tickets d'un dépôt ; archivage automatique ;
- la suppression d'un champ, d'une option ou d'une vue.
