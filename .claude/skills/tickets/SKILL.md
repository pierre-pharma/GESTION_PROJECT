---
name: tickets
description: Écrire et créer un ticket GitHub dans un projet décrit dans projets/ (bug, évolution, tâche technique, ou tâche sans dépôt), soit la forme du fichier, les sections de chaque type, les règles d'écriture, le choix des champs, le découpage en sous-tickets, le contrôle par « python projets.py ticket --essai », puis la création et la relecture sur GitHub. À charger avant d'écrire, de créer ou de reformuler un ticket.
---

# Tickets

Un ticket se lit sans contexte, par deux lecteurs, dans deux parties séparées par un trait :

- **en haut, la personne** : une explication simple et visuelle du problème, comprise en une minute ;
- **en bas, l'assistant qui code**, qui n'a que le ticket et le dépôt : « Pour le développement » entre dans
  tous les détails, soit où regarder, quoi faire, quoi respecter et comment vérifier.

Simplifier le haut n'allège jamais le bas : ce que l'explication laisse de côté se retrouve en entier dans la
partie technique.

## Quand créer

- **Toujours montrer avant de créer.** « Crée un ticket pour… » demande de le rédiger : le ticket n'est créé
  qu'après l'accord de la personne sur le texte et les champs montrés. Un texte changé après l'accord se
  remontre.
- Une idée lancée en passant, ou « faudra penser à… » : proposer le ticket (titre, type, dépôt), sans plus.
- **Plusieurs tickets d'un coup** : montrer d'abord la liste (titre, type, dépôt, priorité), puis chaque texte.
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

> [!WARNING]
> **En bref :** …

**Environnement** : … · **Impact** : …

## Ce qui se passe
…

---

## Pour le développement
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

## L'explication, pour la personne

Elle s'écrit comme on l'expliquerait de vive voix à un développeur qui ne connaît pas le sujet.

**Le résumé** ouvre le ticket : un encadré de couleur, puis « **En bref :** » et une ou deux phrases simples
(300 caractères au plus). Le contrôle exige la bonne couleur :

| Ticket | Encadré | Couleur |
|---|---|---|
| Bug bloquant (impossible de continuer) | `> [!CAUTION]` | rouge |
| Bug gênant (un contournement existe) | `> [!WARNING]` | orange |
| Bug mineur (affichage, confort) | `> [!NOTE]` | bleu |
| Feature | `> [!IMPORTANT]` | violet |
| Task | `> [!NOTE]` | bleu |

Pour un bug, une ligne donne les faits sous l'encadré, après une ligne vide :
`**Environnement** : Prod · **Impact** : gênant`. L'impact est `bloquant`, `gênant` ou `mineur`, suivi d'une
précision si elle aide.

- **Simple** : des phrases courtes et des mots courants. Ni fichier, ni fonction, ni nom technique : leur place
  est en bas. Dire ce que la personne voit, et pourquoi c'est un problème.
- **Visuel** : le **gras** sur les quelques mots qui portent le sens, des listes courtes, et le résultat attendu
  d'un bug dans un encadré vert (`> [!TIP]`). Deux encadrés au plus : au-delà, plus rien ne ressort.
- Un encadré est précédé et suivi d'une ligne vide, et chacune de ses lignes commence par `> `.

## Les sections de chaque type

Après le résumé, chaque section s'écrit `## Nom`, dans cet ordre. Une sous-partie s'écrit `### Nom`. Une section
obligatoire n'est jamais vide. Les trois types finissent par un trait (`---` entre deux lignes vides), puis par
la même section, « Pour le développement » (plus bas).

**Bug**

| Section | Obligatoire | Contenu |
|---|---|---|
| Ce qui se passe | oui | Le constat vu par la personne, avec le message d'erreur exact s'il y en a un. |
| Étapes pour reproduire | oui | Une liste numérotée, depuis un état connu (« Se connecter en administrateur »). |
| Résultat attendu | oui | Ce qui devrait se passer, dans un encadré vert. |
| Références | non | Écran, adresse de la page, identifiants des enregistrements concernés. |
| Journaux | non | Extrait de console ou de journal, dans un bloc de code. |
| Pour le développement | oui | Voir plus bas. |

**Feature** (évolution)

