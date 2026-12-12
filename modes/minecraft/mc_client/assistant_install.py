"""Validate a user-selected Minecraft JAR before copying it to the server."""

from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from .assistant_inventory import METADATA, describe_metadata

PLUGINS = {"plugin.yml", "paper-plugin.yml"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+ -]{0,150}\.jar", re.IGNORECASE)
MAX_JAR = 128 * 1024**2


def install_jar(files, source, directory, cancel):
    source = Path(source)
    if directory not in {"mods", "plugins"} or not NAME.fullmatch(source.name):
        raise ValueError("Выберите JAR и каталог mods или plugins.")
    with TemporaryDirectory(prefix="serverdeck-jar-") as staged:
        frozen = Path(staged) / source.name
        with source.open("rb") as incoming, frozen.open("xb") as temporary:
            remaining = MAX_JAR
            while data := incoming.read(1024**2):
                remaining -= len(data)
                if remaining < 0 or cancel.is_set():
                    raise ValueError("Импорт отменён или JAR превышает 128 МиБ.")
                temporary.write(data)
        try:
            with ZipFile(frozen) as jar:
                descriptors = [name for name in METADATA if (name in PLUGINS) == (directory == "plugins")
                               and name in jar.namelist()]
                if not descriptors:
                    raise ValueError(f"В JAR нет метаданных для каталога {directory}.")
                entry = jar.getinfo(descriptors[0])
                if not 0 < entry.file_size <= 32768:
                    raise ValueError("Манифест JAR превышает допустимый размер или пуст.")
                metadata = describe_metadata(entry.filename, jar.read(entry))
        except (BadZipFile, UnicodeError, RuntimeError) as error:
            raise ValueError("Не удалось прочитать манифест JAR.") from error
        if cancel.is_set():
            raise ValueError("Импорт отменён.")
        try:
            files.create(directory, directory=True)
        except OSError:
            # The normal case is an existing directory. Revalidate it through the transport.
            with files.open_files() as fs:
                files.remote_path(fs, directory, directory=True)
        path = f"{directory}/{source.name}"
        files.upload(frozen, path)
    return f"Установлен {path}.\n{metadata}"
