#!/usr/bin/env python3
"""Second-audit regression checks for the fixes made after the two reviews of the second audit's branch
(docs/security-fixes/audit2-review.md): roulette, gang founding from jail, staff edit forms, the fallback site
address, the site_url upgrade, the session's token store, one token per link, gang war declarations, the mail and
notepad tokens, the lost-fight EXP, attack turns from a second session, votes in two polls at once, the
slots bet token and the login_attempts upgrade.

Every probe is harmless and runs against the local disposable stack only: rows and accounts the steps make
themselves, a made-up attribute name (mccprobe) where a browser would see an attribute, and host names under
.example. Races line requests up with a table lock held on a database connection of the check's own (TableLock),
so they don't depend on timing. Run after verify_seed.py. Writes out/verify-sec2_review.json."""
import html, os, re, subprocess, sys, threading, time
from html.parser import HTMLParser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcclib
from mcclib import (HERE, Session, ENV, sql, one, Steps, Skip, clean, body, U, setu, parse_forms, post_form,
                    make_player, player_pw, arm, lose_fight, TableLock)

steps = Steps("sec2_review")
RUNDIR = getattr(mcclib, "RUN", HERE)
SITE = os.path.join(RUNDIR, "site")
LOG = os.path.join(RUNDIR, "logs", "php_errors.log")
RUN = str(int(time.time()))[-5:]
PROBE = "mccprobe"
N = 8
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
P1 = make_player(A, "rvplay1", player_pw("rvplay1"), money=1000, crystals=10)
P2 = make_player(A, "rvplay2", player_pw("rvplay2"), money=1000, crystals=10)
P3 = make_player(A, "rvplay3", player_pw("rvplay3"), money=1000, crystals=10)
P4 = make_player(A, "rvplay4", player_pw("rvplay4"), money=1000, crystals=10)
P5 = make_player(A, "rvplay5", player_pw("rvplay5"), money=1000, crystals=10)
for _u in (P1, P2, P3, P4, P5):
    sql(f"delete from users_roles where userid={_u}")
S1 = Session("rvplay1", player_pw("rvplay1"))
S3 = Session("rvplay3", player_pw("rvplay3"))
WEAPON = int(one("select itmid from items where weapon > 0 order by itmid limit 1")["itmid"])
JAILED = "cannot be accessed while in jail or hospital"


def free(*uids):
    for u in uids:
        sql(f"update users set jail=0, hospital=0, location=1, fedjail=0, attacking=0, hp=maxhp, energy=maxenergy, "
            f"brave=maxbrave, will=maxwill, gang=0 where userid={u}")


def link(page_html, pattern):
    m = re.search(r"href=['\"]?(" + pattern + r"[^'\" >]*)", page_html)
    return html.unescape(m.group(1)) if m else None


def links(page_html, pattern):
    return [html.unescape(m) for m in re.findall(r"href=['\"]?(" + pattern + r"[^'\" >]*)", page_html)]


def form_on(s, page, action, **match):
    st, b = s.get(page)
    for f in parse_forms(b):
        if action in f["action"] and all(any(x["name"] == k and x["value"] == str(v) for x in f["fields"])
                                         for k, v in match.items()):
            return f
    raise AssertionError(f"no {action} form {match} on {page}: {body(b, 200)}")


