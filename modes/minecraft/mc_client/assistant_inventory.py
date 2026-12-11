"""Bounded Minecraft config search and add-on inventory for local and SFTP profiles."""

import json
import re
import tomllib
from itertools import islice
from zipfile import BadZipFile, ZipFile


METADATA = (
    "fabric.mod.json", "quilt.mod.json", "META-INF/neoforge.mods.toml",
    "META-INF/mods.toml", "paper-plugin.yml", "plugin.yml",
)


def search_configs(files, paths, query):
    needle = query.casefold()
    matches = []
    for path in sorted(paths):
        try:
            snapshot, document = files.read(path)
        except (FileNotFoundError, PermissionError, ValueError):
            continue
        if len(snapshot.data) > 65536:
            continue
        if needle in path.casefold():
            matches.append(path)
        # Return line numbers, keeping secret values and comments out of search results.
        matches.extend(f"{path}:{line_number}" for line_number, line in enumerate(
            document.text.splitlines(), start=1,
        ) if needle in line.casefold())
        if len(matches) > 80:
            return "\n".join([*matches[:80], "Показаны первые 80 совпадений."])
    return "\n".join(matches) or "Совпадений в поддерживаемых конфигурациях нет."


def describe_metadata(name, body):
    if name.endswith(".json"):
        data = json.loads(body)
        data = data.get("quilt_loader", {}) if name == "quilt.mod.json" else data
        metadata = {key: data[key] for key in ("id", "version", "depends", "breaks") if key in data}
    elif name.endswith(".toml"):
        data = tomllib.loads(body.decode("utf-8-sig"))
        mods = [{key: entry[key] for key in ("modId", "version") if key in entry}
                for entry in data.get("mods", [])]
        metadata = {"mods": mods, "dependencies": data.get("dependencies", {})}
    else:
        # Plugin descriptors are YAML. Report scalar fields and inline dependency
        # lists without interpreting YAML tags or treating arbitrary archive text as code.
        lines = body.decode("utf-8-sig").splitlines()
        return " · ".join(line for line in lines if re.match(
            r"^(?:name|version|api-version|depend|softdepend):\s*\S", line,
        ))[:320]
    return json.dumps(metadata, ensure_ascii=False, default=str)[:320]


def inspect_addon(files, filesystem, path):
    try:
        remote = files.remote_path(filesystem, path)
        attrs = files.regular_file(filesystem, remote)
        if not attrs.st_size or attrs.st_size > 32 * 1024 ** 2:
            return ""
        with filesystem.open(remote, "rb") as source, ZipFile(source) as jar:
            for name in METADATA:
                try:
                    member = jar.getinfo(name)
                except KeyError:
                    continue
                if member.file_size <= 32768:
                    return describe_metadata(name, jar.read(member))
    except (OSError, EOFError, BadZipFile, RuntimeError, ValueError, TypeError, AttributeError):
        return ""
    return ""


def addon_inventory(files):
    output = []
    with files.open_files() as filesystem:
        for directory in ("mods", "plugins"):
            try:
                remote = files.remote_path(filesystem, directory, directory=True)
                names = sorted((name for name, folder in files.entries(filesystem, remote)
                                if not folder and name.casefold().endswith(".jar")), key=str.casefold)
            except FileNotFoundError:
                continue
            for index, name in enumerate(islice(names, 80)):
                path = f"{directory}/{name}"
                metadata = inspect_addon(files, filesystem, path) if index < 12 else ""
                output.append(f"{path} · {metadata}" if metadata else path)
            if len(names) > 80:
                output.append(f"{directory}/ · показано 80 из {len(names)}")
    return "\n".join(output)[:12000] or "JAR-файлы в каталогах mods и plugins не найдены."


def read_log_excerpt(files, selector):
    candidates = ("logs/latest.log", "server-console.txt")
    if selector == "latest":
        candidates = candidates[:1]
    elif selector == "console":
        candidates = candidates[1:]
    elif selector == "crash":
        try:
            reports = files.list("crash-reports")
        except FileNotFoundError:
            reports = []
        latest = max((name for name, folder in reports if not folder
                      and re.fullmatch(r"crash-[\w.-]+\.txt", name, re.ASCII)), default="")
        candidates = (f"crash-reports/{latest}",) if latest else ()
    for path in candidates:
        try:
            with files.open_files() as filesystem:
                remote = files.remote_path(filesystem, path)
                attrs = files.regular_file(filesystem, remote)
                with filesystem.open(remote, "rb") as source:
                    source.seek(max(0, (attrs.st_size or 0) - 12000))
                    return f"{path}\n{source.read(12000).decode('utf-8', errors='replace')}"
        except FileNotFoundError:
            continue
    return "Журнал для указанного источника не найден."
