"""Un ticket écrit dans un fichier : lecture, puis contrôle de sa forme et de ses champs avant création.

Le fichier est du Markdown précédé d'un en-tête TOML entre deux lignes « +++ » (skill « tickets ») :

    +++
    project = "exemple"
    repository = "mon-site"
    type = "Bug"
    title = "Le tri par date des commandes ignore l'année"

    [fields]
    "Status" = "À faire"
    +++

    > [!WARNING]
    > **En bref :** …

    **Environnement** : … · **Impact** : gênant

    ## Ce qui se passe
    …

Sans « repository », le ticket est une simple tâche du projet, sans dépôt ni type GitHub."""

import datetime
import math
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

# Le résumé qui ouvre le ticket : un encadré dont GitHub tire la couleur, puis une phrase simple. Un bug prend
# celle de son impact (rouge, orange, bleu), une évolution est violette, une tâche bleue.
IMPACT_BOXES = {"bloquant": "CAUTION", "gênant": "WARNING", "mineur": "NOTE"}
TYPE_BOXES = {"Feature": "IMPORTANT", "Task": "NOTE"}
SUMMARY_MAX = 300
# La partie technique, après la description : de quoi coder sans autre explication.
DEVELOPMENT = "Pour le développement"
DEVELOPMENT_PARTS = [
    ("Contexte", False),
    ("Où regarder", True),
    ("À faire", True),
    ("À respecter", True),
    ("Vérifier", True),
]
# La phrase que chaque ticket porte dans « À respecter », avant les conventions relevées dans le code.
CONVENTIONS = (
    "Respecter la façon de coder du dépôt avant toute autre habitude : nommage, structure, style,"
    " commentaires et tests, comme dans le code voisin."
)
# Les sections de chaque type, dans l'ordre ; True : obligatoire.
SECTIONS = {
    "Bug": [
        ("Ce qui se passe", True),
        ("Étapes pour reproduire", True),
        ("Résultat attendu", True),
        ("Références", False),
        ("Journaux", False),
        (DEVELOPMENT, True),
    ],
    "Feature": [
        ("Besoin", True),
        ("Solution proposée", True),
        ("Critères d'acceptation", True),
        ("Hors périmètre", False),
        ("Mise en production", False),
        (DEVELOPMENT, True),
    ],
    "Task": [
        ("Objectif", True),
        ("Fait quand", True),
        ("Mise en production", False),
        (DEVELOPMENT, True),
    ],
}
CHECKLIST_SECTIONS = {"Critères d'acceptation", "Fait quand"}
HEADER_KEYS = {"project", "repository", "type", "title", "parent", "fields"}
TEXT_KEYS = ("project", "repository", "type", "title")
TITLE_MIN, TITLE_MAX = 10, 90
# Les adresses d'exemple neutres restent permises (« camille@test.fr »).
EXAMPLE_DOMAINS = {"test.fr", "exemple.fr", "example.com"}

