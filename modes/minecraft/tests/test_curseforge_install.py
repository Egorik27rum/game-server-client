import hashlib
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from threading import Event
import unittest
from unittest.mock import patch

from mc_client.local_files import LocalFiles
from mc_client.modrinth_install import install_plan
from mc_client.curseforge_install import CurseForge, plan_catalog_install


def file(mod, filename, dependencies=(), **override):
    record = {"modId": mod, "id": mod + 100, "displayName": filename, "fileName": filename + ".jar",
              "downloadUrl": "https://edge.forgecdn.net/files/example.jar", "fileLength": 100,
              "hashes": [{"algo": 1, "value": "a" * 40}], "releaseType": 1, "fileDate": "2026-01-01",
              "gameVersions": ["1.21.1", "NeoForge"], "isAvailable": True, "dependencies": dependencies}
    return {**record, **override}


class CurseForgeTest(unittest.TestCase):
    def setUp(self):
        self.catalog = CurseForge("1.21.1", "neoforge", Event(), "fixture")
        self.mods = {
            "11": {"name": "Root", "slug": "root", "gameId": 432, "classId": 6, "allowModDistribution": True},
            "12": {"name": "Core", "slug": "core", "gameId": 432, "classId": 6, "allowModDistribution": True},
        }
        self.root = file(11, "root", [{"modId": 12, "relationType": 3}, {"modId": 13, "relationType": 2}])
        self.core = file(12, "core")

    def api(self, path, **params):
        if path == "mods/search":
            return [{"id": 11, **self.mods["11"]}]
        parts = path.split("/")
        if len(parts) == 2:
            return self.mods[parts[1]]
        choice = self.root if parts[1] == "11" else self.core
        if len(parts) == 4:
            return choice
        self.assertEqual(params["gameVersion"], "1.21.1")
        self.assertEqual(params["modLoaderType"], 6)
        return [choice]

    def test_exact_name_or_file_link_resolves_required_mods(self):
        for target in ("Root", "https://www.curseforge.com/minecraft/mc-mods/root/files/111"):
            with patch.object(self.catalog, "api", side_effect=self.api):
                root, pin = self.catalog.choose(target)
                if pin:
                    self.catalog.pins[root] = pin
                plan = self.catalog.plan(root)
            self.assertEqual([(item.project, item.algorithm) for item in plan.artifacts],
                             [("Core", "sha1"), ("Root", "sha1")])

    def test_rejects_loader_mismatch_and_blocked_distribution(self):
        self.core["gameVersions"] = ["1.21.1", "Fabric"]
        with patch.object(self.catalog, "api", side_effect=self.api), self.assertRaisesRegex(ValueError, "Core"):
            self.catalog.plan("11")
        self.catalog.versions.clear()
        self.core["gameVersions"] = ["1.21.1", "NeoForge"]
        self.core["downloadUrl"] = None
        with patch.object(self.catalog, "api", side_effect=self.api), self.assertRaisesRegex(ValueError, "/install-jar"):
            self.catalog.plan("11")

    def test_routes_direct_link_to_curseforge(self):
        with patch("mc_client.curseforge_install.plan_curseforge") as plan:
            url = "https://www.curseforge.com/minecraft/mc-mods/root"
            plan_catalog_install(None, url, "", Event(), "fixture")
            self.assertEqual(plan.call_args.args[1], url)

    def test_downloads_both_files_using_catalog_hashes(self):
        downloads = {}
        for record in (self.root, self.core):
            jar = BytesIO()
            mod_name = record["displayName"]
            with ZipFile(jar, "w") as archive:
                archive.writestr("META-INF/neoforge.mods.toml", f'[[mods]]\nmodId="{mod_name}"')
            data = jar.getvalue()
            record["fileLength"] = len(data)
            record["hashes"] = [{"algo": 1, "value": hashlib.sha1(data).hexdigest()}]
            record["downloadUrl"] = f"https://edge.forgecdn.net/files/{mod_name}.jar"
            downloads[record["downloadUrl"]] = data
        with patch.object(self.catalog, "api", side_effect=self.api):
            plan = self.catalog.plan("11")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "libraries/net/neoforged/neoforge/21.1.209").mkdir(parents=True)
            with patch("mc_client.modrinth_install.open_modrinth",
                       side_effect=lambda url, host, **kwargs: BytesIO(downloads[url])):
                result = install_plan(LocalFiles(root), plan, "", Event())
            self.assertIn("root.jar", result)
            self.assertEqual({file.name for file in (root / "mods").iterdir()}, {"root.jar", "core.jar"})
