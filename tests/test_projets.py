"""La commande, de bout en bout (GitHub simulé) : ce qui s'affiche, ce qui s'écrit, et le code de sortie."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import projets
from outils import configuration, github, plan
from outils.github import GitHubError
from outils.tickets import CONVENTIONS

TITLE = {"id": "F0", "type": "TITLE", "options": []}
STATUS = {
    "id": "F1",
    "type": "SINGLE_SELECT",
    "options": [{"id": "s1", "name": "À faire", "color": "BLUE", "description": ""}],
}

TICKET = f"""+++
project = "mon-projet"
repository = "mon-site"
type = "Task"
title = "Adapter la page des commandes"
[fields]
"Status" = "À faire"
+++

> [!NOTE]
> **En bref :** adapter la page des commandes.

## Objectif
Adapter la page.

## Fait quand
- [ ] La page est adaptée

---

## Pour le développement

### Où regarder
`src/commandes/page.ts`

### À faire
Adapter la page.

### À respecter
- {CONVENTIONS}
- Un composant par fichier.

### Vérifier
`npm test`
"""
BODY = TICKET.split("+++\n\n")[1]
WRITES = (
    "create_project",
    "update_project",
    "link_repository",
    "create_field",
    "update_field",
    "create_view",
    "update_view",
    "create_issue",
    "add_to_project",
    "add_draft",
    "set_field_value",
)
READS = (
    "find_project_number",
    "read_owner_id",
    "read_project",
    "read_repository_id",
    "read_issue_types",
    "read_issue",
    "read_item",
    "find_project_item",
)


class Output(io.StringIO):
    def reconfigure(self, **_):
        """La console règle ses erreurs d'affichage ; un texte gardé en mémoire n'en a pas."""


def make_config(**overrides) -> dict:
    options = [{"name": "À faire", "color": "BLUE", "replaces": "Todo"}]
    config = {
        "owner": "mon-organisation",
        "number": 7,
        "title": "Mon application",
        "repositories": [{"name": "mon-api"}, {"name": "mon-site"}],
        "fields": [{"name": "Status", "type": "SINGLE_SELECT", "options": options}],
    }
    config.update(overrides)
    return {key: value for key, value in config.items() if value is not None}


def make_project(**overrides) -> dict:
    project = {
        "id": "P1",
        "number": 7,
        "title": "Mon application",
        "url": "https://exemple.invalid/projet",
        "description": "",
        "readme": "",
        "repositories": ["mon-api", "mon-site"],
        "fields": {"Title": TITLE, "Status": STATUS},
        "views": [],
        "workflows": [{"name": "Item closed", "enabled": True}],
        "item_count": 3,
    }
    project.update(overrides)
    return project


def make_item(**overrides) -> dict:
    item = {
        "title": "Adapter la page des commandes",
        "body": BODY,
        "type": "Task",
        "parent": None,
        "url": "https://exemple.invalid/42",
        "fields": {"Status": "À faire"},
    }
    item.update(overrides)
    return item


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.config = make_config()
        self.start(mock.patch.object(configuration, "load", side_effect=lambda name: self.config))
        # Chaque accès est simulé : aucun test ne peut joindre GitHub.
        self.start(mock.patch.object(github, "graphql", side_effect=AssertionError("appel à GitHub")))
        self.github = {name: self.start(mock.patch.object(github, name)) for name in (*READS, *WRITES)}
        self.github["read_project"].return_value = make_project()
        self.github["read_repository_id"].return_value = "R1"
        self.github["read_issue_types"].return_value = {"Task": "T1"}
        self.github["read_issue"].return_value = {"id": "I12", "title": "Refondre les commandes"}
        self.github["read_item"].return_value = make_item()
        self.github["create_issue"].return_value = {
            "id": "I42",
            "number": 42,
            "url": "https://exemple.invalid/42",
        }
        self.github["add_to_project"].return_value = "IT1"
        self.github["find_project_item"].return_value = None
        self.github["add_draft"].return_value = "IT2"

    def start(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def run_command(self, *arguments: str) -> tuple[int, str, str]:
        output, errors = Output(), Output()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = projets.main(list(arguments))
        return code, output.getvalue(), errors.getvalue()

    def assert_written(self, *names: str):
        self.assertEqual([name for name in WRITES if self.github[name].called], list(names))


class StateTest(CommandTest):
    def test_affiche_le_projet_sans_rien_ecrire(self):
        code, output, _ = self.run_command("etat", "mon-projet")
        self.assertEqual(code, 0)
        for expected in ("« Mon application »", "3 tâche(s)", "mon-api", "Status (choix unique) : À faire"):
            self.assertIn(expected, output)
        self.assertIn("actif    Item closed", output)
        self.assert_written()

    def test_dit_qu_un_projet_n_existe_pas(self):
        self.config = make_config(number=None)
        self.github["find_project_number"].return_value = None
        code, output, _ = self.run_command("etat", "mon-projet")
        self.assertEqual(code, 1)
        self.assertIn("Aucun projet « Mon application » chez mon-organisation.", output)

    def test_affiche_une_erreur_de_github_sans_trace(self):
        self.github["read_project"].side_effect = GitHubError("GitHub refuse la requête : panne.")
        code, _, errors = self.run_command("etat", "mon-projet")
        self.assertEqual((code, errors), (1, "Erreur : GitHub refuse la requête : panne.\n"))


class ApplyTest(CommandTest):
    def test_l_essai_montre_les_ecarts_sans_rien_ecrire(self):
        self.config = make_config(description="Suivi")
        code, output, _ = self.run_command("appliquer", "mon-projet", "--essai")
        self.assertEqual(code, 0)
        self.assertIn("À faire :\n  Mettre à jour le projet : description", output)
        self.assert_written()

    def test_ne_fait_rien_sur_un_projet_a_jour(self):
        for arguments in (("--essai",), ()):
            code, output, _ = self.run_command("appliquer", "mon-projet", *arguments)
            self.assertEqual((code, output), (0, "Le projet correspond déjà à sa configuration.\n"))
        self.assert_written()

    def test_ecrit_puis_relit(self):
        self.config = make_config(description="Suivi")
        self.github["read_project"].side_effect = [make_project(), make_project(description="Suivi")]
        code, output, _ = self.run_command("appliquer", "mon-projet")
        self.assertEqual(code, 0)
        self.assertIn("fait : Mettre à jour le projet : description", output)
        self.assertIn("Relu sur GitHub : le projet correspond à sa configuration.", output)
        self.assert_written("update_project")

    def test_signale_un_ecart_qui_reste_apres_application(self):
        self.config = make_config(description="Suivi")
        code, _, errors = self.run_command("appliquer", "mon-projet")
        self.assertEqual(code, 1)
        self.assertIn("Écarts restants après application", errors)

    def test_l_essai_detaille_un_projet_qui_n_existe_pas_encore(self):
        self.config = make_config(number=None)
        self.github["find_project_number"].return_value = None
        code, output, _ = self.run_command("appliquer", "mon-projet", "--essai")
        self.assertEqual(code, 0)
        self.assertIn("n'existe pas : il sera créé", output)
        self.assertIn("  Lier le dépôt mon-api\n", output)
        self.assertIn("  Mettre à jour le champ « Status » : options\n", output)
        self.assert_written()

    def test_cree_le_projet_absent_et_donne_son_numero(self):
        self.config = make_config(number=None)
        self.github["find_project_number"].return_value = None
        self.github["create_project"].return_value = 7
        blank = {**plan.new_project("Mon application"), "id": "P1"}
        self.github["read_project"].side_effect = [blank, make_project()]
        code, output, _ = self.run_command("appliquer", "mon-projet")
        self.assertEqual(code, 0)
        self.assertIn("Ajouter « number = 7 » à projets/mon-projet.toml.", output)
        self.assert_written("create_project", "link_repository", "update_field")


class TicketTest(CommandTest):
    def run_ticket(self, *arguments: str, text: str = TICKET) -> tuple[int, str, str]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sujet.md"
            path.write_text(text, encoding="utf-8")
            return self.run_command("ticket", str(path), *arguments)

    def test_l_essai_controle_sans_rien_creer(self):
        code, output, _ = self.run_ticket("--essai")
        self.assertEqual(code, 0)
        self.assertIn("Ticket conforme : issue Task dans mon-site, projet « Mon application ».", output)
        self.assertIn("Rien n'a été créé", output)
        self.assert_written()

    def test_l_essai_montre_le_titre_du_parent(self):
        text = TICKET.replace("[fields]", 'parent = "mon-api#12"\n[fields]')
        _, output, _ = self.run_ticket("--essai", text=text)
        self.assertIn("Ticket parent : mon-api#12, « Refondre les commandes ».", output)
        self.github["read_issue"].assert_called_once_with("mon-organisation", "mon-api", 12)

    def test_un_ticket_non_conforme_n_est_pas_cree(self):
        code, _, errors = self.run_ticket(text=TICKET.replace("- [ ] ", ""))
        self.assertEqual(code, 1)
        self.assertIn("Ticket non conforme, rien n'est créé", errors)
        self.assert_written()

    def test_refuse_de_creer_si_les_champs_du_projet_ont_derive(self):
        self.github["read_project"].return_value = make_project(fields={"Title": TITLE})
        code, _, errors = self.run_ticket()
        self.assertEqual(code, 1)
        self.assertIn("Les champs du projet sur GitHub ne suivent pas sa configuration", errors)
        self.assert_written()

    def test_exige_le_numero_du_projet(self):
        self.config = make_config(number=None)
        code, _, errors = self.run_ticket()
        self.assertEqual(code, 1)
        self.assertIn("Indiquer « number » dans projets/mon-projet.toml.", errors)

    def test_cree_puis_relit(self):
        code, output, errors = self.run_ticket()
        self.assertEqual((code, errors), (0, ""))
        self.assertIn("Créé et relu sur GitHub : https://exemple.invalid/42", output)
        self.assert_written("create_issue", "add_to_project", "set_field_value")

    def test_cree_une_tache_sans_depot_et_dit_ou_la_trouver(self):
        self.github["read_item"].return_value = make_item(type=None, url=None)
        code, output, _ = self.run_ticket(text=TICKET.replace('repository = "mon-site"\n', ""))
        self.assertEqual(code, 0)
        self.assertIn("https://exemple.invalid/projet (tâche « Adapter la page des commandes »)", output)
        self.assert_written("add_draft", "set_field_value")

    def test_remplit_le_ticket_qu_un_automatisme_a_deja_ajoute_au_projet(self):
        # Le projet ajoute lui-même les sous-tickets : l'ajout de l'outil est alors refusé, sans rien d'anormal.
        refusal = GitHubError("GitHub refuse la requête : Content already exists in this project.")
        self.github["add_to_project"].side_effect = refusal
        self.github["find_project_item"].return_value = "IT1"
        code, output, errors = self.run_ticket()
        self.assertEqual((code, errors), (0, ""))
        self.assertIn("Créé et relu sur GitHub : https://exemple.invalid/42", output)
        self.assert_written("create_issue", "add_to_project", "set_field_value")

    def test_donne_l_adresse_du_ticket_quand_la_suite_echoue(self):
        # Sans l'adresse, la personne croirait que rien n'est créé, et relancerait : un doublon.
        refusal = GitHubError("GitHub refuse la requête : panne.")
        for step in ("add_to_project", "read_item"):
            with self.subTest(step), mock.patch.object(github, step, side_effect=refusal):
                code, _, errors = self.run_ticket()
                self.assertEqual(code, 1)
                self.assertIn("https://exemple.invalid/42", errors)
                self.assertIn("Ne pas relancer la commande", errors)


if __name__ == "__main__":
    unittest.main()