SECTION_HEADING = re.compile(r"^## (.+?)\s*$")
PART_HEADING = re.compile(r"^### (.+?)\s*$")
SUMMARY = re.compile(r"> \[!([A-Z]+)\]\n(> \*\*En bref :\*\* \S.*(?:\n> .+)*)(?:\n|\Z)")
FACTS = re.compile(
    r"^\*\*Environnement\*\* : \S.* · \*\*Impact\*\* : (bloquant|gênant|mineur)\b.*$", re.MULTILINE
)
# Le trait qui sépare les deux parties. Collé à un texte, il en ferait un titre : une ligne vide le précède.
SEPARATOR = re.compile(r"(?:\A|\n)[ \t]*\n---\s*\Z")
TOP_HEADING = re.compile(r"^#\s")
FENCE = re.compile(r"^\s*```")
# Python accepte aussi « 20261218 » ou « 2026-W51-5 » : seule la forme que GitHub garde est permise.
DATE_TEXT = re.compile(r"\d{4}-\d{2}-\d{2}")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.DOTALL)
CHECKBOX = re.compile(r"^\s*- \[[ xX]\] \S", re.MULTILINE)
# La longueur est bornée (64 caractères avant « @ », la limite d'une adresse) : sans elle, un long extrait de
# journal sans espace prendrait plusieurs secondes.
EMAIL = re.compile(r"[\w.+-]{1,64}@((?:[\w-]+\.)+[\w-]+)")
PHONE = re.compile(r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.]?\d{2}){4}(?!\d)")
# Les formes connues de clés et de jetons. Un mot de passe en clair ne se reconnaît pas : la consigne demeure.
# Un préfixe court (« sk- ») demande aussi un chiffre : sans lui, c'est un nom ordinaire, une classe CSS.
SECRET = re.compile(
    r"(?<![\w-])(?:gh[oprsu]_[A-Za-z0-9]{36,}|github_pat_\w{20,}|glpat-[\w-]{20,}|sk-(?=[\w-]*\d)[\w-]{20,}"
    r"|[rs]k_live_[A-Za-z0-9]{16,}|xox[abeprs]-[\w-]{10,}|AKIA[0-9A-Z]{16}|AIza[\w-]{35}"
    r"|eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]+)"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    # Une adresse avec son mot de passe (« base://compte:motdepasse@serveur »), sauf s'il est déjà masqué.
    r"|\b[a-z][a-z0-9+.-]{0,30}://[^\s/:@]+:(?![*<$\[{])[^\s/@]+@"
)
# Un ticket d'un autre dépôt du projet : « mon-api#12 ».
PARENT = re.compile(r"([\w.-]+)#([1-9]\d*)")
# Un titre peut commencer par une citation, gardée telle quelle : « à faire », `gh`.
OPENING_QUOTES = "«“\"`"
TYPE_PREFIX = re.compile(r"^\s*(\[[^\]]*\]|(bug|feature|task|évolution|tâche)\s*:)", re.IGNORECASE)


class TicketError(Exception):
    """Un ticket illisible ou non conforme."""


@dataclass
class Ticket:
    project: str
    type: str
    title: str
    body: str
    repository: str | None = None
    parent: int | str | None = None
    fields: dict = field(default_factory=dict)


