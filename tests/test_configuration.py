"""Le contrôle de la configuration : une erreur se dit avant le premier appel à GitHub."""

import unittest

from outils.configuration import ConfigurationError, check, load


def make_config(**overrides) -> dict:
    config = {"owner": "Organisation", "title": "Projet"}
    config.update(overrides)
    return config


class ConfigurationTest(unittest.TestCase):
    def test_charge_l_exemple_avec_son_readme(self):
        config = load("exemple")
        self.assertNotIn("number", config)
        self.assertTrue(config["readme_text"].startswith("## Mon application"))

    def test_refuse_un_projet_inconnu(self):
        with self.assertRaisesRegex(ConfigurationError, "Aucune configuration"):
            load("inconnu")

    def test_exige_le_proprietaire_et_le_titre(self):
        with self.assertRaises(ConfigurationError) as context:
            check({})
        self.assertIn("owner", str(context.exception))
        self.assertIn("title", str(context.exception))

    def test_refuse_une_couleur_inconnue(self):
        field = {"name": "Priorité", "type": "SINGLE_SELECT", "options": [{"name": "Haute", "color": "ROSE"}]}
        with self.assertRaisesRegex(ConfigurationError, "couleur « ROSE »"):
            check(make_config(fields=[field]))

    def test_refuse_des_options_sur_un_champ_date(self):
        field = {"name": "Début", "type": "DATE", "options": [{"name": "Lundi", "color": "BLUE"}]}
        with self.assertRaisesRegex(ConfigurationError, "seuls SINGLE_SELECT et MULTI_SELECT"):
            check(make_config(fields=[field]))

    def test_refuse_un_choix_sans_option(self):
        with self.assertRaisesRegex(ConfigurationError, "au moins une option"):
            check(make_config(fields=[{"name": "Priorité", "type": "SINGLE_SELECT"}]))

    def test_refuse_deux_champs_du_meme_nom(self):
        fields = [{"name": "Début", "type": "DATE"}, {"name": "Début", "type": "DATE"}]
        with self.assertRaisesRegex(ConfigurationError, "en double dans les champs : Début"):
            check(make_config(fields=fields))

    def test_refuse_des_champs_visibles_sur_une_frise(self):
        view = {"name": "Planning", "layout": "ROADMAP", "fields": ["Title"]}
        with self.assertRaisesRegex(ConfigurationError, "frise"):
            check(make_config(views=[view]))

    def test_refuse_un_champ_obligatoire_qui_n_est_pas_configure(self):
        config = make_config(tickets={"required_fields": ["Priorité"]})
        with self.assertRaisesRegex(ConfigurationError, "« Priorité » n'est pas un champ"):
            check(config)


if __name__ == "__main__":
    unittest.main()
