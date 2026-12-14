# Consignes de travail

Ce dépôt pilote les projets GitHub décrits dans `projets/` et y crée les tickets (voir le README). Deux skills
disent comment faire :

- `tickets` : écrire, contrôler, créer et relire un ticket ;
- `projets` : créer ou modifier un projet (statuts, champs, vues, dépôts liés).

## Un dépôt public, générique

L'outil sert à n'importe quel projet, avec un ou plusieurs dépôts. Rien de suivi par git ne nomme une
organisation, un dépôt, un projet ou une personne réels : les configurations réelles restent dans
`projets/` (ignoré par git, sauf l'exemple), les exemples et les tests utilisent des noms inventés
(`mon-organisation`, `mon-api`, `mon-site`), et une adresse ou un numéro de test ne peut appartenir à
personne (domaine `.invalid`, numéros réservés à la fiction).

## Jamais sans demande explicite

- Une écriture sur GitHub : un ticket, `appliquer` sans `--essai`, un réglage de projet ou de dépôt. Montrer
  d'abord ce qui va être écrit (`--essai`).
- Un commit, un push, un dépôt créé.

## Écrire

- Tout ce qui se lit (ticket, README de projet, option, message, commentaire) est en français, avec ses
  accents, ses guillemets « » et son espace avant `: ; ? !`, sans tiret cadratin. « email », jamais « e-mail ».
- Rien de ce qui est écrit (ticket, commit, texte publié sur GitHub, commentaire de code) ne nomme un outil ou
  une IA.
- Code : variables et fonctions en anglais ; messages, commentaires et titres de tests en français.
- Une évolution de l'outil vient avec ses tests ; `python -m unittest` passe avant de rendre la main.

## Pièges connus sous Windows

- Un terminal ouvert avant l'installation de `gh` ne le trouve pas : `outils/github.py` connaît le chemin par
  défaut.
- PowerShell 5.1 retire les guillemets des arguments passés à un programme : une requête GraphQL passe par
  l'entrée standard (`gh api graphql --input -`), comme dans `outils/github.py`.
- Une sortie capturée peut afficher les accents de travers : relire sur GitHub (`etat`) avant de conclure à
  une erreur d'écriture.
- `python -I` empêche d'importer `outils` : lancer `python projets.py` sans cette option.

## Ce que l'API GitHub refuse (constaté)

- Une frise n'accepte pas de champs visibles ; une vue ne se met pas à jour sans son nom ; une vue se crée
  sans filtre, puis le reçoit par une mise à jour.
- Le regroupement et le tri d'une vue, les champs de dates d'une frise, les automatismes : navigateur
  seulement.
