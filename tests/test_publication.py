"""La création d'un ticket (GitHub simulé), les valeurs envoyées, et la comparaison avec ce qu'il garde."""

import datetime
import unittest
from unittest import mock

from outils import publication
from outils.github import GitHubError
from outils.publication import Created, Parent, Prepared, create, differences, field_value, prepare, verify
from outils.tickets import Ticket, TicketError

SIZE = {"type": "SINGLE_SELECT", "options": [{"id": "o1", "name": "S"}, {"id": "o2", "name": "M"}]}
PARTS = {"type": "MULTI_SELECT", "options": [{"id": "p1", "name": "Back"}, {"id": "p2", "name": "Admin"}]}
START = {"type": "DATE", "options": []}

CONFIG = {"owner": "Organisation", "repositories": [{"name": "BACK"}, {"name": "ADMIN"}]}
REFUSAL = GitHubError("GitHub refuse la requête : panne.")
PROJECT = {
    "id": "P1",
    "fields": {
        "Taille": {"id": "F1", **SIZE},
        "Parties": {"id": "F2", **PARTS},
        "Début": {"id": "F3", **START},
    },
}
VALUES = [
    ("Taille", "F1", {"singleSelectOptionId": "o1"}),
    ("Parties", "F2", {"multiSelectOptionIds": ["p1", "p2"]}),
    ("Début", "F3", {"date": "2026-12-14"}),
]


def make_ticket(**overrides) -> Ticket:
    ticket = Ticket(
        project="mon-projet",
        type="Bug",
        title="Le tri par date ignore l'année",
        body="## Ce qui se passe\nTexte.\n",
        repository="BACK",
        fields={"Taille": "S", "Parties": ["Back", "Admin"], "Début": datetime.date(2026, 12, 14)},
    )
    for key, value in overrides.items():
        setattr(ticket, key, value)
    return ticket


def make_item(**overrides) -> dict:
    item = {
        "title": "Le tri par date ignore l'année",
        "body": "## Ce qui se passe\r\nTexte.",
        "type": "Bug",
        "parent": None,
        "fields": {"Taille": "S", "Parties": ["Admin", "Back"], "Début": "2026-12-14"},
    }
    item.update(overrides)
    return item


def sent(ticket: Ticket, type_id: str | None = "T1", parent: Parent | None = None) -> Prepared:
    """Le ticket tel qu'il est parti : avec un type si son dépôt est dans une organisation."""
    repository_id, type_id = ("R1", type_id) if ticket.repository else (None, None)
    return Prepared(ticket, "P1", ticket.repository, repository_id, type_id, parent, [])


class SimulatedGitHubTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(publication, "github")
        self.github = patcher.start()
        self.addCleanup(patcher.stop)
        self.github.read_repository_id.return_value = "R1"
        self.github.read_issue_types.return_value = {"Bug": "T1", "Task": "T2"}
        self.github.read_issue.return_value = {"id": "I12", "title": "Refondre les commandes"}
        self.github.create_issue.return_value = {
            "id": "I1",
            "number": 13,
            "url": "https://exemple.invalid/13",
        }
        self.github.add_to_project.return_value = "IT1"
        self.github.find_project_item.return_value = None
        self.github.add_draft.return_value = "IT2"

    def assert_nothing_written(self):
        for write in ("create_issue", "add_to_project", "add_draft", "set_field_value"):
            getattr(self.github, write).assert_not_called()


class PrepareTest(SimulatedGitHubTest):
    def test_resout_depot_type_parent_et_options_sans_rien_ecrire(self):
        prepared = prepare(make_ticket(repository="back", parent=12), CONFIG, PROJECT)
        self.assertEqual(prepared.repository, "BACK")
        self.assertEqual((prepared.repository_id, prepared.type_id), ("R1", "T1"))
        self.assertEqual(prepared.parent, Parent("I12", "BACK#12", "Refondre les commandes"))
        self.github.read_issue.assert_called_once_with("Organisation", "BACK", 12)
        self.assertEqual(prepared.values, VALUES)
        self.assert_nothing_written()

    def test_cherche_le_parent_dans_le_depot_qu_il_nomme(self):
        prepared = prepare(make_ticket(parent="admin#12"), CONFIG, PROJECT)
        self.github.read_issue.assert_called_once_with("Organisation", "ADMIN", 12)
        self.assertEqual((prepared.repository, prepared.parent.address), ("BACK", "ADMIN#12"))

    def test_refuse_un_type_absent_de_l_organisation_avant_toute_ecriture(self):
        self.github.read_issue_types.return_value = {"Task": "T2"}
        with self.assertRaisesRegex(TicketError, "Type « Bug » absent de Organisation"):
            prepare(make_ticket(), CONFIG, PROJECT)
        self.assert_nothing_written()

    def test_un_compte_personnel_cree_l_issue_sans_type(self):
        self.github.read_issue_types.return_value = None
        prepared = prepare(make_ticket(), CONFIG, PROJECT)
        self.assertEqual((prepared.repository_id, prepared.type_id), ("R1", None))
        create(prepared)
        ticket = make_ticket()
        self.github.create_issue.assert_called_once_with("R1", ticket.title, ticket.body, None, None)

    def test_une_tache_sans_depot_ne_lit_ni_depot_ni_type(self):
        prepared = prepare(make_ticket(repository=None), CONFIG, PROJECT)
        self.assertIsNone(prepared.repository_id)
        self.github.read_repository_id.assert_not_called()
        self.github.read_issue_types.assert_not_called()


