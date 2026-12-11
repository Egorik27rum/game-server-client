import argparse
import sys

from PySide6.QtWidgets import QApplication

from game_picker import GAMES, choose_game, settings


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--game", choices=GAMES)
    parser.add_argument("--setup", action="store_true")
    args, remainder = parser.parse_known_args()
    game = args.game or (None if args.setup else settings().value("game"))
    if game not in GAMES:
        app = QApplication(sys.argv[:1])
        game = choose_game()
        if game is None:
            return 0
        args.setup = True
    if not any(flag.startswith("--demo") for flag in remainder):
        settings().setValue("game", game)
    sys.argv[1:] = (["--setup"] if args.setup else []) + remainder
    if game == "minecraft":
        from modes.minecraft.client_qt import main as run
    else:
        from modes.zomboid.client_qt import main as run
    return run()


if __name__ == "__main__":
    sys.exit(main())
