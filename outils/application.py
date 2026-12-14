"""Exécution d'un plan : les écritures sur GitHub, dans l'ordre du plan (les champs avant les vues)."""

from collections.abc import Callable

from outils import github
from outils.plan import Plan


def apply(plan: Plan, owner: str, project: dict, report: Callable[[str], None]) -> None:
    field_ids = {name: field["id"] for name, field in project["fields"].items()}
    for action in plan.actions:
        data = action.data
        if action.kind == "update_project":
            github.update_project(project["id"], data["title"], data["description"], data["readme"])
        elif action.kind == "link_repository":
            github.link_repository(project["id"], owner, data["name"])
        elif action.kind == "create_field":
            field_ids[data["name"]] = github.create_field(
                project["id"], data["name"], data["type"], data["options"]
            )
        elif action.kind == "update_field":
            github.update_field(data["id"], data["name"], data["type"], data["options"])
            field_ids[data["name"]] = data["id"]
        elif action.kind == "create_view":
            ids = _ids(data["fields"], field_ids)
            view_id = github.create_view(project["id"], data["name"], data["layout"], ids)
            # La création n'accepte pas de filtre : il se pose ensuite.
            if data["filter"]:
                github.update_view(view_id, data["name"], data["layout"], None, data["filter"])
        elif action.kind == "update_view":
            ids = _ids(data["fields"], field_ids)
            github.update_view(data["id"], data["name"], data["layout"], ids, data["filter"])
        else:
            raise ValueError(f"Action inconnue : {action.kind}.")
        report(action.description)


def _ids(names: list[str] | None, field_ids: dict[str, str]) -> list[str] | None:
    return None if names is None else [field_ids[name] for name in names]
