"""URL and network safety checks. No Telegram imports, so it can be tested alone."""
import ipaddress, socket, time, urllib.parse, http.client, ssl
from collections import defaultdict, deque

# Only these sites (and their subdomains) are accepted from users.
ALLOWED_HOSTS = (
    "instagram.com", "facebook.com", "fb.watch", "fb.com",
    "tiktok.com", "x.com", "twitter.com", "t.co",
)
MAX_URL_LEN = 400
MAX_REDIRECTS = 5

def host_allowed(host: str) -> bool:
    host = (host or "").lower().rstrip(".")
    return any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)

def ip_is_public(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if getattr(a, "ipv4_mapped", None):
        a = a.ipv4_mapped
    return a.is_global and not (a.is_multicast or a.is_reserved or a.is_loopback
                                or a.is_link_local or a.is_private or a.is_unspecified)

def check_url_syntax(url: str) -> str:
    """Return a normalized https URL or raise ValueError."""
    if not url or len(url) > MAX_URL_LEN or any(c.isspace() or ord(c) < 32 for c in url):
        raise ValueError("bad url")
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https":
        raise ValueError("https only")
    if u.username or u.password or "@" in u.netloc:
        raise ValueError("userinfo not allowed")
    if u.port not in (None, 443):
        raise ValueError("port not allowed")
    host = u.hostname or ""
    try:
        ipaddress.ip_address(host)
        raise ValueError("ip literal not allowed")
    except ValueError as e:
        if "ip literal" in str(e):
            raise
    if not host_allowed(host):
        raise ValueError("site not allowed")
    return urllib.parse.urlunsplit(("https", host, u.path or "/", u.query, ""))

def resolve_public(host: str):
    """Resolve host; every address must be public."""
    infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    ips = sorted({i[4][0] for i in infos})
    if not ips or not all(ip_is_public(ip) for ip in ips):
        raise ValueError("non-public address")
    return ips

def install_dns_guard():
    """Refuse private/loopback/link-local/metadata addresses for every lookup in this process."""
    real = socket.getaddrinfo
    def guarded(host, *a, **k):
        res = real(host, *a, **k)
        for r in res:
            if not ip_is_public(r[4][0]):
                raise socket.gaierror("blocked non-public address")
        return res
    socket.getaddrinfo = guarded

def follow_redirects(url: str, opener=None) -> str:
    """Follow redirects by hand. Every hop must pass check_url_syntax and resolve to public IPs.
    Returns the final allowed URL. `opener(url)` -> (status, location) is injectable for tests."""
    def real_opener(u):
        p = urllib.parse.urlsplit(u)
        resolve_public(p.hostname)
        c = http.client.HTTPSConnection(p.hostname, 443, timeout=10, context=ssl.create_default_context())
        try:
            c.request("HEAD", (p.path or "/") + (("?" + p.query) if p.query else ""),
                      headers={"User-Agent": "Mozilla/5.0"})
            r = c.getresponse()
            return r.status, r.getheader("Location")
        finally:
            c.close()
    opener = opener or real_opener
    cur = check_url_syntax(url)
    for _ in range(MAX_REDIRECTS + 1):
        status, loc = opener(cur)
        if status in (301, 302, 303, 307, 308) and loc:
            cur = check_url_syntax(urllib.parse.urljoin(cur, loc))
            continue
        return cur
    raise ValueError("too many redirects")

class RateLimiter:
    def __init__(self, max_events: int, window_s: int):
        self.max, self.win, self.ev = max_events, window_s, defaultdict(deque)
    def allow(self, key, now=None) -> bool:
        now = time.monotonic() if now is None else now
        q = self.ev[key]
        while q and now - q[0] > self.win:
            q.popleft()
        if len(q) >= self.max:
            return False
        q.append(now)
        return True
