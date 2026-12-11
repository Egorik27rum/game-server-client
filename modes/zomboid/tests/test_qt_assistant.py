import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from concurrent.futures import Future
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from mc_client.local_files import LocalFiles
from mc_client.qt_window import MainWindow


class AssistantTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = MainWindow(None, demo=True)
        self.window.show()
        self.panel = self.window.assistant
        self.panel.reset()
        self.addCleanup(self.window.close)
        while self.window.tabs.count():
            self.window.close_tab(0)
        self.window.toggle_console()
        self.app.processEvents()

    def test_migrates_provider_without_losing_model(self):
        for old_provider, provider, connection in (
            ("app", "codex", "cli"), ("codex", "codex", "cli"),
            ("api", "api", "api"), ("claude", "claude", "cli"),
        ):
            with self.subTest(old_provider=old_provider), TemporaryDirectory() as directory:
                settings = QSettings(os.path.join(directory, "assistant.ini"), QSettings.Format.IniFormat)
                settings.setValue("provider", old_provider)
                settings.setValue("model", "existing-model")
                with patch("mc_client.qt_assistant.QSettings", return_value=settings):
                    window = MainWindow(None, demo=True)
                try:
                    panel = window.assistant
                    self.assertEqual(panel.provider.count(), 3)
                    self.assertEqual(panel.provider.currentData(), provider)
                    self.assertEqual(settings.value("codexConnection", "cli"), connection)
                    self.assertEqual(settings.value("model"), "existing-model")
                finally:
                    window.close()
                    settings.sync()

    def test_research_reads_discovered_urls_and_continues_the_request(self):
        self.panel.scope = self.panel.current_scope()
        self.panel.mode.setCurrentIndex(1)
        flag = Event()
        result = dict(action="web_search", text="", argument="NeoForge documentation")
        with patch.object(self.panel, "start_web_search") as search:
            self.panel.apply_result(result, flag)
            search.assert_called_once_with("NeoForge documentation", flag)

        future = Future()
        future.set_result("https://docs.example.org/source")
        self.panel.set_job(future, flag, "search")
        with patch.object(self.panel, "ask_provider") as resume:
            self.panel.poll()
            resume.assert_called_once_with(flag)
        self.assertIn("https://docs.example.org/source", self.panel.history[-1]["content"])

        result.update(action="web_read", argument="https://docs.example.org/source")
        with patch.object(self.panel, "start_web_read") as read:
            self.panel.apply_result(result, flag)
            self.panel.apply_result(result, flag)
            read.assert_called_once_with(result["argument"], flag)

    def test_download_commit_respects_mode(self):
        with TemporaryDirectory() as directory:
            output = os.path.join(directory, "selected.txt")
            self.panel.mode.setCurrentIndex(1)
            self.panel.download_path = output
            self.panel.start_operation("Скачивание", "file")
            self.panel.complete_download(b"sample")
            self.assertFalse(os.path.exists(output))
            self.panel.mode.setCurrentIndex(2)
            self.panel.download_path = output
            self.panel.start_operation("Скачивание", "file")
            self.panel.complete_download(b"sample")
            with open(output, "rb") as source:
                self.assertEqual(source.read(), b"sample")
            self.assertIn("6", self.panel.trace.steps[-1].output.toPlainText())

    def test_trace_order_keyboard_disclosure_and_secret_filter(self):
        self.panel.reset()
        self.panel.post("user", "Check configuration")
        self.panel.start_operation("Рассуждение", "request")
        self.panel.finish_operation("done", "Finished reasoning")
        self.panel.start_operation("Чтение", "file", environment="SFTP", command="read config")
        output = "enable-rcon=true\nrcon.password=sensitive-value\npvp=false"
        self.panel.finish_operation("done", output)
        trace = self.panel.trace
        self.panel.pending_reply = "Final answer"
        self.panel.finish_turn()
        transcript = self.panel.transcript.rows
        self.assertIn("Check configuration", transcript.itemAt(0).widget().text())
        self.assertIs(transcript.itemAt(1).widget(), trace)
        self.assertIn("Final answer", transcript.itemAt(2).widget().text())
        self.assertFalse(trace.header.isChecked())
        first, second = trace.steps
        self.assertEqual(first.category, "request")
        QTest.keyClick(trace.header, Qt.Key.Key_Return)
        QTest.qWait(205)
        self.assertTrue(trace.body.isVisible())
        self.assertFalse(first.body.isVisible())
        QTest.keyClick(second.header, Qt.Key.Key_Space)
        QTest.qWait(205)
        self.assertTrue(second.body.isVisible())
        self.assertTrue(second.output.isReadOnly())
        detail = second.output.toPlainText()
        self.assertIn("$ read config", detail)
        self.assertIn("pvp=false", detail)
        self.assertNotIn("sensitive-value", detail)
        QTest.keyClick(trace.header, Qt.Key.Key_Return)
        QTest.qWait(205)
        self.assertFalse(trace.body.isVisible())
        self.panel.reset()
        self.assertEqual(transcript.count(), 1)

    def test_models_use_separate_settings_and_existing_api_value(self):
        with TemporaryDirectory() as directory:
            self.panel.settings = QSettings(os.path.join(directory, "assistant.ini"), QSettings.Format.IniFormat)
            self.panel.settings.setValue("model", "existing-api")
            self.assertEqual(self.panel.model_selection("codex"), "")
            self.assertEqual(self.panel.model_selection("claude"), "")
            self.panel.settings.setValue("codexModel", "custom-codex")
            self.panel.settings.setValue("claudeModel", "sonnet")
            self.assertEqual(self.panel.model_selection("api"), "existing-api")
            self.assertEqual(self.panel.model_selection("codex"), "custom-codex")
            self.assertEqual(self.panel.model_selection("claude"), "sonnet")

    def test_visibility_transitions(self):
        self.assertTrue(self.panel.isVisible())
        self.panel.message.setPlainText("Draft")
        self.window.toggle_console()
        self.assertFalse(self.panel.isVisible())
        self.window.open_file("servertest.ini", "motd=test")
        self.window.toggle_console()
        self.assertFalse(self.panel.isVisible())
        self.window.close_tab(0)
        self.assertTrue(self.panel.isVisible())
        self.assertEqual(self.panel.message.toPlainText(), "Draft")
        self.window.open_file("servertest.ini", "motd=test")
        self.assertFalse(self.panel.isVisible())
        self.window.close_tab(0)
        self.assertTrue(self.panel.isVisible())

    def test_access_modes_and_declined_action(self):
        session = Mock()
        self.window.connection = Mock(session=session)
        self.addCleanup(setattr, self.window, "connection", None)
        self.panel.scope = self.panel.current_scope()
        result = dict(action="command", argument="servermsg test", text="")
        with patch.object(self.panel.executor, "submit") as dispatch:
            with patch.object(self.panel, "confirm_action", return_value=False) as confirm:
                self.panel.apply_result(result, Event())
                confirm.assert_called_once()
                self.panel.mode.setCurrentIndex(1)
                self.panel.apply_result(result, Event())
                dispatch.assert_not_called()
                self.panel.mode.setCurrentIndex(2)
                self.assertEqual(self.panel.mode.currentText(), "Полный доступ")
                self.panel.apply_result(result, Event())
                dispatch.assert_called_once()
                self.panel.apply_result(dict(result, argument="banuser test"), Event())
                confirm.assert_called_with("command", "banuser test", "")
                self.panel.web_requests.add(("web_read", "https://example.org"))
                self.panel.apply_result(dict(result, argument="servermsg after-research"), Event())
                confirm.assert_called_with("command", "servermsg after-research", "")
                dispatch.assert_called_once()

    def test_explicit_workshop_request_installs_without_provider(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            server = root / "Zomboid" / "Server"
            server.mkdir(parents=True)
            ini = server / "servertest.ini"
            ini.write_text("WorkshopItems=12345\nMods=Demo\n", encoding="utf-8")
            cache = root / "cache"
            source = cache / "12345" / "mods" / "DemoFolder"
            source.mkdir(parents=True)
            (source / "mod.info").write_text("id=Demo", encoding="utf-8")
            self.window.demo = False
            self.window.files = SimpleNamespace(files=LocalFiles(server))
            self.addCleanup(setattr, self.window, "files", None)
            self.panel.settings = QSettings(str(root / "assistant.ini"), QSettings.Format.IniFormat)
            self.panel.mode.setCurrentIndex(2)
            self.panel.message.setPlainText("прочитай servertest.ini  и установи моды которые там перечислены на сервер")
            with patch("mc_client.workshop_install.workshop_locations", return_value=[cache]), patch.object(
                    self.panel, "ask_provider") as provider, patch.object(self.panel, "confirm_action") as confirm:
                self.panel.submit()
                for _ in range(60):
                    if self.panel.job is None:
                        break
                    QTest.qWait(50)
            self.assertIsNone(self.panel.job)
            provider.assert_not_called()
            confirm.assert_not_called()
            self.assertTrue((server.parent / "mods" / "DemoFolder" / "mod.info").is_file())
            self.assertIn("Установлены в mods: Demo", self.panel.transcript.toPlainText())

    def test_cancel_and_profile_change_discard_provider_results(self):
        for change in (False, True):
            with self.subTest(change=change):
                self.panel.scope = self.panel.current_scope()
                future = Future()
                future.set_running_or_notify_cancel()
                flag = Event()
                self.panel.set_job(future, flag, "provider")
                if change:
                    self.window.connection = Mock(session=Mock())
                    self.addCleanup(setattr, self.window, "connection", None)
                else:
                    self.panel.cancel_request()
                future.set_result(dict(reply="stale", action="restart", argument="", text=""))
                with patch.object(self.panel, "apply_result") as apply:
                    self.panel.poll()
                    apply.assert_not_called()
                self.assertTrue(flag.is_set())
                self.assertNotIn("stale", self.panel.transcript.toPlainText())
