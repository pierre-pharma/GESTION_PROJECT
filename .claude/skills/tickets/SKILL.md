---
name: tickets
description: Écrire et créer un ticket GitHub dans un projet décrit dans projets/ (bug, évolution, tâche technique, ou tâche sans dépôt), soit la forme du fichier, les sections de chaque type, les règles d'écriture, le choix des champs, le découpage en sous-tickets, le contrôle par « python projets.py ticket --essai », puis la création et la relecture sur GitHub. À charger avant d'écrire, de créer ou de reformuler un ticket.
---

# Tickets

Un ticket se lit sans contexte : la personne qui le prend dans un mois comprend le besoin, sait quoi faire,
et sait quand c'est fini.

## Quand créer

- **Sur demande explicite seulement.** « Crée un ticket pour… » vaut accord pour CE ticket. Une idée lancée
  en passant, ou « faudra penser à… » : proposer le ticket (titre, type, dépôt), ne pas le créer.
- **Plusieurs tickets d'un coup** : montrer d'abord la liste (titre, type, dépôt, priorité), créer ensuite.
- **Chercher le doublon avant d'écrire** :
  `gh issue list -R <propriétaire>/<dépôt> --state all --search "<mots clés>"`. S'il existe, le dire et
  proposer de le compléter plutôt que d'en créer un second.

## Le fichier

Un ticket s'écrit dans `brouillons/<sujet>.md` (dossier non suivi par git), en Markdown précédé d'un en-tête
TOML entre deux lignes `+++` :

```
+++
project = "mon-projet"
repository = "mon-site"
type = "Bug"
title = "Le tri par date des commandes ignore l'année"

[fields]
"Status" = "À faire"
"Priorité" = "Haute"
"Taille" = "S"
+++

## Ce qui se passe
…
```

| Clé | Rôle |
|---|---|
| `project` | Le nom du fichier de `projets/`, sans `.toml`. |
| `repository` | Le dépôt où naît l'issue, parmi ceux du projet. **Absent : une tâche du projet, sans dépôt** (pour une idée pas encore rattachée à un dépôt ; GitHub ne lui donne alors pas de type). |
| `type` | `Bug`, `Feature` (évolution) ou `Task` (tâche technique). Dans un compte personnel, GitHub n'a pas de types : l'issue naît sans type, mais suit la forme du sien. |
| `title` | Le titre (règles plus bas). |
| `parent` | Le ticket parent : son numéro s'il est dans le même dépôt (`parent = 12`), avec son dépôt s'il est dans un autre dépôt du projet (`parent = "mon-api#12"`). Facultatif. |
| `[fields]` | Les champs du projet. **Le nom d'un champ s'écrit entre guillemets** (`"Priorité"`) : TOML refuse les accents et les espaces sans eux. Une date s'écrit `2026-12-18`. |

## Les sections de chaque type

Chaque section s'écrit `## Nom`, dans cet ordre, sans texte avant la première. Une sous-partie s'écrit
`### Nom`. Une section obligatoire n'est jamais vide.

**Bug**

| Section | Obligatoire | Contenu |
|---|---|---|
| Ce qui se passe | oui | Le constat, factuel, avec le message d'erreur exact. |
| Étapes pour reproduire | oui | Une liste numérotée, depuis un état connu (« Se connecter en administrateur »). |
| Résultat attendu | oui | Ce qui devrait se passer. |
| Environnement | oui | Prod, Dev ou Local, puis l'impact : bloquant (impossible de continuer), gênant (un contournement existe) ou mineur (affichage, confort). |
| Références | non | Écran, adresse de la page, identifiants des enregistrements concernés. |
| Journaux | non | Extrait de console ou de journal, dans un bloc de code. |

**Feature** (évolution)

| Section | Obligatoire | Contenu |
|---|---|---|
| Besoin | oui | Le problème à résoudre, pour qui, et pourquoi. |
| Solution proposée | oui | Ce qui change à l'écran et dans le comportement. |
| Critères d'acceptation | oui | Des cases `- [ ] …`, chacune vérifiable par quelqu'un d'autre. |
| Hors périmètre | non | Ce que le ticket ne fait volontairement pas. |
| Mise en production | non | Voir plus bas. |

**Task** (tâche technique : rien de visible pour les utilisateurs)

| Section | Obligatoire | Contenu |
|---|---|---|
| Objectif | oui | Ce qu'il faut faire, et pourquoi. |
| Détails techniques | non | Fichiers, tables ou services concernés, pistes, risques. |
| Fait quand | oui | Des cases `- [ ] …`. |
| Mise en production | non | Voir plus bas. |

**Mise en production**, quand elle compte : la migration de base de données (aucune, avant ou après le
déploiement), l'ordre de déploiement des dépôts, puis ce qui accompagne la livraison (note de version,
documentation à mettre à jour).

## Écrire

