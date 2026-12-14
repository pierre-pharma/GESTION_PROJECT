"""Le contrôle de la configuration : une erreur se dit avant le premier appel à GitHub."""

import tempfile
import unittest
from pathlib import Path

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

    def test_lit_un_fichier_avec_marque_d_encodage_et_refuse_un_autre_encodage(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "projet.toml"
            text = 'owner = "mon-organisation"\ntitle = "Été"\n'
            path.write_text(text, encoding="utf-8-sig")
            self.assertEqual(load("projet", Path(directory))["title"], "Été")
            path.write_text(text, encoding="utf-16")
            with self.assertRaisesRegex(ConfigurationError, "pas enregistré en UTF-8"):
                load("projet", Path(directory))

    def test_signale_un_readme_introuvable(self):
        with tempfile.TemporaryDirectory() as directory:
            for readme in ("absent.md", "."):
                text = f'owner = "mon-organisation"\ntitle = "Projet"\nreadme = "{readme}"\n'
                (Path(directory) / "projet.toml").write_text(text, encoding="utf-8")
                with self.subTest(readme), self.assertRaisesRegex(ConfigurationError, "README introuvable"):
                    load("projet", Path(directory))

    def test_signale_une_cle_mal_ecrite_sans_s_interrompre(self):
        select = {"name": "Priorité", "type": "SINGLE_SELECT"}
        cases = [
            ({"repositories": ["mon-api"]}, "« repositories » : elle s'écrit en blocs"),
            ({"fields": {"name": "Priorité"}}, "« fields » : elle s'écrit en blocs"),
            ({"views": "Liste"}, "« views » : elle s'écrit en blocs"),
            ({"repositories": [{"name": 12}]}, "Dépôt : « name » s'écrit entre guillemets"),
            ({"description": 12}, "Projet : « description » s'écrit entre guillemets"),
            ({"fields": [{"name": "Priorité", "type": ["DATE"]}]}, "« type » s'écrit entre guillemets"),
            ({"fields": [{**select, "options": ["Haute"]}]}, "une option s'écrit"),
            ({"fields": [{**select, "options": [{"name": 1, "color": "RED"}]}]}, "« name » s'écrit entre"),
            ({"views": [{"name": "Liste", "layout": ["TABLE"]}]}, "« layout » s'écrit entre guillemets"),
            ({"views": [{"name": "Liste", "layout": "TABLE", "fields": "Title"}]}, "liste de noms de champs"),
            ({"tickets": {"required_fields": "Status"}}, "liste de noms de champs"),
            ({"tickets": ["Status"]}, "liste de noms de champs"),
        ]
        for overrides, expected in cases:
            with self.subTest(overrides), self.assertRaisesRegex(ConfigurationError, expected):
                check(make_config(**overrides))

    def test_refuse_un_champ_obligatoire_qui_n_est_pas_configure(self):
        config = make_config(tickets={"required_fields": ["Priorité"]})
        with self.assertRaisesRegex(ConfigurationError, "« Priorité » n'est pas un champ"):
            check(config)


if __name__ == "__main__":
    unittest.main()
