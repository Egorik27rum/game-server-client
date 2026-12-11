import unittest

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "requires PySide6")
class QtCommandTests(unittest.TestCase):
    def test_completion_and_history_through_the_command_widget(self):
        from mc_client.qt_window import MainWindow

        app = QApplication.instance() or QApplication([])
        window = MainWindow("localhost", demo=True)
        self.addCleanup(window.close)
        window.show()
        window.activateWindow()
        app.processEvents()
        field = window.command
        QTest.mouseClick(field.viewport(), Qt.MouseButton.LeftButton)
        QTest.keyClicks(field, "/pla")
        self.assertTrue(field.popup.isVisible())
        field_top = field.mapTo(window.console_body, field.rect().topLeft()).y()
        self.assertLess(field.popup.geometry().bottom(), field_top)
        QTest.keyClick(field, Qt.Key.Key_Tab)
        self.assertEqual(field.text(), "/players")
        QTest.keyClick(field, Qt.Key.Key_Return)
        self.assertEqual(field.text(), "")
        self.assertIn("> players", window.output.toPlainText())
        QTest.keyClicks(field, "save")
        QTest.keyClick(field, Qt.Key.Key_Return)
        self.assertIn("> save", window.output.toPlainText())
        QTest.keyClicks(field, "pl")
        self.assertTrue(field.popup.isVisible())
        QTest.keyClick(field, Qt.Key.Key_Up, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(field.text(), "save")
        QTest.keyClick(field, Qt.Key.Key_Down)
        self.assertEqual(field.text(), "pl")
        QTest.mouseClick(window.quick_button, Qt.MouseButton.LeftButton)
        self.addCleanup(window.quick_commands.close)
        window.quick_commands.add_button("players")
        QTest.mouseClick(window.quick_commands.buttons[-1], Qt.MouseButton.LeftButton)
        self.assertTrue(window.output.toPlainText().splitlines()[-2].endswith("> players"))
        self.assertEqual(field.text(), "pl")
