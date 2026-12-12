import json
from threading import Event
import unittest
from unittest.mock import patch

from mc_client.assistant_web import read_page, search_github


class ResearchTest(unittest.TestCase):
    def test_preserves_public_documentation_links_after_redirect(self):
        page = b'<a href="docs/start">Docs</a><a href="http://example.org">HTTP</a><script>hidden</script>'
        with patch("mc_client.assistant_web.fetch",
                   return_value=("https://example.org/mod/", "text/html", page)):
            host, body = read_page("https://example.org/original", Event())
        self.assertEqual(host, "example.org")
        self.assertIn("https://example.org/mod/docs/start", body)
        self.assertNotIn("http://example.org", body)
        self.assertNotIn("hidden", body)

    def test_repository_search_then_open_nested_tree_and_blob(self):
        repository = "https://github.com/demo/mod"
        api = "https://api.github.com/repos/demo/mod/contents/docs?ref=main"
        def fetch(url, limit, cancel):
            if url.startswith("https://api.github.com/search/repositories?"):
                data = {"items": [{"full_name": "demo/mod", "html_url": repository, "description": "Docs"}]}
            elif url == api:
                data = [{"type": "file", "name": "guide.md", "html_url": repository + "/blob/main/docs/guide.md"}]
            else:
                self.assertEqual(url, "https://raw.githubusercontent.com/demo/mod/main/docs/guide.md")
                return "raw.githubusercontent.com", "text/plain", b"setup details"
            return "api.github.com", "application/json", json.dumps(data).encode()

        with patch("mc_client.assistant_web.fetch", side_effect=fetch):
            self.assertIn(repository, search_github("mod docs", Event()))
            _, listing = read_page(repository + "/tree/main/docs", Event())
            self.assertIn("/blob/main/docs/guide.md", listing)
            _, text = read_page(repository + "/blob/main/docs/guide.md", Event())
            self.assertIn("setup details", text)

    def test_reads_public_gitlab_tree(self):
        project = "https://gitlab.com/group/subgroup/mod"
        with patch("mc_client.assistant_web.fetch",
                   return_value=("gitlab.com", "application/json", json.dumps([
                       {"type": "blob", "name": "setup.md", "path": "docs/setup.md"}
                   ]).encode())) as serve:
            _, listing = read_page(project + "/-/tree/main/docs", Event())
        self.assertIn(project + "/-/blob/main/docs/setup.md", listing)
        self.assertIn("group%2Fsubgroup%2Fmod/repository/tree?", serve.call_args.args[0])