def fire(calls):
    """Run the callables at the same moment, one thread each. Returns their results in order."""
    gate, out, errs = threading.Barrier(len(calls)), [None] * len(calls), []

    def run(i, fn):
        try:
            gate.wait()
            out[i] = fn()
        except Exception as e:  # noqa: BLE001
            errs.append(e)
    ts = [threading.Thread(target=run, args=(i, fn)) for i, fn in enumerate(calls)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errs, f"request errors: {errs[:2]}"
    for r in out:
        if r:
            clean(r[1], "raced request")
    return out


def crons_not_due():
    """v2.5 can run its crons from page loads, before the page reads the player, and they write to users. A cron due
    during a lock step would make the request wait before it reads, so the step would pass whether the fix is in or
    not. Mark them as just run for the step; the returned function puts the times back. (v2 has no cron_times.)"""
    if one("select count(*) n from information_schema.tables where table_schema=database() "
           "and table_name='cron_times'")["n"] == "0":
        return lambda: None
    saved = sql("select id, last_run from cron_times")
    sql("update cron_times set last_run = NOW() + INTERVAL 1 DAY")

    def put_back():
        for r in saved:
            sql(f"update cron_times set last_run='{r['last_run']}' where id={int(r['id'])}")
    return put_back


def under_lock(calls, then=""):
    """Start the requests while users is READ-locked, wait until each has read its page-start snapshot and is waiting
    to write, then unlock (running `then` first on the lock's connection). Returns their results."""
    out, errs = [None] * len(calls), []

    def run(i, fn):
        try:
            out[i] = fn()
        except Exception as e:  # noqa: BLE001
            errs.append(e)
    ts = [threading.Thread(target=run, args=(i, fn)) for i, fn in enumerate(calls)]
    put_back = crons_not_due()
    try:
        lock = TableLock("users")
        try:
            [t.start() for t in ts]
            lined_up = lock.wait_for(len(calls))
        finally:
            lock.release(then)
        [t.join() for t in ts]
    finally:
        put_back()
    assert not errs, f"request errors: {errs[:2]}"
    assert lined_up, f"the {len(calls)} requests never waited on the lock"
    for r in out:
        if r:
            clean(r[1], "request")
    return out


def gang_for(pres, name):
    sql(f"delete from gangs where gangNAME='{name}'")
    sql("insert into gangs (gangNAME, gangDESC, gangPREF, gangSUFF, gangMONEY, gangCRYSTALS, gangRESPECT, gangPRESIDENT, "
        f"gangVICEPRES, gangCAPACITY, gangCRIME, gangCHOURS, gangAMENT) values ('{name}', 'x', '', '', 0, 0, 100, {pres}, "
        f"{pres}, 10, 0, 0, '')")
    g = int(one(f"select gangID from gangs where gangNAME='{name}'")["gangID"])
    sql(f"update users set gang={g} where userid={pres}")
    return g


class _Attrs(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.attrs = []

    def handle_starttag(self, tag, attrs):
        self.attrs += [(tag, k, v) for k, v in attrs]

    handle_startendtag = handle_starttag


def attrs(page):
    p = _Attrs()
    p.feed(page)
    p.close()
    return p.attrs


def session_forms(s):
    """How many forms' tokens the session behind s holds, read from its session file in the web container."""
    sid = next((c.value for c in s.jar if c.name == "MCCSID"), None)
    assert sid and re.fullmatch(r"[A-Za-z0-9,-]+", sid), f"no session cookie: {[c.name for c in s.jar]}"
    code = ('session_save_path(ini_get("session.save_path") ?: sys_get_temp_dir()); session_id($argv[1]); '
            'session_start(["read_and_close" => true]); '
            'echo count(array_filter(array_keys($_SESSION), fn($k) => is_string($k) && str_starts_with($k, "csrf_")));')
    out = subprocess.run(["docker", "compose", "exec", "-T", "-u", "www-data", "web", "php", "-r", code, sid],
                         capture_output=True, text=True, cwd=HERE)
    assert out.returncode == 0 and out.stdout.strip().isdigit(), f"session read failed: {out.stdout} {out.stderr}"
    return int(out.stdout.strip())


# ---------------------------------------------------------------- 1. roulette

@steps("R1: a roulette bet needs the bet form's token")
def _():
    free(P1)
    setu("money=100, level=1", P1)
    st, b = S1.get("roulette.php?tresde=777")
    f = next(f for f in parse_forms(b) if "roulette.php" in f["action"])
    data = {x["name"]: x["value"] for x in f["fields"] if x["name"] != "verf"}
    st, b = S1.post(html.unescape(f["action"]), dict(data, bet=100, number=18))
    clean(b, "roulette without a token")
    assert U("money", P1) == "100", f"bet without a token was played: money 100 -> {U('money', P1)}"
    st, b = post_form(S1, "roulette.php", form_on(S1, "roulette.php?tresde=778", "roulette.php"), bet=1, number=18)
    clean(b, "roulette with the form")
    assert int(U("money", P1)) in (99, 136), f"the bet form did not play: money 100 -> {U('money', P1)}: {body(b, 200)}"
    return f"tokenless bet refused; the form's bet played (money 100 -> {U('money', P1)})"


@steps("R1: parallel roulette bets can't push money below zero")
def _():
    out = []
    for i in range(4):
        free(P1)
        setu("money=150, level=1", P1)

        def prep(s, i=i):
            st, b = s.get(f"roulette.php?tresde={101 + (int(time.time() * 1000) + i) % 800}")
            return next(f for f in parse_forms(b) if "roulette.php" in f["action"])
        sessions = [Session("rvplay1", player_pw("rvplay1")) for _ in range(N)]
        forms = [prep(s) for s in sessions]
        fire([lambda s=s, f=f: post_form(s, "roulette.php", f, bet=150, number=18) for s, f in zip(sessions, forms)])
        m = int(U("money", P1))
        assert m >= 0, f"round {i + 1}: {N} bets of 150 with 150 in hand: money 150 -> {m}"
        out.append(m)
    return f"4 rounds of {N} bets of 150 with 150 in hand: money ends {out}"


# ---------------------------------------------------------------- 2. gangs from jail or hospital

@steps("R2: founding a gang, or applying to one, is refused in jail and in hospital")
def _():
    out = []
    g = gang_for(P3, f"RvGang{RUN}")
    for state in ("jail=20", "hospital=20"):
        free(P1)
        sql(f"delete from gangs where gangPRESIDENT={P1}")
        setu("money=600000", P1)
        form = form_on(S1, "creategang.php", "creategang")   # taken while still free
        apply = form_on(S1, f"gangs.php?action=apply&ID={g}", "applys")
        setu(state, P1)
        st, b = S1.get("creategang.php"); clean(b, "creategang")
        assert JAILED in b, f"{state}: creategang.php opened: {body(b, 160)}"
        st, b = post_form(S1, "creategang.php", form, name=f"RvJail{RUN}", desc="x"); clean(b, "creategang post")
        st, b2 = S1.get(f"gangs.php?action=apply&ID={g}"); clean(b2, "apply")
        apps0 = int(one(f"select count(*) c from applications where appUSER={P1}")["c"])
        st, b3 = post_form(S1, f"gangs.php?action=apply&ID={g}", apply, application="let me in"); clean(b3, "applys")
        apps = int(one(f"select count(*) c from applications where appUSER={P1}")["c"])
        made = one(f"select gangID from gangs where gangPRESIDENT={P1}")
        assert not made and U("money", P1) == "600000", f"{state}: a gang was founded"
        assert JAILED in b2 and apps == apps0, f"{state}: gang application offered or saved"
        out.append(state.split("=")[0])
    free(P1)
    st, b = S1.get("creategang.php")
    assert "creategang" in b and JAILED not in b, "a free player no longer gets the form"
    st, b = S1.get(f"gangs.php?action=view&ID={g}")
    assert JAILED not in b, "viewing a gang is refused to a free player"
    sql(f"delete from gangs where gangID={g}")
    sql(f"delete from applications where appUSER={P1}")
    free(P1, P3)
    return "refused in " + " and ".join(out) + "; a free player still gets the form"


# ---------------------------------------------------------------- 3. staff edit forms

def staff_form(page, action, **pick):
    st, b = A.submit(page, action, **pick)
    clean(b, page)
    return b


@steps("R3: saved text with quotes stays inside the staff edit forms' value attributes")
def _():
    plant = f"x' {PROBE}='1 \" {PROBE}2=\"2 &"
    e = plant.replace("\\", "\\\\").replace("'", "''")
    checked = []
    # job and job rank
    sql(f"insert into jobs (jNAME, jFIRST, jDESC, jOWNER) values ('RvJob{RUN}', 0, '{e}', 'RvOwner')")
    jid = one(f"select jID from jobs where jNAME='RvJob{RUN}'")["jID"]
    sql(f"insert into jobranks (jrNAME, jrJOB, jrPAY, jrIQG, jrLABOURG, jrSTRG, jrIQN, jrLABOURN, jrSTRN) values "
        f"('{e}', {jid}, 1, 1, 1, 1, 0, 0, 0)")
    jr = one(f"select jrID from jobranks where jrJOB={jid}")["jrID"]
    sql(f"update jobs set jFIRST={jr} where jID={jid}")
    sql(f"insert into cities (cityname, citydesc, cityminlevel) values ('{e}', '{e}', 1)")
    city = one("select max(cityid) m from cities")["m"]
    sql(f"insert into houses (hNAME, hPRICE, hWILL) values ('{e}', 1, 1{RUN})")
    house = one(f"select hID from houses where hWILL=1{RUN}")["hID"]
    g = gang_for(P3, f"RvStaff{RUN}")
    sql(f"update gangs set gangPREF='a''b' where gangID={g}")
    cases = [
        ("job", staff_form("staff_jobs.php?action=jobedit", "jobedit", jID=jid), {"jDESC": plant}),
        ("job rank", staff_form("staff_jobs.php?action=jobrankedit", "jobrankedit", jrID=jr), {"jrNAME": plant}),
        ("city", staff_form("staff_cities.php?action=editcity", "editcity", city=city), {"name": plant, "desc": plant}),
        ("house", staff_form("staff_houses.php?action=edithouse", "edithouse", house=house), {"name": plant}),
    ]
    if one("select count(*) c from courses")["c"] != "0":
        cr = one("select crID from courses order by crID limit 1")["crID"]
        old = one(f"select crNAME, crDESC from courses where crID={cr}")
        sql(f"update courses set crDESC='{e}' where crID={cr}")
        try:
            cases.append(("course", staff_form("staff_courses.php?action=editcourse", "editcourse", course=cr), {"desc": plant}))
        finally:
            sql(f"update courses set crDESC='{old['crDESC'].replace(chr(39), chr(39) * 2)}' where crID={cr}")
    # a gang name saved the way creategang.php saves it (entities) shows once-decoded, not as &amp;#039;
    sql(f"update gangs set gangNAME='O&#039;Rv{RUN}' where gangID={g}")
    st, b = A.get(f"staff_gangs.php?action=gedit_name&gang={g}"); clean(b, "gang name form")
    cases.append(("gang name", b, {"gangNAME": f"O'Rv{RUN}"}))
    st, b = A.get(f"staff_gangs.php?action=gedit_prefix&gang={g}"); clean(b, "gang prefix form")
    cases.append(("gang prefix", b, {"gangPREF": "a'b"}))
    try:
        for what, page, want in cases:
            bad = [(t, k) for t, k, v in attrs(page) if k.startswith(PROBE)]
            assert not bad, f"{what}: saved text broke out of the attribute: {bad}"
            got = {x["name"]: x["value"] for f in parse_forms(page) for x in f["fields"] if x["name"] in want}
            assert got == want, f"{what}: form shows {got!r}, saved {want!r}"
            checked.append(what)
    finally:
        sql(f"update jobs set jFIRST=0 where jID={jid}")
        sql(f"delete from jobranks where jrJOB={jid}")
        sql(f"delete from jobs where jID={jid}")
        sql(f"delete from cities where cityid={city}")
        sql(f"delete from houses where hID={house}")
        sql(f"delete from gangs where gangID={g}")
        free(P3)
    return "value attributes hold the saved text exactly: " + ", ".join(checked)


# ---------------------------------------------------------------- 4. fallback site address

PROBE_PHP = r"""<?php
require 'global_func.php';
$cases = [
  ['proxy ends TLS, port 80', '', ['SERVER_NAME' => 'game.example', 'SERVER_PORT' => '80', 'HTTP_X_FORWARDED_PROTO' => 'https', 'SCRIPT_NAME' => '/donator.php']],
  ['proxy ends TLS, port 8080', '', ['SERVER_NAME' => 'game.example', 'SERVER_PORT' => '8080', 'HTTP_X_FORWARDED_PROTO' => 'https', 'SCRIPT_NAME' => '/g/donator.php']],
  ['plain http, port 80', '', ['SERVER_NAME' => 'game.example', 'SERVER_PORT' => '80', 'SCRIPT_NAME' => '/donator.php']],
  ['https on 443', '', ['SERVER_NAME' => 'game.example', 'SERVER_PORT' => '443', 'HTTPS' => 'on', 'SCRIPT_NAME' => '/donator.php']],
  ['https on 80', '', ['SERVER_NAME' => 'game.example', 'SERVER_PORT' => '80', 'HTTPS' => 'on', 'SCRIPT_NAME' => '/donator.php']],
  ['http on 8080', '', ['SERVER_NAME' => 'game.example', 'SERVER_PORT' => '8080', 'SCRIPT_NAME' => '/donator.php']],
  ['site_url set', 'https://play.example/game', ['SERVER_NAME' => 'game.example', 'SERVER_PORT' => '80', 'SCRIPT_NAME' => '/donator.php']],
];
foreach ($cases as [$name, $url, $server]) {
  $set = ['site_url' => $url];
  $_SERVER = $server;
  echo $name, '|', implode('://', game_site_address()), "\n";
}
"""
WANT_ADDR = {
    "proxy ends TLS, port 80": "https://game.example",
    "proxy ends TLS, port 8080": "https://game.example/g",
    "plain http, port 80": "http://game.example",
    "https on 443": "https://game.example",
    "https on 80": "https://game.example",
    "http on 8080": "http://game.example:8080",
    "site_url set": "https://play.example/game",
}


@steps("R4: with site_url empty, the fallback address never gets :80 or :443, nor a port behind a proxy")
def _():
    out = subprocess.run(["docker", "compose", "exec", "-T", "-u", "www-data", "-w", "/var/www/html", "web", "php"],
                         input=PROBE_PHP, capture_output=True, text=True, cwd=HERE)
    got = dict(l.split("|", 1) for l in out.stdout.splitlines() if "|" in l)
    assert got == WANT_ADDR, f"addresses {got} (stderr {out.stderr.strip()[:200]})"
    return f"{len(got)} server setups give the expected address"


# ---------------------------------------------------------------- 5. upgrade/site_url.sql

def run_upgrade_file(name):
    """Run upgrade/<name>.sql the way an owner would: the staff upgrader in v2.5, the mysql client in v2."""
    if os.path.exists(os.path.join(SITE, "upgrader.php")):
        st, b = A.submit("upgrader.php", "code=install", hostname="db", username="root", password="rootpass1",
                         database="mccv2", sqlname=name)
        clean(b, f"upgrader {name}")
        return
    text = open(os.path.join(SITE, "upgrade", f"{name}.sql"), encoding="utf-8").read()
    sql(text)


@steps("R5: upgrade/site_url.sql can run twice, and on a game that already has the row")
def _():
    old = one("select conf_value v from settings where conf_name='site_url'")
    assert old, "a fresh install has no site_url row"
    try:
        run_upgrade_file("site_url")
        run_upgrade_file("site_url")
        on_fresh = int(one("select count(*) c from settings where conf_name='site_url'")["c"])
        sql("delete from settings where conf_name='site_url'")
        run_upgrade_file("site_url")
        run_upgrade_file("site_url")
        rows = sql("select conf_value v, data_type t from settings where conf_name='site_url'")
    finally:
        sql("delete from settings where conf_name='site_url'")
        sql(f"insert into settings (conf_name, conf_value, data_type) values ('site_url', '{old['v']}', 'string')")
    assert on_fresh == 1, f"run twice on a fresh install: {on_fresh} site_url rows"
    assert rows == [{"v": "", "t": "string"}], f"run twice on a game without the row: {rows}"
    return "one row after two runs on a fresh install, and after two runs on a game without it"


# ---------------------------------------------------------------- 6. token store size

def tonic():
    effect = 'a:4:{s:4:"stat";s:8:"crystals";s:3:"dir";s:3:"pos";s:8:"inc_type";s:6:"figure";s:10:"inc_amount";i:10;}'
    r = one("select itmid from items where itmname='Rv Tonic'")
    if not r:
        sql("insert into items (itmtype, itmname, itmdesc, itmbuyprice, itmsellprice, itmbuyable, effect1_on, effect1, "
            f"effect2_on, effect2, effect3_on, effect3, weapon, armor) values (1, 'Rv Tonic', 'x', 0, 0, 0, 1, '{effect}', "
            "0, '', 0, '', 0, 0)")
        r = one("select itmid from items where itmname='Rv Tonic'")
    return int(r["itmid"])


@steps("R6: the session keeps at most 100 forms' tokens however many links a player opens")
def _():
    item = tonic()
    free(P1)
    sql(f"delete from inventory where inv_userid={P1}")
    sql("insert into inventory (inv_itemid, inv_userid, inv_qty) values " + ", ".join([f"({item}, {P1}, 1)"] * 150))
    s = Session("rvplay1", player_pw("rvplay1"))
    try:
        st, b = s.get("inventory.php"); clean(b, "inventory")
        uses = links(b, r"itemuse\.php\?ID=")
        n1 = session_forms(s)
        st, b = s.get("inventory.php")
        n2 = session_forms(s)
        c0 = int(U("crystals", P1))
        st, b2 = s.get(links(b, r"itemuse\.php\?ID=")[-1]); clean(b2, "itemuse")
        used = int(U("crystals", P1)) - c0
    finally:
        sql(f"delete from inventory where inv_userid={P1}")
    assert len(uses) == 150, f"{len(uses)} Use links on the inventory"
    assert n1 <= 100 and n2 <= 100, f"150 Use links: the session holds {n1}, then {n2} forms' tokens"
    assert used == 10, f"the newest Use link did not work: crystals +{used}"
    return f"150 Use links on one page: {n1} forms kept, {n2} after a second visit; the newest link works"


# ---------------------------------------------------------------- 7. one token per link

@steps("R7: links opened from one page all work: jail bail and bust, events, mail, contacts, item use, polls")
def _():
    out = []
    free(P1, P2, P3, P4, P5)
    # jail: bail two prisoners, then bust two others, all from one load of the jail page. A bust can fail (the
    # chance is never 100%) and jail the buster, so the buster is let out again between the two, and a bust counts
    # as played when the page says how it went.
    for u in (P2, P3, P4, P5):
        setu("jail=30, level=1", u)
    setu("money=100000", P1)
    st, b = S1.get("jail.php")
    bails = [link(b, rf"jailbail\.php\?ID={u}&") for u in (P2, P3)]
    busts = [link(b, rf"jailbust\.php\?ID={u}&") for u in (P4, P5)]
    for l in bails:
        st, x = S1.get(l); clean(x, "bail")
    assert (U("jail", P2), U("jail", P3)) == ("0", "0"), f"two bail links from one page: the second did nothing: {body(x, 160)}"
    for i, l in enumerate(busts):
        free(P1)
        st, y = S1.get(l); clean(y, "bust")
        assert "You successfully busted" in y or "a guard spotted you" in y, \
            f"two bust links from one page: bust {i + 1} was not played: {body(y, 160)}"
    out.append("jail")
    free(P1, P2, P3, P4, P5)
    # events
    for i in (1, 2):
        sql(f"insert into events (evUSER, evTIME, evREAD, evTEXT) values ({P1}, unix_timestamp(), 0, 'rv event {i}')")
    st, b = S1.get("events.php")
    dels = links(b, r"events\.php\?delete=")[:2]
    for l in dels:
        S1.get(l)
    left = int(one(f"select count(*) c from events where evUSER={P1} and evTEXT like 'rv event %'")["c"])
    assert len(dels) == 2 and left == 0, f"two delete links from one page: {left} of 2 events left"
    out.append("events")
    # mail
    for i in (1, 2):
        sql(f"insert into mail (mail_read, mail_from, mail_to, mail_time, mail_subject, mail_text) values "
            f"(0, {P2}, {P1}, unix_timestamp(), 'rv', 'rv mail {i}')")
    st, b = S1.get("mailbox.php")
    dels = links(b, r"mailbox\.php\?action=delete&(?:amp;)?ID=")[:2]
    for l in dels:
        S1.get(l)
    left = int(one(f"select count(*) c from mail where mail_to={P1} and mail_text like 'rv mail %'")["c"])
    assert len(dels) == 2 and left == 0, f"two delete links from one page: {left} of 2 mails left"
    out.append("mail")
    # contacts
    sql(f"delete from contactlist where cl_ADDER={P1}")
    sql(f"insert into contactlist (cl_ADDER, cl_ADDED) values ({P1}, {P2}), ({P1}, {P3})")
    st, b = S1.get("contactlist.php")
    dels = links(b, r"contactlist\.php\?action=remove")
    for l in dels:
        S1.get(l)
    left = int(one(f"select count(*) c from contactlist where cl_ADDER={P1}")["c"])
    assert len(dels) == 2 and left == 0, f"two remove links from one page: {left} of 2 contacts left"
    out.append("contacts")
    # item use
    item = tonic()
    sql(f"delete from inventory where inv_userid={P1}")
    sql(f"insert into inventory (inv_itemid, inv_userid, inv_qty) values ({item}, {P1}, 1), ({item}, {P1}, 1)")
    c0 = int(U("crystals", P1))
    st, b = S1.get("inventory.php")
    uses = links(b, r"itemuse\.php\?ID=")
    for l in uses:
        S1.get(l)
    gained = int(U("crystals", P1)) - c0
    sql(f"delete from inventory where inv_userid={P1}")
    assert len(uses) == 2 and gained == 20, f"two Use links from one page: crystals +{gained}"
    out.append("item use")
    # two polls on one page
    sql("delete from polls where question like 'Rv poll%'")
    sql("insert into polls (active, question, choice1, choice2) values ('1', 'Rv poll A', 'a', 'b'), ('1', 'Rv poll B', 'a', 'b')")
    pa, pb = (one(f"select id from polls where question='Rv poll {x}'")["id"] for x in "AB")
    setu("voted=''", P1)
    st, b = S1.get("polling.php")
    forms = {x["value"]: f for f in parse_forms(b) for x in f["fields"] if x["name"] == "poll"}
    post_form(S1, "polling.php", forms[pa], choice=1)
    post_form(S1, "polling.php", forms[pb], choice=2)
    votes = [one(f"select votes from polls where id={p}")["votes"] for p in (pa, pb)]
    sql("delete from polls where question like 'Rv poll%'")
    assert votes == ["1", "1"], f"two poll forms from one page: votes {votes}"
    out.append("polls")
    return "second link from the same page works: " + ", ".join(out)


@steps("R7: staff links opened from one page all work: forum post delete and cron failure flags")
def _():
    out = []
    # forum: a topic with three posts; delete the second and third from one load of the topic
    st, b = A.submit("staff_forums.php?action=addforum", "addforum", name=f"Rv forum {RUN}", desc="checks", auth="public")
    fid = int(one(f"select ff_id from forum_forums where ff_name='Rv forum {RUN}'")["ff_id"])
    st, b = A.get(f"forums.php?viewforum={fid}")
    st, b = A.submit(link(b, r"forums\.php\?act=newtopicform"), "act=newtopic", ft_name=f"rv{RUN}", ft_desc="x", fp_text="one")
    t = int(one(f"select ft_id from forum_topics where ft_name='rv{RUN}'")["ft_id"])
    for text in ("two", "three"):
        A.submit(f"forums.php?viewtopic={t}", "reply", fp_text=text)
    st, b = A.get(f"forums.php?viewtopic={t}")
    dels = links(b, r"forums\.php\?act=delepost&(?:amp;)?post=")
    for l in dels:
        st, x = A.get(l); clean(x, "delepost")
    left = int(one(f"select count(*) c from forum_posts where fp_topic_id={t}")["c"])
    assert len(dels) == 2 and left == 1, f"two delete links from one page: {left} of 3 posts left ({len(dels)} links)"
    out.append("forum post delete")
    # cron failures
    sql("delete from logs_cron_fails where cron='rv-test'")
    sql("insert into logs_cron_fails (cron, method, message, handled) values ('rv-test', 'a', 'one', 0), ('rv-test', 'b', 'two', 0)")
    st, b = A.get("staff_logs.php?action=cron-fails")
    flags = links(b, r"staff_logs\.php\?action=cron-fails&(?:amp;)?page=\d+&(?:amp;)?id=")
    ids = [r["id"] for r in sql("select id from logs_cron_fails where cron='rv-test'")]
    mine = [l for l in flags if re.search(r"[?&]id=(\d+)", l).group(1) in ids]
    for l in mine:
        A.get(l)
    handled = int(one("select count(*) c from logs_cron_fails where cron='rv-test' and handled=1")["c"])
    sql("delete from logs_cron_fails where cron='rv-test'")
    assert len(mine) == 2 and handled == 2, f"two flag links from one page: {handled} of 2 flagged"
    out.append("cron failure flags")
    return "second link from the same page works: " + ", ".join(out)


# ---------------------------------------------------------------- 8. gang war declarations

@steps("R8: a gang can't declare war twice on the same gang, either way round, even all at once")
def _():
    free(P1, P3)
    g1, g2 = gang_for(P1, f"RvWarA{RUN}"), gang_for(P3, f"RvWarB{RUN}")

    def wars():
        return int(one(f"select count(*) c from gangwars where (warDECLARER={g1} and warDECLARED={g2}) "
                       f"or (warDECLARER={g2} and warDECLARED={g1})")["c"])
    try:
        for _ in range(2):
            post_form(S1, "yourgang.php", form_on(S1, "yourgang.php?action=staff&act2=declare", "act2=declare"), gang=g2)
        twice = wars()
        post_form(S3, "yourgang.php", form_on(S3, "yourgang.php?action=staff&act2=declare", "act2=declare"), gang=g1)
        back = wars()
        sql(f"delete from gangwars where warDECLARER in ({g1},{g2}) or warDECLARED in ({g1},{g2})")
        sessions = [Session("rvplay1", player_pw("rvplay1")) for _ in range(N)]
        forms = [form_on(s, "yourgang.php?action=staff&act2=declare", "act2=declare") for s in sessions]
        fire([lambda s=s, f=f: post_form(s, "yourgang.php", f, gang=g2) for s, f in zip(sessions, forms)])
        burst = wars()
    finally:
        sql(f"delete from gangwars where warDECLARER in ({g1},{g2}) or warDECLARED in ({g1},{g2})")
        sql(f"delete from gangs where gangID in ({g1},{g2})")
        free(P1, P3)
    assert twice == 1, f"declared twice: {twice} wars"
    assert back == 1, f"the other gang declared back: {back} wars"
    assert burst == 1, f"{N} declarations at once: {burst} wars"
    return f"twice: 1 war; declared back: 1 war; {N} at once: 1 war"


# ---------------------------------------------------------------- 9. mail and notepad tokens

@steps("R9: sending mail and saving the notepad need their forms' tokens")
def _():
    free(P1)
    m0 = int(one(f"select count(*) c from mail where mail_to={P2}")["c"])
    S1.post("mailbox.php?action=send", {"user2": "rvplay2", "subject": "rv", "message": "forged mail"})
    m1 = int(one(f"select count(*) c from mail where mail_to={P2}")["c"])
    st, b = S1.submit("mailbox.php?action=compose", "action=send", user2="rvplay2", subject="rv", message="real mail")
    clean(b, "send")
    m2 = int(one(f"select count(*) c from mail where mail_to={P2}")["c"])
    setu("user_notepad='rv notes'", P1)
    S1.post("index.php", {"pn_update": "forged notes"})
    n1 = U("user_notepad", P1)
    st, b = S1.submit("index.php", "index.php", pn_update="real notes")
    clean(b, "notepad")
    n2 = U("user_notepad", P1)
    assert m1 == m0, "mail sent without a token"
    assert m2 == m0 + 1, f"the compose form did not send: {body(b, 160)}"
    assert n1 == "rv notes", "notepad saved without a token"
    assert n2 == "real notes", f"the notepad form did not save: {n2!r}"
    return "tokenless mail and notepad posts refused; both forms work"


# ---------------------------------------------------------------- 10. lost fight EXP

@steps("R10: losing a fight takes EXP from the current value, so EXP gained meanwhile is kept")
def _():
    free(P1, P2)
    setu("level=10, exp=500", P1)
    setu("level=10", P2)
    try:
        lost = lose_fight(S1, P1, P2, WEAPON)
        cont = next(f for f in parse_forms(lost) if "attacklost.php" in f["action"])
        # the loss reads EXP 500 at page start; 1000 EXP lands before it writes
        under_lock([lambda: post_form(S1, "attack.php", cont)],
                   then=f"UPDATE users SET exp = exp + 1000 WHERE userid = {P1};")
        got = float(U("exp", P1))
    finally:
        free(P1, P2)
        setu("level=1, exp=0", P1)
        setu("level=1", P2)
    loss = abs((10 - 10) ^ 3)
    assert got == 500 - loss + 1000, f"EXP 500, lost {loss}, gained 1000 meanwhile: ended at {got}"
    return f"EXP 500, lost {loss} and gained 1000 at the same moment: {got:g}"


# ---------------------------------------------------------------- 11. attack turns from another session

def attack_warnings():
    if not os.path.exists(LOG):
        return []
    return [l for l in open(LOG, encoding="utf-8", errors="replace")
            if "Undefined array key" in l and ("attackdmg" in l or "attacklog" in l)]


@steps("R11: a turn from a second session mid-fight logs no PHP warnings")
def _():
    w0 = len(attack_warnings())
    free(P1, P3)
    arm(P1, WEAPON)
    sql(f"update users set maxhp=100000, hp=100000, equip_primary=0, equip_secondary=0 where userid={P3}")
    try:
        # a second session opens the fight page before the fight starts, as with two tabs or turns sent at once.
        # (Any other page ends a fight for running away, so the second session must go straight to its turn.)
        other = Session("rvplay1", player_pw("rvplay1"))
        st, b = other.get(f"attack.php?ID={P3}")
        later = link(b, r"attack\.php\?nextstep=")
        st, b = S1.get(f"attack.php?ID={P3}")
        st, b = S1.get(link(b, r"attack\.php\?nextstep="))
        clean(b, "first turn")
        assert U("attacking", P1) == str(P3), f"fight did not start: {body(b, 200)}"
        # the fight is under way in the first session; the second plays a turn of it without the running totals
        st, b = other.get(later)
        clean(b, "turn from the second session")
        assert "hit" in b or "missed" in b, f"the second session's turn was not played: {body(b, 200)}"
        for _ in range(2):
            st, b = other.get(link(b, r"attack\.php\?nextstep="))
            clean(b, "turn from the second session")
    finally:
        sql(f"update users set maxhp=100, hp=100 where userid={P3}")
        free(P1, P3)
    new = attack_warnings()[w0:]
    assert not new, f"{len(new)} warnings: {new[0].strip()[:200]}"
    return "three turns from a second session that opened the fight page before the fight began, no warnings"


@steps("R11: the attack races and fights in the earlier checks left no attackdmg or attacklog warnings")
def _():
    if not os.path.exists(LOG):
        return "no PHP errors or warnings logged at all"
    w = attack_warnings()
    assert not w, f"{len(w)} warnings, first: {w[0].strip()[:200]}"
    return "php_errors.log has none"


# ---------------------------------------------------------------- 12. votes in two polls at once

@steps("R12: votes in two different polls at the same moment both count")
def _():
    free(P1)
    sql("delete from polls where question like 'Rv race%'")
    sql("insert into polls (active, question, choice1, choice2) values ('1', 'Rv race A', 'a', 'b'), ('1', 'Rv race B', 'a', 'b')")
    pa, pb = (one(f"select id from polls where question='Rv race {x}'")["id"] for x in "AB")
    setu("voted=''", P1)
    sa, sb = Session("rvplay1", player_pw("rvplay1")), Session("rvplay1", player_pw("rvplay1"))
    fa, fb = form_on(sa, "polling.php", "polling.php", poll=pa), form_on(sb, "polling.php", "polling.php", poll=pb)
    out = under_lock([lambda: post_form(sa, "polling.php", fa, choice=1), lambda: post_form(sb, "polling.php", fb, choice=2)])
    votes = [one(f"select votes from polls where id={p}")["votes"] for p in (pa, pb)]
    sql("delete from polls where question like 'Rv race%'")
    refused = [body(r[1], 80) for r in out if "already voted" in r[1]]
    assert votes == ["1", "1"] and not refused, f"votes {votes}; refused: {refused}"
    return "both votes counted"


# ---------------------------------------------------------------- 13. slots token

@steps("R13: a slots bet needs the bet form's token, and the play-again form carries one")
def _():
    free(P1)
    setu("money=100, level=1", P1)
    st, b = S1.get("slotsmachine.php?tresde=771")
    f = next(f for f in parse_forms(b) if "slotsmachine.php" in f["action"])
    data = {x["name"]: x["value"] for x in f["fields"] if x["name"] != "verf"}
    st, b = S1.post(html.unescape(f["action"]), dict(data, bet=100))
    clean(b, "slots without a token")
    assert U("money", P1) == "100", f"bet without a token was played: money 100 -> {U('money', P1)}"
    st, b = post_form(S1, "slotsmachine.php", form_on(S1, "slotsmachine.php?tresde=772", "slotsmachine.php"), bet=1)
    clean(b, "slots with the form")
    m = int(U("money", P1))
    assert m in (99, 102, 113), f"the bet form did not play: money 100 -> {m}: {body(b, 200)}"
    again = [f for f in parse_forms(b) if "slotsmachine.php" in f["action"]]
    assert again and any(x["name"] == "verf" and x["value"] for x in again[0]["fields"]), \
        "the play-again form has no token"
    st, b = post_form(S1, "slotsmachine.php", again[0])
    clean(b, "slots play again")
    assert int(U("money", P1)) != m, f"the play-again form did not play: money stayed {m}: {body(b, 200)}"
    return f"tokenless bet refused; the bet form and the play-again form both played (money 100 -> {U('money', P1)})"


# ---------------------------------------------------------------- 14. upgrade/login_attempts.sql

@steps("R14: upgrade/login_attempts.sql can run twice, and on a game without the table")
def _():
    names = re.findall(r"SELECT '(\w+)'", open(os.path.join(SITE, "upgrade", "login_attempts.sql"), encoding="utf-8").read())
    if not names:
        names = re.findall(r"\('(\w+)', '[^']*', '\w+'\)", open(os.path.join(SITE, "upgrade", "login_attempts.sql"),
                                                              encoding="utf-8").read())
    assert len(names) >= 2, f"settings rows not found in the file: {names}"
    inlist = ", ".join(f"'{n}'" for n in names)
    old = sql(f"select conf_name n, conf_value v, data_type t from settings where conf_name in ({inlist})")
    assert len(old) == len(names), f"a fresh install has {len(old)} of {names}"

    def counts():
        return {n: int(one(f"select count(*) c from settings where conf_name='{n}'")["c"]) for n in names}
    try:
        run_upgrade_file("login_attempts")
        run_upgrade_file("login_attempts")
        on_fresh = counts()
        sql(f"delete from settings where conf_name in ({inlist})")
        sql("drop table if exists login_attempts")
        run_upgrade_file("login_attempts")
        run_upgrade_file("login_attempts")
        on_old = counts()
        table = one("select count(*) c from information_schema.tables where table_schema=database() "
                    "and table_name='login_attempts'")["c"]
    finally:
        sql(f"delete from settings where conf_name in ({inlist})")
        for r in old:
            sql(f"insert into settings (conf_name, conf_value, data_type) values ('{r['n']}', '{r['v']}', '{r['t']}')")
        sql("create table if not exists login_attempts (id int(11) NOT NULL AUTO_INCREMENT, ip varchar(45) NOT NULL "
            "DEFAULT '', login_name varchar(255) NOT NULL DEFAULT '', attempt_time int(11) NOT NULL DEFAULT 0, "
            "PRIMARY KEY (id), KEY ip_time (ip, attempt_time), KEY login_time (login_name(191), attempt_time)) "
            "ENGINE=MyISAM")
    want = {n: 1 for n in names}
    assert on_fresh == want, f"run twice on a fresh install: {on_fresh}"
    assert on_old == want and table == "1", f"run twice on a game without it: {on_old}, table {table}"
    return f"one row each of {', '.join(names)} and one table, after two runs on a fresh install and on a game without them"


steps.done()
