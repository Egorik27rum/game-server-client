import argparse
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMessageBox, QPushButton, QVBoxLayout

GAMES = {"minecraft": "Minecraft", "zomboid": "Project Zomboid"}


def choose_game(parent=None):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Выбор игры")
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Выберите игру для управления сервером"))
    selection = []

    def choose(game):
        selection.append(game)
        dialog.accept()

    for game, title in GAMES.items():
        button = QPushButton(title)
        layout.addWidget(button)
        button.clicked.connect(lambda checked=False, game=game: choose(game))
    dialog.exec()
    return selection[0] if selection else None


def settings():
    return QSettings("Egorik27rum", "GameServerClient")


def add_game_button(dialog, form, current):
    button = QPushButton(f"Выбрать игру · {GAMES[current]}")
    form.addRow("Игра", button)

    def switch():
        game = choose_game(dialog)
        if game is None or game == current:
            return
        command = [sys.executable]
        if not getattr(sys, "frozen", False):
            command.append(str(Path(__file__).with_name("game_server_client.py")))
        try:
            subprocess.Popen([*command, "--game", game, "--setup"])
        except OSError as error:
            QMessageBox.warning(dialog, "Выбор игры", str(error))
            return
        dialog.reject()

    button.clicked.connect(switch)