| Section | Obligatoire | Contenu |
|---|---|---|
| Besoin | oui | Le problème à résoudre, pour qui, et pourquoi. |
| Solution proposée | oui | Ce qui change à l'écran et dans le comportement. |
| Critères d'acceptation | oui | Des cases `- [ ] …`, chacune vérifiable par quelqu'un d'autre. |
| Hors périmètre | non | Ce que le ticket ne fait volontairement pas. |
| Mise en production | non | Voir plus bas. |
| Pour le développement | oui | Voir plus bas. |

**Task** (tâche technique : rien de visible pour les utilisateurs)

| Section | Obligatoire | Contenu |
|---|---|---|
| Objectif | oui | Ce qu'il faut faire, et pourquoi. |
| Fait quand | oui | Des cases `- [ ] …`. |
| Mise en production | non | Voir plus bas. |
| Pour le développement | oui | Voir plus bas. |

**Mise en production**, quand elle compte : la migration de base de données (aucune, avant ou après le
déploiement), l'ordre de déploiement des dépôts, puis ce qui accompagne la livraison (note de version,
documentation à mettre à jour).

## Pour le développement

La dernière section, sous le trait, pour l'assistant qui code. Elle entre dans le détail autant qu'il le faut :
tout ce qui sert à coder sans poser de question y est. Facultative pour une tâche sans dépôt, qui n'a pas encore
de code à désigner.

| Sous-partie | Obligatoire | Contenu |
|---|---|---|
| `### Contexte` | non | L'explication technique que le haut ne donne pas : la cause, le mécanisme, ce qui est lu dans le code et ce qui reste à reproduire. |
| `### Où regarder` | oui | Les fichiers et les fonctions concernés, chacun avec son rôle ; un code existant à imiter. |
| `### À faire` | oui | Le changement attendu, par étapes ; par dépôt s'il y en a plusieurs, dans l'ordre de livraison. |
| `### À respecter` | oui | La façon de coder du dépôt, d'abord (ci-dessous), puis ce qui ne doit pas changer et les pièges connus. |
| `### Vérifier` | oui | Les commandes du dépôt (tests, lint, build), les tests à ajouter, le contrôle à l'écran. |

**La façon de coder du dépôt passe avant tout.** « À respecter » commence toujours par cette phrase, que le
contrôle exige :

> Respecter la façon de coder du dépôt avant toute autre habitude : nommage, structure, style, commentaires et tests, comme dans le code voisin.

Elle est suivie des conventions de CE dépôt, relevées dans son code, jamais supposées ni reprises d'un autre :

- **nommage** : langue et forme des fichiers, fonctions, variables, types, tests ;
- **structure** : où va un nouveau code (dossier, couche, fichier), ce qui existe déjà et se réutilise ;
- **style** : le formateur et ses réglages, le typage, la gestion des erreurs et des journaux ;
- **commentaires et tests** : leur langue, leur ton, leur forme, où ils se rangent ;
- **livraison** : la forme des messages de commit, la documentation à tenir à jour.

Elles se trouvent dans le README, les consignes du dépôt, la configuration du lint et de la CI, et surtout dans
le code voisin de celui à modifier. Ne citer que celles qui servent au ticket, avec un exemple réel chacune.
Une règle générale (« toujours », « jamais », « partout ») se vérifie par une recherche dans le dépôt avant
d'être écrite : les conventions changent souvent d'un dossier à l'autre, et le ticket dit alors laquelle suivre.

- **Lire le code avant d'écrire**, dans le clone du poste ou par `gh`, sans rien y modifier. Un chemin, une
  fonction ou une commande ne se cite que s'il a été lu : l'assistant suivra une erreur à la lettre.
- **Dire ce qui est su et ce qui est supposé.** Une cause lue dans le code mais pas reproduite s'écrit « lu dans
  le code, à reproduire ». Le code n'a pas pu être lu : l'écrire dans « Où regarder », sans deviner.
- Un fichier se cite par son chemin et sa fonction, jamais par un numéro de ligne : il change au prochain
  commit. Dire la branche lue si ce n'est pas la branche par défaut.
- Donner le but et les contraintes, pas le code tout écrit. Plusieurs solutions se valent : les citer, avec ce
  qui les départage.
