import argparse
import sys

from game_picker import GAMES, settings


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--game", choices=GAMES)
    args, remainder = parser.parse_known_args()
    game = args.game or settings().value("game")
    if game not in GAMES:
        game = "minecraft"
    if not any(flag.startswith("--demo") for flag in remainder):
        settings().setValue("game", game)
    sys.argv[1:] = remainder
    if game == "minecraft":
        from modes.minecraft.client_qt import main as run
    else:
        from modes.zomboid.client_qt import main as run
    return run()


if __name__ == "__main__":
    sys.exit(main())