def read(path: Path) -> Ticket:
    if not path.is_file():
        raise TicketError(f"Fichier introuvable : {path}.")
    try:
        # Encodage « utf-8-sig » : sous Windows, une marque invisible précède parfois le texte.
        return parse(path.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError:
        raise TicketError(f"Le fichier {path.name} n'est pas enregistré en UTF-8.") from None


def parse(text: str) -> Ticket:
    lines = text.replace("\r\n", "\n").split("\n")
    if lines[0].strip() != "+++":
        raise TicketError("Le fichier commence par une ligne « +++ », puis l'en-tête TOML.")
    closing = next((index for index, line in enumerate(lines[1:], 1) if line.strip() == "+++"), None)
    if closing is None:
        raise TicketError("L'en-tête n'est pas refermé par une ligne « +++ ».")
    try:
        header = tomllib.loads("\n".join(lines[1:closing]))
    except tomllib.TOMLDecodeError as error:
        raise TicketError(
            f"En-tête TOML invalide : {error}. Un nom de champ s'écrit entre guillemets :"
            ' "Priorité" = "Haute".'
        ) from None

    unknown = sorted(set(header) - HEADER_KEYS)
    if unknown:
        raise TicketError(f"Clés inconnues dans l'en-tête : {', '.join(unknown)}.")
    missing = [key for key in ("project", "type", "title") if not header.get(key)]
    if missing:
        raise TicketError(f"Clés obligatoires manquantes dans l'en-tête : {', '.join(missing)}.")
    not_text = [key for key in TEXT_KEYS if key in header and not isinstance(header[key], str)]
    if not_text:
        raise TicketError(
            f"Clés de l'en-tête à écrire entre guillemets, comme du texte : {', '.join(not_text)}."
        )
    if not isinstance(header.get("fields", {}), dict):
        raise TicketError("La clé « fields » est une table : une ligne [fields], puis un champ par ligne.")
    return Ticket(
        project=header["project"],
        type=header["type"],
        title=header["title"],
        body="\n".join(lines[closing + 1 :]).strip() + "\n",
        repository=header.get("repository"),
        parent=header.get("parent"),
        fields=header.get("fields", {}),
    )


def parent_reference(ticket: Ticket) -> tuple[str | None, int] | None:
    """Le dépôt et le numéro du parent : un numéro seul désigne le dépôt du ticket. None : mal écrit."""
    parent = ticket.parent
    if isinstance(parent, int) and not isinstance(parent, bool) and parent > 0:
        return ticket.repository, parent
    match = PARENT.fullmatch(parent) if isinstance(parent, str) else None
    return (match.group(1), int(match.group(2))) if match else None


def check(ticket: Ticket, config: dict) -> list[str]:
    """Tout ce qui ne va pas dans le ticket ; une liste vide veut dire conforme."""
    return [
        *_check_header(ticket, config),
        *_check_title(ticket.title),
        *_check_sections(ticket),
        *_check_text(f"{ticket.title}\n{ticket.body}"),
        *_check_fields(ticket.fields, config),
    ]


def _check_header(ticket: Ticket, config: dict) -> list[str]:
    errors = []
    if ticket.type not in SECTIONS:
        errors.append(f"Type « {ticket.type} » inconnu (attendu : {', '.join(SECTIONS)}).")
    repositories = [repository["name"] for repository in config.get("repositories", [])]
    known = {name.lower() for name in repositories}
    if ticket.repository and ticket.repository.lower() not in known:
        errors.append(
            f"Dépôt « {ticket.repository} » absent du projet (dépôts : {', '.join(repositories)})."
        )
    if ticket.parent is not None:
        if not ticket.repository:
            errors.append("Un ticket parent demande un dépôt : une tâche sans dépôt n'a pas de parent.")
        reference = parent_reference(ticket)
        if reference is None:
            errors.append(
                "La clé « parent » est le numéro du ticket parent (parent = 12), avec son dépôt s'il est dans"
                ' un autre (parent = "mon-api#12").'
            )
        elif isinstance(ticket.parent, str) and reference[0].lower() not in known:
            errors.append(
                f"Dépôt du parent « {reference[0]} » absent du projet (dépôts : {', '.join(repositories)})."
            )
    return errors


def _check_title(title: str) -> list[str]:
    errors = []
    if not TITLE_MIN <= len(title) <= TITLE_MAX:
        errors.append(f"Titre de {len(title)} caractères : entre {TITLE_MIN} et {TITLE_MAX}.")
    if title and not (title[0].isupper() or title[0].isdigit() or title[0] in OPENING_QUOTES):
        errors.append("Le titre commence par une majuscule.")
    if title.rstrip().endswith("."):
        errors.append("Le titre ne se termine pas par un point.")
    if TYPE_PREFIX.match(title):
        errors.append("Le type se donne par « type », pas dans le titre.")
    return errors


def _check_sections(ticket: Ticket) -> list[str]:
    spec = SECTIONS.get(ticket.type)
    if spec is None:
        return []
    if not ticket.repository:
        # Une idée sans dépôt n'a pas encore de code à désigner : sa partie technique est facultative.
        spec = [(name, required and name != DEVELOPMENT) for name, required in spec]
    preamble, sections, top_headings = _split(ticket.body, SECTION_HEADING)
    errors = [
        f"Titre « {heading} » refusé : une section s'écrit « ## Nom », une sous-partie « ### Nom »."
        for heading in top_headings
    ]
    errors += _check_summary(preamble, ticket.type, spec[0][0])
    names = [name for name, _ in sections]
    if DEVELOPMENT in names[1:]:
        last = names.index(DEVELOPMENT, 1) - 1
        name, text = sections[last]
        if not SEPARATOR.search(text):
            errors.append(f"Un trait « --- », entre deux lignes vides, précède « ## {DEVELOPMENT} ».")
        sections[last] = (name, SEPARATOR.sub("", text))
    errors += _check_outline(sections, spec, "Section", f"pour un {ticket.type}")
    for name, text in sections:
        if name in CHECKLIST_SECTIONS and text.strip() and not CHECKBOX.search(text):
            errors.append(f"Section « {name} » : une liste de cases « - [ ] … ».")
        if name == DEVELOPMENT and text.strip():
            parts = _split(text, PART_HEADING)[1]
            errors += _check_outline(parts, DEVELOPMENT_PARTS, "Sous-partie", f"dans « {DEVELOPMENT} »")
            errors += _check_conventions(dict(parts).get("À respecter", ""))
    return errors


def _check_summary(text: str, ticket_type: str, first_section: str) -> list[str]:
    """L'encadré « En bref », de la couleur attendue, puis pour un bug son environnement et son impact."""
    errors = []
    text = text.strip()
    expected = TYPE_BOXES.get(ticket_type)
    facts = FACTS.search(text) if ticket_type == "Bug" else None
    if facts:
        expected = IMPACT_BOXES[facts.group(1)]
    elif ticket_type == "Bug":
        errors.append(
            "Sous le résumé, un bug donne une ligne « **Environnement** : … · **Impact** : … »"
            f" (impact : {', '.join(IMPACT_BOXES)})."
        )
    summary = SUMMARY.match(text)
    if not summary:
        box = expected or "WARNING"
        errors.append(f"Le texte commence par un encadré : « > [!{box}] », puis « > **En bref :** … ».")
        return errors
    if expected and summary.group(1) != expected:
        box = summary.group(1)
        errors.append(f"Encadré « [!{box}] » : la couleur attendue ici est « [!{expected}] ».")
    length = len(" ".join(summary.group(2).replace("> ", "").split()))
    if length > SUMMARY_MAX:
        errors.append(f"Résumé de {length} caractères : {SUMMARY_MAX} au plus, en phrases simples.")
    rest = text[summary.end() :]
    if facts:
        # Collée à l'encadré, la ligne s'afficherait dedans.
        if rest.split("\n", 1)[0].strip():
            errors.append("Une ligne vide sépare le résumé de la ligne « **Environnement** : … ».")
        rest = rest.replace(facts.group(0), "", 1)
    if rest.strip():
        errors.append(f"Après le résumé, le texte continue directement par « ## {first_section} ».")
    return errors


def _check_conventions(text: str) -> list[str]:
    """La phrase sur la façon de coder du dépôt, puis au moins une règle précise : seule, elle reste vague."""
    if not text.strip():
        return []
    # La phrase peut être en gras, en citation, ou coupée sur plusieurs lignes.
    flat = " ".join(text.replace("**", "").split())
    if CONVENTIONS not in flat:
        return [f"Sous-partie « À respecter » : elle contient la phrase « {CONVENTIONS} »."]
    if not flat.replace(CONVENTIONS, "").strip(" -*>"):
        return ["Sous-partie « À respecter » : citer aussi les conventions relevées dans le code du dépôt."]
    return []


def _split(text: str, heading: re.Pattern) -> tuple[str, list[tuple[str, str]], list[str]]:
    """Le texte avant la première section, chaque section avec son contenu, puis les titres « # », refusés.
    Dans un bloc de code, un titre n'en est pas un."""
    blocks: list[tuple[str, list[str]]] = [("", [])]
    top_headings = []
    in_code = False
    for line in text.split("\n"):
        if FENCE.match(line):
            in_code = not in_code
        match = None if in_code else heading.match(line)
        if match:
            blocks.append((match.group(1), []))
        elif not in_code and TOP_HEADING.match(line):
            top_headings.append(line.strip())
        else:
            blocks[-1][1].append(line)
    preamble, *sections = [(name, "\n".join(lines)) for name, lines in blocks]
    return preamble[1], sections, top_headings


def _check_outline(
    sections: list[tuple[str, str]], spec: list[tuple[str, bool]], kind: str, where: str
) -> list[str]:
    """Les noms attendus, sans doublon, dans l'ordre, aucun obligatoire absent, aucun vide."""
    errors = []
    order = [name for name, _ in spec]
    names = [name for name, _ in sections]
    for name in names:
        if name not in order:
            errors.append(f"{kind} « {name} » inconnue {where} ({kind.lower()}s : {', '.join(order)}).")
    for name in sorted({name for name in names if names.count(name) > 1}):
        errors.append(f"{kind} « {name} » en double.")
    known = [name for name in names if name in order]
    if known != sorted(known, key=order.index):
        errors.append(f"{kind}s dans le désordre ; l'ordre est : {', '.join(order)}.")
    for name, required in spec:
        if required and name not in names:
            errors.append(f"{kind} obligatoire manquante : « {name} ».")
    errors += [f"{kind} « {name} » vide." for name, text in sections if not text.strip()]
    return errors


def _check_text(text: str) -> list[str]:
    errors = []
    prose = CODE.sub("", text)
    if "—" in prose:
        errors.append("Tiret cadratin « — » : le remplacer par « : », « , », « ; » ou deux phrases.")
    if re.search(r"e-mail", prose, re.IGNORECASE):
        errors.append("Écrire « email », jamais « e-mail ».")
    if "..." in prose:
        errors.append("Écrire « … », jamais « ... ».")
    for match in EMAIL.finditer(text):
        if match.group(1).lower() not in EXAMPLE_DOMAINS:
            errors.append(f"Adresse email « {match.group(0)} » : désigner la personne par un identifiant.")
    for match in PHONE.finditer(text):
        errors.append(f"Numéro de téléphone « {match.group(0)} » : aucune donnée personnelle dans un ticket.")
    for match in SECRET.finditer(text):
        # Le début suffit à le retrouver : le message ne recopie pas le secret.
        errors.append(f"Clé, jeton ou mot de passe « {match.group(0)[:6]}… » : aucun secret dans un ticket.")
    return errors


def _check_fields(values: dict, config: dict) -> list[str]:
    errors = []
    fields = {field["name"]: field for field in config.get("fields", [])}
    for name in config.get("tickets", {}).get("required_fields", []):
        if name not in values:
            errors.append(f"Champ obligatoire manquant : « {name} ».")
    for name, value in values.items():
        field_spec = fields.get(name)
        if field_spec is None:
            errors.append(f"Champ « {name} » inconnu (champs : {', '.join(fields)}).")
            continue
        options = [option["name"] for option in field_spec.get("options", [])]
        allowed = f"valeurs permises : {', '.join(options)}"
        field_type = field_spec["type"]
        if field_type == "SINGLE_SELECT" and value not in options:
            errors.append(f"Champ « {name} » : « {value} » n'existe pas ; {allowed}.")
        elif field_type == "MULTI_SELECT" and not _is_option_list(value, options):
            errors.append(f"Champ « {name} » : une liste sans doublon, non vide ; {allowed}.")
        elif field_type == "DATE" and not _is_date(value):
            errors.append(f"Champ « {name} » : une date AAAA-MM-JJ.")
        elif field_type == "NUMBER" and not _is_number(value):
            errors.append(f"Champ « {name} » : un nombre.")
        elif field_type == "TEXT" and (not isinstance(value, str) or not value.strip()):
            errors.append(f"Champ « {name} » : un texte non vide.")
    return errors


def _is_option_list(value, options: list[str]) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(item in options for item in value)
        and len(set(value)) == len(value)
    )


def _is_number(value) -> bool:
    # TOML connaît « inf » et « nan », pas GitHub.
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def _is_date(value) -> bool:
    if isinstance(value, datetime.datetime):
        return False
    if isinstance(value, datetime.date):
        return True
    if not isinstance(value, str) or not DATE_TEXT.fullmatch(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True