- **Si le code contredit la demande** (la donnée n'existe pas, la fonction est déjà là), le dire à la personne
  avant d'écrire le ticket.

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
- **Ni nom d'outil d'écriture, ni IA, ni signature** : le ticket est celui de la personne. Les commandes et les
  bibliothèques du projet se citent normalement.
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

## Un sujet, plusieurs dépôts

**Un seul ticket**, dans le dépôt principal : celui de la cause pour un bug, celui où se fait l'essentiel du
travail sinon. Le champ des parties liste tous les dépôts touchés, et « À faire » détaille chacun.

Le ticket se ferme à la première pull request fusionnée qui porte `Closes` : seule la **dernière** à livrer
l'écrit, les autres citent le ticket (`Refs mon-organisation/mon-api#12`). Le rappeler dans « À respecter ».

## Découper

Seulement un sujet trop gros pour un seul ticket (`XL`) : un ticket parent (la Feature, dans le dépôt
principal), puis des sous-tickets livrables séparément (`type = "Task"`,
`parent = "<dépôt du parent>#<numéro>"`). Le parent se crée d'abord : son numéro est dans l'adresse rendue.
Un numéro seul désigne le dépôt du sous-ticket : ailleurs, il viserait un autre ticket. `--essai` affiche le
titre du parent trouvé : vérifier que c'est le bon.

## Créer

1. Lire le code concerné, puis écrire le fichier dans `brouillons/`.
2. `python projets.py ticket brouillons/<sujet>.md --essai`, et corriger jusqu'à « Ticket conforme ».
3. Montrer le ticket à la personne : dépôt, titre, champs, puis le texte du fichier tel quel, pas un résumé.
   Dire à part ce qui est supposé ou reste à confirmer. Attendre son accord.
4. `python projets.py ticket brouillons/<sujet>.md` : crée le ticket, remplit ses champs, le relit sur GitHub.
   La sortie doit finir par « Créé et relu sur GitHub : <adresse> ».
5. Donner l'adresse à la personne, puis supprimer le brouillon.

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

> [!IMPORTANT]
> **En bref :** l'équipe veut **partager la liste des commandes** d'une période. Aujourd'hui, elle la recopie à
> la main.

## Besoin
Chaque mois, l'équipe envoie les commandes à la comptabilité. Il n'existe **aucun export** : elle recopie
l'écran, avec des oublis.

## Solution proposée
Un bouton **« Exporter »** au-dessus de la liste. Il donne un fichier Excel avec **une ligne par commande**
(numéro, date, montant, statut), pour la période affichée.

## Critères d'acceptation
- [ ] Le fichier contient toutes les commandes de la période, annulées comprises
- [ ] Les dates sont au format français
- [ ] L'action n'apparaît pas si la période n'a aucune commande

## Mise en production
Migration de base de données : aucune. L'API avant le site. Note de version : un article.

---

## Pour le développement

### Contexte
La liste affichée est paginée par l'API : le site n'a jamais toutes les commandes de la période, il ne peut donc
pas fabriquer le fichier seul.

### Où regarder
- mon-api, `src/commandes/liste.ts`, fonction `listerCommandes` : la liste paginée et ses filtres.
- mon-site, `src/pages/Commandes.tsx` : la page et sa période filtrée.
- mon-site, `src/export/factures.ts` : un export Excel existant, à imiter.

### À faire
1. mon-api : une route qui rend toutes les commandes de la période, sans pagination, annulées comprises.
2. mon-site : l'action « Exporter », absente si la période est vide, et le fichier.

### À respecter
- **Respecter la façon de coder du dépôt avant toute autre habitude : nommage, structure, style, commentaires et tests, comme dans le code voisin.**
- Nommage : fonctions en français, à l'infinitif (`listerCommandes`) ; fichiers en minuscules (`liste.ts`).
- Style : celui du lint de chaque dépôt, sans nouvelle dépendance ; commentaires et tests en français.
- La route garde les droits de la liste : une personne n'exporte que ce qu'elle voit.
- Deux pull requests : celle de mon-api écrit `Refs`, celle de mon-site, livrée en dernier, écrit `Closes`.

### Vérifier
- `npm test` et `npm run lint` dans les deux dépôts.
- Tests à ajouter : une commande annulée est exportée ; une période vide n'a pas d'action.
```
