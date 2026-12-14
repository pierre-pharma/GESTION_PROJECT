"""Ce qu'il faut changer sur GitHub pour que le projet suive sa configuration. Rien n'est écrit ici.

RIEN NE SE SUPPRIME : un dépôt lié, un champ, une option ou une vue présents sur GitHub mais absents de la
configuration sont gardés, et signalés dans les remarques du plan."""

from dataclasses import dataclass, field

from outils.configuration import FIELD_TYPES, SELECT_TYPES

# Les champs qu'un projet peut porter en plus de ceux que GitHub fournit (Title, Assignees, Status…).
CUSTOM_TYPES = FIELD_TYPES | {"ITERATION"}

# Ce que GitHub met dans un projet neuf.
NATIVE_FIELDS = {
    "Title": "TITLE",
    "Assignees": "ASSIGNEES",
    "Labels": "LABELS",
    "Linked pull requests": "LINKED_PULL_REQUESTS",
    "Milestone": "MILESTONE",
    "Repository": "REPOSITORY",
    "Reviewers": "REVIEWERS",
    "Parent issue": "PARENT_ISSUE",
    "Sub-issues progress": "SUB_ISSUES_PROGRESS",
    "Created": "CREATED",
    "Updated": "UPDATED",
    "Closed": "CLOSED",
}
NATIVE_STATUSES = {"Todo": "GREEN", "In Progress": "YELLOW", "Done": "PURPLE"}


class PlanError(Exception):
    """Un écart que l'outil ne corrige pas seul."""


@dataclass
class Action:
    kind: str
    description: str
    data: dict


@dataclass
class Plan:
    actions: list[Action] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def build(config: dict, project: dict) -> Plan:
    plan = Plan()
    _plan_project(config, project, plan)
    _plan_repositories(config, project, plan)
    _plan_fields(config, project, plan)
    _plan_views(config, project, plan)
    return plan


def new_project(title: str) -> dict:
    """Un projet neuf tel que GitHub le crée : de quoi prévoir son plan avant de le créer vraiment."""
    statuses = [
        {"id": name, "name": name, "color": color, "description": ""}
        for name, color in NATIVE_STATUSES.items()
    ]
    fields = {name: {"id": name, "type": kind, "options": []} for name, kind in NATIVE_FIELDS.items()}
    fields["Status"] = {"id": "Status", "type": "SINGLE_SELECT", "options": statuses}
    view = {"id": "View 1", "name": "View 1", "layout": "TABLE", "filter": "", "fields": ["Title"]}
    return {
        "title": title,
        "description": "",
        "readme": "",
        "repositories": [],
        "fields": fields,
        "views": [view],
    }


def merge_options(current: list[dict], wanted: list[dict]) -> tuple[list[dict], list[str]]:
    """Les options à envoyer : celles de la configuration, chacune avec l'identifiant de l'option du même nom
    (ou de celle qu'elle remplace), puis celles que GitHub a en plus.

    Garder l'identifiant garde la valeur des tâches et les automatismes qui visent l'option : une option
    envoyée sans identifiant est une option NOUVELLE, et l'ancienne disparaît avec ses valeurs."""
    by_name = {option["name"]: option for option in current}
    used: set[str] = set()
    merged = []
    for option in wanted:
        entry = {
            "name": option["name"],
            "color": option["color"],
            "description": option.get("description", ""),
        }
        existing = by_name.get(option["name"]) or by_name.get(option.get("replaces", ""))
        if existing and existing["id"] not in used:
            entry["id"] = existing["id"]
            used.add(existing["id"])
        merged.append(entry)
    extras = [option for option in current if option["id"] not in used]
    merged += [
        {
            "id": option["id"],
            "name": option["name"],
            "color": option["color"],
            "description": option["description"] or "",
        }
        for option in extras
    ]
    return merged, [option["name"] for option in extras]


def normalize_text(text: str) -> str:
    return text.replace("\r\n", "\n").strip()


def _plan_project(config: dict, project: dict, plan: Plan) -> None:
    # Une clé absente de la configuration laisse la valeur de GitHub telle quelle.
    wanted = {
        "title": config["title"],
        "description": config.get("description", project["description"]),
        "readme": config.get("readme_text", project["readme"]),
    }
    labels = {"title": "titre", "description": "description", "readme": "README"}
    changes = [
        labels[key]
        for key in labels
        if normalize_text(project[key]) != normalize_text(wanted[key])
    ]
    if changes:
        plan.actions.append(
            Action("update_project", f"Mettre à jour le projet : {', '.join(changes)}", wanted)
        )


