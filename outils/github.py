"""Accès à GitHub par la CLI gh : lecture de l'état d'un projet, puis les écritures une à une."""

import json
import os
import shutil
import subprocess

# Emplacement par défaut sous Windows : un terminal ouvert avant l'installation ne trouve pas « gh ».
DEFAULT_GH_PATH = r"C:\Program Files\GitHub CLI\gh.exe"

OPTION_INPUTS = {
    "SINGLE_SELECT": ("singleSelectOptions", "ProjectV2SingleSelectFieldOptionInput"),
    "MULTI_SELECT": ("multiSelectOptions", "ProjectV2MultiSelectFieldOptionInput"),
}

PROJECT_SELECTION = """
  id number title url shortDescription readme
  repositories(first: 100) { nodes { name } }
  fields(first: 100) { nodes {
    ... on ProjectV2Field { id name dataType }
    ... on ProjectV2SingleSelectField { id name dataType options { id name color description } }
    ... on ProjectV2MultiSelectField { id name dataType multiSelectOptions { id name color description } }
    ... on ProjectV2IterationField { id name dataType }
  } }
  views(first: 100) { nodes {
    id name layout filter
    fields(first: 100) { nodes { ... on ProjectV2FieldCommon { name } } }
  } }
  workflows(first: 100) { nodes { name enabled } }
  items(first: 1) { totalCount }
"""


class GitHubError(Exception):
    """Une requête refusée par GitHub, ou gh absent."""


def graphql(query: str, **variables) -> dict:
    # La requête passe par l'entrée standard : un README long dépasserait la longueur permise d'une
    # ligne de commande sous Windows.
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    command = [os.environ.get("GH_PATH") or shutil.which("gh") or DEFAULT_GH_PATH]
    try:
        result = subprocess.run(
            [*command, "api", "graphql", "--input", "-"], input=body, capture_output=True
        )
    except FileNotFoundError:
        raise GitHubError(
            "GitHub CLI introuvable : l'installer, ou donner son chemin dans la variable GH_PATH."
        ) from None
    try:
        output = json.loads(result.stdout.decode("utf-8") or "{}")
    except ValueError:
        # Une panne de GitHub peut répondre par une page web : c'est alors gh qui dit ce qui s'est passé.
        output = {}
    errors = output.get("errors") or []
    if result.returncode != 0 or errors:
        # Le détail vient de GitHub ou de gh, en anglais : il est cité tel quel.
        detail = " ; ".join(error.get("message", "") for error in errors)
        detail = detail or result.stderr.decode("utf-8", "replace").strip()
        raise GitHubError(f"GitHub refuse la requête : {detail.rstrip('.')}.")
    if "data" not in output:
        raise GitHubError("Réponse de GitHub illisible.")
    return output["data"]


def read_owner_id(owner: str) -> str:
    data = graphql("query($owner: String!) { repositoryOwner(login: $owner) { id } }", owner=owner)
    if data["repositoryOwner"] is None:
        raise GitHubError(f"Compte ou organisation « {owner} » introuvable.")
    return data["repositoryOwner"]["id"]


def find_project_number(owner: str, title: str) -> int | None:
    """Le numéro du projet qui porte exactement ce titre, pour ne pas le créer deux fois."""
    data = graphql(
        """query($owner: String!, $title: String!) { repositoryOwner(login: $owner) {
          ... on ProjectV2Owner { projectsV2(first: 50, query: $title) { nodes { number title } } } } }""",
        owner=owner,
        title=title,
    )
    if data["repositoryOwner"] is None:
        raise GitHubError(f"Compte ou organisation « {owner} » introuvable.")
    numbers = [
        project["number"]
        for project in data["repositoryOwner"]["projectsV2"]["nodes"]
        if project["title"] == title
    ]
    if len(numbers) > 1:
        raise GitHubError(f"Plusieurs projets s'appellent « {title} » : indiquer « number ».")
    return numbers[0] if numbers else None


def read_project(owner: str, number: int) -> dict:
    data = graphql(
        "query($owner: String!, $number: Int!) { repositoryOwner(login: $owner) {"
        f" ... on ProjectV2Owner {{ projectV2(number: $number) {{ {PROJECT_SELECTION} }} }} }} }}",
        owner=owner,
        number=number,
    )
    if data["repositoryOwner"] is None:
        raise GitHubError(f"Compte ou organisation « {owner} » introuvable.")
    raw = data["repositoryOwner"]["projectV2"]
    fields = {}
    for node in raw["fields"]["nodes"]:
        options = node.get("options") or node.get("multiSelectOptions") or []
        fields[node["name"]] = {"id": node["id"], "type": node["dataType"], "options": options}
    views = [
        {
            "id": view["id"],
            "name": view["name"],
            "layout": view["layout"].removesuffix("_LAYOUT"),
            "filter": view["filter"] or "",
            "fields": [field["name"] for field in view["fields"]["nodes"] if field],
        }
        for view in raw["views"]["nodes"]
    ]
    return {
        "id": raw["id"],
        "number": raw["number"],
        "title": raw["title"],
        "url": raw["url"],
        "description": raw["shortDescription"] or "",
        "readme": raw["readme"] or "",
        "repositories": [repository["name"] for repository in raw["repositories"]["nodes"]],
        "fields": fields,
        "views": views,
        "workflows": raw["workflows"]["nodes"],
        "item_count": raw["items"]["totalCount"],
    }