class CreateTest(SimulatedGitHubTest):
    def test_cree_l_issue_l_ajoute_au_projet_puis_remplit_ses_champs(self):
        created = create(prepare(make_ticket(parent=12), CONFIG, PROJECT))
        self.assertEqual(created, Created("IT1", "https://exemple.invalid/13", []))
        writes = [call for call in self.github.mock_calls if not call[0].startswith("read_")]
        ticket = make_ticket()
        self.assertEqual(
            writes,
            [
                mock.call.create_issue("R1", ticket.title, ticket.body, "T1", "I12"),
                mock.call.add_to_project("P1", "I1"),
                *[mock.call.set_field_value("P1", "IT1", field_id, value) for _, field_id, value in VALUES],
            ],
        )

    def test_cree_une_tache_sans_depot_dans_le_projet(self):
        ticket = make_ticket(repository=None)
        self.assertEqual(create(prepare(ticket, CONFIG, PROJECT)), Created("IT2", None, []))
        self.github.add_draft.assert_called_once_with("P1", ticket.title, ticket.body)
        self.github.create_issue.assert_not_called()
        self.assertEqual(self.github.set_field_value.call_count, len(VALUES))

    def test_une_creation_refusee_se_leve_car_rien_n_existe(self):
        self.github.create_issue.side_effect = REFUSAL
        with self.assertRaises(GitHubError):
            create(prepare(make_ticket(), CONFIG, PROJECT))

    def test_garde_l_adresse_du_ticket_que_le_projet_refuse(self):
        self.github.add_to_project.side_effect = REFUSAL
        created = create(prepare(make_ticket(), CONFIG, PROJECT))
        self.assertEqual((created.item_id, created.url), (None, "https://exemple.invalid/13"))
        self.assertEqual(created.failures[1], "Champs non remplis : Taille, Parties, Début.")
        self.github.set_field_value.assert_not_called()

    def test_retrouve_le_ticket_qu_un_automatisme_a_deja_ajoute_au_projet(self):
        self.github.add_to_project.side_effect = GitHubError(
            "GitHub refuse la requête : Content already exists in this project."
        )
        self.github.find_project_item.return_value = "IT9"
        created = create(prepare(make_ticket(), CONFIG, PROJECT))
        self.assertEqual(created, Created("IT9", "https://exemple.invalid/13", []))
        self.github.find_project_item.assert_called_once_with("P1", "I1")
        self.assertEqual(
            self.github.set_field_value.mock_calls,
            [mock.call("P1", "IT9", field_id, value) for _, field_id, value in VALUES],
        )

    def test_garde_le_refus_de_l_ajout_quand_la_recherche_du_ticket_echoue(self):
        self.github.add_to_project.side_effect = REFUSAL
        self.github.find_project_item.side_effect = REFUSAL
        created = create(prepare(make_ticket(), CONFIG, PROJECT))
        self.assertEqual((created.item_id, created.failures[0]), (None, f"Ajout au projet : {REFUSAL}"))
        self.github.set_field_value.assert_not_called()

    def test_ne_parle_pas_de_champs_quand_le_ticket_n_en_a_pas(self):
        self.github.add_to_project.side_effect = REFUSAL
        created = create(prepare(make_ticket(fields={}), CONFIG, PROJECT))
        self.assertEqual(created.failures, [f"Ajout au projet : {REFUSAL}"])

    def test_un_champ_refuse_n_empeche_pas_les_suivants(self):
        self.github.set_field_value.side_effect = [REFUSAL, None, None]
        created = create(prepare(make_ticket(), CONFIG, PROJECT))
        self.assertEqual(created.item_id, "IT1")
        self.assertEqual(created.failures, [f"Écriture du champ « Taille » : {REFUSAL}"])
        self.assertEqual(self.github.set_field_value.call_count, len(VALUES))


