"""L'exécution d'un plan (GitHub simulé) : les écritures dans l'ordre, avec les bons identifiants."""

import unittest
from unittest import mock

from outils import application
from outils.plan import Action, Plan

PROJECT = {"id": "P1", "fields": {"Title": {"id": "F0"}, "Status": {"id": "F1"}}}


def run(*actions: Action):
    reported: list[str] = []
    with mock.patch.object(application, "github") as github:
        github.create_field.return_value = "F2"
        github.create_view.return_value = "V2"
        application.apply(Plan(actions=list(actions)), "Organisation", PROJECT, reported.append)
    return github, reported


def view(kind: str, **data) -> Action:
    defaults = {"layout": "BOARD", "fields": None, "filter": None}
    return Action(kind, f"Vue « {data['name']} »", {**defaults, **data})


class ApplyTest(unittest.TestCase):
    def test_met_a_jour_le_projet_et_lie_un_depot(self):
        readme = {"title": "Projet", "description": "Suivi", "readme": "## Projet"}
        github, reported = run(
            Action("update_project", "Mettre à jour le projet : README", readme),
            Action("link_repository", "Lier le dépôt BACK", {"name": "BACK"}),
        )
        github.update_project.assert_called_once_with("P1", "Projet", "Suivi", "## Projet")
        github.link_repository.assert_called_once_with("P1", "Organisation", "BACK")
        self.assertEqual(reported, ["Mettre à jour le projet : README", "Lier le dépôt BACK"])

    def test_cree_une_vue_avec_un_champ_cree_par_le_meme_plan(self):
        size = {"name": "Taille", "type": "SINGLE_SELECT", "options": []}
        github, _ = run(
            Action("create_field", "Créer le champ « Taille »", size),
            view("create_view", name="Kanban", fields=["Title", "Taille"]),
        )
        github.create_view.assert_called_once_with("P1", "Kanban", "BOARD", ["F0", "F2"])
        github.update_view.assert_not_called()

    def test_pose_le_filtre_apres_la_creation_de_la_vue(self):
        github, _ = run(view("create_view", name="Mes tâches", filter="assignee:@me"))
        github.create_view.assert_called_once_with("P1", "Mes tâches", "BOARD", None)
        github.update_view.assert_called_once_with("V2", "Mes tâches", "BOARD", None, "assignee:@me")

    def test_cite_un_champ_renomme_par_son_nouveau_nom(self):
        status = {"id": "F1", "name": "Statut", "type": "SINGLE_SELECT", "options": []}
        github, _ = run(
            Action("update_field", "Mettre à jour le champ « Statut »", status),
            view("update_view", id="V1", name="Liste", layout="TABLE", fields=["Title", "Statut"]),
        )
        github.update_field.assert_called_once_with("F1", "Statut", "SINGLE_SELECT", [])
        github.update_view.assert_called_once_with("V1", "Liste", "TABLE", ["F0", "F1"], None)

    def test_refuse_une_action_inconnue(self):
        with self.assertRaisesRegex(ValueError, "Action inconnue : delete_field."):
            run(Action("delete_field", "Supprimer", {}))


if __name__ == "__main__":
    unittest.main()