def create_project(owner_id: str, title: str) -> int:
    data = graphql(
        """mutation($owner: ID!, $title: String!) {
          createProjectV2(input: {ownerId: $owner, title: $title}) { projectV2 { number } } }""",
        owner=owner_id,
        title=title,
    )
    return data["createProjectV2"]["projectV2"]["number"]


def update_project(project_id: str, title: str, description: str, readme: str) -> None:
    graphql(
        """mutation($project: ID!, $title: String!, $description: String!, $readme: String!) {
          updateProjectV2(input: {projectId: $project, title: $title, shortDescription: $description,
            readme: $readme}) { projectV2 { id } } }""",
        project=project_id,
        title=title,
        description=description,
        readme=readme,
    )


def read_repository_id(owner: str, name: str) -> str:
    data = graphql(
        "query($owner: String!, $name: String!) { repository(owner: $owner, name: $name) { id } }",
        owner=owner,
        name=name,
    )
    return data["repository"]["id"]


def link_repository(project_id: str, owner: str, name: str) -> None:
    graphql(
        """mutation($project: ID!, $repository: ID!) {
          linkProjectV2ToRepository(input: {projectId: $project, repositoryId: $repository}) {
            repository { id } } }""",
        project=project_id,
        repository=read_repository_id(owner, name),
    )


def create_field(project_id: str, name: str, field_type: str, options: list[dict] | None) -> str:
    argument, declaration = "", ""
    variables = {"project": project_id, "name": name, "type": field_type}
    if field_type in OPTION_INPUTS:
        key, input_type = OPTION_INPUTS[field_type]
        argument, declaration = f", {key}: $options", f", $options: [{input_type}!]"
        variables["options"] = options
    data = graphql(
        f"""mutation($project: ID!, $name: String!, $type: ProjectV2CustomFieldType!{declaration}) {{
          createProjectV2Field(input: {{projectId: $project, name: $name, dataType: $type{argument}}}) {{
            projectV2Field {{ ... on ProjectV2FieldCommon {{ id }} }} }} }}""",
        **variables,
    )
    return data["createProjectV2Field"]["projectV2Field"]["id"]


def update_field(field_id: str, name: str, field_type: str, options: list[dict] | None) -> None:
    argument, declaration = "", ""
    variables = {"field": field_id, "name": name}
    if field_type in OPTION_INPUTS:
        key, input_type = OPTION_INPUTS[field_type]
        argument, declaration = f", {key}: $options", f", $options: [{input_type}!]"
        variables["options"] = options
    graphql(
        f"""mutation($field: ID!, $name: String!{declaration}) {{
          updateProjectV2Field(input: {{fieldId: $field, name: $name{argument}}}) {{
            projectV2Field {{ ... on ProjectV2FieldCommon {{ id }} }} }} }}""",
        **variables,
    )


def create_view(project_id: str, name: str, layout: str, field_ids: list[str] | None) -> str:
    data = graphql(
        """mutation($project: ID!, $name: String!, $layout: ProjectV2ViewLayout!,
            $configuration: ProjectV2ViewConfigurationInput) {
          createProjectV2View(input: {projectId: $project, name: $name, layout: $layout,
            configuration: $configuration}) { projectV2View { id } } }""",
        project=project_id,
        name=name,
        layout=f"{layout}_LAYOUT",
        configuration={"visibleFieldIds": field_ids} if field_ids is not None else None,
    )
    return data["createProjectV2View"]["projectV2View"]["id"]


def read_issue_types(owner: str) -> dict[str, str] | None:
    """Les types de ticket de l'organisation (Bug, Feature, Task…), par nom. None pour un compte personnel :
    GitHub ne lui en donne pas."""
    data = graphql(
        """query($owner: String!) { repositoryOwner(login: $owner) { __typename
          ... on Organization { issueTypes(first: 50) { nodes { id name isEnabled } } } } }""",
        owner=owner,
    )
    if data["repositoryOwner"] is None:
        raise GitHubError(f"Compte ou organisation « {owner} » introuvable.")
    if data["repositoryOwner"]["__typename"] != "Organization":
        return None
    nodes = data["repositoryOwner"]["issueTypes"]["nodes"]
    return {node["name"]: node["id"] for node in nodes if node["isEnabled"]}


def read_issue(owner: str, repository: str, number: int) -> dict:
    data = graphql(
        """query($owner: String!, $name: String!, $number: Int!) {
          repository(owner: $owner, name: $name) { issue(number: $number) { id title } } }""",
        owner=owner,
        name=repository,
        number=number,
    )
    if data["repository"]["issue"] is None:
        raise GitHubError(f"Ticket #{number} introuvable dans {repository}.")
    return data["repository"]["issue"]


