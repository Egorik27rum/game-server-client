"""Project Zomboid connection setup."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QSpinBox,
)

from .profile import Profile, save_profile
from .sftp_files import ServerFiles
from .ssh import SshSession
from .qt_style import STYLE


def check_remote(profile):
    session = SshSession(profile.host, port=profile.port, directory=profile.directory,
                         identity=profile.identity)
    try:
        ServerFiles(session).list("")
        session.send("status")
    except FileNotFoundError as error:
        raise RuntimeError("Установите клиент OpenSSH и добавьте ssh в PATH.") from error
    finally:
        session.close()


class Setup(QDialog):
    def __init__(self, parent=None, profile=None):
        super().__init__(parent)
        palette = self.palette()
        for role, color in (
            (QPalette.ColorRole.Base, "#0b111d"),
            (QPalette.ColorRole.Button, "#182437"),
            (QPalette.ColorRole.Text, "#e5edf7"),
            (QPalette.ColorRole.ButtonText, "#e5edf7"),
            (QPalette.ColorRole.Highlight, "#294361"),
            (QPalette.ColorRole.HighlightedText, "#e5edf7"),
            (QPalette.ColorRole.Link, "#6ccaff"),
        ):
            palette.setColor(role, QColor(color))
        self.setPalette(palette)
        self.setStyleSheet(STYLE + """
QComboBox, QSpinBox {
    background: #0b111d;
    border: 1px solid #202e42;
    border-radius: 4px;
    padding: 5px 8px;
}
QComboBox:focus, QSpinBox:focus { border-color: #4a7896; }
QComboBox QAbstractItemView {
    background: #182437;
    color: #e5edf7;
    selection-background-color: #294361;
}
""")
        self.setWindowTitle("Настройка Project Zomboid Server Client")
        self.resize(650, 400)
        self.profile = None
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.form = QFormLayout(self)
        from game_picker import add_game_button

        add_game_button(self, self.form, "zomboid")
        self.mode = QComboBox()
        self.mode.addItems(["Termux ARM64", "Удалённый · Linux"])
        self.form.addRow("Сценарий", self.mode)
        self.help = QLabel(wordWrap=True)
        self.help.setOpenExternalLinks(True)
        self.form.addRow(self.help)
        self.directory = QLineEdit()
        self.form.addRow("Каталог сервера", self.directory)
        self.host = QLineEdit()
        self.form.addRow("SSH · алиас или пользователь@хост", self.host)
        self.port = QSpinBox(minimum=0, maximum=65535, value=0, specialValueText="Из OpenSSH")
        self.form.addRow("Порт SSH", self.port)
        self.identity = QLineEdit(placeholderText="Путь к ключу или оставьте пустым для OpenSSH")
        self.form.addRow("Приватный ключ SSH", self.identity)
        self.key_browse = QPushButton("Выбрать файл ключа")
        self.key_browse.clicked.connect(self.choose_key)
        self.form.addRow(self.key_browse)
        self.game = QLineEdit()
        self.game.setPlaceholderText("Например play.example.org:16261")
        self.form.addRow("Игровой адрес PZ", self.game)
        self.submit = QPushButton()
        self.submit.clicked.connect(self.apply)
        self.form.addRow(self.submit)
        self.timer = QTimer(self, interval=100)
        self.timer.timeout.connect(self.poll)
        self.mode.currentIndexChanged.connect(self.update_mode)
        self.update_mode()
        if profile and profile.mode == "remote":
            self.directory.setText(profile.directory)
            self.host.setText(profile.host)
            self.port.setValue(profile.port or 0)
            self.game.setText(profile.game)
            self.identity.setText(profile.identity)

    def update_mode(self):
        self.host.setPlaceholderText("pz-termux" if self.mode.currentIndex() == 0 else "admin@server.example.org")
        self.directory.setPlaceholderText("/абсолютный/путь/к/pz-server")
        self.help.setText(
            "Настройте OpenSSH и проверьте отпечаток ключа при первом входе. "
            "Поместите serverctl.sh и нативный start.sh в каталог сервера Build 42. "
            "Для NoSteam запускайте сервер и игру с -nosteam. Версии игры и сервера должны совпадать."
        )
        self.submit.setText("Проверить SSH/SFTP и сохранить")

    def choose_key(self):
        path, _ = QFileDialog.getOpenFileName(self, "Приватный ключ SSH", str(Path.home() / ".ssh"))
        if path:
            self.identity.setText(path)

    def apply(self):
        try:
            profile = Profile("remote", self.directory.text().strip(), self.game.text().strip(),
                              self.host.text().strip(), self.port.value() or None,
                              self.identity.text().strip())
            if profile.identity and not Path(profile.identity).is_file():
                raise ValueError("Файл приватного ключа SSH не найден.")
            self.work(lambda: check_remote(profile), lambda _: self.finish(profile))
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Настройка сервера", str(error))

    def work(self, operation, done):
        self.pending = self.executor.submit(operation), done
        self.setEnabled(False)
        self.timer.start()

    def poll(self):
        future, done = self.pending
        if not future.done():
            return
        self.pending = None
        self.timer.stop()
        self.setEnabled(True)
        try:
            done(future.result())
        except Exception as error:
            QMessageBox.warning(self, "Настройка сервера", str(error))

    def reject(self):
        if self.pending is None:
            super().reject()

    def finish(self, profile):
        save_profile(profile)
        self.profile = profile
        self.accept()