class VerifyTest(SimulatedGitHubTest):
    def test_ne_releve_rien_sur_un_ticket_conforme(self):
        self.github.read_item.return_value = make_item()
        self.assertEqual(verify(sent(make_ticket()), Created("IT1", None, [])), [])

    def test_explique_un_ecart_par_le_refus_de_github(self):
        self.github.read_item.return_value = make_item(fields={**make_item()["fields"], "Taille": None})
        found = verify(sent(make_ticket()), Created("IT1", None, ["Écriture du champ « Taille » : panne."]))
        self.assertEqual(len(found), 2)
        self.assertEqual(found[1], "Écriture du champ « Taille » : panne.")

    def test_la_relecture_fait_foi_si_l_ecriture_est_passee_malgre_le_refus(self):
        self.github.read_item.return_value = make_item()
        self.assertEqual(verify(sent(make_ticket()), Created("IT1", None, ["Écriture : panne."])), [])

    def test_dit_que_la_relecture_est_impossible(self):
        self.github.read_item.side_effect = REFUSAL
        found = verify(sent(make_ticket()), Created("IT1", None, []))
        self.assertEqual(found, [f"Relecture impossible : {REFUSAL}"])

    def test_ne_relit_pas_un_ticket_absent_du_projet(self):
        created = Created(None, "https://exemple.invalid/13", ["Ajout au projet : panne."])
        found = verify(sent(make_ticket()), created)
        self.assertEqual(found, ["Ajout au projet : panne."])
        self.github.read_item.assert_not_called()


class FieldValueTest(unittest.TestCase):
    def test_envoie_un_choix_par_l_identifiant_de_son_option(self):
        self.assertEqual(field_value(SIZE, "M"), {"singleSelectOptionId": "o2"})
        self.assertEqual(field_value(PARTS, ["Admin", "Back"]), {"multiSelectOptionIds": ["p2", "p1"]})

    def test_envoie_dates_nombres_et_textes_tels_quels(self):
        day = datetime.date(2026, 12, 14)
        self.assertEqual(field_value(START, day), {"date": "2026-12-14"})
        self.assertEqual(field_value({"type": "NUMBER", "options": []}, 3), {"number": 3.0})
        self.assertEqual(field_value({"type": "TEXT", "options": []}, "Note"), {"text": "Note"})


class DifferencesTest(unittest.TestCase):
    def test_ne_releve_rien_quand_github_garde_le_ticket(self):
        self.assertEqual(differences(sent(make_ticket()), make_item()), [])

    def test_releve_chaque_ecart(self):
        item = make_item(title="Autre", body="Autre texte", type="Task", fields={"Taille": "M"})
        found = differences(sent(make_ticket()), item)
        self.assertIn("Titre : « Autre » sur GitHub.", found)
        self.assertIn("Texte : différent de celui du fichier.", found)
        self.assertIn("Type : « Task » sur GitHub, « Bug » attendu.", found)
        self.assertIn("Champ « Taille » : « M » sur GitHub, « S » attendu.", found)
        self.assertIn("Champ « Parties » : « None » sur GitHub, « ['Admin', 'Back'] » attendu.", found)

    def test_ne_controle_pas_le_type_d_une_tache_sans_depot(self):
        self.assertEqual(differences(sent(make_ticket(repository=None)), make_item(type=None)), [])

    def test_ne_controle_pas_le_type_dans_un_compte_personnel(self):
        self.assertEqual(differences(sent(make_ticket(), type_id=None), make_item(type=None)), [])

    def test_controle_le_parent(self):
        prepared = sent(make_ticket(parent=12), parent=Parent("I12", "BACK#12", "Refondre les commandes"))
        self.assertEqual(differences(prepared, make_item(parent="back#12")), [])
        found = differences(prepared, make_item(parent=None))
        self.assertEqual(found, ["Parent : aucun sur GitHub, BACK#12 attendu."])
        # Le même numéro dans un autre dépôt est un autre ticket.
        found = differences(prepared, make_item(parent="ADMIN#12"))
        self.assertEqual(found, ["Parent : ADMIN#12 sur GitHub, BACK#12 attendu."])


if __name__ == "__main__":
    unittest.main()
