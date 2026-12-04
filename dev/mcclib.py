"""Shared helpers for the MCCodes v2 verification scripts (stdlib only).
Adapted from the MCCodes v2.5 harness (github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5, dev/mcclib.py).

Session: a logged-in (or anonymous) browser-like client with cookie jar.
  .get(path) -> (status, html)
  .forms(path) -> list of forms on that page (action, method, fields with defaults)
  .submit(path, action_contains, **overrides) -> (status, html): loads the page,
      picks the first form whose action contains the text, keeps every default
      (hidden CSRF tokens included), applies overrides, posts it.
sql(query) -> list of row dicts, run against the test database in the db container.
text(html) -> readable text.
"""
import html as _html, http.cookiejar, json, os, re, subprocess, urllib.parse, urllib.request
from html.parser import HTMLParser

BASE = os.environ.get("MCC_BASE") or "http://127.0.0.1:%s" % os.environ.get("MCC_WEB_PORT", "4577")
HERE = os.path.dirname(os.path.abspath(__file__))
# site/, logs/ and out/ live here (paypal-env.sh exports it; default is this folder)
RUN = os.environ.get("MCC_RUN_DIR") or HERE
OUT = os.path.join(RUN, "out")
ENV = dict(l.strip().split("=", 1) for l in open(os.path.join(HERE, "test-accounts.env")) if "=" in l)


class _Forms(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms, self.cur, self.sel, self.ta = [], None, None, None

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "form":
            self.cur = {"action": a.get("action", ""), "method": (a.get("method") or "get").lower(), "fields": [], "submits": []}
            self.forms.append(self.cur)
        elif self.cur is None:
            return
        elif tag == "input":
            t = (a.get("type") or "text").lower()
            name = a.get("name")
            if t == "submit":
                if name:
                    self.cur["submits"].append((name, a.get("value", "")))
                return
            if not name:
                return
            if t in ("radio", "checkbox"):
                self.cur["fields"].append({"name": name, "type": t, "value": a.get("value", "on"), "checked": "checked" in a})
            else:
                self.cur["fields"].append({"name": name, "type": t, "value": a.get("value", "")})
        elif tag == "select" and a.get("name"):
            self.sel = {"name": a["name"], "type": "select", "options": [], "value": None}
            self.cur["fields"].append(self.sel)
        elif tag == "option" and self.sel is not None:
            v = a.get("value")
            self.sel["options"].append(v)
            if "selected" in a or self.sel["value"] is None:
                if "selected" in a or not self.sel.get("_picked"):
                    self.sel["value"] = v
                    if "selected" in a:
                        self.sel["_picked"] = True
        elif tag == "textarea" and a.get("name"):
            self.ta = {"name": a["name"], "type": "textarea", "value": ""}
            self.cur["fields"].append(self.ta)

    def handle_data(self, d):
        if self.ta is not None:
            self.ta["value"] += d
        if self.sel is not None and self.sel["options"] and self.sel["options"][-1] is None:
            self.sel["options"][-1] = d.strip()
            if self.sel["value"] is None or self.sel["value"] == "":
                self.sel["value"] = d.strip()

    def handle_endtag(self, tag):
        if tag == "select":
            self.sel = None
        elif tag == "textarea":
            self.ta = None
        elif tag == "form":
            self.cur = None


def parse_forms(page):
    p = _Forms()
    p.feed(page)
    return p.forms


def text(page):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", page)
    t = re.sub(r"<br\s*/?>|</(p|tr|h\d|div|li|table)>", "\n", t, flags=re.I)
    t = _html.unescape(re.sub(r"<[^>]+>", " ", t))
    return "\n".join(re.sub(r"\s+", " ", l).strip() for l in t.splitlines() if l.strip())


ERR = re.compile(r"Fatal error|Uncaught|Parse error|<b>Warning</b>|<b>Notice</b>|<b>Deprecated</b>|Critical Error|SQL syntax", re.I)


# v2 as shipped redirects to https:// on every login, logout and logged-out bounce (K3), and the local
# stack only speaks http. A browser would stop there. The harness instead follows such a redirect back to
# http on the same host, counts it in HTTPS_BOUNCES, and lets a dedicated step report K3, so one bug
# doesn't hide every other check.
HTTPS_BOUNCES = []


class _BackToHttp(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        here = urllib.parse.urlparse(BASE)
        u = urllib.parse.urlparse(newurl)
        if u.scheme == "https" and u.netloc == here.netloc:
            HTTPS_BOUNCES.append(newurl)
            newurl = urllib.parse.urlunparse(u._replace(scheme="http"))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Session:
    def __init__(self, user=None, pw=None):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar), _BackToHttp)
        self.last = ""
        if user:
            self.login(user, pw)

    def _req(self, path, data=None):
        url = path if path.startswith("http") else BASE + "/" + path.lstrip("/")
        d = urllib.parse.urlencode(data, doseq=True).encode() if data is not None else None
        try:
            r = self.op.open(urllib.request.Request(url, data=d, headers={"User-Agent": "mcc2-verify/1"}), timeout=60)
            st, body = r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            st, body = e.code, e.read().decode("utf-8", "replace")
        self.last = body
        return st, body

    def get(self, path):
        return self._req(path)

    def peek(self, path):
        """GET without following redirects: returns (status, Location)."""
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar), NoRedirect)
        try:
            r = op.open(BASE + "/" + path.lstrip("/"), timeout=60)
            return r.status, r.headers.get("Location")
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Location")

    def post(self, path, data):
        return self._req(path, data)

    def login(self, user, pw):
        _, b = self.get("login.php")
        tok = re.search(r"name='verf' value='([^']+)'", b).group(1)
        st, b = self.post("authenticate.php", {"username": user, "password": pw, "verf": tok, "save": "OFF"})
        if "loggedin" not in b and "Welcome" not in b and st != 200:
            raise RuntimeError(f"login failed for {user}: {st}")
        return st, b

    def forms(self, path):
        _, b = self.get(path)
        return parse_forms(b)

    def submit(self, path, action_contains="", form_index=None, submit=None, **over):
        _, b = self.get(path)
        forms = parse_forms(b)
        cands = [f for f in forms if action_contains in f["action"]] if action_contains else forms
        if not cands:
            raise RuntimeError(f"no form with action ~ {action_contains!r} on {path}; forms: {[f['action'] for f in forms]}")
        f = cands[form_index or 0]
        data = {}
        for fld in f["fields"]:
            if fld["type"] in ("radio", "checkbox"):
                if fld["checked"] and fld["name"] not in data:
                    data[fld["name"]] = fld["value"]
                elif fld["type"] == "radio" and fld["name"] not in data and not any(x["name"] == fld["name"] and x.get("checked") for x in f["fields"]):
                    data[fld["name"]] = fld["value"]
            else:
                data.setdefault(fld["name"], fld["value"] or "")
        if submit is not None:
            data[submit[0]] = submit[1]
        elif f["submits"]:
            data.setdefault(*f["submits"][0])
        data.update({k: str(v) for k, v in over.items()})
        base = BASE + "/" + path.lstrip("/")
        target = urllib.parse.urljoin(base, _html.unescape(f["action"])) if f["action"] else base
        if f["method"] == "get":
            sep = "&" if "?" in target else "?"
            return self.get(target + sep + urllib.parse.urlencode(data))
        return self.post(target, data)


