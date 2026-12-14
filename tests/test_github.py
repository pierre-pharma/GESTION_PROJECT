"""L'accès à GitHub (gh simulé) : la requête envoyée, les refus, et la lecture d'une tâche du projet."""

import json
import subprocess
import unittest
from unittest import mock

from outils import github
from outils.github import GitHubError, find_project_item, graphql, read_issue, read_issue_types, read_item


def gh_answers(stdout: dict | None = None, returncode: int = 0, stderr: bytes = b""):
    output = json.dumps(stdout).encode("utf-8") if stdout is not None else b""
    result = subprocess.CompletedProcess([], returncode, output, stderr)
    return mock.patch.object(github.subprocess, "run", return_value=result)


class GraphqlTest(unittest.TestCase):
    def test_envoie_la_requete_par_l_entree_standard(self):
        with gh_answers({"data": {"viewer": {"login": "compte"}}}) as run:
            data = graphql("query { viewer { login } }", owner="Organisation")
        self.assertEqual(data, {"viewer": {"login": "compte"}})
        sent = json.loads(run.call_args.kwargs["input"])
        self.assertEqual(sent["query"], "query { viewer { login } }")
        self.assertEqual(sent["variables"], {"owner": "Organisation"})
        self.assertEqual(run.call_args.args[0][-4:], ["api", "graphql", "--input", "-"])

    def test_cite_le_refus_de_github(self):
        refusal = {"errors": [{"message": "Could not resolve to a Repository."}]}
        with gh_answers(refusal, returncode=1), self.assertRaises(GitHubError) as context:
            graphql("query { x }")
        expected = "GitHub refuse la requête : Could not resolve to a Repository."
        self.assertEqual(str(context.exception), expected)

    def test_cite_gh_quand_github_ne_repond_pas(self):
        stderr = b"To get started with GitHub CLI, please run: gh auth login\n"
        with gh_answers(None, returncode=1, stderr=stderr), self.assertRaises(GitHubError) as context:
            graphql("query { x }")
        self.assertEqual(
            str(context.exception),
            "GitHub refuse la requête : To get started with GitHub CLI, please run: gh auth login.",
        )

    def test_cite_gh_quand_github_repond_par_une_page_web(self):
        result = subprocess.CompletedProcess([], 1, b"<html>Bad Gateway</html>", b"gh: HTTP 502\n")
        with mock.patch.object(github.subprocess, "run", return_value=result):
            with self.assertRaisesRegex(GitHubError, "gh: HTTP 502"):
                graphql("query { x }")

    def test_signale_une_reponse_illisible(self):
        for stdout in (b"", b"<html></html>", b"\xff"):
            result = subprocess.CompletedProcess([], 0, stdout, b"")
            with self.subTest(stdout), mock.patch.object(github.subprocess, "run", return_value=result):
                with self.assertRaisesRegex(GitHubError, "Réponse de GitHub illisible"):
                    graphql("query { x }")

    def test_signale_gh_absent(self):
        with mock.patch.object(github.subprocess, "run", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(GitHubError, "GitHub CLI introuvable"):
                graphql("query { x }")


class ReadIssueTypesTest(unittest.TestCase):
    def read(self, owner: dict | None):
        with mock.patch.object(github, "graphql", return_value={"repositoryOwner": owner}):
            return read_issue_types("mon-organisation")

    def test_lit_les_types_actifs_d_une_organisation(self):
        nodes = [
            {"id": "T1", "name": "Bug", "isEnabled": True},
            {"id": "T2", "name": "Ancien", "isEnabled": False},
        ]
        types = self.read({"__typename": "Organization", "issueTypes": {"nodes": nodes}})
        self.assertEqual(types, {"Bug": "T1"})

    def test_un_compte_personnel_n_a_pas_de_types(self):
        self.assertIsNone(self.read({"__typename": "User"}))

    def test_signale_un_proprietaire_introuvable(self):
        with self.assertRaisesRegex(GitHubError, "« mon-organisation » introuvable"):
            self.read(None)


class ReadIssueTest(unittest.TestCase):
    def read(self, issue: dict | None) -> dict:
        with mock.patch.object(github, "graphql", return_value={"repository": {"issue": issue}}):
            return read_issue("mon-organisation", "mon-api", 12)

    def test_lit_l_identifiant_et_le_titre(self):
        issue = {"id": "I12", "title": "Refondre les commandes"}
        self.assertEqual(self.read(issue), issue)

    def test_signale_un_ticket_introuvable(self):
        with self.assertRaisesRegex(GitHubError, "Ticket #12 introuvable dans mon-api"):
            self.read(None)


class FindProjectItemTest(unittest.TestCase):
    def find(self, node: dict | None) -> str | None:
        with mock.patch.object(github, "graphql", return_value={"node": node}) as request:
            found = find_project_item("P1", "I13")
        self.assertEqual(request.call_args.kwargs, {"content": "I13"})
        return found

    def test_trouve_la_tache_du_projet_parmi_celles_du_ticket(self):
        items = [
            {"id": "IT8", "project": {"id": "P2"}},
            # Une entrée de la liste peut arriver vide : elle est ignorée.
            None,
            {"id": "IT9", "project": {"id": "P1"}},
        ]
        self.assertEqual(self.find({"projectItems": {"nodes": items}}), "IT9")

    def test_ne_trouve_rien_quand_le_ticket_n_est_pas_dans_le_projet(self):
        other = {"projectItems": {"nodes": [{"id": "IT8", "project": {"id": "P2"}}]}}
        # Un ticket d'un autre projet, un ticket sans projet, puis un identifiant que GitHub ne connaît pas.
        for node in (other, {"projectItems": {"nodes": []}}, None):
            with self.subTest(node):
                self.assertIsNone(self.find(node))


class ReadItemTest(unittest.TestCase):
    def read(self, content: dict, values: list[dict]) -> dict:
        data = {"node": {"content": content, "fieldValues": {"nodes": values}}}
        with mock.patch.object(github, "graphql", return_value=data):
            return read_item("IT1")

    def test_lit_une_issue_et_chacun_de_ses_champs(self):
        content = {
            "url": "https://exemple.invalid/13",
            "title": "Le tri ignore l'année",
            "body": "Texte",
            "issueType": {"name": "Bug"},
            "parent": {"number": 12, "repository": {"name": "mon-api"}},
        }
        values = [
            {"name": "Haute", "field": {"name": "Priorité"}},
            {"options": [{"name": "Back"}, {"name": "Admin"}], "field": {"name": "Parties"}},
            {"date": "2026-12-18", "field": {"name": "Date cible"}},
            # Une valeur d'un type que la requête ne lit pas (dépôt, personnes assignées) arrive vide.
            {},
        ]
        item = self.read(content, values)
        self.assertEqual(
            item,
            {
                "title": "Le tri ignore l'année",
                "body": "Texte",
                "type": "Bug",
                "parent": "mon-api#12",
                "url": "https://exemple.invalid/13",
                "fields": {"Priorité": "Haute", "Parties": ["Admin", "Back"], "Date cible": "2026-12-18"},
            },
        )

    def test_lit_une_tache_sans_depot(self):
        item = self.read({"title": "Une idée à creuser", "body": None}, [])
        self.assertEqual((item["body"], item["type"], item["parent"], item["url"]), ("", None, None, None))


if __name__ == "__main__":
    unittest.main()
