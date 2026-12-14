"""Pilote les projets GitHub décrits dans projets/ : lecture, configuration, création de tickets.

    python projets.py etat <projet>
    python projets.py appliquer <projet> --essai
    python projets.py appliquer <projet>
    python projets.py ticket brouillons/<sujet>.md --essai
    python projets.py ticket brouillons/<sujet>.md
"""

import argparse
import sys
from pathlib import Path

from outils import application, configuration, github, plan, publication, tickets

FIELD_TYPE_LABELS = {
    "SINGLE_SELECT": "choix unique",
    "MULTI_SELECT": "choix multiple",
    "TEXT": "texte",
    "NUMBER": "nombre",
    "DATE": "date",
    "ITERATION": "itération",
}
LAYOUT_LABELS = {"BOARD": "kanban", "TABLE": "tableau", "ROADMAP": "frise"}
UP_TO_DATE = "Le projet correspond déjà à sa configuration."


def main(argv: list[str] | None = None) -> int:
    # Un caractère que la console ne sait pas afficher ne doit pas interrompre une application en cours.
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Pilote les projets GitHub décrits dans projets/.")
    commands = parser.add_subparsers(dest="command", required=True)
    state = commands.add_parser("etat", help="Afficher le projet tel qu'il est sur GitHub.")
    state.add_argument("projet", help="Nom du fichier de projets/, sans .toml.")
    apply = commands.add_parser("appliquer", help="Faire correspondre le projet GitHub à sa configuration.")
    apply.add_argument("projet", help="Nom du fichier de projets/, sans .toml.")
    apply.add_argument("--essai", action="store_true", help="Montrer sans rien écrire.")
    ticket = commands.add_parser("ticket", help="Contrôler un ticket, le créer, puis le relire sur GitHub.")
    ticket.add_argument("fichier", help="Le ticket : en-tête TOML entre deux « +++ », puis le texte.")
    ticket.add_argument("--essai", action="store_true", help="Contrôler sans rien créer.")
    args = parser.parse_args(argv)

    try:
        if args.command == "ticket":
            return create_ticket(Path(args.fichier), args.essai)
        config = configuration.load(args.projet)
        if args.command == "etat":
            return show_state(config)
        return apply_configuration(config, args.projet, args.essai)
    except (
        configuration.ConfigurationError,
        github.GitHubError,
        plan.PlanError,
        tickets.TicketError,
    ) as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1


def show_state(config: dict) -> int:
    number = config.get("number") or github.find_project_number(config["owner"], config["title"])
    if number is None:
        print(f"Aucun projet « {config['title']} » chez {config['owner']}.")
        return 1
    project = github.read_project(config["owner"], number)
    print(f"Projet « {project['title']} » ({config['owner']}, n° {project['number']})")
    print(project["url"])
    if project["description"]:
        print(project["description"])
    print(f"{project['item_count']} tâche(s)")

    print("\nDépôts liés")
    for name in project["repositories"] or ["aucun"]:
        print(f"  {name}")

    print("\nChamps")
    for name, field in project["fields"].items():
        if field["type"] not in plan.CUSTOM_TYPES:
            continue
        options = " | ".join(option["name"] for option in field["options"])
        print(f"  {name} ({FIELD_TYPE_LABELS[field['type']]})" + (f" : {options}" if options else ""))

    print("\nVues")
    for view in project["views"]:
        details = [LAYOUT_LABELS.get(view["layout"], view["layout"])]
        if view["filter"]:
            details.append(f"filtre « {view['filter']} »")
        print(f"  {view['name']} ({', '.join(details)})")

    print("\nAutomatismes")
    for workflow in project["workflows"]:
        print(f"  {'actif  ' if workflow['enabled'] else 'inactif'}  {workflow['name']}")
    return 0


def apply_configuration(config: dict, name: str, dry_run: bool) -> int:
    owner = config["owner"]
    number = config.get("number")
    if number is None:
        number = github.find_project_number(owner, config["title"])
        if number is None and dry_run:
            print(f"Le projet « {config['title']} » n'existe pas : il sera créé, puis configuré.")
            show_plan(plan.build(config, plan.new_project(config["title"])))
            return 0
        if number is None:
            number = github.create_project(github.read_owner_id(owner), config["title"])
            print(f"Projet créé : n° {number}.")
        print(f"Ajouter « number = {number} » à projets/{name}.toml.")

    project = github.read_project(owner, number)
    result = plan.build(config, project)
    if dry_run:
        show_plan(result)
        return 0
    show_notes(result)
    if not result.actions:
        print(UP_TO_DATE)
        return 0
    print("Application :")
    application.apply(result, owner, project, lambda description: print(f"  fait : {description}"))

    # Relecture : ce qui a été écrit doit maintenant correspondre.
    remaining = plan.build(config, github.read_project(owner, number)).actions
    if remaining:
        print("Écarts restants après application :", file=sys.stderr)
        for action in remaining:
            print(f"  {action.description}", file=sys.stderr)
        return 1
    print("Relu sur GitHub : le projet correspond à sa configuration.")
    return 0


def show_plan(result: plan.Plan) -> None:
    show_notes(result)
    print("À faire :" if result.actions else UP_TO_DATE)
    for action in result.actions:
        print(f"  {action.description}")


def show_notes(result: plan.Plan) -> None:
    for note in result.notes:
        print(f"Remarque : {note}")


def create_ticket(path: Path, dry_run: bool) -> int:
    ticket = tickets.read(path)
    config = configuration.load(ticket.project)
    errors = tickets.check(ticket, config)
    if errors:
        print("Ticket non conforme, rien n'est créé :", file=sys.stderr)
        for error in errors:
            print(f"  {error}", file=sys.stderr)
        return 1
    if "number" not in config:
        raise configuration.ConfigurationError(f"Indiquer « number » dans projets/{ticket.project}.toml.")

    project = github.read_project(config["owner"], config["number"])
    # Les champs du ticket sont contrôlés contre la configuration : ses champs doivent être ceux de GitHub.
    field_actions = [
        action
        for action in plan.build(config, project).actions
        if action.kind in ("create_field", "update_field")
    ]
    if field_actions:
        raise plan.PlanError(
            "Les champs du projet sur GitHub ne suivent pas sa configuration :"
            f" python projets.py appliquer {ticket.project} --essai."
        )
    prepared = publication.prepare(ticket, config, project)
    if prepared.repository is None:
        where = "tâche sans dépôt"
    elif prepared.type_id:
        where = f"issue {ticket.type} dans {prepared.repository}"
    else:
        where = f"issue dans {prepared.repository}, sans type (un compte personnel n'en a pas)"
    print(f"Ticket conforme : {where}, projet « {project['title']} ».")
    if prepared.parent:
        print(f"Ticket parent : {prepared.parent.address}, « {prepared.parent.title} ».")
    if dry_run:
        print("Rien n'a été créé (--essai).")
        return 0

    created = publication.create(prepared)
    address = created.url or f"{project['url']} (tâche « {ticket.title} »)"
    found = publication.verify(prepared, created)
    if found:
        print(f"Créé, mais incomplet ou différent sur GitHub : {address}", file=sys.stderr)
        for difference in found:
            print(f"  {difference}", file=sys.stderr)
        print("Ne pas relancer la commande (doublon) : corriger le ticket sur GitHub.", file=sys.stderr)
        return 1
    print(f"Créé et relu sur GitHub : {address}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
