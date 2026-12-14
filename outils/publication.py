"""Création d'un ticket sur GitHub, puis relecture : ce que GitHub garde doit être exactement le ticket.

Tout ce qui se lit (dépôt, type, parent, options des champs) est résolu AVANT la première écriture : un ticket
qui ne peut pas être créé en entier n'est pas créé du tout. Si GitHub refuse quand même une écriture en
route, le ticket existe déjà : le refus est noté, pas levé, pour que personne ne le crée deux fois."""

import datetime
from dataclasses import dataclass

from outils import github
from outils.github import GitHubError
from outils.plan import normalize_text
from outils.tickets import Ticket, TicketError, parent_reference


@dataclass
class Parent:
    id: str
    # Sous la forme « dépôt#numéro » : le numéro seul ne dit pas de quel dépôt il vient.
    address: str
    title: str


@dataclass
class Prepared:
    ticket: Ticket
    project_id: str
    repository: str | None
    repository_id: str | None
    type_id: str | None
    parent: Parent | None
    # Pour chaque champ : son nom, son identifiant, puis la valeur telle que GitHub l'attend.
    values: list[tuple[str, str, dict]]


@dataclass
class Created:
    """Ce qui existe sur GitHub après l'envoi, et les écritures refusées une fois le ticket créé."""

    item_id: str | None
    url: str | None
    failures: list[str]


def prepare(ticket: Ticket, config: dict, project: dict) -> Prepared:
    owner = config["owner"]
    repository = repository_id = type_id = parent = None
    if ticket.repository:
        names = {repository["name"].lower(): repository["name"] for repository in config["repositories"]}
        repository = names[ticket.repository.lower()]
        repository_id = github.read_repository_id(owner, repository)
        types = github.read_issue_types(owner)
        # Un compte personnel n'a pas de types : l'issue naît sans type, mais suit la forme du sien.
        if types is not None:
            if ticket.type not in types:
                raise TicketError(f"Type « {ticket.type} » absent de {owner} (types : {', '.join(types)}).")
            type_id = types[ticket.type]
        if ticket.parent is not None:
            parent_repository, number = parent_reference(ticket)
            parent_repository = names[parent_repository.lower()]
            issue = github.read_issue(owner, parent_repository, number)
            parent = Parent(issue["id"], f"{parent_repository}#{number}", issue["title"])
    values = [
        (name, project["fields"][name]["id"], field_value(project["fields"][name], value))
        for name, value in ticket.fields.items()
    ]
    return Prepared(ticket, project["id"], repository, repository_id, type_id, parent, values)


def field_value(field: dict, value) -> dict:
    """La valeur telle que GitHub l'attend : un choix s'envoie par l'identifiant de son option. Les options
    existent : la commande « ticket » vérifie d'abord que le projet suit sa configuration."""
    option_ids = {option["name"]: option["id"] for option in field["options"]}
    if field["type"] == "SINGLE_SELECT":
        return {"singleSelectOptionId": option_ids[value]}
    if field["type"] == "MULTI_SELECT":
        return {"multiSelectOptionIds": [option_ids[option] for option in value]}
    if field["type"] == "DATE":
        return {"date": str(value)}
    if field["type"] == "NUMBER":
        return {"number": float(value)}
    return {"text": value}


def create(prepared: Prepared) -> Created:
    """Crée le ticket et remplit ses champs. Seule la création elle-même peut lever une erreur."""
    ticket = prepared.ticket
    url = None
    if prepared.repository_id:
        parent_id = prepared.parent.id if prepared.parent else None
        issue = github.create_issue(
            prepared.repository_id, ticket.title, ticket.body, prepared.type_id, parent_id
        )
        url = issue["url"]
        try:
            item_id = github.add_to_project(prepared.project_id, issue["id"])
        except GitHubError as error:
            # Un automatisme du projet peut avoir ajouté le ticket entre-temps (sous-ticket ajouté d'office) :
            # GitHub refuse alors l'ajout, mais le ticket est bien dans le projet, et ses champs se remplissent.
            item_id = _find_added(prepared.project_id, issue["id"])
            if item_id is None:
                failures = [f"Ajout au projet : {error}"]
                if prepared.values:
                    names = ", ".join(name for name, _, _ in prepared.values)
                    failures.append(f"Champs non remplis : {names}.")
                return Created(None, url, failures)
    else:
        item_id = github.add_draft(prepared.project_id, ticket.title, ticket.body)
    failures = []
    for name, field_id, value in prepared.values:
        try:
            github.set_field_value(prepared.project_id, item_id, field_id, value)
        except GitHubError as error:
            failures.append(f"Écriture du champ « {name} » : {error}")
    return Created(item_id, url, failures)


def _find_added(project_id: str, content_id: str) -> str | None:
    """La tâche du projet qui porte déjà ce ticket ; None s'il n'y est pas, ou si GitHub ne le dit pas."""
    try:
        return github.find_project_item(project_id, content_id)
    except GitHubError:
        return None


def verify(prepared: Prepared, created: Created) -> list[str]:
    """Relit le ticket : ce qui manque ou diffère sur GitHub, puis les refus qui l'expliquent. Une liste vide
    veut dire conforme : la relecture fait foi, même si une écriture a semblé échouer."""
    if created.item_id is None:
        return created.failures
    try:
        item = github.read_item(created.item_id)
    except GitHubError as error:
        return [*created.failures, f"Relecture impossible : {error}"]
    found = differences(prepared, item)
    return [*found, *created.failures] if found else []


def differences(prepared: Prepared, item: dict) -> list[str]:
    """Ce que GitHub garde et qui diffère du ticket envoyé ; une liste vide veut dire conforme."""
    ticket = prepared.ticket
    found = []
    if item["title"] != ticket.title:
        found.append(f"Titre : « {item['title']} » sur GitHub.")
    if normalize_text(item["body"]) != normalize_text(ticket.body):
        found.append("Texte : différent de celui du fichier.")
    if prepared.type_id and item["type"] != ticket.type:
        found.append(f"Type : « {item['type']} » sur GitHub, « {ticket.type} » attendu.")
    # GitHub ne distingue pas les majuscules dans le nom d'un dépôt.
    if prepared.parent and (item["parent"] or "").lower() != prepared.parent.address.lower():
        found.append(f"Parent : {item['parent'] or 'aucun'} sur GitHub, {prepared.parent.address} attendu.")
    for name, value in ticket.fields.items():
        expected = _comparable(value)
        actual = item["fields"].get(name)
        if actual != expected:
            found.append(f"Champ « {name} » : « {actual} » sur GitHub, « {expected} » attendu.")
    return found


def _comparable(value):
    if isinstance(value, list):
        return sorted(value)
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return value