- **Le titre** : 10 à 90 caractères, une majuscule, pas de point final, pas de type (`[Bug]`, « Bug : »).
  Un bug se titre par son constat (« Le tri par date des commandes ignore l'année ») ; une évolution ou une
  tâche par son résultat, à l'infinitif (« Exporter la liste des commandes »).
- **Un ticket, un sujet.** Deux sujets font deux tickets.
- Des phrases complètes, en français, avec accents, guillemets « » et espace avant `: ; ? !`.
- Jamais de tiret cadratin « — » ; « email », jamais « e-mail » ; « … », jamais « ... » (hors bloc de code).
- **Aucune donnée personnelle ni aucun secret** : ni adresse email (seules les adresses d'exemple neutres,
  `camille@test.fr`), ni téléphone, ni nom de personne ou de client, ni mot de passe, clé ou jeton. Un
  enregistrement se désigne par son identifiant (numéro de commande, identifiant technique…). Le contrôle
  reconnaît les clés et jetons de forme connue, mais ni un mot de passe ni un nom : relire avant de créer.
- **Ni nom d'outil, ni IA, ni signature** : le ticket est celui de la personne.
- Ce qui n'est pas vérifié se dit comme tel (« à confirmer »), jamais affirmé.

## Les champs

Les champs, leurs valeurs permises et à quoi sert chacune sont dans `projets/<projet>.toml` : **lire la
description de chaque option avant de choisir**. Le contrôle refuse un champ obligatoire absent ou une
valeur inconnue. Les noms ci-dessous sont ceux de l'exemple (`projets/exemple.toml`).

- **Le statut** : celui d'une idée non planifiée (`Backlog`) ou d'une demande à traiter (`À faire`). Jamais un
  statut d'avancement (`En cours`, `Terminé`) à la création, sauf si la personne le dit.
- **La priorité** : la valeur normale par défaut. La plus haute (`Urgente`) seulement si la production ou les
  utilisateurs sont bloqués ; `Haute` si la personne le dit ou si un bug gêne réellement.
- **La taille** : l'estimation du travail. La plus grande (`XL`) se découpe (section suivante).
- **Un champ propre au projet** (`Domaine` dans l'exemple) : une seule valeur, celle du cœur du sujet.
- **Les parties** (`Parties` dans l'exemple) : les dépôts à modifier, pas seulement celui du ticket.
- **Les dates et les autres champs facultatifs** : seulement si la personne les donne. Ne jamais inventer
  une date.

## Découper

Un sujet trop gros pour un seul ticket, ou qui touche plusieurs dépôts avec du travail propre à chacun : un
ticket parent (la Feature, dans le dépôt principal), puis un sous-ticket par dépôt (`type = "Task"`,
`parent = "<dépôt du parent>#<numéro>"`). Le parent se crée d'abord : son numéro est dans l'adresse rendue.
Un numéro seul désigne le dépôt du sous-ticket : ailleurs, il viserait un autre ticket. `--essai` affiche le
titre du parent trouvé : vérifier que c'est le bon.

## Créer

1. Écrire le fichier dans `brouillons/`.
2. `python projets.py ticket brouillons/<sujet>.md --essai`, et corriger jusqu'à « Ticket conforme ».
3. `python projets.py ticket brouillons/<sujet>.md` : crée le ticket, remplit ses champs, le relit sur GitHub.
   La sortie doit finir par « Créé et relu sur GitHub : <adresse> ».
4. Donner l'adresse à la personne, puis supprimer le brouillon.

**Si la sortie dit « Créé, mais incomplet ou différent »**, le ticket existe déjà : ne pas relancer la commande
(ce serait un doublon). Corriger sur GitHub ce qu'elle signale (un champ, l'ajout au projet), le relire, et dire
à la personne ce qui a été corrigé.

**Si elle s'arrête sur une erreur sans donner d'adresse**, chercher le ticket par son titre avant de relancer :
une coupure peut avoir caché la réponse de GitHub.

## Exemple complet

```
+++
project = "mon-projet"
repository = "mon-api"
type = "Feature"
title = "Exporter la liste des commandes"

[fields]
"Status" = "Backlog"
"Priorité" = "Normale"
"Taille" = "M"
"Domaine" = "Données et exports"
"Parties" = ["API", "Site"]
+++

## Besoin
L'équipe veut la liste des commandes d'une période dans un fichier Excel, pour la partager.

## Solution proposée
Une action « Exporter » au-dessus de la liste des commandes : une ligne par commande (numéro, date,
montant, statut), pour la période filtrée.

## Critères d'acceptation
- [ ] Le fichier contient toutes les commandes de la période, annulées comprises
- [ ] Les dates sont au format français
- [ ] L'action n'apparaît pas si la période n'a aucune commande

## Mise en production
Migration de base de données : aucune. Note de version : un article.
```
