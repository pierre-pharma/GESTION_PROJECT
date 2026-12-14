"""Lecture et contrôle de la configuration d'un projet (projets/<nom>.toml)."""

import tomllib
from pathlib import Path

PROJECTS_DIR = Path(__file__).resolve().parent.parent / "projets"

# Les valeurs que l'API GitHub accepte.
COLORS = {"GRAY", "BLUE", "GREEN", "YELLOW", "ORANGE", "RED", "PINK", "PURPLE"}
SELECT_TYPES = {"SINGLE_SELECT", "MULTI_SELECT"}
FIELD_TYPES = SELECT_TYPES | {"TEXT", "NUMBER", "DATE"}
LAYOUTS = {"BOARD", "TABLE", "ROADMAP"}


class ConfigurationError(Exception):
    """Une configuration absente ou mal formée."""


def load(name: str, directory: Path = PROJECTS_DIR) -> dict:
    path = directory / f"{name}.toml"
    if not path.exists():
        raise ConfigurationError(f"Aucune configuration « {name} » dans {directory}.")
    try:
        config = tomllib.loads(_read_text(path))
    except tomllib.TOMLDecodeError as error:
        raise ConfigurationError(f"Le fichier {path.name} n'est pas un TOML valide : {error}.") from None
    check(config)
    if "readme" in config:
        readme_path = directory / config["readme"]
        if not readme_path.is_file():
            raise ConfigurationError(f"README introuvable : {readme_path}.")
        config["readme_text"] = _read_text(readme_path)
    return config


def _read_text(path: Path) -> str:
    try:
        # Encodage « utf-8-sig » : sous Windows, une marque invisible précède parfois le texte.
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ConfigurationError(f"Le fichier {path.name} n'est pas enregistré en UTF-8.") from None


def check(config: dict) -> None:
    errors: list[str] = []
    _check_texts(config, ("owner", "title", "description", "readme"), "Projet", errors)
    if not config.get("owner"):
        errors.append("Clé « owner » manquante : le compte ou l'organisation propriétaire est obligatoire.")
    if not config.get("title"):
        errors.append("Clé « title » manquante : le titre du projet est obligatoire.")
    if "number" in config and not isinstance(config["number"], int):
        errors.append("La clé « number » doit être un nombre entier.")

    repositories = _blocks(config, "repositories", errors)
    for repository in repositories:
        _check_texts(repository, ("name",), "Dépôt", errors)
        if not repository.get("name"):
            errors.append("Un dépôt n'a pas de « name ».")
    _check_unique(repositories, "dépôts", errors)

    fields = _blocks(config, "fields", errors)
    for field in fields:
        _check_field(field, errors)
    _check_unique(fields, "champs", errors)

    views = _blocks(config, "views", errors)
    for view in views:
        _check_view(view, errors)
    _check_unique(views, "vues", errors)

    field_names = [field.get("name") for field in fields]
    tickets = config.get("tickets", {})
    required = tickets.get("required_fields", []) if isinstance(tickets, dict) else None
    if not _is_text_list(required):
        errors.append("Bloc [tickets] : « required_fields » est une liste de noms de champs.")
        required = []
    for name in required:
        if name not in field_names:
            errors.append(
                f"Clé « tickets.required_fields » : « {name} » n'est pas un champ de la configuration."
            )

    if errors:
        raise ConfigurationError("\n".join(errors))


def _blocks(config: dict, key: str, errors: list[str]) -> list[dict]:
    """Les blocs [[key]] de la configuration ; une autre écriture (repositories = ["mon-api"]) est refusée."""
    blocks = config.get(key, [])
    if _is_table_list(blocks):
        return blocks
    errors.append(f"Clé « {key} » : elle s'écrit en blocs [[{key}]], un par élément.")
    return []


def _is_table_list(value) -> bool:
    return isinstance(value, list) and all(isinstance(item, dict) for item in value)


def _is_text_list(value) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _check_texts(item: dict, keys: tuple[str, ...], label: str, errors: list[str]) -> bool:
    wrong = [key for key in keys if key in item and not isinstance(item[key], str)]
    errors += [f"{label} : « {key} » s'écrit entre guillemets, comme du texte." for key in wrong]
    return not wrong


def _check_field(field: dict, errors: list[str]) -> None:
    name = field.get("name")
    if not _check_texts(field, ("name", "type", "replaces"), f"Champ « {name} »", errors):
        return
    if not name:
        errors.append("Un champ n'a pas de « name ».")
    field_type = field.get("type")
    if field_type not in FIELD_TYPES:
        expected = ", ".join(sorted(FIELD_TYPES))
        errors.append(f"Champ « {name} » : type « {field_type} » inconnu (attendu : {expected}).")
    options = field.get("options", [])
    if not _is_table_list(options):
        errors.append(f"Champ « {name} » : une option s'écrit {{ name = \"…\", color = \"…\" }}.")
        return
    if field_type in SELECT_TYPES and not options:
        errors.append(f"Champ « {name} » : un choix demande au moins une option.")
    if field_type not in SELECT_TYPES and options:
        errors.append(f"Champ « {name} » : seuls SINGLE_SELECT et MULTI_SELECT ont des options.")
    for option in options:
        label = f"Champ « {name} », option « {option.get('name')} »"
        if not _check_texts(option, ("name", "color", "description", "replaces"), label, errors):
            continue
        if not option.get("name"):
            errors.append(f"Champ « {name} » : une option n'a pas de « name ».")
        if option.get("color") not in COLORS:
            expected = ", ".join(sorted(COLORS))
            errors.append(f"{label} : couleur « {option.get('color')} » inconnue (attendu : {expected}).")
    _check_unique(options, f"options du champ « {name} »", errors)


def _check_view(view: dict, errors: list[str]) -> None:
    name = view.get("name")
    if not _check_texts(view, ("name", "layout", "filter", "replaces"), f"Vue « {name} »", errors):
        return
    if not name:
        errors.append("Une vue n'a pas de « name ».")
    layout = view.get("layout")
    if layout not in LAYOUTS:
        expected = ", ".join(sorted(LAYOUTS))
        errors.append(f"Vue « {name} » : disposition « {layout} » inconnue (attendu : {expected}).")
    # GitHub refuse une liste de champs visibles sur une frise.
    if layout == "ROADMAP" and "fields" in view:
        errors.append(f"Vue « {name} » : une frise (ROADMAP) n'a pas de champs visibles.")
    elif not _is_text_list(view.get("fields", [])):
        errors.append(f"Vue « {name} » : « fields » est une liste de noms de champs.")


def _check_unique(items: list[dict], label: str, errors: list[str]) -> None:
    names = [item["name"] for item in items if item.get("name") and isinstance(item["name"], str)]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        errors.append(f"Noms en double dans les {label} : {', '.join(duplicates)}.")