def _plan_repositories(config: dict, project: dict, plan: Plan) -> None:
    linked = {name.lower(): name for name in project["repositories"]}
    configured = {repository["name"].lower() for repository in config.get("repositories", [])}
    for repository in config.get("repositories", []):
        if repository["name"].lower() not in linked:
            description = f"Lier le dépôt {repository['name']}"
            plan.actions.append(Action("link_repository", description, {"name": repository["name"]}))
    for key, name in sorted(linked.items()):
        if key not in configured:
            plan.notes.append(f"Dépôt lié absent de la configuration, gardé : {name}.")


def _plan_fields(config: dict, project: dict, plan: Plan) -> None:
    fields = project["fields"]
    configured: set[str] = set()
    for wanted in config.get("fields", []):
        name = wanted["name"]
        existing_name = name if name in fields else wanted.get("replaces")
        if existing_name not in fields:
            options = merge_options([], wanted.get("options", []))[0]
            data = {"name": name, "type": wanted["type"], "options": options}
            plan.actions.append(Action("create_field", f"Créer le champ « {name} »", data))
            configured.add(name)
            continue

        existing = fields[existing_name]
        configured.add(existing_name)
        if existing["type"] != wanted["type"]:
            raise PlanError(
                f"Le champ « {existing_name} » est de type {existing['type']} sur GitHub et {wanted['type']}"
                " dans la configuration : à trancher à la main, l'outil ne supprime rien."
            )
        changes = []
        if existing_name != name:
            changes.append(f"renommé depuis « {existing_name} »")
        options = None
        if wanted["type"] in SELECT_TYPES:
            options, extras = merge_options(existing["options"], wanted["options"])
            if _signature(existing["options"]) != _signature(options):
                changes.append("options")
            plan.notes += [
                f"Option absente de la configuration, gardée : {name} > {extra}." for extra in extras
            ]
        if changes:
            plan.actions.append(
                Action(
                    "update_field",
                    f"Mettre à jour le champ « {name} » : {', '.join(changes)}",
                    {"id": existing["id"], "name": name, "type": wanted["type"], "options": options},
                )
            )

    for name, existing in fields.items():
        if existing["type"] in CUSTOM_TYPES and name not in configured and name != "Status":
            plan.notes.append(f"Champ absent de la configuration, gardé : {name}.")


def _signature(options: list[dict]) -> list[tuple]:
    return [
        (option.get("id"), option["name"], option["color"], option.get("description") or "")
        for option in options
    ]


def _plan_views(config: dict, project: dict, plan: Plan) -> None:
    by_name = {view["name"]: view for view in project["views"]}
    known_fields = set(project["fields"]) | {field["name"] for field in config.get("fields", [])}
    configured: set[str] = set()
    for wanted in config.get("views", []):
        name = wanted["name"]
        # Absents de la configuration, les champs visibles et le filtre restent ceux de GitHub.
        wanted_fields = wanted.get("fields")
        wanted_filter = wanted.get("filter")
        unknown = [field for field in wanted_fields or [] if field not in known_fields]
        if unknown:
            raise PlanError(f"Vue « {name} » : champ inconnu « {', '.join(unknown)} ».")

        existing = by_name.get(name) or by_name.get(wanted.get("replaces", ""))
        data = {"name": name, "layout": wanted["layout"], "fields": wanted_fields, "filter": wanted_filter}
        if existing is None:
            plan.actions.append(Action("create_view", f"Créer la vue « {name} »", data))
            configured.add(name)
            continue

        configured.add(existing["name"])
        changes = []
        if existing["name"] != name:
            changes.append(f"renommée depuis « {existing['name']} »")
        if existing["layout"] != wanted["layout"]:
            changes.append("disposition")
        if wanted_filter is not None and existing["filter"] != wanted_filter:
            changes.append("filtre")
        if wanted_fields is not None and set(existing["fields"]) != set(wanted_fields):
            changes.append("champs visibles")
        if changes:
            plan.actions.append(
                Action(
                    "update_view",
                    f"Mettre à jour la vue « {name} » : {', '.join(changes)}",
                    {**data, "id": existing["id"]},
                )
            )

    for view in project["views"]:
        if view["name"] not in configured:
            plan.notes.append(f"Vue absente de la configuration, gardée : {view['name']}.")
