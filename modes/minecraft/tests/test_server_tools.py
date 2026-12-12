import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from zipfile import ZipFile

from assistant_server_tools import archive, backup_target, diagnose, query
from mc_client.assistant_install import install_jar
from mc_client.local_files import LocalFiles


class ServerToolsTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.files = LocalFiles(self.root)

    def test_file_queries_and_archive(self):
        logs = self.root / "logs"
        logs.mkdir()
        content = b"Server started\nError: missing dependencies"
        (logs / "latest.log").write_bytes(content)
        self.assertIn("logs/latest.log", query(self.files, "find", "|*.log", None))
        self.assertIn(hashlib.sha256(content).hexdigest(),
                      query(self.files, "checksum", "logs/latest.log", None))
        self.assertIn("missing dependencies", diagnose(query(self.files, "tail", "logs/latest.log", None)))
        with self.assertRaises(ValueError):
            query(self.files, "checksum", "../private.txt", None)
        output = self.root / "backup.zip"
        archive(self.files, "logs", output, Event())
        with ZipFile(output) as saved:
            self.assertEqual(saved.read("logs/latest.log"), content)

    def test_backup_identity(self):
        name = "server.properties.012345abcdef.bak"
        (self.root / name).write_text("motd=Backup", encoding="utf-8")
        (self.root / ("other." + name)).touch()
        self.assertEqual(backup_target(name), "server.properties")
        self.assertEqual(query(self.files, "backups", "server.properties", lambda name: None), name)

    def test_jar_import_preserves_existing_and_routes_by_descriptor(self):
        source = self.root / "Example.jar"
        with ZipFile(source, "w") as jar:
            jar.writestr("META-INF/neoforge.mods.toml", '[[mods]]\nmodId="example"\nversion="1"')
        with self.assertRaises(ValueError):
            install_jar(self.files, source, "plugins", Event())
        install_jar(self.files, source, "mods", Event())
        target = self.root / "mods" / source.name
        self.assertEqual(source.read_bytes(), target.read_bytes())
        with self.assertRaises(OSError):
            install_jar(self.files, source, "mods", Event())