def sql(query):
    # no -f: run from dev/ so COMPOSE_PROJECT_NAME and COMPOSE_FILE (PayPal overlay) apply as in the shell scripts
    out = subprocess.run(["docker", "compose", "exec", "-T", "db",
                          "mysql", "-uroot", "-prootpass1", "--default-character-set=utf8mb4", "mccv2", "--batch", "-e", query],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=HERE)
    lines = [l for l in out.stdout.splitlines()]
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip())
    if not lines:
        return []
    cols = lines[0].split("\t")
    return [dict(zip(cols, l.split("\t"))) for l in lines[1:]]


def one(query):
    rows = sql(query)
    return rows[0] if rows else None


# ---------------------------------------------------------------------------
# Extras for the extended checks (verify_accounts/social/economy/staff/crons.py)

def _raw(self, path, data=None, headers=None, follow=True):
    """Request returning (status, headers, bytes). data may be bytes (sent as is) or a dict (urlencoded)."""
    url = path if path.startswith("http") else BASE + "/" + path.lstrip("/")
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data, doseq=True).encode()
    h = {"User-Agent": "mcc2-verify/1"}
    h.update(headers or {})
    op = self.op
    if not follow:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar), NoRedirect)
    try:
        r = op.open(urllib.request.Request(url, data=data, headers=h), timeout=60)
        return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def _upload(self, path, fields, files):
    """multipart/form-data POST. files: {field: (filename, bytes, content_type)}. Returns (status, html)."""
    b = "----mcc2verify" + os.urandom(8).hex()
    parts = []
    for k, v in fields.items():
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for k, (fn, data, ct) in files.items():
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{fn}"\r\nContent-Type: {ct}\r\n\r\n'.encode() + data + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    st, _, body = self.raw(path, b"".join(parts), {"Content-Type": f"multipart/form-data; boundary={b}"})
    self.last = body.decode("utf-8", "replace")
    return st, self.last


Session.raw = _raw
Session.upload = _upload


class Skip(Exception):
    """Raise inside a step to record it as skipped (with the reason)."""


