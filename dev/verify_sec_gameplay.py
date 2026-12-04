#!/usr/bin/env python3
"""Security regression checks for the gameplay, money and output group (docs/security-fixes/gameplay.md):
M4, M5, M6, M10, M11, L7.
Every check runs against the local disposable stack only, with harmless inputs; canary files live in the
site copy ($MCC_RUN_DIR/site) and are removed afterwards. Run after verify_seed.py.
Writes out/verify-sec_gameplay.json. Adapted from the MCCodes v2.5 harness (dev/verify_sec_gameplay.py)."""
import html, os, re, shutil, subprocess, sys, threading, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import (BASE, HERE, RUN as RUNDIR, Session, ENV, sql, one, Steps, Skip, clean, body, U, setu, parse_forms,
                    post_form, make_player, player_pw, arm, web)

steps = Steps("sec_gameplay")
SITE = os.path.join(RUNDIR, "site")
LOG = os.path.join(RUNDIR, "logs", "php_errors.log")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
P1 = make_player(A, "secplay1", player_pw("secplay1"), money=100000, crystals=100, donatordays=30)
P2 = make_player(A, "secplay2", player_pw("secplay2"), money=100000, crystals=100, donatordays=30)
S1, S2 = Session("secplay1", player_pw("secplay1")), Session("secplay2", player_pw("secplay2"))
ADMIN_ID = 1
WEAPON = int(one("select itmid from items where weapon > 0 order by itmid limit 1")["itmid"])
LEAK = re.compile(r"/var/www/html|Stack trace|#0 |Attempted to execute query|canary_secret_col|canary_missing_table", re.I)


def free(*uids):
    for u in uids:
        sql(f"update users set jail=0, hospital=0, location=1, fedjail=0, attacking=0, hp=maxhp, energy=maxenergy, "
            f"brave=maxbrave, will=maxwill where userid={u}")


def link(page_html, pattern):
    """The first href on the page matching pattern (regex), unescaped."""
    m = re.search(r"href=['\"]?(" + pattern + r"[^'\" >]*)", page_html)
    return html.unescape(m.group(1)) if m else None


def status(s, path):
    st, _, _ = s.raw(path, follow=False)
    return st


# ---------------------------------------------------------------- M5: files that should not be on the web

CANARIES = {
    "crons/logs/sec_canary.log": "canary log line\n",
    "docs/sec_canary.txt": "canary doc\n",
    "dev/sec_canary.txt": "canary dev file\n",
    ".git/config": "[core]\n\tcanary = 1\n",
    "notes_canary.md": "canary notes\n",
}


