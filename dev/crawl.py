#!/usr/bin/env python3
"""MCCodes v2 smoke crawler (adapted from the MCCodes v2.5 harness, dev/crawl.py).

Logs in as the installer's admin, then walks every root .php page and every
same-site link it finds (breadth first), recording HTTP status and any PHP /
engine / SQL error text in the body plus new lines in the PHP error log.
A second pass hits every root page logged out to see which ones leak or break.

Links that look destructive or session-ending are not followed; they are
listed in the report for hand testing instead.

Usage: python3 -I crawl.py <site_dir> <out_dir> [max_requests]
"""
import html, http.cookiejar, json, os, re, sys, time, urllib.parse, urllib.request

BASE = os.environ.get("MCC_BASE") or "http://127.0.0.1:%s" % os.environ.get("MCC_WEB_PORT", "4577")
SITE, OUT = sys.argv[1], sys.argv[2]
MAX = int(sys.argv[3]) if len(sys.argv) > 3 else 1500
LOG = os.path.join(os.environ.get("MCC_RUN_DIR") or os.path.dirname(os.path.abspath(__file__)), "logs", "php_errors.log")

SKIP_FILES = {"installer.php", "installer_head.php", "installer_foot.php", "logout.php",
              "upgrader.php", "upgrade_head.php", "ipn_donator.php", "ipn_wp.php"}
# Link words we never follow automatically (they change or end the session, or destroy data)
RISKY = re.compile(r"logout|del|kill|remove|wipe|reset|purge|truncate|fedjail|ban|jailuser|"
                   r"mailban|forcelogout|leave|disband|kick|sell|send|bust|bail|attack|"
                   r"upgrade|install|demo|dummy|staff_api|cron", re.I)
MARKERS = [
    ("php-fatal", re.compile(r"Fatal error|Uncaught (Error|Exception|TypeError|ValueError|ArgumentCountError)", re.I)),
    ("php-parse", re.compile(r"Parse error", re.I)),
    ("php-warning", re.compile(r"<b>Warning</b>|PHP Warning", re.I)),
    ("php-notice", re.compile(r"<b>(Notice|Deprecated)</b>|PHP (Notice|Deprecated)", re.I)),
    ("engine-critical", re.compile(r"Critical Error", re.I)),
    ("sql-error", re.compile(r"Attempted to execute query|You have an error in your SQL syntax|Unknown column|doesn't exist", re.I)),
]

def log_size():
    try:
        return os.path.getsize(LOG)
    except OSError:
        return 0

def log_since(off):
    try:
        with open(LOG, "rb") as f:
            f.seek(off)
            return f.read().decode("utf-8", "replace").strip()
    except OSError:
        return ""

def opener():
    jar = http.cookiejar.CookieJar()
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect)

def fetch(op, url, data=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None,
                                 headers={"User-Agent": "mcc2-smoke/1"})
    t = time.time()
    try:
        r = op.open(req, timeout=30)
        code, body, loc = r.status, r.read(), r.headers.get("Location")
    except urllib.error.HTTPError as e:
        code, body, loc = e.code, e.read(), e.headers.get("Location")
    except Exception as e:  # timeouts, resets
        return {"status": 0, "body": str(e), "loc": None, "ms": int((time.time() - t) * 1000)}
    return {"status": code, "body": body.decode("utf-8", "replace"), "loc": loc,
            "ms": int((time.time() - t) * 1000)}

def check(op, url, data=None):
    off = log_size()
    r = fetch(op, url, data)
    found = [name for name, rx in MARKERS if rx.search(r["body"])]
    logged = log_since(off)
    snippet = ""
    for name, rx in MARKERS:
        m = rx.search(r["body"])
        if m:
            text = re.sub(r"<[^>]+>", " ", r["body"][max(0, m.start() - 200): m.end() + 400])
            snippet = re.sub(r"\s+", " ", html.unescape(text)).strip()[:500]
            break
    return r, {"url": url.replace(BASE, ""), "status": r["status"], "ms": r["ms"], "loc": r["loc"],
               "markers": found, "log": logged[-1500:], "snippet": snippet, "bytes": len(r["body"])}

def login(op, user, pw):
    r = fetch(op, BASE + "/login.php")
    m = re.search(r"name='verf' value='([^']+)'", r["body"])
    if not m:
        raise SystemExit("login form has no verf token")
    r = fetch(op, BASE + "/authenticate.php", {"username": user, "password": pw, "verf": m.group(1), "save": "OFF"})
    if r["status"] not in (301, 302) or "loggedin.php" not in (r["loc"] or ""):
        raise SystemExit(f"login failed: {r['status']} {r['loc']} {r['body'][:300]}")

def links(page_url, body):
    out = set()
    for href in re.findall(r"""href\s*=\s*['"]?([^'" >]+)""", body, re.I):
        href = html.unescape(href)
        if href.startswith(("javascript:", "mailto:", "#")):
            continue
        u = urllib.parse.urljoin(page_url, href)
        p = urllib.parse.urlparse(u)
        if p.netloc != urllib.parse.urlparse(BASE).netloc or not p.path.endswith(".php"):
            continue
        out.add(urllib.parse.urlunparse(p._replace(fragment="")))
    return out

def main():
    env = dict(l.strip().split("=", 1) for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test-accounts.env")) if "=" in l)
    os.makedirs(OUT, exist_ok=True)
    roots = sorted(f for f in os.listdir(SITE) if f.endswith(".php") and f not in SKIP_FILES)

    # Pass 1: logged out
    anon = []
    for f in roots:
        if RISKY.search(f) and f not in ("login.php",):
            continue
        _, rec = check(opener(), f"{BASE}/{f}")
        anon.append(rec)

    # Pass 2: logged in, BFS over links
    op = opener()
    login(op, env["ADMIN_USER"], env["ADMIN_PASS"])
    seen, queue, results, skipped = set(), [f"{BASE}/{f}" for f in roots if not RISKY.search(f)], [], set()
    skipped.update(f for f in roots if RISKY.search(f))
    while queue and len(results) < MAX:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        r, rec = check(op, url)
        results.append(rec)
        if r["status"] in (301, 302) and "login" in (r["loc"] or ""):
            login(op, env["ADMIN_USER"], env["ADMIN_PASS"])  # session lost: note it and carry on
            rec["markers"].append("lost-session")
        for l in links(url, r["body"]):
            path = urllib.parse.urlparse(l)
            rel = path.path.lstrip("/") + ("?" + path.query if path.query else "")
            if l in seen:
                continue
            if RISKY.search(rel) or os.path.basename(path.path) in SKIP_FILES:
                skipped.add(rel)
                continue
            queue.append(l)

    json.dump({"anon": anon, "authed": results, "skipped": sorted(skipped), "unvisited": queue[:200]},
              open(os.path.join(OUT, "crawl.json"), "w"), indent=1)
    bad = [r for r in results if r["markers"] or r["status"] >= 500 or r["log"]]
    print(f"authed requests: {len(results)}  with problems: {len(bad)}  skipped links: {len(skipped)}  left in queue: {len(queue)}")
    print(f"anon requests: {len(anon)}  anon problems: {sum(1 for r in anon if r['markers'] or r['status'] >= 500)}")

if __name__ == "__main__":
    main()
