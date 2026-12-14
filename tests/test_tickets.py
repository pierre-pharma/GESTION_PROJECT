"""La lecture et le contrôle d'un ticket : tout ce qui sort du cadre est refusé avant la création."""

import datetime
import tempfile
import time
import unittest
from pathlib import Path

from outils.configuration import check as check_configuration
from outils.tickets import TicketError, check, parent_reference, parse, read


def select(name: str, *options: str, field_type: str = "SINGLE_SELECT") -> dict:
    choices = [{"name": option, "color": "GRAY"} for option in options]
    return {"name": name, "type": field_type, "options": choices}


# Un projet propre aux tests, contrôlé comme une vraie configuration.
CONFIG = {
    "owner": "mon-organisation",
    "title": "Mon application",
    "repositories": [{"name": "mon-api"}, {"name": "mon-site"}],
    "tickets": {"required_fields": ["Status", "Priorité", "Taille", "Parties"]},
    "fields": [
        select("Status", "Backlog", "À faire", "Terminé"),
        select("Priorité", "Urgente", "Haute", "Normale", "Basse"),
        select("Taille", "S", "M", "L"),
        select("Parties", "API", "Site", field_type="MULTI_SELECT"),
        {"name": "Début", "type": "DATE"},
        {"name": "Date cible", "type": "DATE"},
    ],
}
check_configuration(CONFIG)

HEADER = """+++
project = "mon-projet"
repository = "mon-site"
type = "Bug"
title = "Le tri par date des commandes ignore l'année"

[fields]
"Status" = "À faire"
"Priorité" = "Haute"
"Taille" = "S"
"Parties" = ["Site"]
+++
"""

ENVIRONMENT = "## Environnement\nProd. Impact : gênant, un contournement existe.\n"
BUG_BODY = f"""
## Ce qui se passe
Trier les commandes par date mélange les années.

## Étapes pour reproduire
1. Ouvrir la liste des commandes, sur deux années.
2. Trier par date.

## Résultat attendu
Un tri chronologique complet.

{ENVIRONMENT}"""

FEATURE_HEADER = HEADER.replace('type = "Bug"', 'type = "Feature"')
FEATURE_BODY = """
## Besoin
Un export.

## Solution proposée
Un bouton.

## Critères d'acceptation
Ça marche.
"""


def make_ticket(header: str = HEADER, body: str = BUG_BODY):
    return parse(header + body)


def errors_for(**changes) -> list[str]:
    ticket = make_ticket()
    for key, value in changes.items():
        setattr(ticket, key, value)
    return check(ticket, CONFIG)


def errors_with(body: str = BUG_BODY, extra: str = "", header: str = HEADER) -> list[str]:
    return check(make_ticket(header, body + extra), CONFIG)


def mentions(errors: list[str], fragment: str) -> bool:
    return any(fragment in error for error in errors)


class ReadTest(unittest.TestCase):
    def read(self, encoding: str):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sujet.md"
            path.write_text(HEADER + BUG_BODY, encoding=encoding)
            return read(path)

    def test_lit_un_fichier_avec_ou_sans_marque_d_encodage(self):
        self.assertEqual(self.read("utf-8-sig"), self.read("utf-8"))

    def test_refuse_un_fichier_absent_ou_un_dossier(self):
        with tempfile.TemporaryDirectory() as directory:
            for path in (Path(directory), Path(directory) / "absent.md"):
                with self.subTest(path), self.assertRaisesRegex(TicketError, "Fichier introuvable"):
                    read(path)

    def test_refuse_un_fichier_qui_n_est_pas_en_utf_8(self):
        for encoding in ("utf-16", "cp1252"):
            with self.subTest(encoding), self.assertRaisesRegex(TicketError, "pas enregistré en UTF-8"):
                self.read(encoding)


class ParseTest(unittest.TestCase):
    def test_lit_l_en_tete_et_le_texte(self):
        ticket = make_ticket()
        self.assertEqual((ticket.project, ticket.type), ("mon-projet", "Bug"))
        self.assertEqual(ticket.repository, "mon-site")
        self.assertEqual(ticket.fields["Parties"], ["Site"])
        self.assertTrue(ticket.body.startswith("## Ce qui se passe"))

    def test_refuse_un_fichier_sans_en_tete(self):
        with self.assertRaisesRegex(TicketError, "commence par une ligne « \\+\\+\\+ »"):
            parse("## Ce qui se passe\n")

    def test_refuse_un_en_tete_non_referme(self):
        with self.assertRaisesRegex(TicketError, "pas refermé"):
            parse('+++\ntitle = "Titre"\n')

    def test_refuse_une_cle_inconnue(self):
        with self.assertRaisesRegex(TicketError, "Clés inconnues dans l'en-tête : labels"):
            parse(HEADER.replace("[fields]", "labels = []\n\n[fields]"))

    def test_exige_projet_type_et_titre(self):
        with self.assertRaisesRegex(TicketError, "manquantes dans l'en-tête : project, type"):
            parse('+++\ntitle = "Un titre assez long"\n+++\n')

    def test_rappelle_les_guillemets_autour_d_un_nom_de_champ(self):
        with self.assertRaisesRegex(TicketError, 'entre guillemets : "Priorité"'):
            parse(HEADER.replace('"Priorité"', "Priorité"))

    def test_refuse_une_cle_de_texte_ecrite_sans_guillemets(self):
        header = HEADER.replace('title = "Le tri par date des commandes ignore l\'année"', "title = 2026")
        with self.assertRaisesRegex(TicketError, "entre guillemets, comme du texte : title"):
            parse(header)