def create_issue(
    repository_id: str, title: str, body: str, type_id: str | None, parent_id: str | None
) -> dict:
    data = graphql(
        """mutation($repository: ID!, $title: String!, $body: String!, $type: ID, $parent: ID) {
          createIssue(input: {repositoryId: $repository, title: $title, body: $body, issueTypeId: $type,
            parentIssueId: $parent}) { issue { id number url } } }""",
        repository=repository_id,
        title=title,
        body=body,
        type=type_id,
        parent=parent_id,
    )
    return data["createIssue"]["issue"]


def add_to_project(project_id: str, content_id: str) -> str:
    data = graphql(
        """mutation($project: ID!, $content: ID!) {
          addProjectV2ItemById(input: {projectId: $project, contentId: $content}) { item { id } } }""",
        project=project_id,
        content=content_id,
    )
    return data["addProjectV2ItemById"]["item"]["id"]


def find_project_item(project_id: str, content_id: str) -> str | None:
    """La tâche du projet qui porte déjà ce ticket, ou None."""
    data = graphql(
        """query($content: ID!) { node(id: $content) { ... on Issue {
          projectItems(first: 50) { nodes { id project { id } } } } } }""",
        content=content_id,
    )
    items = ((data.get("node") or {}).get("projectItems") or {}).get("nodes") or []
    return next((item["id"] for item in items if item and item["project"]["id"] == project_id), None)


def add_draft(project_id: str, title: str, body: str) -> str:
    data = graphql(
        """mutation($project: ID!, $title: String!, $body: String!) {
          addProjectV2DraftIssue(input: {projectId: $project, title: $title, body: $body}) {
            projectItem { id } } }""",
        project=project_id,
        title=title,
        body=body,
    )
    return data["addProjectV2DraftIssue"]["projectItem"]["id"]


def set_field_value(project_id: str, item_id: str, field_id: str, value: dict) -> None:
    graphql(
        """mutation($project: ID!, $item: ID!, $field: ID!, $value: ProjectV2FieldValue!) {
          updateProjectV2ItemFieldValue(input: {projectId: $project, itemId: $item, fieldId: $field,
            value: $value}) { projectV2Item { id } } }""",
        project=project_id,
        item=item_id,
        field=field_id,
        value=value,
    )


def read_item(item_id: str) -> dict:
    """Une tâche du projet telle que GitHub la garde : texte, type, parent et valeur de chaque champ."""
    field_name = "field { ... on ProjectV2FieldCommon { name } }"
    data = graphql(
        f"""query($item: ID!) {{ node(id: $item) {{ ... on ProjectV2Item {{
          content {{
            ... on Issue {{ url title body issueType {{ name }}
              parent {{ number repository {{ name }} }} }}
            ... on DraftIssue {{ title body }}
          }}
          fieldValues(first: 50) {{ nodes {{
            ... on ProjectV2ItemFieldSingleSelectValue {{ name {field_name} }}
            ... on ProjectV2ItemFieldMultiSelectValue {{ options {{ name }} {field_name} }}
            ... on ProjectV2ItemFieldDateValue {{ date {field_name} }}
            ... on ProjectV2ItemFieldNumberValue {{ number {field_name} }}
            ... on ProjectV2ItemFieldTextValue {{ text {field_name} }}
          }} }} }} }} }}""",
        item=item_id,
    )
    content = data["node"]["content"]
    parent = content.get("parent")
    values = {}
    for node in data["node"]["fieldValues"]["nodes"]:
        if not node:
            continue
        if "options" in node:
            value = sorted(option["name"] for option in node["options"])
        else:
            value = next(node[key] for key in ("name", "date", "number", "text") if key in node)
        values[node["field"]["name"]] = value
    return {
        "title": content["title"],
        "body": content["body"] or "",
        "type": (content.get("issueType") or {}).get("name"),
        "parent": f"{parent['repository']['name']}#{parent['number']}" if parent else None,
        "url": content.get("url"),
        "fields": values,
    }


def update_view(
    view_id: str, name: str, layout: str, field_ids: list[str] | None, filter_text: str | None
) -> None:
    # Le nom est toujours envoyé : GitHub refuse la mise à jour d'une vue sans lui.
    graphql(
        """mutation($view: ID!, $name: String!, $layout: ProjectV2ViewLayout,
            $configuration: ProjectV2ViewConfigurationInput, $filter: String) {
          updateProjectV2View(input: {viewId: $view, name: $name, layout: $layout,
            configuration: $configuration, filter: $filter}) { projectV2View { id } } }""",
        view=view_id,
        name=name,
        layout=f"{layout}_LAYOUT",
        configuration={"visibleFieldIds": field_ids} if field_ids is not None else None,
        filter=filter_text,
    )
