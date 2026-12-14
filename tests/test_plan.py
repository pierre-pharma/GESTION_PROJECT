"""Le plan : ce qui change sur GitHub, et surtout ce qui ne change pas."""

import unittest

from outils.configuration import load
from outils.plan import PlanError, build, merge_options, new_project

STATUS_OPTIONS = [
    {"id": "a1", "name": "Todo", "color": "GRAY", "description": ""},
    {"id": "b2", "name": "In Progress", "color": "YELLOW", "description": ""},
    {"id": "c3", "name": "Done", "color": "GREEN", "description": ""},
]


def make_view(**overrides) -> dict:
    view = {"id": "V1", "name": "View 1", "layout": "TABLE", "filter": "", "fields": ["Title"]}
    view.update(overrides)
    return view


def make_project(**overrides) -> dict:
    project = {
        "id": "P1",
        "title": "Projet",
        "description": "",
        "readme": "",
        "repositories": ["BACK"],
        "fields": {
            "Title": {"id": "F0", "type": "TITLE", "options": []},
            "Status": {"id": "F1", "type": "SINGLE_SELECT", "options": STATUS_OPTIONS},
        },
        "views": [make_view()],
    }
    project.update(overrides)
    return project


def make_config(**overrides) -> dict:
    config = {
        "owner": "Organisation",
        "title": "Projet",
        "repositories": [{"name": "BACK"}],
        "fields": [{"name": "Status", "type": "SINGLE_SELECT", "options": STATUS_OPTIONS}],
        "views": [{"name": "View 1", "layout": "TABLE", "fields": ["Title"]}],
    }
    config.update(overrides)
    return config


class NewProjectTest(unittest.TestCase):
    def test_prevoit_le_plan_de_l_exemple_avant_que_le_projet_existe(self):
        config = load("exemple")
        result = build(config, new_project(config["title"]))
        self.assertEqual(result.notes, [])
        self.assertEqual(
            [action.description for action in result.actions],
            [
                "Mettre à jour le projet : description, README",
                "Lier le dépôt mon-api",
                "Lier le dépôt mon-site",
                "Mettre à jour le champ « Status » : options",
                *[
                    f"Créer le champ « {name} »"
                    for name in ("Priorité", "Taille", "Domaine", "Parties", "Début", "Date cible")
                ],
                "Mettre à jour la vue « Tableau » : renommée depuis « View 1 », disposition, champs visibles",
                *[f"Créer la vue « {name} »" for name in ("Liste", "Mes tâches", "Planning")],
            ],
        )


class MergeOptionsTest(unittest.TestCase):
    def test_garde_l_identifiant_d_une_option_renommee_par_replaces(self):
        wanted = [{"name": "À faire", "color": "BLUE", "replaces": "Todo"}]
        merged, _ = merge_options(STATUS_OPTIONS[:1], wanted)
        self.assertEqual(merged, [{"id": "a1", "name": "À faire", "color": "BLUE", "description": ""}])

    def test_garde_a_la_fin_les_options_absentes_de_la_configuration(self):
        wanted = [{"name": "Done", "color": "GREEN"}]
        merged, extras = merge_options(STATUS_OPTIONS, wanted)
        self.assertEqual([option["id"] for option in merged], ["c3", "a1", "b2"])
        self.assertEqual(extras, ["Todo", "In Progress"])

    def test_envoie_sans_identifiant_une_option_nouvelle(self):
        merged, _ = merge_options([], [{"name": "Backlog", "color": "GRAY"}])
        self.assertNotIn("id", merged[0])


