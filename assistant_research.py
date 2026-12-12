"""Read and discover public documentation and GitHub repository contents."""

from html.parser import HTMLParser
import base64
import json
import re
from urllib.parse import quote, unquote, urlencode, urljoin, urlsplit

GITHUB_NAME = re.compile(r"[A-Za-z0-9._-]{1,100}")
LIMIT = 256 * 1024
LINK_LIMIT = 40
HIDDEN = {"script", "style", "template", "noscript", "svg"}


class Documentation(HTMLParser):
    def __init__(self, base, check_url):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.check_url = check_url
        self.hidden = None
        self.text = []
        self.anchor = None
        self.links = {}

    def handle_starttag(self, element, attributes):
        if element in HIDDEN and self.hidden is None:
            self.hidden = element
        if not self.hidden and element == "a":
            href = dict(attributes).get("href") or ""
            self.anchor = (href, [])

    def handle_data(self, data):
        if self.hidden is None and data.strip():
            self.text.append(data.strip())
            if self.anchor:
                self.anchor[1].append(data.strip())

    def handle_endtag(self, element):
        if element == self.hidden:
            self.hidden = None
        if element != "a" or self.anchor is None:
            return
        href, words = self.anchor
        self.anchor = None
        if not href or href.startswith("#") or len(self.links) >= 300:
            return
        result = urljoin(self.base, href).split("#", 1)[0]
        try:
            self.check_url(result)
        except ValueError:
            return
        title = " ".join(words)[:160]
        if title:
            self.links.setdefault(result, title)

    def body(self):
        def rank(item):
            url, title = item
            score = bool(re.search(r"docs?|wiki|guide|manual|source|репозитор|документац|github|gitlab",
                                   f"{url} {title}", re.I))
            return not score
        links = sorted(self.links.items(), key=rank)[:LINK_LIMIT]
        related = "\n".join(f"{title} · {url}" for url, title in links)
        body = "\n".join(self.text)[:10000]
        return f"{body}\n\nСсылки на странице:\n{related}"[:16000] if related else body


def json_get(fetch, url, cancel):
    _, _, data = fetch(url, LIMIT, cancel)
    return json.loads(data)


def search_repositories(query, cancel, fetch):
    query = query.strip()
    if not query or len(query) > 400:
        raise ValueError("Поисковый запрос должен содержать от 1 до 400 символов.")
    if query.lower().startswith("gitlab:"):
        term = query.split(":", 1)[1].strip()
        if not term:
            raise ValueError("Укажите имя проекта GitLab.")
        url = "https://gitlab.com/api/v4/projects?" + urlencode(
            {"search": term, "visibility": "public", "per_page": 8})
        records = json_get(fetch, url, cancel)
        rows = (f"{item['path_with_namespace']}\n{item['web_url']}\n{(item.get('description') or '')[:350]}"
                for item in records[:8])
    else:
        url = "https://api.github.com/search/repositories?" + urlencode({"q": query, "per_page": 8})
        records = json_get(fetch, url, cancel).get("items", ())
        rows = (f"{item['full_name']}\n{item['html_url']}\n{(item.get('description') or '')[:350]}"
                for item in records[:8])
    return "\n\n".join(rows) or "Публичные репозитории не найдены."


def contents(fetch, endpoint, fragment, cancel):
    if not fragment:
        return json_get(fetch, endpoint + "/contents", cancel)
    if fragment[0] != "tree" or len(fragment) < 2:
        return None
    # Try the usual single-component ref first, then slash-containing refs.
    for boundary in range(2, min(len(fragment), 6) + 1):
        ref = "/".join(unquote(part) for part in fragment[1:boundary])
        path = "/".join(quote(unquote(part), safe="") for part in fragment[boundary:])
        url = endpoint + "/contents" + ("/" + path if path else "") + "?" + urlencode({"ref": ref})
        try:
            return json_get(fetch, url, cancel)
        except ValueError as error:
            if "HTTP 404" not in str(error):
                raise
    raise ValueError("Ветка или каталог репозитория не найдены.")