class Steps:
    """Step runner shared by the extended checks.

    @steps("name") runs the function at once and records PASS/FAIL with its return value as evidence.
    @steps("name", known="K5") marks a step that hits a known open bug: a failure is XFAIL (expected),
    a pass is XPASS (the bug looks fixed). Raise Skip("why") to record SKIP.
    steps.done() writes out/verify-<name>.json and prints the counts line."""

    def __init__(self, name):
        self.name, self.results = name, []

    def __call__(self, title, known=None):
        import traceback

        def deco(fn):
            try:
                ev, status = fn(), ("XPASS" if known else "PASS")
            except Skip as e:
                ev, status = str(e), "SKIP"
            except Exception as e:
                ev, status = f"{type(e).__name__}: {e}", ("XFAIL" if known else "FAIL")
                if status == "FAIL":
                    ev += " | at " + traceback.format_exc().strip().splitlines()[-3].strip()[:200]
            self.results.append({"step": title, "status": status, "known": known, "ok": status != "FAIL", "evidence": str(ev)})
            tag = f"{status}[{known}]" if known else status
            print(f"{tag:12s}{title}: {str(ev)[:400]}", flush=True)
            return fn
        return deco

    def done(self):
        os.makedirs(OUT, exist_ok=True)
        json.dump(self.results, open(os.path.join(OUT, f"verify-{self.name}.json"), "w"), indent=1)
        c = {s: sum(r["status"] == s for r in self.results) for s in ("PASS", "FAIL", "XFAIL", "XPASS", "SKIP")}
        print(f"\n{self.name}: {c['PASS'] + c['XPASS']}/{len(self.results)} passed, {c['FAIL']} failed, "
              f"{c['XFAIL']} expected-fail, {c['XPASS']} unexpectedly passed, {c['SKIP']} skipped")


def clean(page, what):
    m = ERR.search(page)
    assert not m, f"{what}: error on page: {text(page[max(0, m.start()-80): m.end()+260])[:300]}"


def body(page, n=300):
    t = text(page)
    t = t.split("Time is now")[-1] if "Time is now" in t else t
    return t[:n].replace("\n", " | ")


def U(col, who):
    """Column from users+userstats for a login_name (or numeric userid)."""
    w = f"u.userid={int(who)}" if str(who).isdigit() else f"login_name='{who}'"
    r = one(f"select u.*, s.* from users u join userstats s using(userid) where {w}")
    return r[col] if r else None


def setu(sqlset, who):
    w = f"userid={int(who)}" if str(who).isdigit() else f"login_name='{who}'"
    sql(f"update users set {sqlset} where {w}")


def setting(name):
    r = one(f"select conf_value from settings where conf_name='{name}'")
    return r["conf_value"] if r else None


SETTING_SIDE_EFFECTS = []


def set_settings(admin, strict=False, **kv):
    """Change settings through the staff Basic Settings form (staff.php?action=basicset) and check that
    only the named keys changed. Returns {key: (old, new)}.
    As shipped, saving the form also moves willp_item from 0 to the first item in the list (K24). Unless
    strict=True, that one side effect is recorded in SETTING_SIDE_EFFECTS and put back instead of failing."""
    before = {r["conf_name"]: r["conf_value"] for r in sql("select conf_name, conf_value from settings")}
    st, b = admin.submit("staff.php?action=basicset", "basicset", **kv)
    clean(b, "basic settings")
    after = {r["conf_name"]: r["conf_value"] for r in sql("select conf_name, conf_value from settings")}
    for k, v in kv.items():
        assert after.get(k) == str(v), f"setting {k}: wanted {v!r}, got {after.get(k)!r}"
    # The form prints values raw, so a browser sends the entity '&#163;' back as a literal '£': same symbol, not a change.
    side = {k: (before.get(k), after.get(k)) for k in after if k not in kv
            and _html.unescape(before.get(k) or "") != _html.unescape(after.get(k) or "")
            and k not in ("hospital_count", "jail_count")}
    if not strict and "willp_item" in side and "willp_item" not in kv:
        SETTING_SIDE_EFFECTS.append(side.pop("willp_item"))
        sql(f"update settings set conf_value='{before['willp_item']}' where conf_name='willp_item'")
    assert not side, f"basic settings form also changed {side}"
    return {k: (before.get(k), after.get(k)) for k in kv}


def player_pw(login):
    """Password for the harness's players: tester1 is ADMIN_PASS reversed (verify_seed.py), others add their name."""
    return ENV["ADMIN_PASS"][::-1] + ("" if login == "tester1" else login[-1])


