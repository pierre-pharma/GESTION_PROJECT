## Mon application

Suivi du développement de Mon application :

- l'API : mon-api ;
- le site web : mon-site.

### Statuts

| Statut | Signification |
|---|---|
| Backlog | Idée ou demande notée, pas encore planifiée |
| À faire | Planifié, prêt à être pris |
| En cours | En développement |
| À recetter | Livré sur l'environnement de test, à vérifier avant la mise en production |
| Terminé | En production, ou clos |

Les automatismes du projet (menu Workflows) mettent le statut à jour à l'ajout d'un ticket, quand une pull request y est liée, à la fusion et à la fermeture.

### Champs

- **Priorité** : Urgente (bloque la production ou les utilisateurs), Haute, Normale, Basse.
- **Taille** : de XS (moins d'une heure) à XL (plus d'une semaine : à découper en sous-tickets).
- **Domaine** : partie fonctionnelle de l'application.
- **Parties** : dépôts à modifier, utile quand un ticket en touche plusieurs.
- **Début** et **Date cible** : alimentent la vue Planning.

### Vues

- **Tableau** : toutes les tâches, par statut.
- **Liste** : toutes les tâches avec leurs champs, pour trier et filtrer.
- **Mes tâches** : les tâches qui me sont assignées.
- **Planning** : les tâches datées, sur une frise.

### Règles

1. Un ticket a un type (Bug, Feature ou Task), suit la forme de ce type, et ses champs Status, Priorité et Taille sont remplis. Seule une tâche du projet sans dépôt n'affiche pas de type.
2. Un sujet fait un seul ticket, même s'il touche plusieurs dépôts : le champ Parties les liste. Seul un ticket XL se découpe en sous-tickets.
3. Une pull request cite ses tickets : `Closes #12` dans le même dépôt, `Closes mon-organisation/mon-api#12` depuis un autre. Ils se ferment à la fusion dans la branche par défaut.
4. Quand un ticket demande plusieurs pull requests, seule la dernière à livrer écrit `Closes` ; les autres écrivent `Refs`, sans quoi la première fusionnée le fermerait.