class BuildTest(unittest.TestCase):
    def test_ne_propose_rien_quand_github_suit_la_configuration(self):
        plan = build(make_config(), make_project())
        self.assertEqual(plan.actions, [])
        self.assertEqual(plan.notes, [])

    def test_met_a_jour_le_readme_qui_differe_mais_pas_pour_des_fins_de_ligne(self):
        project = make_project(readme="## Titre\r\n\r\nTexte\r\n")
        self.assertEqual(build(make_config(readme_text="## Titre\n\nTexte\n"), project).actions, [])
        plan = build(make_config(readme_text="## Autre titre\n"), project)
        self.assertEqual([action.kind for action in plan.actions], ["update_project"])
        self.assertIn("README", plan.actions[0].description)

    def test_laisse_le_readme_de_github_si_la_configuration_n_en_a_pas(self):
        plan = build(make_config(), make_project(readme="Écrit à la main"))
        self.assertEqual(plan.actions, [])

    def test_lie_un_depot_absent_et_signale_un_depot_lie_en_plus(self):
        config = make_config(repositories=[{"name": "BACK"}, {"name": "FRONT"}])
        plan = build(config, make_project(repositories=["BACK", "ANCIEN"]))
        self.assertEqual([action.data["name"] for action in plan.actions], ["FRONT"])
        self.assertEqual(plan.notes, ["Dépôt lié absent de la configuration, gardé : ANCIEN."])

    def test_compare_les_depots_sans_tenir_compte_de_la_casse(self):
        plan = build(make_config(repositories=[{"name": "back"}]), make_project())
        self.assertEqual(plan.actions, [])

    def test_cree_un_champ_absent(self):
        high = {"name": "Haute", "color": "RED"}
        priority = {"name": "Priorité", "type": "SINGLE_SELECT", "options": [high]}
        config = make_config(fields=[*make_config()["fields"], priority])
        plan = build(config, make_project())
        self.assertEqual([action.kind for action in plan.actions], ["create_field"])
        self.assertEqual(plan.actions[0].data["options"], [{**high, "description": ""}])

    def test_renomme_les_statuts_en_gardant_leurs_identifiants(self):
        options = [
            {"name": "À faire", "color": "BLUE", "replaces": "Todo"},
            {"name": "En cours", "color": "YELLOW", "replaces": "In Progress"},
            {"name": "Terminé", "color": "GREEN", "replaces": "Done"},
        ]
        config = make_config(fields=[{"name": "Status", "type": "SINGLE_SELECT", "options": options}])
        plan = build(config, make_project())
        sent = plan.actions[0].data["options"]
        self.assertEqual([option["id"] for option in sent], ["a1", "b2", "c3"])
        self.assertEqual([option["name"] for option in sent], ["À faire", "En cours", "Terminé"])

    def test_signale_les_options_gardees(self):
        options = [{"name": "Done", "color": "GREEN"}]
        config = make_config(fields=[{"name": "Status", "type": "SINGLE_SELECT", "options": options}])
        plan = build(config, make_project())
        self.assertIn("Option absente de la configuration, gardée : Status > Todo.", plan.notes)

    def test_refuse_un_champ_dont_le_type_differe(self):
        config = make_config(fields=[{"name": "Status", "type": "TEXT"}])
        with self.assertRaises(PlanError):
            build(config, make_project())

    def test_signale_un_champ_personnalise_absent_de_la_configuration(self):
        estimate = {"id": "F9", "type": "NUMBER", "options": []}
        fields = {**make_project()["fields"], "Estimation": estimate}
        plan = build(make_config(), make_project(fields=fields))
        self.assertEqual(plan.notes, ["Champ absent de la configuration, gardé : Estimation."])

    def test_renomme_la_vue_par_defaut_par_replaces(self):
        view = {"name": "Tableau", "layout": "BOARD", "replaces": "View 1", "fields": ["Title"]}
        plan = build(make_config(views=[view]), make_project())
        action = plan.actions[0]
        self.assertEqual((action.kind, action.data["id"]), ("update_view", "V1"))
        self.assertIn("renommée depuis « View 1 »", action.description)
        self.assertIn("disposition", action.description)

    def test_compare_les_champs_d_une_vue_sans_tenir_compte_de_l_ordre(self):
        project = make_project(views=[make_view(fields=["Status", "Title"])])
        view = {"name": "View 1", "layout": "TABLE", "fields": ["Title", "Status"]}
        self.assertEqual(build(make_config(views=[view]), project).actions, [])

    def test_ne_touche_pas_au_filtre_absent_de_la_configuration(self):
        project = make_project(views=[make_view(filter="is:open")])
        self.assertEqual(build(make_config(), project).actions, [])

    def test_met_a_jour_un_filtre_qui_differe(self):
        view = {"name": "View 1", "layout": "TABLE", "fields": ["Title"], "filter": "assignee:@me"}
        plan = build(make_config(views=[view]), make_project())
        self.assertIn("filtre", plan.actions[0].description)

    def test_cree_une_vue_qui_cite_un_champ_cree_par_le_meme_plan(self):
        size = {"name": "Taille", "type": "SINGLE_SELECT", "options": [{"name": "S", "color": "BLUE"}]}
        kanban = {"name": "Kanban", "layout": "BOARD", "fields": ["Title", "Taille"]}
        views = [*make_config()["views"], kanban]
        config = make_config(fields=[*make_config()["fields"], size], views=views)
        plan = build(config, make_project())
        self.assertEqual([action.kind for action in plan.actions], ["create_field", "create_view"])

    def test_refuse_une_vue_qui_cite_un_champ_inconnu(self):
        view = {"name": "View 1", "layout": "TABLE", "fields": ["Inconnu"]}
        with self.assertRaises(PlanError):
            build(make_config(views=[view]), make_project())

    def test_signale_une_vue_absente_de_la_configuration(self):
        plan = build(make_config(views=[]), make_project())
        self.assertEqual(plan.notes, ["Vue absente de la configuration, gardée : View 1."])


if __name__ == "__main__":
    unittest.main()