def github_view(url, cancel, fetch, check_url):
    host, _ = check_url(url)
    parts = urlsplit(url).path.strip("/").split("/")
    if host != "github.com" or len(parts) < 2 or not all(
            GITHUB_NAME.fullmatch(part) and part not in {".", ".."} for part in parts[:2]):
        return None
    name = "/".join(parts[:2]).removesuffix(".git")
    endpoint = "https://api.github.com/repos/" + name
    fragment = parts[2:]
    if fragment and fragment[0] not in {"tree", "blob"}:
        return None
    if len(fragment) >= 3 and fragment[0] == "blob":
        raw = "https://raw.githubusercontent.com/" + name + "/" + "/".join(fragment[1:])
        _, mime, body = fetch(raw, LIMIT, cancel)
        if b"\0" in body or mime not in {"application/json", "application/xml"} and not mime.startswith("text/"):
            raise ValueError("Файл репозитория не является текстовым.")
        return host, f"{url}\n{body.decode('utf-8-sig', 'replace')[:15500]}"
    records = contents(fetch, endpoint, fragment, cancel)
    if not isinstance(records, list):
        return None
    readme = ""
    if not fragment and any(entry["name"].lower().startswith("readme") for entry in records):
        try:
            value = json_get(fetch, endpoint + "/readme", cancel)
            if value.get("encoding") == "base64":
                readme = base64.b64decode(value["content"]).decode("utf-8", "replace")
        except (ValueError, KeyError):
            pass
    entries = [f"{entry['type']} {entry['name']} {entry.get('html_url') or entry.get('download_url')}"
               for entry in records[:75]]
    return host, "\n".join([url, readme[:7500], "", *entries])[:16000]

def gitlab_view(url, cancel, fetch, check_url):
    host, _ = check_url(url)
    if host != "gitlab.com":
        return None
    project, marker, fragment = urlsplit(url).path.strip("/").partition("/-/")
    if len(project.split("/")) < 2 or not all(GITHUB_NAME.fullmatch(part) and part not in {".", ".."}
                                             for part in project.split("/")):
        return None
    endpoint = "https://gitlab.com/api/v4/projects/" + quote(project.removesuffix(".git"), safe="")
    browse = "https://gitlab.com/" + project.removesuffix(".git") + "/-"
    parts = fragment.split("/") if marker else []
    if parts and (len(parts) < 2 or parts[0] not in {"tree", "blob", "raw"}):
        return None
    information = json_get(fetch, endpoint, cancel) if not parts else {}
    ref = unquote(parts[1]) if parts else information.get("default_branch")
    if not ref:
        raise ValueError("У репозитория не найдена ветка по умолчанию.")
    relative = "/".join(unquote(part) for part in parts[2:])
    if parts and parts[0] in {"blob", "raw"}:
        if not relative:
            raise ValueError("Укажите файл репозитория GitLab.")
        raw = endpoint + "/repository/files/" + quote(relative, safe="") + "/raw?" + urlencode({"ref": ref})
        _, _, data = fetch(raw, LIMIT, cancel)
        if b"\0" in data:
            raise ValueError("Файл репозитория не является текстовым.")
        return host, f"{url}\n{data.decode('utf-8-sig', 'replace')[:15500]}"
    endpoint += "/repository/tree?" + urlencode({"ref": ref, "path": relative, "per_page": 50})
    items = json_get(fetch, endpoint, cancel)
    readme = information.get("readme_url") or ""
    entries = []
    for item in items[:50]:
        kind = "tree" if item["type"] == "tree" else "blob"
        location = browse + f"/{kind}/{quote(ref, safe='')}/" + quote(item["path"], safe="/")
        entries.append(f"{item['type']} {item['name']} {location}")
    return host, "\n".join([url, readme, *entries])[:16000]