@steps("M5: shipped files (schema, upgrade, compose, notes, logs, .git, dev, docs) are refused by the web server")
def _():
    # dev/ and docs/ are not copied into the test site, so put them (with the repo's .htaccess) there as canaries
    for d in ("docs", "dev"):
        os.makedirs(os.path.join(SITE, d), exist_ok=True)
        src = os.path.join(HERE, "..", d, ".htaccess")
        if os.path.exists(src):
            shutil.copy(src, os.path.join(SITE, d, ".htaccess"))
    for rel, content in CANARIES.items():
        path = os.path.join(SITE, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").write(content)
    anon = Session()
    paths = ["dbdata.sql", "DBDATA.SQL", "upgrade/login_attempts.sql", "upgrade/", "docker-compose.yml", "README.md",
             "notes_canary.md", "crons/logs/sec_canary.log", "docs/sec_canary.txt", "dev/sec_canary.txt", ".git/config"]
    got = {p: status(anon, p) for p in paths}
    leaked = {p: s for p, s in got.items() if s not in (403, 404)}
    # Pages still work, and the server itself can still read the SQL files (installer, upgrader)
    ok = {p: status(anon, p) for p in ("login.php", "register.php")}
    rc, head = web("head -c 64 dbdata.sql && head -c 16 upgrade/login_attempts.sql")
    assert not leaked, f"served to the web: {leaked}"
    assert all(v == 200 for v in ok.values()), f"normal pages broke: {ok}"
    assert rc == 0 and head.strip(), f"web user can't read the SQL files any more: {head}"
    return f"{len(paths)} paths refused ({sorted(set(got.values()))}); login/register 200; SQL files readable on the server"


@steps("M5: clean up the canary files")
def _():
    for rel in CANARIES:
        try:
            os.remove(os.path.join(SITE, rel))
        except OSError:
            pass
    for d in ("docs", "dev", ".git"):
        shutil.rmtree(os.path.join(SITE, d), ignore_errors=True)
    return "removed"


# ---------------------------------------------------------------- M4: error output

CANARY_PHP = """<?php
declare(strict_types=1);
$m = $_GET['m'] ?? '';
if ($m === 'staff') { require 'sglobals.php'; } elseif ($m === 'auth') { require 'globals.php'; } else { require 'globals_nonauth.php'; }
if (($_GET['e'] ?? '') === 'warn') { trigger_error('canary warning', E_USER_WARNING); }
$db->query('SELECT canary_secret_col FROM canary_missing_table');
echo 'not reached';
"""


@steps("M4: a failed query shows a generic error page (no SQL, path or trace) on all three bootstraps, and is logged")
def _():
    open(os.path.join(SITE, "sec_canary_err.php"), "w").write(CANARY_PHP)
    try:
        log0 = os.path.getsize(LOG) if os.path.exists(LOG) else 0
        out = []
        for who, s, mode in (("anon", Session(), "nonauth"), ("player", S1, "auth"), ("staff", A, "staff")):
            st, b = s.get(f"sec_canary_err.php?m={mode}")
            m = LEAK.search(b)
            assert not m, f"{who} ({mode}) sees {b[max(0, m.start() - 60): m.end() + 120]!r}"
            assert "not reached" not in b and re.search(r"Critical Error|Internal Server Error", b), f"{who}: {body(b)}"
            out.append(f"{who} {st}")
        time.sleep(0.5)
        logged = open(LOG, errors="replace").read()[log0:] if os.path.exists(LOG) else ""
        assert "canary_missing_table" in logged, "the exception was not logged"
        return ", ".join(out) + "; full detail in php_errors.log"
    finally:
        pass


@steps("M4: a PHP warning shows its message to the player, not the file path")
def _():
    st, b = S1.get("sec_canary_err.php?m=auth&e=warn")
    os.remove(os.path.join(SITE, "sec_canary_err.php"))
    assert "Critical Error" in b and "canary warning" in b, body(b)
    assert "/var/www/html" not in b and "Line executed" not in b, f"path shown: {body(b)}"
    return body(b, 160)


@steps("M4: logged-out ipn_donator.php shows no stack trace or SQL")
def _():
    # (Plain PHP warnings still print their file there while display_errors is On, as in this dev image;
    # production hosting should have display_errors Off. The exception handler covers traces and SQL.)
    st, b = Session().get("ipn_donator.php")
    m = re.search(r"Stack trace|#0 |Uncaught|Attempted to execute query", b)
    assert not m, f"leak: {b[max(0, m.start() - 60): m.end() + 120]!r}"
    return f"status {st}"


# ---------------------------------------------------------------- M6 and L7: forum BBCode and image fetches

FORUM = {}


def forum_post(s, text):
    """New topic in a staff-made public forum; returns the rendered topic page."""
    if "id" not in FORUM:
        A.submit("staff_forums.php?action=addforum", "addforum", name="Sec checks", desc="security checks", auth="public")
        FORUM["id"] = one("select max(ff_id) m from forum_forums")["m"]
    st, b = s.get(f"forums.php?viewforum={FORUM['id']}")
    new = link(b, r"forums\.php\?act=newtopicform")
    assert new, f"no new-topic link: {body(b)}"
    st, b = s.submit(new, "act=newtopic", ft_name=f"t{int(time.time() * 1000) % 100000}", ft_desc="x", fp_text=text)
    t = one("select ft_id from forum_topics order by ft_id desc limit 1")
    st, b = s.get(f"forums.php?viewtopic={t['ft_id']}")
    return b


@steps("M6: [url] only links to http(s), however the scheme is spelled; normal links still work")
def _():
    payloads = ["[url=jajavascript:vascript:alert(1)]XSSA[/url]", "[url=&#106;avascript:alert(1)]XSSB[/url]",
                "[url=data:text/html;base64,PHNjcmlwdD4=]XSSC[/url]", "[url=vbscript:x]XSSD[/url]",
                "[url=java&#09;script:alert(1)]XSSE[/url]", "[url=//example.test/x]XSSF[/url]",
                "[url=https://example.test/ok?a=1&b=2]GOODLINK[/url]"]
    b = forum_post(S1, "\n".join(payloads))
    clean(b, "viewtopic")
    bad = []
    for tag in "ABCDEF":
        m = re.search(r"<a\s[^>]*href=['\"]([^'\"]*)['\"][^>]*>XSS" + tag + "</a>", b)
        if m:
            bad.append(f"XSS{tag} -> {m.group(1)!r}")
    assert not bad, f"unsafe links rendered: {bad}"
    good = re.search(r"<a href='(https://example\.test/ok[^']*)'>GOODLINK</a>", b)
    assert good, "a normal https link is no longer rendered"
    return f"6 unsafe [url]s rendered as text; good link {html.unescape(good.group(1))}"


@steps("M6: [style] keeps text styling but can't position or size itself over the page")
def _():
    b = forum_post(S1, "[style=position:fixed;top:0;left:0;width:100%;height:100%;z-index:99;color:red]OVERLAY[/style]")
    clean(b, "viewtopic")
    m = re.search(r"<span style='([^']*)'>OVERLAY</span>", b)
    css = html.unescape(m.group(1)) if m else ""
    assert not re.search(r"position|width|height|z-index|top|left", css), f"style kept: {css!r}"
    assert "color: red" in css or "color:red" in css, f"text colour dropped: {css!r}"
    return f"rendered style {css!r}"


LISTEN = r"""$s = stream_socket_server('tcp://127.0.0.1:%d', $e1, $e2);
$c = @stream_socket_accept($s, %d);
file_put_contents('/tmp/sec_l7_%d', $c ? 'hit' : 'none');"""


def listen(port, secs=6):
    """A one-shot TCP listener inside the web container; returns a callable that says if anything connected."""
    subprocess.run(["docker", "compose", "exec", "-T", "-d", "web", "php", "-r", LISTEN % (port, secs, port)], cwd=HERE)
    time.sleep(0.7)

    def result():
        for _ in range(secs * 4):
            rc, out = web(f"cat /tmp/sec_l7_{port} 2>/dev/null")
            if out.strip():
                web(f"rm -f /tmp/sec_l7_{port}", user="root")
                return out.strip()
            time.sleep(0.5)
        return "timeout"
    return result


@steps("L7: forum [img] at a loopback address is refused without contacting it")
def _():
    res = listen(9443)
    b = forum_post(S1, "[img]https://127.0.0.1:9443/a.png[/img] [img=https://127.0.0.1:9443/b.png]")
    clean(b, "viewtopic with [img]")
    r = res()
    assert r == "none", f"the server connected to 127.0.0.1:9443 ({r})"
    return "page renders; no connection to the loopback listener"


GF_PHP = r"""require 'global_func.php';
$out = [];
foreach (['https://127.0.0.1/a.png', 'https://10.1.2.3/a.png', 'https://192.168.1.5/a.png', 'https://172.16.0.1/a.png',
          'https://169.254.169.254/latest', 'https://[::1]/a.png', 'https://0.0.0.0/a.png', 'https://2130706433/a.png',
          'https://localhost/a.png', 'http://93.184.216.34/a.png', 'https://93.184.216.34:8443/a.png'] as $u) {
    $out[$u] = remote_url_public_ip($u);
}
$out['public'] = remote_url_public_ip('https://93.184.216.34/a.png');
echo json_encode($out);"""


@steps("L7: the remote size helper (avatars, signatures) refuses non-public and non-https addresses")
def _():
    res = listen(9444)
    rc, out = web("php -r " + "'" + "require \"global_func.php\"; echo get_filesize_remote(\"http://127.0.0.1:9444/a.png\"), get_filesize_remote(\"https://127.0.0.1:9444/a.png\");" + "'")
    r = res()
    assert r == "none", f"get_filesize_remote connected to the loopback listener ({r}): {out[:200]}"
    rc, out = web("php -r '" + GF_PHP.replace("'", "'\"'\"'") + "'")
    assert rc == 0 and out.strip().startswith("{"), out[:300]
    import json
    got = json.loads(out)
    let_through = {k: v for k, v in got.items() if k != "public" and v is not None}
    assert not let_through, f"allowed: {let_through}"
    assert got["public"] == "93.184.216.34", f"a public address is refused: {got['public']}"
    return "loopback listener untouched; private, loopback, link-local, reserved, odd spellings, http and other ports refused; public IP allowed"


# ---------------------------------------------------------------- M10: balance races

def race(n, prepare, fire):
    """n sessions each prepare a request (form + token) first, then all fire at once."""
    sessions = [Session("secplay1", player_pw("secplay1")) for _ in range(n)]
    prepared = [prepare(s) for s in sessions]
    gate = threading.Barrier(n)
    errs = []

    def run(s, p):
        try:
            gate.wait()
            fire(s, p)
        except Exception as e:
            errs.append(e)
    ts = [threading.Thread(target=run, args=(s, p)) for s, p in zip(sessions, prepared)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return errs


def form_on(s, page, action):
    st, b = s.get(page)
    f = next((f for f in parse_forms(b) if action in f["action"]), None)
    assert f, f"no {action} form on {page}: {body(b)}"
    return f


@steps("M10: eight parallel sendcash requests can't send more money than the player has")
def _():
    free(P1)
    setu("money=1000", P1)
    a0 = int(U("money", ADMIN_ID))
    race(8, lambda s: form_on(s, f"sendcash.php?ID={ADMIN_ID}", "sendcash"),
         lambda s, f: post_form(s, f"sendcash.php?ID={ADMIN_ID}", f, money=1000))
    m, a1 = int(U("money", P1)), int(U("money", ADMIN_ID))
    assert m == 0 and a1 - a0 == 1000, f"sender 1000->{m}, recipient +{a1 - a0}"
    return "sender 1000->0, recipient +1000 exactly"


@steps("M10: eight parallel bank withdrawals can't take more than the balance")
def _():
    free(P1)
    setu("money=0, bankmoney=1000", P1)
    race(8, lambda s: form_on(s, "bank.php", "withdraw"),
         lambda s, f: post_form(s, "bank.php", f, withdraw=1000))
    m, bm = int(U("money", P1)), int(U("bankmoney", P1))
    assert (m, bm) == (1000, 0), f"money {m}, bank {bm}"
    return "bank 1000->0, money 0->1000 exactly"


@steps("M10: eight parallel buys of one crystal listing sell it once")
def _():
    free(P1, P2)
    setu("money=1000000, crystals=0", P1); setu("money=0, crystals=0", P2)
    sql(f"delete from crystalmarket where cmADDER={P2}")
    sql(f"insert into crystalmarket (cmQTY, cmADDER, cmPRICE) values (10, {P2}, 100)")
    cm = one(f"select cmID from crystalmarket where cmADDER={P2}")["cmID"]
    race(8, lambda s: form_on(s, f"cmarket.php?action=buy&ID={cm}", "action=buy"),
         lambda s, f: post_form(s, f"cmarket.php?action=buy&ID={cm}", f, QTY=10))
    got = (int(U("crystals", P1)), int(U("money", P1)), int(U("money", P2)))
    left = one(f"select cmQTY from crystalmarket where cmID={cm}")
    assert got == (10, 1000000 - 1000, 1000) and not left, f"buyer crystals/money, seller money {got}, listing {left}"
    return "10 crystals sold once for 1000; listing gone"


@steps("M10: eight parallel buys of one item listing sell it once")
def _():
    free(P1, P2)
    item = int(one("select itmid from items where itmname='Leather Vest'")["itmid"])
    setu("money=1000000", P1); setu("money=0", P2)
    sql(f"delete from inventory where inv_userid in ({P1},{P2}) and inv_itemid={item}")
    sql(f"delete from itemmarket where imADDER={P2}")
    sql(f"insert into itemmarket (imITEM, imADDER, imPRICE, imCURRENCY, imQTY) values ({item}, {P2}, 500, 'money', 1)")
    im = one(f"select imID from itemmarket where imADDER={P2}")["imID"]
    race(8, lambda s: form_on(s, f"itemmarket.php?action=buy&ID={im}", "buy"),
         lambda s, f: post_form(s, f"itemmarket.php?action=buy&ID={im}", f, QTY=1))
    q = int(one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={P1} and inv_itemid={item}")["q"])
    got = (q, int(U("money", P1)), int(U("money", P2)))
    assert got == (1, 1000000 - 500, 500), f"buyer items/money, seller money {got}"
    sql(f"delete from inventory where inv_userid={P1} and inv_itemid={item}")
    return "1 item sold once for 500"


# ---------------------------------------------------------------- M11: player actions need a token

def unchanged(cols, uid, act):
    w = f"u.userid={uid}"
    before = one(f"select {cols} from users u join userstats s using(userid) where {w}")
    st, b = act()
    clean(b, "forged request")
    after = one(f"select {cols} from users u join userstats s using(userid) where {w}")
    assert before == after, f"changed {before} -> {after}: {body(b, 160)}"
    return body(b, 60)


@steps("M11: requests without the page's token change nothing (bank, cyber bank, crystal market, estate, shop, gym, crime, school, job)")
def _():
    free(P1)
    setu("money=200000, bankmoney=5000, cybermoney=5000, crystals=50, job=0, course=0, maxwill=100", P1)
    shop = one("select si.sitemID, s.shopLOCATION from shopitems si join shops s on s.shopID=si.sitemSHOP limit 1")
    setu(f"location={shop['shopLOCATION']}", P1)
    house = one("select hID from houses where hWILL > 100 order by hWILL limit 1")["hID"]
    crime = one("select crimeID from crimes order by crimeBRAVE limit 1")["crimeID"]
    course = one("select crID from courses order by crID limit 1")["crID"]
    job = one("select jID from jobs order by jID limit 1")["jID"]
    cols = "u.money, u.bankmoney, u.cybermoney, u.crystals, u.maxwill, u.energy, u.brave, u.job, u.course, s.strength"
    inv0 = one(f"select count(*) c from inventory where inv_userid={P1}")["c"]
    cm0 = one(f"select count(*) c from crystalmarket where cmADDER={P1}")["c"]
    tried = {
        "bank deposit": lambda: S1.post("bank.php?action=deposit", {"deposit": 1000}),
        "bank withdraw": lambda: S1.post("bank.php?action=withdraw", {"withdraw": 1000}),
        "cyber deposit": lambda: S1.post("cyberbank.php?action=deposit", {"deposit": 1000}),
        "cyber withdraw": lambda: S1.post("cyberbank.php?action=withdraw", {"withdraw": 1000}),
        "crystal listing": lambda: S1.post("cmarket.php?action=add", {"amnt": 10, "price": 5}),
        "estate buy": lambda: S1.get(f"estate.php?property={house}"),
        "shop buy": lambda: S1.post(f"itembuy.php?ID={shop['sitemID']}", {"qty": 1}),
        "gym": lambda: S1.post("gym.php", {"stat": "Strength", "amnt": 1}),
        "crime": lambda: S1.get(f"docrime.php?c={crime}"),
        "course": lambda: S1.get(f"education.php?cstart={course}"),
        "job": lambda: S1.get(f"job.php?interview={job}"),
    }
    for name, act in tried.items():
        unchanged(cols, P1, act)
    assert one(f"select count(*) c from inventory where inv_userid={P1}")["c"] == inv0, "shop item added"
    assert one(f"select count(*) c from crystalmarket where cmADDER={P1}")["c"] == cm0, "crystal listing added"
    setu("bankmoney=-1, cybermoney=-1, money=20000000", P1)
    for page in ("bank.php?buy", "cyberbank.php?buy"):
        unchanged("u.money, u.bankmoney, u.cybermoney", P1, lambda: S1.get(page))
    setu("maxwill=150, money=0", P1)
    unchanged("u.money, u.maxwill", P1, lambda: S1.get("estate.php?sellhouse"))
    free(P1)
    setu("maxwill=100, bankmoney=0, cybermoney=-1, money=200000, location=1", P1)
    return f"{len(tried) + 3} forged requests refused"


@steps("M11: items, equipment, attack, friends, black list, polls and crystal removal need the token too")
def _():
    free(P1, P2)
    item = int(one("select itmid from items where itmname='Will Potion'")["itmid"])
    sql(f"delete from inventory where inv_userid={P1}")
    sql(f"insert into inventory (inv_itemid, inv_userid, inv_qty) values ({item}, {P1}, 1), ({WEAPON}, {P1}, 1)")
    pot = one(f"select inv_id from inventory where inv_userid={P1} and inv_itemid={item}")["inv_id"]
    wep = one(f"select inv_id from inventory where inv_userid={P1} and inv_itemid={WEAPON}")["inv_id"]
    setu(f"will=0, equip_primary={WEAPON}, equip_secondary=0", P1)
    inv = lambda: sql(f"select inv_itemid, inv_qty from inventory where inv_userid={P1} order by inv_itemid")
    i0 = inv()
    S1.get(f"itemuse.php?ID={pot}")
    S1.post(f"equip_weapon.php?ID={wep}", {"type": "equip_secondary"})
    S1.get("unequip.php?type=equip_primary")
    assert inv() == i0 and U("will", P1) == "0", f"inventory {i0} -> {inv()}, will {U('will', P1)}"
    assert (U("equip_primary", P1), U("equip_secondary", P1)) == (str(WEAPON), "0"), "equipment changed"
    # attack: a turn link without the token plays no turn
    arm(P2, WEAPON)
    hp2 = U("hp", P2)
    unchanged("u.energy, u.attacking, u.hp", P1, lambda: S1.get(f"attack.php?nextstep=1&ID={P2}&wepid={WEAPON}"))
    assert U("hp", P2) == hp2, "target took damage"
    # friends and black list
    sql(f"delete from friendslist where fl_ADDER={P1}"); sql(f"delete from blacklist where bl_ADDER={P1}")
    S1.post("friendslist.php?action=add", {"ID": P2, "comment": "x"})
    S1.post("blacklist.php?action=add", {"ID": P2, "comment": "x"})
    assert not one(f"select fl_ID from friendslist where fl_ADDER={P1}"), "friend added"
    assert not one(f"select bl_ID from blacklist where bl_ADDER={P1}"), "enemy added"
    sql(f"insert into friendslist (fl_ADDER, fl_ADDED, fl_COMMENT) values ({P1}, {P2}, 'x')")
    sql(f"insert into blacklist (bl_ADDER, bl_ADDED, bl_COMMENT) values ({P1}, {P2}, 'x')")
    fl = one(f"select fl_ID from friendslist where fl_ADDER={P1}")["fl_ID"]
    bl = one(f"select bl_ID from blacklist where bl_ADDER={P1}")["bl_ID"]
    S1.get(f"friendslist.php?action=remove&f={fl}")
    S1.get(f"blacklist.php?action=remove&b={bl}")
    assert one(f"select fl_ID from friendslist where fl_ID={fl}") and one(f"select bl_ID from blacklist where bl_ID={bl}"), "removed"
    # crystal listing removal
    sql(f"insert into crystalmarket (cmQTY, cmADDER, cmPRICE) values (5, {P1}, 10)")
    cm = one(f"select max(cmID) m from crystalmarket where cmADDER={P1}")["m"]
    S1.get(f"cmarket.php?action=remove&ID={cm}")
    assert one(f"select cmID from crystalmarket where cmID={cm}"), "listing removed"
    # polls
    sql("insert into polls (active, question, choice1, choice2) values ('1', 'Sec vote', 'a', 'b')")
    poll = one("select max(id) m from polls where question='Sec vote'")["m"]
    setu("voted=''", P1)
    S1.post("polling.php", {"poll": poll, "choice": 1})
    votes = one(f"select votes from polls where id={poll}")["votes"]
    assert votes == "0", f"vote counted ({votes})"
    return "item use, equip, unequip, attack turn, friend/enemy add and remove, crystal removal, vote: all refused"


@steps("M11: the links and forms the game renders carry tokens that work")
def _():
    out = []
    # friends list: add form, then the Remove link on the list
    sql(f"delete from friendslist where fl_ADDER={P1}"); sql(f"delete from blacklist where bl_ADDER={P1}")
    st, b = S1.submit(f"friendslist.php?action=add&ID={P2}", "action=add", comment="pal"); clean(b, "friend add")
    assert one(f"select fl_ID from friendslist where fl_ADDER={P1}"), f"friend not added: {body(b)}"
    st, b = S1.get("friendslist.php"); rm = link(b, r"friendslist\.php\?action=remove")
    st, b = S1.get(rm); clean(b, "friend remove")
    assert not one(f"select fl_ID from friendslist where fl_ADDER={P1}"), f"friend not removed: {body(b)}"
    out.append("friends add/remove")
    st, b = S1.submit(f"blacklist.php?action=add&ID={P2}", "action=add", comment="foe"); clean(b, "enemy add")
    st, b = S1.get("blacklist.php"); rm = link(b, r"blacklist\.php\?action=remove")
    st, b = S1.get(rm); clean(b, "enemy remove")
    assert not one(f"select bl_ID from blacklist where bl_ADDER={P1}"), f"enemy not removed: {body(b)}"
    out.append("black list add/remove")
    # unequip link from the inventory
    setu(f"equip_primary={WEAPON}", P1)
    st, b = S1.get("inventory.php"); un = link(b, r"unequip\.php\?type=equip_primary")
    st, b = S1.get(un); clean(b, "unequip")
    assert U("equip_primary", P1) == "0", f"not unequipped: {body(b)}"
    out.append("unequip")
    # crystal market Remove link
    sql(f"delete from crystalmarket where cmADDER={P1}")
    sql(f"insert into crystalmarket (cmQTY, cmADDER, cmPRICE) values (5, {P1}, 10)")
    c0 = int(U("crystals", P1))
    st, b = S1.get("cmarket.php"); rm = link(b, r"cmarket\.php\?action=remove")
    st, b = S1.get(rm); clean(b, "cmarket remove")
    assert int(U("crystals", P1)) == c0 + 5 and not one(f"select cmID from crystalmarket where cmADDER={P1}"), body(b)
    out.append("crystal listing remove")
    # estate: sell link, then buy link
    setu("maxwill=100, money=10000000", P1)
    st, b = S1.get("estate.php"); buy = link(b, r"estate\.php\?property=")
    st, b = S1.get(buy); clean(b, "estate buy")
    assert int(U("maxwill", P1)) > 100, f"house not bought: {body(b)}"
    st, b = S1.get("estate.php"); sell = link(b, r"estate\.php\?sellhouse")
    st, b = S1.get(sell); clean(b, "estate sell")
    assert U("maxwill", P1) == "100", f"house not sold: {body(b)}"
    out.append("estate buy/sell")
    # a stale crime link gets a working Try Again
    free(P1)
    st, b = S1.get("docrime.php?c=1"); again = link(b, r"docrime\.php\?c=1")
    b0 = int(U("brave", P1))
    st, b = S1.get(again); clean(b, "crime retry")
    assert int(U("brave", P1)) < b0, f"retry link did nothing: {body(b)}"
    free(P1)
    out.append("crime Try Again")
    sql("delete from polls where question='Sec vote'")
    return ", ".join(out)


steps.done()
