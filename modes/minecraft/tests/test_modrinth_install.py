import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from mc_client.local_files import LocalFiles
from mc_client.modrinth_install import Artifact, Plan, Resolver, install_plan, install_request, server_runtime


def edition(project, build, dependencies=(), *, game="1.21.1"):
    return {"id": build, "version_number": build, "game_versions": [game], "loaders": ["fabric"],
            "version_type": "release", "date_published": build, "dependencies": dependencies,
            "files": [{"filename": project + ".jar", "primary": True, "size": 20,
                       "hashes": {"sha512": "0"*128}, "url": "https://cdn.modrinth.com/test.jar"}]}


class ModrinthTest(unittest.TestCase):
    def test_explicit_intent_and_runtime(self):
        self.assertEqual(install_request("найди и поставь мод Fabric API на сервер"), "Fabric API")
        self.assertEqual(install_request("Установи мод по ссылке: https://modrinth.com/mod/fabric-api"),
                         "https://modrinth.com/mod/fabric-api")
        self.assertIsNone(install_request("Не устанавливай мод Fabric API"))
        with TemporaryDirectory() as root:
            self.assertEqual(server_runtime(LocalFiles(root), "Loading Minecraft 1.21.1 with Fabric Loader 0.16"),
                             ("1.21.1", "fabric"))

    def test_prefers_required_pin_and_rejects_wrong_game(self):
        resolver = Resolver("1.21.1", "fabric", Event())
        for project in ("root", "lib", "helper"):
            resolver.projects[project] = {"title": project, "project_type": "mod"}
        resolver.versions = {
            "root": [edition("root", "v1", [{"dependency_type": "required", "project_id": "lib"},
                                          {"dependency_type": "required", "project_id": "helper"}])],
            "lib": [edition("lib", "v1"), edition("lib", "v2")],
            "helper": [edition("helper", "v1", [{"dependency_type": "required", "project_id": "lib",
                                                "version_id": "v1"}])],
        }
        plan = resolver.plan("root")
        self.assertEqual([(a.project, a.version) for a in plan.artifacts],
                         [("lib", "v1"), ("helper", "v1"), ("root", "v1")])
        resolver.versions["lib"] = [edition("lib", "v1", game="1.21.2")]
        with self.assertRaises(ValueError):
            resolver.plan("root")

    def test_existing_mod_id_cannot_be_overwritten(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            mods = root / "mods"
            mods.mkdir()
            existing = mods / "old.jar"
            frozen = root / "staged.jar"
            for path, version in ((existing, "1"), (frozen, "2")):
                with ZipFile(path, "w") as archive:
                    archive.writestr("fabric.mod.json", '{"id":"demo","version":"' + version + '"}')
            data = frozen.read_bytes()
            plan = Plan("1.21.1", "fabric", (Artifact("demo", "2", "demo.jar", "",
                        hashlib.sha512(data).hexdigest(), len(data)),))
            with patch("mc_client.modrinth_install.download", side_effect=lambda item, path, flag: path.write_bytes(data)):
                with self.assertRaisesRegex(ValueError, "old.jar"):
                    install_plan(LocalFiles(root), plan, "Loading Minecraft 1.21.1 with Fabric Loader", Event())
            self.assertEqual(list(mods.iterdir()), [existing])
