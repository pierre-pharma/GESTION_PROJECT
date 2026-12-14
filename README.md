# GESTION_GITHUB_PROJECT

Pilote les projets GitHub (l'onglet *Projects*) et leurs tickets, pour qu'une IA de développement les tienne
proprement, quels que soient le projet et ses dépôts :

- **un projet** se décrit dans un fichier de configuration (statuts, champs, vues, dépôts liés, README), et
  GitHub s'aligne dessus ;
- **un ticket** s'écrit dans un fichier, est contrôlé (forme de son type, écriture, champs), créé, puis relu
  sur GitHub pour vérifier qu'il y est exactement ;
- **les consignes** de l'IA vivent dans `CLAUDE.md` et deux skills, `tickets` et `projets`
  (`.claude/skills/`).

## Prérequis

- Python 3.11 ou plus. Aucune dépendance à installer.
- GitHub CLI, connecté avec le droit sur les projets :

  ```
  winget install GitHub.cli
  gh auth login --scopes project
  ```

  Un terminal ouvert avant l'installation ne connaît pas `gh` : l'outil le cherche aussi dans
  `C:\Program Files\GitHub CLI\gh.exe`, ou à l'adresse donnée par la variable `GH_PATH`.

## Les commandes

`<projet>` est le nom d'un fichier de `projets/`, sans `.toml`.

| Commande | Effet |
|---|---|
| `python projets.py etat <projet>` | Le projet tel qu'il est sur GitHub : dépôts, champs, vues, automatismes. Lecture seule. |
| `python projets.py appliquer <projet> --essai` | Ce qui changerait sur GitHub. Lecture seule. |
| `python projets.py appliquer <projet>` | Écrit les changements, puis relit le projet pour vérifier qu'il suit sa configuration. |
| `python projets.py ticket brouillons/<sujet>.md --essai` | Contrôle un ticket sans rien créer. |
| `python projets.py ticket brouillons/<sujet>.md` | Crée le ticket, remplit ses champs, puis le relit sur GitHub. |

Toujours `--essai` avant d'écrire.

## Ajouter un projet

1. Copier `projets/exemple.toml` et `projets/exemple.md` sous un nouveau nom (`projets/mon-projet.toml`,
   `projets/mon-projet.md`), puis les adapter : propriétaire, titre, dépôts (un ou plusieurs), champs propres
   au projet, champs obligatoires des tickets, et `readme` vers le nouveau `.md`.
2. Sans `number`, l'outil retrouve le projet par son titre, ou le crée, et donne le numéro à reporter.
3. `appliquer --essai`, puis `appliquer`. Pour un projet qui n'existe pas encore, `--essai` donne le détail
   prévu, d'après ce que GitHub met dans un projet neuf.
4. Finir dans le navigateur (section suivante).

**Les configurations des projets restent sur le poste** : git ignore `projets/`, sauf l'exemple. Le dépôt
ne publie ni organisation, ni dépôt, ni projet réels.

## Ce qui se règle dans le navigateur

L'API de GitHub ne permet pas de régler :

- le regroupement, le tri et les colonnes d'une vue (*Group by*, *Sort by*, *Column by*) ;
- les champs de dates d'une frise : vue Planning, *Date fields*, puis Début et Date cible ;
- les automatismes (menu *Workflows* du projet) : le statut posé à l'ajout d'un ticket, à la liaison d'une
  pull request, à la fermeture ; l'ajout automatique des tickets d'un dépôt ; l'archivage automatique.

## Un ticket

Un fichier Markdown dans `brouillons/` (non suivi par git), précédé d'un en-tête TOML entre deux lignes
`+++` : projet, dépôt (absent : une tâche du projet, sans dépôt), type (`Bug`, `Feature`, `Task`), titre,
parent éventuel (`parent = 12`, ou `parent = "mon-api#12"` s'il est dans un autre dépôt du projet), et les
champs. La skill `tickets` décrit la forme complète, avec un exemple.

Le texte a deux parties, séparées par un trait : une explication simple et visuelle pour les personnes (un
résumé dans un encadré de couleur, du gras, des phrases courtes), puis « Pour le développement », détaillée, pour
l'assistant qui code (où regarder, quoi faire, quoi respecter, comment vérifier), écrite après lecture du code.
Un sujet qui touche plusieurs dépôts fait un seul ticket. Aucun ticket n'est créé sans avoir été montré.

Le contrôle refuse un ticket :

- dont l'en-tête est incomplet ou mal formé, ou dont le dépôt n'est pas lié au projet ;
- dont le titre fait moins de 10 ou plus de 90 caractères, commence par une minuscule (sauf une citation),
  finit par un point ou porte son type ;
- qui ne s'ouvre pas sur un résumé (`> [!WARNING]`, puis `> **En bref :** …`) de la couleur attendue ; pour un
  bug, sans son environnement ni son impact ;
- dont les sections ne sont pas celles de son type, dans l'ordre, sans section obligatoire vide ; dont les
  critères d'acceptation (ou « Fait quand ») ne sont pas des cases à cocher ;
- dont la partie « Pour le développement » manque (sauf pour une tâche sans dépôt), n'est pas précédée d'un
  trait, est incomplète, ou ne demande pas de respecter la façon de coder du dépôt, avec ses conventions
  précises ;
- qui contient un tiret cadratin, « e-mail » ou « ... » (hors code), une adresse email (hors exemples
  neutres), un numéro de téléphone, ou une clé ou un jeton de forme connue ;
- dont un champ obligatoire manque (`[tickets] required_fields`), dont une valeur n'existe pas dans le
  projet, ou dont une date ne s'écrit pas `AAAA-MM-JJ`.

Avant de créer, l'outil vérifie que les champs du projet sur GitHub suivent sa configuration, et résout tout
ce qu'il lit (dépôt, type, parent) : un ticket qui ne peut pas être créé en entier n'est pas créé du tout.
Après, il le relit et signale tout écart. Si GitHub refuse une écriture alors que le ticket existe déjà, l'outil
donne son adresse et ce qui lui manque : le compléter sur GitHub, sans relancer la commande.

Dans une organisation, l'issue reçoit son type GitHub (`Bug`, `Feature`, `Task`). Un compte personnel n'a pas
de types : l'issue est créée sans type, mais suit toujours la forme du sien.

## La configuration

Un fichier `projets/<nom>.toml` par projet. Les clés sont en anglais, les valeurs en français.

| Clé | Rôle |
|---|---|
| `owner` | Organisation ou compte propriétaire du projet. |
| `number` | Numéro du projet. Absent : le projet est retrouvé par son titre, ou créé. |
| `title`, `description` | Titre et description courte. |
| `readme` | Fichier Markdown du README du projet, à côté du `.toml`. |
| `[[repositories]]` | Un dépôt à lier : `name`. Autant de blocs que de dépôts ; un ticket ne naît que dans l'un d'eux. |
| `[[fields]]` | Un champ : `name` ; `type` parmi `SINGLE_SELECT`, `MULTI_SELECT`, `TEXT`, `NUMBER`, `DATE` ; pour un choix, `options` (`name`, `color`, `description`). Couleurs : `GRAY`, `BLUE`, `GREEN`, `YELLOW`, `ORANGE`, `RED`, `PINK`, `PURPLE`. |
| `[[views]]` | Une vue : `name` ; `layout` parmi `BOARD` (kanban), `TABLE`, `ROADMAP` (frise) ; `fields`, les champs visibles (pas sur une frise) ; `filter`. Sans `fields` ni `filter`, ceux de GitHub restent tels quels. |
| `[tickets]` | `required_fields` : les champs qu'un ticket doit remplir. |
| `replaces` | Sur une option, un champ ou une vue : l'ancien nom à reprendre. Sert à renommer ce que GitHub crée avec un projet neuf (Todo, In Progress, Done, View 1). |

## Les règles de l'outil

- **Rien ne se supprime.** Un dépôt lié, un champ, une option ou une vue présents sur GitHub mais absents de la
  configuration sont gardés, et signalés en « Remarque ».
- **Une option garde son identifiant.** Renommée, elle garde les valeurs des tâches et les automatismes qui la
  visent. Une option envoyée sans identifiant serait une option neuve, et l'ancienne disparaîtrait avec ses
  valeurs.
- **Un champ dont le type diffère arrête l'outil** : c'est à trancher à la main.
- **Ce que la configuration ne dit pas reste tel quel** : sans `readme`, le README du projet n'est pas touché.

## Vérifier

- `python -m unittest` : les tests, sans appel à GitHub.
- Sur un projet à jour, `appliquer --essai` répond « Le projet correspond déjà à sa configuration. »

## Arborescence

```
projets.py               la commande
outils/configuration.py  lecture et contrôle des fichiers .toml
outils/github.py         lecture et écritures, par gh
outils/plan.py           les écarts entre GitHub et la configuration
outils/application.py    l'exécution d'un plan
outils/tickets.py        lecture et contrôle d'un ticket
outils/publication.py    création d'un ticket, puis relecture
projets/                 une configuration et un README par projet (seul l'exemple est suivi par git)
.claude/skills/          les consignes de l'IA : tickets, projets
tests/
```
