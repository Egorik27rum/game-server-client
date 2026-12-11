import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QDialog, QLabel, QMessageBox, QPushButton, QVBoxLayout

GAMES = {"minecraft": "Minecraft", "zomboid": "Project Zomboid"}
FLATPAK_APP_ID = "io.github.Egorik27rum.GameServerClient"


def choose_game(parent, current, stylesheet):
    dialog = QDialog(parent)
    dialog.setWindowTitle("ServerDeck · Выбор игры")
    dialog.setStyleSheet(stylesheet)
    dialog.setMinimumWidth(280)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(16, 16, 16, 16)
    layout.setSpacing(8)
    layout.addWidget(QLabel(f"Сейчас открыт {GAMES[current]}"))
    selection = None

    def choose(game):
        nonlocal selection
        selection = game
        dialog.accept()

    for game, title in GAMES.items():
        button = QPushButton(title)
        button.setEnabled(game != current)
        button.clicked.connect(lambda checked=False, game=game: choose(game))
        layout.addWidget(button)
    dialog.exec()
    return selection


def settings():
    return QSettings("Egorik27rum", "GameServerClient")


def switch_game(window, current, stylesheet):
    game = choose_game(window, current, stylesheet)
    if game is None or not window.can_close():
        return

    if Path("/.flatpak-info").is_file():
        command = ["flatpak-spawn", "--host", "flatpak", "run", FLATPAK_APP_ID]
    else:
        command = [os.environ.get("APPIMAGE") or sys.executable]
    if not getattr(sys, "frozen", False) and command[0] == sys.executable:
        command.append(str(Path(__file__).with_name("game_server_client.py")))
    command.extend(("--game", game))
    if window.demo:
        command.append("--demo")
    try:
        subprocess.Popen(command, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
    except OSError as error:
        QMessageBox.warning(window, "Выбор игры", str(error))
        return
    window.setProperty("switchingGame", True)
    window.close()
