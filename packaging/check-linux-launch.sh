#!/usr/bin/env bash
set -euo pipefail

check_mode() (
    title=$1
    shift
    "$@" &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT
    for attempt in {1..30}; do
        kill -0 "$pid"
        if xdotool search --onlyvisible --name "^$title$" >/dev/null 2>&1; then
            echo "Launched: $* ($title)"
            return
        fi
        sleep 1
    done
    echo "Missing visible window: $title" >&2
    exit 1
)

flatpak_cmd=(flatpak run --user io.github.Egorik27rum.GameServerClient)
for game in minecraft zomboid; do
    title='Minecraft Server Client'
    if [[ $game == zomboid ]]; then title='Project Zomboid Server Client'; fi
    check_mode "$title" dist/linux/GameServerClient-x86_64.AppImage --game "$game" --demo
    check_mode "$title" "${flatpak_cmd[@]}" --game "$game" --demo
done
