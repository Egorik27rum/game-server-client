"""CurseForge Core API adapter for the Minecraft mod installer."""

from dataclasses import replace
import json
import re
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener

from .assistant_install import MAX_JAR, NAME
from .modrinth_install import Artifact, ModNotFound, NoRedirect, Resolver, approved_url, plan_mod, server_runtime

LOADER_IDS = {"forge": 1, "fabric": 4, "quilt": 5, "neoforge": 6}
CDN_HOSTS = {"edge.forgecdn.net", "mediafilez.forgecdn.net", "media.forgecdn.net"}
HOSTS = {"curseforge.com", "www.curseforge.com"}
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,149}", re.I)


def project_id(value):
    value = str(value)
    if not re.fullmatch(r"[1-9][0-9]{0,9}", value):
        raise ValueError("Недопустимый идентификатор CurseForge.")
    return value


def requested(target):
    return urlsplit(target).hostname in HOSTS or target.lower().startswith(("curseforge:", "cf:"))


class CurseForge(Resolver):
    def __init__(self, game, loader, cancel, key):
        super().__init__(game, loader, cancel)
        self.key = key.strip()
        if not self.key:
            raise ValueError("Добавьте ключ CurseForge Core API через кнопку «CurseForge» или переменную CURSEFORGE_API_KEY.")
        if len(self.key) > 1024 or not self.key.isascii() or not self.key.isprintable():
            raise ValueError("Проверьте формат ключа CurseForge Core API.")

    def api(self, path, **params):
        if self.cancel.is_set():
            raise ValueError("Поиск отменён.")
        query = "?" + urlencode(params) if params else ""
        request = Request(f"https://api.curseforge.com/v1/{path}{query}", headers={
            "x-api-key": self.key, "Accept": "application/json",
            "User-Agent": "Egorik27rum/ServerDeck",
        })
        try:
            with build_opener(NoRedirect()).open(request, timeout=20) as response:
                data = response.read(4 * 1024**2 + 1)
        except URLError as error:
            status = getattr(error, "code", "сеть")
            if status in {401, 403}:
                raise ValueError("CurseForge отклонил API-ключ или доступ к этому ресурсу.") from error
            raise ValueError(f"Запрос к CurseForge завершился ошибкой ({status}).") from error
        if len(data) > 4 * 1024**2:
            raise ValueError("Ответ каталога CurseForge слишком большой.")
        return json.loads(data)["data"]

    def choose(self, target):
        parts = urlsplit(target)
        sections = parts.path.strip("/").split("/")
        root = {"gameId": 432, "classId": 6, "pageSize": 12}
        pin = ""
        if "://" in target:
            if (parts.scheme != "https" or parts.netloc not in HOSTS or sections[:2] != ["minecraft", "mc-mods"]
                    or len(sections) not in {3, 5} or not SLUG.fullmatch(sections[2])
                    or len(sections) == 5 and sections[3] != "files"):
                raise ValueError("Откройте ссылку CurseForge на мод Minecraft или конкретный файл.")
            found = self.api("mods/search", slug=sections[2], **root)
            if len(sections) == 5:
                pin = project_id(sections[4])
        else:
            if not target or len(target) > 150 or not target.isprintable():
                raise ValueError("Укажите название мода CurseForge.")
            hits = self.api("mods/search", searchFilter=target, gameVersion=self.game,
                            modLoaderType=LOADER_IDS[self.loader], **root)
            exact = [hit for hit in hits if target.casefold() in {hit["name"].casefold(), hit["slug"].casefold()}]
            found = exact or hits
        if len(found) != 1:
            if not found:
                raise ValueError(f"CurseForge не нашёл мод для Minecraft {self.game} · {self.loader}.")
            choices = ", ".join(f"{hit['name']} (https://www.curseforge.com/minecraft/mc-mods/{hit['slug']})"
                                for hit in found[:5])
            raise ValueError("Уточните ссылку на мод CurseForge: " + choices)
        return project_id(found[0]["id"]), pin

    def project(self, identifier):
        if identifier not in self.projects:
            source = self.api(f"mods/{project_id(identifier)}")
            if source.get("gameId") != 432 or source.get("classId") != 6:
                raise ValueError("Зависимость CurseForge не является модом Minecraft.")
            self.projects[identifier] = {
                "title": source["name"], "project_type": "mod", "distribution": source.get("allowModDistribution"),
                "slug": source["slug"],
            }
        return self.projects[identifier]

    def editions(self, identifier):
        if identifier not in self.versions:
            root = f"mods/{project_id(identifier)}/files"
            pin = self.pins.get(identifier)
            if pin:
                candidates = [self.api(root + "/" + project_id(pin))]
            else:
                candidates = []
                for index in range(0, 200, 50):
                    page = self.api(root, gameVersion=self.game, modLoaderType=LOADER_IDS[self.loader],
                                    index=index, pageSize=50)
                    candidates.extend(page)
                    if len(page) < 50:
                        break
            versions = []
            for item in candidates:
                tags = {tag.casefold() for tag in item.get("gameVersions", ())}
                if (str(item.get("modId")) != identifier or self.game.casefold() not in tags
                        or self.loader not in tags or item.get("isAvailable") is False):
                    continue
                dependencies = []
                for dep in item.get("dependencies", ()):
                    relation = {3: "required", 5: "incompatible"}.get(dep["relationType"])
                    if relation:
                        dependencies.append({"dependency_type": relation, "project_id": project_id(dep["modId"])})
                versions.append({
                    "id": project_id(item["id"]), "version_number": item["displayName"],
                    "version_type": "release" if item["releaseType"] == 1 else "beta",
                    "date_published": item["fileDate"], "game_versions": [self.game], "loaders": [self.loader],
                    "dependencies": dependencies, "file": item,
                })
            self.versions[identifier] = versions
        return self.versions[identifier]

    def artifact(self, project, edition):
        file = edition["file"]
        if project.get("distribution") is False or not file.get("downloadUrl"):
            raise ValueError(f"Автор {project['title']} ограничил стороннюю загрузку. "
                             f"Откройте https://www.curseforge.com/minecraft/mc-mods/{project['slug']} "
                             "и импортируйте полученный JAR через /install-jar mods.")
        url = file["downloadUrl"]
        sha1 = next((entry["value"].lower() for entry in file.get("hashes", ()) if entry["algo"] == 1), "")
        if (not NAME.fullmatch(file["fileName"]) or not re.fullmatch(r"[0-9a-f]{40}", sha1)
                or not 0 < file["fileLength"] <= MAX_JAR or not any(approved_url(url, host) for host in CDN_HOSTS)):
            raise ValueError(f"CurseForge не предоставил проверяемый JAR для {project['title']}.")
        return Artifact(project["title"], edition["version_number"], file["fileName"], url, sha1,
                        file["fileLength"], algorithm="sha1")


def plan_curseforge(files, target, live, cancel, key):
    game, loader = server_runtime(files, live)
    resolver = CurseForge(game, loader, cancel, key)
    if target.lower().startswith(("curseforge:", "cf:")):
        target = target.split(":", 1)[1].strip()
    root, pin = resolver.choose(target)
    if pin:
        resolver.pins[root] = pin
    return replace(resolver.plan(root), source="CurseForge")


def plan_catalog_install(files, target, live, cancel, key):
    if requested(target):
        return plan_curseforge(files, target, live, cancel, key)
    try:
        return plan_mod(files, target, live, cancel)
    except ModNotFound:
        if not key or "://" in target:
            raise
        return plan_curseforge(files, target, live, cancel, key)
