"""Read bounded public HTTPS responses without a proxy or DNS re-resolution."""

from http.client import HTTPSConnection
from ipaddress import ip_address, ip_network
import socket
from threading import Timer
import time
from urllib.parse import quote, urlencode, urljoin, urlsplit
from xml.etree import ElementTree

from assistant_research import Documentation, github_view, gitlab_view, search_repositories


READ_LIMIT = 256 * 1024
DOCUMENTATION_LIMIT = 1024 * 1024
DOWNLOAD_LIMIT = 8 * 1024 * 1024
GLOBAL_V6 = ip_network("2000::/3")


def target(url):
    if (len(url) > 2048 or "\\" in url
            or any(ord(char) <= 32 or ord(char) == 127 for char in url)):
        raise ValueError("Введите корректный публичный HTTPS-адрес.")
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.port not in (443, None)
            or parts.username is not None or parts.password is not None
            or "%" in parts.hostname or "." not in parts.hostname and ":" not in parts.hostname):
        raise ValueError("Разрешён публичный HTTPS на порту 443, без учётных данных.")
    host = parts.hostname.encode("idna").decode("ascii")
    resource = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
    if parts.query:
        resource += "?" + quote(parts.query, safe="/%?:@!$&'()*+,;=-._~")
    return host, resource


def public_addresses(host):
    records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    addresses = []
    for family, kind, protocol, _, address in records:
        ip = ip_address(address[0])
        if (not ip.is_global or ip.is_multicast or ip.is_reserved
                or (ip.version == 6 and
                    (ip not in GLOBAL_V6 or ip.sixtofour or ip.teredo or ip.ipv4_mapped))):
            raise ValueError("Адрес ведёт в закрытую или специальную сеть.")
        addresses.append((family, kind, protocol, address))
    if not addresses:
        raise ValueError("У адреса нет публичного сетевого назначения.")
    return addresses


class PublicConnection(HTTPSConnection):
    def __init__(self, host, deadline):
        super().__init__(host, timeout=5)
        self.deadline = deadline
        self.addresses = public_addresses(host)
        # Keep hostname verification and SNI in HTTPSConnection; dial only checked addresses.
        self._create_connection = self.connect_address

    def connect(self):
        super().connect()
        # The response may detach the socket from HTTPConnection on a closing response.
        self.read_socket = self.sock

    def abort(self):
        active = getattr(self, "read_socket", None)
        if active is not None:
            try:
                active.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def connect_address(self, _address, _timeout, _source_address):
        error = TimeoutError()
        for family, kind, protocol, address in self.addresses:
            connection = socket.socket(family, kind, protocol)
            try:
                remaining = self.deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError()
                connection.settimeout(min(5, remaining))
                connection.connect(address)
                return connection
            except OSError as exc:
                error = exc
                connection.close()
        raise error


def fetch(url, limit, cancel, *, return_url=False):
    deadline = time.monotonic() + 20
    for _ in range(4):
        if cancel.is_set() or time.monotonic() >= deadline:
            raise TimeoutError()
        host, resource = target(url)
        connection = PublicConnection(host, deadline)
        # TLS/socket operations also have an idle timeout. Stop a slow response
        # at the total deadline even if it continuously dribbles header bytes.
        watchdog = Timer(max(0, deadline - time.monotonic()), connection.abort)
        watchdog.daemon = True
        watchdog.start()
        try:
            connection.request("GET", resource, headers={"Accept-Encoding": "identity",
                                                         "User-Agent": "ProjectZomboidServerClient"})
            with connection.getresponse() as response:
                if response.status in {301, 302, 303, 307, 308}:
                    location = response.headers.get("Location")
                    if not location:
                        raise ValueError("Сайт вернул неполное перенаправление.")
                    url = urljoin(url, location)
                    continue
                if response.status != 200:
                    raise ValueError(f"Сайт вернул HTTP {response.status}.")
                encoding = response.headers.get("Content-Encoding", "identity").lower()
                if encoding != "identity":
                    raise ValueError("Сайт вернул сжатый ответ.")
                size = response.headers.get("Content-Length")
                if size is not None and (not size.isdecimal() or int(size) > limit):
                    raise ValueError("Ответ превышает лимит или имеет неверный размер.")
                transfer = response.headers.get("Transfer-Encoding")
                if transfer and (transfer.lower() != "chunked" or size is not None):
                    raise ValueError("Сайт вернул противоречивый формат передачи.")
                data = bytearray()
                while not cancel.is_set() and time.monotonic() < deadline:
                    chunk = response.read1(min(65536, limit + 1 - len(data)))
                    if not chunk:
                        if time.monotonic() >= deadline or cancel.is_set():
                            raise TimeoutError()
                        if size is not None and len(data) != int(size):
                            raise ValueError("Сайт закрыл соединение до конца загрузки.")
                        return url if return_url else host, response.headers.get_content_type(), bytes(data)
                    data.extend(chunk)
                    if len(data) > limit:
                        raise ValueError("Ответ превышает лимит.")
                raise TimeoutError()
        finally:
            watchdog.cancel()
            connection.close()
    raise ValueError("Слишком много перенаправлений.")


def search_web(query, cancel):
    query = query.strip()
    if not query or len(query) > 400:
        raise ValueError("Поисковый запрос должен содержать от 1 до 400 символов.")
    url = "https://www.bing.com/search?" + urlencode({"format": "rss", "q": query})
    _, _, data = fetch(url, READ_LIMIT, cancel)
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("Недопустимый формат результатов поиска.")
    items = ElementTree.fromstring(data).findall("./channel/item")[:8]
    results = []
    for item in items:
        link = item.findtext("link", "")
        try:
            target(link)
        except ValueError:
            continue
        title = item.findtext("title", "")[:300]
        description = item.findtext("description", "")[:450]
        results.append(f"{title}\n{link}\n{description}")
    return "\n\n".join(results) or "Поиск не нашёл публичных HTTPS-результатов."


def search_github(query, cancel):
    return search_repositories(query, cancel, fetch)


def read_page(url, cancel):
    repository = github_view(url, cancel, fetch, target) or gitlab_view(url, cancel, fetch, target)
    if repository is not None:
        return repository
    final_url, mime, data = fetch(url, DOCUMENTATION_LIMIT, cancel, return_url=True)
    host, _ = target(final_url)
    if (not mime.startswith("text/") and mime not in {"application/json", "application/xml"}
            or b"\0" in data):
        raise ValueError("Для чтения выберите текстовую страницу или исходник в режиме Raw.")
    text = data.decode("utf-8-sig", "replace")
    if mime == "text/html":
        parser = Documentation(final_url, target)
        parser.feed(text)
        text = parser.body()
    return host, text[:16000]