class CheckTest(unittest.TestCase):
    def test_accepte_un_bug_complet(self):
        self.assertEqual(errors_with(), [])

    def test_accepte_une_tache_sans_depot(self):
        self.assertEqual(errors_for(repository=None), [])

    def test_refuse_un_type_inconnu(self):
        self.assertIn("Type « Story » inconnu (attendu : Bug, Feature, Task).", errors_for(type="Story"))

    def test_refuse_un_depot_hors_du_projet(self):
        self.assertTrue(mentions(errors_for(repository="AUTRE"), "absent du projet"))

    def test_accepte_un_depot_a_la_casse_pres(self):
        self.assertEqual(errors_for(repository="MON-SITE"), [])

    def test_refuse_un_parent_sans_depot(self):
        self.assertTrue(mentions(errors_for(repository=None, parent=3), "parent demande un dépôt"))

    def test_accepte_un_parent_du_meme_depot_ou_d_un_autre(self):
        self.assertEqual(errors_for(parent=12), [])
        self.assertEqual(errors_for(parent="mon-api#12"), [])
        ticket = make_ticket()
        ticket.parent = 12
        self.assertEqual(parent_reference(ticket), ("mon-site", 12))
        ticket.parent = "mon-api#12"
        self.assertEqual(parent_reference(ticket), ("mon-api", 12))

    def test_refuse_un_parent_mal_ecrit_ou_hors_du_projet(self):
        for written in (0, -1, True, 1.5, "12", "#12", "mon-api#0", "mon-organisation/mon-api#12"):
            self.assertTrue(mentions(errors_for(parent=written), "La clé « parent »"), written)
        self.assertTrue(mentions(errors_for(parent="autre#12"), "Dépôt du parent « autre » absent du projet"))

    def test_regle_le_titre(self):
        self.assertIn("Titre de 6 caractères : entre 10 et 90.", errors_for(title="Erreur"))
        self.assertIn("Le titre commence par une majuscule.", errors_for(title="le tri ignore l'année"))
        self.assertIn("Le titre ne se termine pas par un point.", errors_for(title="Le tri ignore l'année."))
        self.assertIn(
            "Le type se donne par « type », pas dans le titre.",
            errors_for(title="[Bug] Le tri ignore l'année"),
        )
        # Une citation garde son écriture.
        self.assertEqual(errors_for(title="« à faire » n'apparaît plus dans la liste"), [])

    def test_exige_les_sections_du_type(self):
        body = BUG_BODY.replace("## Résultat attendu\nUn tri chronologique complet.\n", "")
        self.assertIn("Section obligatoire manquante : « Résultat attendu ».", errors_with(body))

    def test_refuse_une_section_inconnue(self):
        errors = errors_with(extra="\n## Remarques\nRien.\n")
        self.assertTrue(mentions(errors, "Section « Remarques » inconnue"))

    def test_refuse_des_sections_dans_le_desordre(self):
        body = "\n" + ENVIRONMENT + BUG_BODY.replace(ENVIRONMENT, "")
        self.assertTrue(mentions(errors_with(body), "désordre"))

    def test_refuse_une_section_vide_ou_en_double(self):
        errors = errors_with(extra="\n## Environnement\n\n")
        self.assertIn("Section « Environnement » en double.", errors)
        self.assertIn("Section « Environnement » vide.", errors)

    def test_refuse_du_texte_avant_la_premiere_section(self):
        errors = errors_with("Bonjour,\n" + BUG_BODY)
        self.assertIn("Le texte commence directement par « ## Ce qui se passe ».", errors)

    def test_refuse_un_titre_de_premier_niveau(self):
        self.assertTrue(mentions(errors_with(extra="\n# Annexe\n"), "une section s'écrit « ## Nom »"))

    def test_ignore_les_titres_dans_un_bloc_de_code(self):
        logs = "\n## Journaux\n```\n## pas une section\n# ni un titre\n```\n"
        self.assertEqual(errors_with(extra=logs), [])

    def test_exige_des_cases_dans_les_criteres_d_une_evolution(self):
        errors = errors_with(FEATURE_BODY, header=FEATURE_HEADER)
        self.assertIn("Section « Critères d'acceptation » : une liste de cases « - [ ] … ».", errors)
        checked = FEATURE_BODY.replace("Ça marche.", "- [ ] Le fichier s'ouvre")
        self.assertEqual(errors_with(checked, header=FEATURE_HEADER), [])

    def test_regle_la_typographie_hors_du_code(self):
        errors = errors_with(extra="\n## Journaux\nVoir — l'e-mail reçu...\n")
        self.assertTrue(mentions(errors, "Tiret cadratin"))
        self.assertIn("Écrire « email », jamais « e-mail ».", errors)
        self.assertIn("Écrire « … », jamais « ... ».", errors)
        self.assertEqual(errors_with(extra="\n## Journaux\n```\nat main (app.js) ...\n```\n"), [])

    def test_refuse_les_donnees_personnelles(self):
        # Une adresse en « .invalid » et un numéro réservé à la fiction : ils ne sont à personne.
        errors = errors_with(extra="\n## Références\nCompte jean.martin@societe.invalid, 06 39 98 12 34\n")
        self.assertTrue(mentions(errors, "jean.martin@societe.invalid"))
        self.assertTrue(mentions(errors, "Numéro de téléphone"))
        self.assertEqual(errors_with(extra="\n## Références\nCompte camille@test.fr\n"), [])

    def test_refuse_les_secrets_sans_les_recopier(self):
        # Assemblés ici : écrits d'un bloc, ils passeraient pour de vrais secrets publiés.
        secrets = (
            "ghp_" + "a1" * 18,
            "sk-" + "a1" * 12,
            "AKIA" + "A1" * 8,
            "-----BEGIN RSA " + "PRIVATE KEY-----",
            "base://compte:" + "motdepasse@serveur",
        )
        for secret in secrets:
            errors = errors_with(extra=f"\n## Journaux\n```\n{secret}\n```\n")
            self.assertTrue(mentions(errors, "aucun secret dans un ticket"), secret)
            self.assertFalse(mentions(errors, secret))
        for harmless in (
            "base://compte:***@serveur",
            "https://exemple.invalid:8080/a",
            "sk-chargement-de-la-liste-des-commandes",
            "task-sk-a1b2c3d4e5f6g7h8i9j0",
        ):
            self.assertEqual(errors_with(extra=f"\n## Journaux\n{harmless}\n"), [], harmless)

    def test_controle_vite_un_long_extrait_sans_espace(self):
        start = time.perf_counter()
        for block in ("a" * 60_000, "a." * 30_000):
            self.assertEqual(errors_with(extra=f"\n## Journaux\n```\n{block}\n```\n"), [])
        # Une borne large : le contrôle prend une fraction de seconde, contre plus de dix sans limite.
        self.assertLess(time.perf_counter() - start, 5)

    def test_refuse_une_valeur_mal_formee_sans_s_interrompre(self):
        ticket = make_ticket()
        for written in ([["API"]], [{"name": "API"}], [], ["API", "API"]):
            ticket.fields["Parties"] = written
            self.assertTrue(mentions(check(ticket, CONFIG), "Champ « Parties » : une liste"), written)

    def test_refuse_un_nombre_que_github_ne_connait_pas(self):
        config = {**CONFIG, "fields": [*CONFIG["fields"], {"name": "Points", "type": "NUMBER"}]}
        ticket = make_ticket()
        for written in (3, 0.5):
            ticket.fields["Points"] = written
            self.assertEqual(check(ticket, config), [])
        for written in (float("inf"), float("nan"), True, "3"):
            ticket.fields["Points"] = written
            self.assertIn("Champ « Points » : un nombre.", check(ticket, config), written)

    def test_controle_les_champs_contre_la_configuration(self):
        ticket = make_ticket()
        del ticket.fields["Taille"]
        ticket.fields["Priorité"] = "Moyenne"
        ticket.fields["Parties"] = "Admin"
        ticket.fields["Couleur"] = "Bleu"
        errors = check(ticket, CONFIG)
        self.assertIn("Champ obligatoire manquant : « Taille ».", errors)
        self.assertTrue(
            mentions(errors, "Champ « Priorité » : « Moyenne » n'existe pas ; valeurs permises : Urgente")
        )
        self.assertTrue(mentions(errors, "Champ « Parties » : une liste"))
        self.assertTrue(mentions(errors, "Champ « Couleur » inconnu"))

    def test_accepte_une_date_ecrite_en_toml_ou_en_texte(self):
        ticket = make_ticket()
        ticket.fields["Début"] = datetime.date(2026, 12, 14)
        ticket.fields["Date cible"] = "2026-12-18"
        self.assertEqual(check(ticket, CONFIG), [])
        for written in ("18/12/2026", "20261218", "2026-W51-5", "2026-02-30"):
            ticket.fields["Date cible"] = written
            self.assertIn("Champ « Date cible » : une date AAAA-MM-JJ.", check(ticket, CONFIG), written)


if __name__ == "__main__":
    unittest.main()