def make_player(admin, login, pw, **extra):
    """Create a player through staff 'Create user' (staff_users.php?action=newuser) if missing; returns userid."""
    r = one(f"select userid from users where login_name='{login}'")
    if r:
        return int(r["userid"])
    f = dict(username=login, login_name=login, email=f"{login}@example.test", userpass=pw, user_level=1, level=1,
             money=100000, crystals=100, donatordays=0, gender="Male", strength=10, agility=10, guard=10, labour=10, iq=10)
    f.update(extra)
    st, b = admin.submit("staff_users.php?action=newuser", "newusersub", **f)
    r = one(f"select userid from users where login_name='{login}'")
    if not r and "doesn't have a default value" in b:
        # Strict SQL mode stops staff Create user (K2, see verify_seed.py). Make the row the way loose mode
        # would have, so the checks that only need a second player can still run.
        return sql_player(login, pw, money=f["money"], crystals=f["crystals"], user_level=f["user_level"])
    clean(b, f"create user {login}")
    assert r, f"staff Create user did not make {login}: {body(b)}"
    return int(r["userid"])


def sql_player(login, pw, money=100, crystals=0, gender="Male", user_level=1):
    """Make a player straight in the database with the column list staff Create user uses, plus the four text
    columns that have no default, in loose SQL mode. Only a fallback for strict-mode runs before the K2 fix.
    The password is plain md5 with no salt; authenticate.php moves it to a salted hash on the first log-in."""
    e = lambda v: str(v).replace("'", "''")
    sql("SET SESSION sql_mode=''; INSERT INTO users (username, login_name, userpass, level, money, crystals, donatordays, "
        "user_level, energy, maxenergy, will, maxwill, brave, maxbrave, hp, maxhp, location, gender, signedup, email, "
        "bankmoney, pass_salt, display_pic, staffnotes, voted, user_notepad) VALUES "
        f"('{e(login)}', '{e(login)}', md5('{e(pw)}'), 1, {int(money)}, {int(crystals)}, 0, {int(user_level)}, 12, 12, 100, 100, "
        f"5, 5, 100, 100, 1, '{e(gender)}', unix_timestamp(), '{e(login)}@example.test', -1, '', '', '', '', ''); "
        "INSERT INTO userstats VALUES (LAST_INSERT_ID(), 10, 10, 10, 10, 10)")
    SQL_PLAYERS.append(login)
    return int(one(f"select userid from users where login_name='{e(login)}'")["userid"])


SQL_PLAYERS = []


def post_form(s, page_url, form, **over):
    """Submit an already-parsed form (from parse_forms) the way a browser would."""
    data = {f["name"]: f["value"] or "" for f in form["fields"] if f["type"] not in ("radio", "checkbox") or f.get("checked")}
    if form["submits"]:
        data.setdefault(*form["submits"][0])
    data.update({k: str(v) for k, v in over.items()})
    target = urllib.parse.urljoin(BASE + "/" + page_url.lstrip("/"), _html.unescape(form["action"]))
    if form["method"] == "get":
        return s.get(target + ("&" if "?" in target else "?") + urllib.parse.urlencode(data))
    return s.post(target, data)


def arm(uid, item_id):
    """Precondition helper: give a player one weapon and equip it as primary."""
    if not one(f"select inv_id from inventory where inv_userid={uid} and inv_itemid={item_id}"):
        sql(f"insert into inventory (inv_itemid, inv_userid, inv_qty) values ({item_id}, {uid}, 1)")
    sql(f"update users set equip_primary={item_id} where userid={uid}")


def fight(s, target, finish="attackbeat.php", turns=100):
    """Play attack.php?ID=target turn by turn until the end screen, then pick `finish`
    (attackwon.php = mug, attackbeat.php = hospitalise, attacktake.php = leave) or Continue after a loss.
    Returns (end page name, html)."""
    url = f"attack.php?ID={target}"
    st, b = s.get(url)
    for _ in range(turns):
        clean(b, url)
        ends = [f for f in parse_forms(b) if re.search(r"attack(won|beat|take|lost)\.php", f["action"])]
        if ends:
            f = next((f for f in ends if finish in f["action"]), None) or next((f for f in ends if "attacklost" in f["action"]), ends[0])
            name = re.search(r"attack\w+\.php", f["action"]).group(0)
            st, b = post_form(s, url, f)
            clean(b, name)
            return name, b
        nxt = re.findall(r"href=['\"]?(attack\.php\?nextstep=[^'\" >]+)", b)
        if not nxt:
            raise AssertionError(f"fight stopped: {body(b, 200)}")
        url = _html.unescape(nxt[0])
        st, b = s.get(url)
    raise AssertionError(f"fight did not end in {turns} turns")


def web(cmd, user="www-data"):
    """Run a shell command in the web container from the web root. Returns (returncode, stdout+stderr)."""
    out = subprocess.run(["docker", "compose", "exec", "-T", "-u", user, "-w", "/var/www/html", "web", "sh", "-c", cmd],
                         capture_output=True, text=True, cwd=HERE)
    return out.returncode, (out.stdout + out.stderr)
