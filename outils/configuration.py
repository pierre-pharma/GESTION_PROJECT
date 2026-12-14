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
    with path.open("rb") as file:
        try:
            config = tomllib.load(file)
        except tomllib.TOMLDecodeError as error:
            raise ConfigurationError(f"Le fichier {path.name} n'est pas un TOML valide : {error}.") from None
    if "readme" in config:
        readme_path = directory / config["readme"]
        if not readme_path.exists():
            raise ConfigurationError(f"README introuvable : {readme_path}.")
        config["readme_text"] = readme_path.read_text(encoding="utf-8")
    check(config)
    return config


def check(config: dict) -> None:
    errors: list[str] = []
    if not config.get("owner"):
        errors.append("Clé « owner » manquante : le compte ou l'organisation propriétaire est obligatoire.")
    if not config.get("title"):
        errors.append("Clé « title » manquante : le titre du projet est obligatoire.")
    if "number" in config and not isinstance(config["number"], int):
        errors.append("La clé « number » doit être un nombre entier.")

    repositories = config.get("repositories", [])
    for repository in repositories:
        if not repository.get("name"):
            errors.append("Un dépôt n'a pas de « name ».")
    _check_unique(repositories, "dépôts", errors)

    fields = config.get("fields", [])
    for field in fields:
        _check_field(field, errors)
    _check_unique(fields, "champs", errors)

    views = config.get("views", [])
    for view in views:
        _check_view(view, errors)
    _check_unique(views, "vues", errors)

    field_names = {field.get("name") for field in fields}
    for name in config.get("tickets", {}).get("required_fields", []):
        if name not in field_names:
            errors.append(
                f"Clé « tickets.required_fields » : « {name} » n'est pas un champ de la configuration."
            )

    if errors:
        raise ConfigurationError("\n".join(errors))


def _check_field(field: dict, errors: list[str]) -> None:
    name = field.get("name")
    if not name:
        errors.append("Un champ n'a pas de « name ».")
    field_type = field.get("type")
    if field_type not in FIELD_TYPES:
        expected = ", ".join(sorted(FIELD_TYPES))
        errors.append(f"Champ « {name} » : type « {field_type} » inconnu (attendu : {expected}).")
    options = field.get("options", [])
    if field_type in SELECT_TYPES and not options:
        errors.append(f"Champ « {name} » : un choix demande au moins une option.")
    if field_type not in SELECT_TYPES and options:
        errors.append(f"Champ « {name} » : seuls SINGLE_SELECT et MULTI_SELECT ont des options.")
    for option in options:
        if not option.get("name"):
            errors.append(f"Champ « {name} » : une option n'a pas de « name ».")
        if option.get("color") not in COLORS:
            expected = ", ".join(sorted(COLORS))
            errors.append(
                f"Champ « {name} », option « {option.get('name')} » : couleur « {option.get('color')} »"
                f" inconnue (attendu : {expected})."
            )
    _check_unique(options, f"options du champ « {name} »", errors)


def _check_view(view: dict, errors: list[str]) -> None:
    name = view.get("name")
    if not name:
        errors.append("Une vue n'a pas de « name ».")
    layout = view.get("layout")
    if layout not in LAYOUTS:
        expected = ", ".join(sorted(LAYOUTS))
        errors.append(f"Vue « {name} » : disposition « {layout} » inconnue (attendu : {expected}).")
    # GitHub refuse une liste de champs visibles sur une frise.
    if layout == "ROADMAP" and "fields" in view:
        errors.append(f"Vue « {name} » : une frise (ROADMAP) n'a pas de champs visibles.")


def _check_unique(items: list[dict], label: str, errors: list[str]) -> None:
    names = [item.get("name") for item in items]
    duplicates = sorted({name for name in names if name and names.count(name) > 1})
    if duplicates:
        errors.append(f"Noms en double dans les {label} : {', '.join(duplicates)}.")
