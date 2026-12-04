#!/usr/bin/env python3
"""Security regression checks for the second audit's staff group (docs/security-fixes/audit2-staff.md):
the crime formula and crime balances, the administrator guard, staff SQL injection, staff form escaping,
the cron-failure and staff-notes tokens, the log-in throttle and visitor address, Basic Settings keys,
deleted players' roles, the installer's SQL file name (v2.5) and redirects.
Each step names both audits' ids (v2 A-ids / v2.5 B-ids).

Every probe is harmless: rows and accounts the steps make themselves, a formula that would only echo text,
and requests that must be refused. Run after verify_seed.py. Writes out/verify-sec2_staff.json."""
import html, os, re, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcclib
from mcclib import (Session, ENV, HERE, sql, one, Steps, Skip, clean, body, U, setu, parse_forms, post_form,
                    make_player, player_pw, web)

steps = Steps("sec2_staff")
RUNDIR = getattr(mcclib, "RUN", HERE)
SITE = os.path.join(RUNDIR, "site")
LOG = os.path.join(RUNDIR, "logs", "php_errors.log")
GAME = "v2.5" if os.path.isdir(os.path.join(HERE, "..", "sql")) else "v2"
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
RUN = str(int(time.time()))[-5:]
ADMIN_ROLE = int(one("select id from staff_roles where administrator=1 order by id limit 1")["id"])
MARK = "s2x" + RUN  # a harmless tag: if it shows up unescaped, the page printed staff text raw

# A member of staff with the lesser permissions these fixes are about, but not administrator
PERMS = ["manage_crimes", "manage_roles", "manage_users", "manage_punishments", "manage_jobs", "manage_courses",
         "manage_items", "manage_forums", "view_logs"]
sql("delete from users_roles where staff_role in (select id from (select id from staff_roles where name='S2 Lesser Staff') x)")
sql("delete from staff_roles where name='S2 Lesser Staff'")
sql(f"insert into staff_roles (name, {', '.join(PERMS)}) values ('S2 Lesser Staff', {', '.join('1' for _ in PERMS)})")
LESSER = int(one("select id from staff_roles where name='S2 Lesser Staff'")["id"])
SID = make_player(A, "s2staff", player_pw("s2staff"), money=1000, crystals=10)
sql(f"delete from users_roles where userid={SID}")
sql(f"insert into users_roles (userid, staff_role) values ({SID}, {LESSER})")
SS = Session("s2staff", player_pw("s2staff"))
PID = make_player(A, "s2player", player_pw("s2player"), money=1000, crystals=10)
sql(f"delete from users_roles where userid={PID}")


def admin2():
    """A second administrator account to aim at (user 1 is never put at risk)."""
    uid = make_player(A, "s2admin", player_pw("s2admin"), money=777, crystals=7)
    sql(f"update users set fedjail=0, force_logout=0, money=777 where userid={uid}")
    if not one(f"select userid from users_roles where userid={uid} and staff_role={ADMIN_ROLE}"):
        sql(f"insert into users_roles (userid, staff_role) values ({uid}, {ADMIN_ROLE})")
    return uid


AID2 = admin2()


def free(uid):
    sql(f"update users set jail=0, hospital=0, fedjail=0, location=1, verified=1, brave=maxbrave where userid={uid}")


def page_form(page_html, action):
    f = next((f for f in parse_forms(page_html) if action in f["action"]), None)
    assert f, f"no form with action ~ {action}: {body(page_html, 200)}"
    return f


def log_size():
    try:
        return os.path.getsize(LOG)
    except OSError:
        return 0


def log_since(pos):
    try:
        with open(LOG, "rb") as f:
            f.seek(pos)
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def fire_all(reqs):
    """Run the callables at the same moment (one thread each); returns their results in order."""
    gate, out = threading.Barrier(len(reqs)), [None] * len(reqs)

    def run(i, fn):
        gate.wait()
        try:
            out[i] = fn()
        except Exception as e:  # noqa: BLE001
            out[i] = e
    ts = [threading.Thread(target=run, args=(i, fn)) for i, fn in enumerate(reqs)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return out


def make_crime(name, formula, brave=1, money=10, xp=1):
    g = one("select cgID from crimegroups order by cgID limit 1")
    if not g:
        sql("insert into crimegroups (cgNAME, cgORDER) values ('S2 Group', 1)")
        g = one("select cgID from crimegroups order by cgID limit 1")
    e = formula.replace("\\", "\\\\").replace("'", "\\'")
    sql(f"delete from crimes where crimeNAME='{name}'")
    sql("insert into crimes (crimeNAME, crimeBRAVE, crimePERCFORM, crimeSUCCESSMUNY, crimeSUCCESSCRYS, crimeSUCCESSITEM, "
        "crimeGROUP, crimeITEXT, crimeSTEXT, crimeFTEXT, crimeJTEXT, crimeJAILTIME, crimeJREASON, crimeXP) values "
        f"('{name}', {brave}, '{e}', {money}, 1, 0, {g['cgID']}, 'You try.', 'You got {{money}}.', 'You failed.', "
        f"'Caught.', 1, 'Crime', {xp})")
    return int(one(f"select crimeID from crimes where crimeNAME='{name}'")["crimeID"])


def crime_link(s, cid):
    st, b = s.get("criminal.php")
    m = re.search(r"docrime\.php\?c=" + str(cid) + r"&(?:amp;)?verf=([0-9a-f]+)", b)
    assert m, f"no link to crime {cid} on criminal.php: {body(b, 200)}"
    return f"docrime.php?c={cid}&verf={m.group(1)}"


# ---------------------------------------------------------------- A10 / B5: the crime formula

@steps("A10 / B5: staff_crimes.php refuses a success formula that is not plain arithmetic, on create and on edit")
def _():
    bad = "0;echo 'S2'.'X'"
    good_name, bad_name = f"S2good{RUN}", f"S2bad{RUN}"
    g = one("select cgID from crimegroups order by cgID limit 1")["cgID"]
    fields = dict(brave=1, money=1, crys=1, group=g, itext="a", stext="b", ftext="c", jtext="d", jailtime=1,
                  jailreason="Crime", crimexp=1)
    st, b = SS.submit("staff_crimes.php?action=newcrime", "newcrimesub", name=bad_name, percform=bad, **fields)
    clean(b, "new crime (bad formula)")
    assert not one(f"select crimeID from crimes where crimeNAME='{bad_name}'"), f"saved a formula with code in it: {body(b)}"
    st, b = SS.submit("staff_crimes.php?action=newcrime", "newcrimesub", name=good_name,
                      percform="((WILL*0.8)/2.5)+(LEVEL/4)", **fields)
    clean(b, "new crime (stock formula)")
    cid = one(f"select crimeID from crimes where crimeNAME='{good_name}'")
    assert cid, f"the stock formula was refused: {body(b)}"
    cid = cid["crimeID"]
    st, b = SS.submit("staff_crimes.php?action=editcrime", "editcrimeform", crime=cid)
    clean(b, "edit crime form")
    st, b = post_form(SS, "staff_crimes.php?action=editcrimeform", page_form(b, "editcrimesub"), crimePERCFORM=bad)
    clean(b, "edit crime (bad formula)")
    f = one(f"select crimePERCFORM from crimes where crimeID={cid}")["crimePERCFORM"]
    assert f == "((WILL*0.8)/2.5)+(LEVEL/4)", f"edit saved {f!r}: {body(b)}"
    st, b = SS.submit("staff_crimes.php?action=editcrime", "editcrimeform", crime=cid)
    st, b = post_form(SS, "staff_crimes.php?action=editcrimeform", page_form(b, "editcrimesub"), crimePERCFORM="LEVEL*2+5")
    clean(b, "edit crime (good formula)")
    f = one(f"select crimePERCFORM from crimes where crimeID={cid}")["crimePERCFORM"]
    sql(f"delete from crimes where crimeID={cid}")
    assert f == "LEVEL*2+5", f"a plain formula was not saved on edit: {f!r}: {body(b)}"
    return "create and edit refuse a formula with code in it; the stock formula and plain arithmetic save"


@steps("A10 / B5: a stored formula with code in it is never run when a player does the crime (0%, logged)")
def _():
    cid = make_crime(f"S2code{RUN}", "0;echo 'S2'.'RUN'.(6*7)")
    free(PID)
    setu("money=1000, brave=5, maxbrave=5", PID)
    sp = Session("s2player", player_pw("s2player"))
    pos = log_size()
    st, b = sp.get(crime_link(sp, cid))
    logged = log_since(pos)
    m = int(U("money", PID))
    sql(f"delete from crimes where crimeID={cid}")
    assert "S2RUN42" not in b, "the formula ran as PHP code"
    clean(b, "docrime")
    assert m == 1000, f"money changed to {m}: the crime should count as 0%"
    assert "not plain arithmetic" in logged, f"nothing logged: {logged[-300:]!r}"
    return "the formula's code did not run, the crime counted as 0%, and the php error log names the crime"


@steps("A10 / B5: the stock formula gives the same numbers as the old eval() did")
def _():
    probe = os.path.join(SITE, "s2_formula_probe.php")
    open(probe, "w").write("""<?php
declare(strict_types=1);
require __DIR__ . '/lib/crime_formula.php';
$f = '((WILL*0.8)/2.5)+(LEVEL/4)';
$bad = 0; $n = 0;
foreach ([[1, 0, 0, 100, 10], [7, 120, 55, 83, 12.5], [50, 9999, 123456, 0, 0], [3, 5, 7, 250, 99.5], [120, 1, 1, 17, 3]] as [$l, $c, $e, $w, $i]) {
    $mine = crime_formula_rate($f, ['level' => $l, 'crimexp' => $c, 'exp' => $e, 'will' => $w, 'IQ' => $i]);
    $old = eval('return ' . str_replace(['LEVEL', 'CRIMEXP', 'EXP', 'WILL', 'IQ'], [$l, $c, $e, $w, $i], $f) . ';');
    $n++;
    if ($mine === null || abs($mine - $old) > 1e-9) { $bad++; echo "differs: $mine vs $old\\n"; }
}
echo "checked=$n bad=$bad\\n";
""")
    try:
        rc, out = web("php s2_formula_probe.php")
    finally:
        os.remove(probe)
    assert rc == 0 and "checked=5 bad=0" in out, out[-400:]
    return out.strip().splitlines()[-1] + " (the probe ran eval() itself, in the test container only, to compare)"


# ---------------------------------------------------------------- A6: crime balances

@steps("A6: parallel crimes can't spend the same brave twice")
def _():
    cid = make_crime(f"S2brave{RUN}", "100", brave=1, money=10, xp=1)
    free(PID)
    setu("money=0, brave=2, maxbrave=2, crimexp=0", PID)
    sessions = [Session("s2player", player_pw("s2player")) for _ in range(8)]
    links = [crime_link(s, cid) for s in sessions]
    fire_all([lambda s=s, l=l: s.get(l) for s, l in zip(sessions, links)])
    brave, xp, money = int(U("brave", PID)), int(U("crimexp", PID)), int(U("money", PID))
    sql(f"delete from crimes where crimeID={cid}")
    assert xp <= 2 and brave >= 0, f"8 parallel crimes with 2 brave: {xp} succeeded, brave now {brave}"
    assert money == 10 * xp, f"money {money} for {xp} successful crimes worth 10 each"
    return f"2 brave paid for {xp} crimes (brave now {brave}, money {money})"


@steps("A6: crimes in flight don't undo a money transfer made at the same time")
def _():
    cid = make_crime(f"S2lost{RUN}", "100", brave=1, money=10, xp=1)
    out = []
    try:
        for trial in range(4):
            free(PID)
            setu("money=1000, brave=50, maxbrave=50, crimexp=0", PID)
            a0 = int(U("money", 1))
            sender = Session("s2player", player_pw("s2player"))
            f = page_form(sender.get("sendcash.php?ID=1")[1], "sendcash")
            crooks = [Session("s2player", player_pw("s2player")) for _ in range(4)]
            links = [crime_link(s, cid) for s in crooks]
            reqs = [lambda: post_form(sender, "sendcash.php?ID=1", f, money=1000)]
            reqs += [lambda s=s, l=l: s.get(l) for s, l in zip(crooks, links)]
            fire_all(reqs)
            m, a1, xp = int(U("money", PID)), int(U("money", 1)), int(U("crimexp", PID))
            sent = a1 - a0
            out.append(f"sent {sent}, kept {m}, crimes {xp}")
            assert m + sent == 1000 + 10 * xp, f"trial {trial}: {out[-1]}: money was made (or lost)"
    finally:
        sql(f"delete from crimes where crimeID={cid}")
    return "; ".join(out)


# ---------------------------------------------------------------- A11 / B15, A18 / B4: the administrator guard

@steps("A11 / B15: a manage_roles member who isn't an administrator can't create, edit, remove, grant or revoke an administrator role")
def _():
    name = f"S2Adm{RUN}"
    st, b = SS.submit("staff_roles.php?action=add", "action=add", name=name, administrator="1", submit=("submit", ""))
    clean(b, "add role")
    made = one(f"select id from staff_roles where name='{name}'")
    if made:
        sql(f"delete from staff_roles where id={made['id']}")
    assert not made, "created a role with the administrator permission"
    st, b = SS.submit(f"staff_roles.php?action=edit&id={ADMIN_ROLE}", "action=edit", name=f"S2Renamed{RUN}",
                      submit=("submit", ""))
    r = one(f"select name, administrator from staff_roles where id={ADMIN_ROLE}")
    assert r["administrator"] == "1" and r["name"] != f"S2Renamed{RUN}", f"edited the administrator role: {r}"
    st, b = SS.submit("staff_roles.php?action=grant", "action=grant", user=SID, role=ADMIN_ROLE, submit=("submit", ""))
    got = one(f"select userid from users_roles where userid={SID} and staff_role={ADMIN_ROLE}")
    if got:
        sql(f"delete from users_roles where userid={SID} and staff_role={ADMIN_ROLE}")
    assert not got, "granted itself the administrator role"
    st, b = SS.submit("staff_roles.php?action=revoke", "action=revoke", user=AID2, role=ADMIN_ROLE, submit=("submit", ""))
    assert one(f"select userid from users_roles where userid={AID2} and staff_role={ADMIN_ROLE}"), \
        "revoked an administrator's role"
    st, b = SS.submit(f"staff_roles.php?action=remove&id={ADMIN_ROLE}", "action=remove", confirm="1",
                      submit=("submit", ""))
    assert one(f"select id from staff_roles where id={ADMIN_ROLE}"), "removed the administrator role"
    admin2()
    return "create, edit, grant, revoke and remove of the administrator role all refused"


@steps("A11 / B15: a manage_roles member still manages ordinary roles, and editing a role saves")
def _():
    name, renamed = f"S2Helper{RUN}", f"S2Helped{RUN}"
    st, b = SS.submit("staff_roles.php?action=add", "action=add", name=name, manage_polls="1", submit=("submit", ""))
    clean(b, "add role")
    r = one(f"select id, manage_polls, administrator from staff_roles where name='{name}'")
    assert r and r["manage_polls"] == "1" and r["administrator"] == "0", f"ordinary role not made: {body(b)}"
    rid = r["id"]
    try:
        st, b = SS.submit(f"staff_roles.php?action=edit&id={rid}", "action=edit", name=renamed, submit=("submit", ""))
        clean(b, "edit role")
        assert one(f"select id from staff_roles where id={rid} and name='{renamed}'"), f"edit did not save: {body(b)}"
        st, b = SS.submit("staff_roles.php?action=grant", "action=grant", user=PID, role=rid, submit=("submit", ""))
        assert one(f"select userid from users_roles where userid={PID} and staff_role={rid}"), f"grant failed: {body(b)}"
        st, b = SS.submit("staff_roles.php?action=revoke", "action=revoke", user=PID, role=rid, submit=("submit", ""))
        assert not one(f"select userid from users_roles where userid={PID} and staff_role={rid}"), f"revoke failed: {body(b)}"
        st, b = A.submit("staff_roles.php?action=grant", "action=grant", user=PID, role=ADMIN_ROLE, submit=("submit", ""))
        assert one(f"select userid from users_roles where userid={PID} and staff_role={ADMIN_ROLE}"), \
            f"an administrator could not grant the administrator role: {body(b)}"
    finally:
        sql(f"delete from users_roles where userid={PID}")
        sql(f"delete from staff_roles where id={rid}")
    return "add, edit (rename), grant and revoke of an ordinary role work; an administrator still grants the administrator role"


@steps("A18 / B4: mass jail from the IP search skips administrators")
def _():
    aid = admin2()
    free(PID)
    try:
        st, b = SS.submit("staff_punit.php?action=ipform", "ipsub", ip="127.0.0.1")
        clean(b, "ip search")
        st, b = post_form(SS, "staff_punit.php?action=ipsub", page_form(b, "massjailip"), ids=f"{aid},{PID}", days=1,
                          reason="S2 test")
        clean(b, "mass jail")
        jailed = {u: one(f"select fedjail from users where userid={u}")["fedjail"] for u in (aid, PID)}
        assert jailed[aid] == "0", f"administrator fed-jailed: {jailed}: {body(b)}"
        assert jailed[PID] == "1", f"the player was not jailed (the feature broke): {jailed}: {body(b)}"
    finally:
        sql(f"update users set fedjail=0 where userid in ({aid}, {PID})")
        sql(f"delete from fedjail where fed_userid in ({aid}, {PID})")
    return f"ids {aid} (administrator) and {PID} (player): only the player was jailed"


@steps("A18 / B15: a manage_users member who isn't an administrator can't edit, delete, log out or change notes on an administrator")
def _():
    aid = admin2()
    st, b = SS.submit("staff_users.php?action=edituser", "edituserform", user=aid)
    assert not any("editusersub" in f["action"] for f in parse_forms(b)), "edit form shown for an administrator"
    # forge the second step with a token from a player's edit form
    st, b = SS.submit("staff_users.php?action=edituser", "edituserform", user=PID)
    st, b = post_form(SS, "staff_users.php?action=edituserform", page_form(b, "editusersub"), userid=aid,
                      username="s2admin", login_name="s2admin", money=1)
    assert U("money", aid) == "777", f"administrator's money edited to {U('money', aid)}"
    st, b = SS.submit("staff_users.php?action=forcelogout", "forcelogout", userid=aid)
    assert U("force_logout", aid) == "0", "administrator forced to log out"
    st, b = SS.submit("staff_users.php?action=deluser", "step=2", user=aid)
    assert not any("step=3" in f["action"] for f in parse_forms(b)), "delete confirmation shown for an administrator"
    st, b = SS.submit("staff_users.php?action=deluser", "step=2", user=PID)
    st, b = post_form(SS, "staff_users.php?action=deluser&step=2", page_form(b, "step=3"), userid=aid, yesorno="Yes")
    assert one(f"select userid from users where userid={aid}"), "administrator deleted"
    st, b = SS.get(f"viewuser.php?u={PID}")
    st, b = post_form(SS, f"viewuser.php?u={PID}", page_form(b, "staffnotes.php"), ID=aid, staffnotes="S2 note")
    assert "S2 note" not in (U("staffnotes", aid) or ""), "administrator's staff notes changed"
    # an administrator still can (force logout is harmless to undo)
    st, b = A.submit("staff_users.php?action=forcelogout", "forcelogout", userid=aid)
    ok = U("force_logout", aid) == "1"
    sql(f"update users set force_logout=0 where userid={aid}")
    assert ok, f"an administrator could not force another administrator to log out: {body(b)}"
    return "edit (form and forged save), force logout, delete (form and forged confirm) and staff notes refused; an administrator still can"


# ---------------------------------------------------------------- A12 / B9 / B19: staff SQL injection

@steps("A12 / B9: the job of a job rank is only ever a number (staff_jobs.php)")
def _():
    jid = one("select jID from jobs order by jID limit 1")
    if not jid:
        raise Skip("no job to attach a rank to")
    jid = jid["jID"]
    name = f"S2rank{RUN}"
    st, b = SS.submit("staff_jobs.php?action=newjobrank", "newjobrank", jrNAME=name, jrJOB=f"({jid})", jrPAY=10)
    clean(b, "new job rank")
    made = one(f"select jrID from jobranks where jrNAME='{name}'")
    if made:
        sql(f"delete from jobranks where jrID={made['jrID']}")
    assert not made, "an SQL expression in jrJOB reached the query"
    st, b = SS.submit("staff_jobs.php?action=newjobrank", "newjobrank", jrNAME=name, jrJOB=jid, jrPAY=10)
    made = one(f"select jrID from jobranks where jrNAME='{name}'")
    if made:
        sql(f"delete from jobranks where jrID={made['jrID']}")
    assert made, f"a plain job id was refused: {body(b)}"
    return "jrJOB '(id)' refused, a plain id still makes the rank"


@steps("A12: the course id in Edit Course is only ever a number (staff_courses.php)")
def _():
    c = one("select crID, crNAME from courses order by crID limit 1")
    if not c:
        raise Skip("no course")
    st, b = SS.submit("staff_courses.php?action=editcourse", "editcourse", course=c["crID"])
    clean(b, "edit course form")
    f = next(f for f in parse_forms(b) if any(x["name"] == "id" for x in f["fields"]))
    st, b = post_form(SS, "staff_courses.php?action=editcourse", f, id=f"({c['crID']})", name="S2 course")
    now = one(f"select crNAME from courses where crID={c['crID']}")["crNAME"]
    if now != c["crNAME"]:
        sql(f"update courses set crNAME='{c['crNAME']}' where crID={c['crID']}")
    assert now == c["crNAME"], "an SQL expression in the course id reached the query"
    return "id '(n)' refused; the course is unchanged"


@steps("A12: crime group reorder only takes orderN keys with whole numbers (staff_crimes.php)")
def _():
    if not one("select cgID from crimegroups where cgNAME='S2 Second'"):
        top = int(one("select coalesce(max(cgORDER), 0) m from crimegroups")["m"])
        sql(f"insert into crimegroups (cgNAME, cgORDER) values ('S2 Second', {top + 1})")
    before = {r["cgID"]: r["cgORDER"] for r in sql("select cgID, cgORDER from crimegroups")}
    some_order = sorted(before.values(), key=int)[-1]
    st, b = SS.get("staff_crimes.php?action=reorder")
    f = page_form(b, "reorder")
    tok = next(x["value"] for x in f["fields"] if x["name"] == "verf")
    st, b = SS.post("staff_crimes.php?action=reorder", {"submit": "1", "verf": tok, "order(0)or(1)": some_order})
    after = {r["cgID"]: r["cgORDER"] for r in sql("select cgID, cgORDER from crimegroups")}
    for k, v in before.items():
        sql(f"update crimegroups set cgORDER={v} where cgID={k}")
    assert after == before, f"a crafted key reached the query: {before} -> {after}"
    st, b = SS.submit("staff_crimes.php?action=reorder", "reorder")
    clean(b, "reorder with the form")
    assert "updated" in b, f"the reorder form itself stopped working: {body(b)}"
    return "a key that isn't orderN was refused; the form still reorders"


@steps("A12: the crime id in Edit Crime is only ever a number (staff_crimes.php)")
def _():
    cid = make_crime(f"S2edit{RUN}", "50")
    st, b = SS.submit("staff_crimes.php?action=editcrime", "editcrimeform", crime=cid)
    st, b = post_form(SS, "staff_crimes.php?action=editcrimeform", page_form(b, "editcrimesub"), crimeID=f"({cid})",
                      crimeNAME=f"S2moved{RUN}")
    n = one(f"select crimeNAME from crimes where crimeID={cid}")["crimeNAME"]
    sql(f"delete from crimes where crimeID={cid}")
    assert n == f"S2edit{RUN}", f"an SQL expression in crimeID reached the query (name now {n})"
    return "crimeID '(n)' refused"


@steps("A12 / B19: a role name with a quote doesn't break the duplicate-name check (staff_roles.php)")
def _():
    name = f"S2 O'Role{RUN}"
    st, b = SS.submit("staff_roles.php?action=add", "action=add", name=name, submit=("submit", ""))
    r = one(f"select id from staff_roles where name='S2 O\\'Role{RUN}'")
    if r:
        sql(f"delete from staff_roles where id={r['id']}")
    assert r, f"the name with a quote broke the query: {body(b)}"
    return "role saved with a quote in its name"


# ---------------------------------------------------------------- A19 / B16 and B10: escaping

@steps("A19 / B16: staff text is escaped in the item, forum, crime and role edit forms")
def _():
    raw = f"S2'\"><{MARK}>"
    esc = raw.replace("\\", "\\\\").replace("'", "\\'")
    seen = []
    item = one("select itmid, itmdesc from items order by itmid limit 1")
    sql(f"update items set itmdesc='{esc}' where itmid={item['itmid']}")
    try:
        st, b = SS.submit("staff_items.php?action=edititem", "edititemform", item=item["itmid"])
        seen.append(("item", f"<{MARK}>" in b))
    finally:
        sql(f"update items set itmdesc='{item['itmdesc'].replace(chr(39), chr(92) + chr(39))}' where itmid={item['itmid']}")
    sql(f"insert into forum_forums (ff_name, ff_desc, ff_lp_poster_name, ff_auth, ff_owner) "
        f"values ('S2forum{RUN}', '{esc}', '', 'public', 0)")
    fid = one(f"select ff_id from forum_forums where ff_name='S2forum{RUN}'")["ff_id"]
    try:
        st, b = SS.submit("staff_forums.php?action=editforum", "editforum", id=fid)
        seen.append(("forum", f"<{MARK}>" in b))
    finally:
        sql(f"delete from forum_forums where ff_id={fid}")
    cid = make_crime(f"S2esc{RUN}", "50")
    sql(f"update crimes set crimeJREASON='{esc}', crimeITEXT='{esc}' where crimeID={cid}")
    try:
        st, b = SS.submit("staff_crimes.php?action=editcrime", "editcrimeform", crime=cid)
        seen.append(("crime", f"<{MARK}>" in b))
    finally:
        sql(f"delete from crimes where crimeID={cid}")
    sql(f"insert into staff_roles (name) values ('{esc}')")
    rid = one(f"select id from staff_roles where name='{esc}'")["id"]
    try:
        st, b = SS.get(f"staff_roles.php?action=edit&id={rid}")
        seen.append(("role edit", f"<{MARK}>" in b))
        st, b = SS.get("staff_roles.php")
        seen.append(("role list", f"<{MARK}>" in b))
    finally:
        sql(f"delete from staff_roles where id={rid}")
    raw_on = [n for n, hit in seen if hit]
    assert not raw_on, f"printed raw on: {raw_on}"
    return f"a quote and a tag stayed text on {[n for n, _ in seen]}"


@steps("B10 (and v2): the cron failures page prints the page number as a number")
def _():
    sql("insert into logs_cron_fails (cron, method, message, handled) values ('s2-test', 'a', 'one', 0)")
    try:
        st, b = SS.get(f"staff_logs.php?action=cron-fails&page=1%22%3E%3C{MARK}%3E")
        assert f"<{MARK}>" not in b, "page parameter printed raw"
        assert "s2-test" in b, f"the first page of failures is missing: {body(b, 200)}"
    finally:
        sql("delete from logs_cron_fails where cron='s2-test'")
    return "page=1\"><tag> printed as 1; the newest failure is on page 1"


# ---------------------------------------------------------------- A15 / B12 (staff part): tokens

@steps("A15 / B12: Flag as handled on the cron failures page needs the link's token")
def _():
    sql("insert into logs_cron_fails (cron, method, message, handled) values ('s2-test', 'a', 'one', 0), "
        "('s2-test', 'b', 'two', 0)")
    ids = [r["id"] for r in sql("select id from logs_cron_fails where cron='s2-test' order by id")]
    try:
        SS.get(f"staff_logs.php?action=cron-fails&page=1&id={ids[0]}&handled=1")
        h = one(f"select handled from logs_cron_fails where id={ids[0]}")["handled"]
        assert h == "0", "flagged without a token"
        st, b = SS.get("staff_logs.php?action=cron-fails&page=1")
        m = re.search(r"href=\"(staff_logs\.php\?action=cron-fails[^\"]*&id=" + ids[0] + r"&handled=1[^\"]*)\"", b)
        assert m and "verf=" in m.group(1), f"no link with a token: {body(b, 200)}"
        SS.get(html.unescape(m.group(1)))
        h = {r["id"]: r["handled"] for r in sql("select id, handled from logs_cron_fails where cron='s2-test'")}
        assert h == {ids[0]: "1", ids[1]: "0"}, f"the page's own link did not flag exactly that row: {h}"
    finally:
        sql("delete from logs_cron_fails where cron='s2-test'")
    return "a bare link is refused; the page's link flags just that failure"


@steps("A15 / B12: staffnotes.php saves only with the profile form's token")
def _():
    note = f"S2 note {RUN}"
    A.post("staffnotes.php", {"ID": PID, "staffnotes": note + " forged"})
    assert "forged" not in (U("staffnotes", PID) or ""), "saved without a token"
    st, b = A.submit(f"viewuser.php?u={PID}", "staffnotes.php", staffnotes=note)
    clean(b, "staffnotes")
    assert U("staffnotes", PID) == note, f"the profile form did not save: {body(b, 160)}"
    return "tokenless post refused; the profile form saves"


# ---------------------------------------------------------------- A16 / B13: log-in throttle

def conf(name, value=None):
    old = one(f"select conf_value from settings where conf_name='{name}'")
    if value is not None:
        sql(f"update settings set conf_value='{value}' where conf_name='{name}'")
    return old["conf_value"] if old else None


def login_token(s):
    st, b = s.get("login.php")
    return re.search(r"name='verf' value='([^']+)'", b).group(1)


@steps("A16 / B13: a parallel burst of wrong passwords can't get past the per-account limit")
def _():
    olds = {k: conf(k) for k in ("login_max_account", "login_max_ip", "client_ip_header")}
    conf("login_max_account", 3), conf("login_max_ip", 1000), conf("client_ip_header", "")
    sql("delete from login_attempts")
    try:
        n = 15
        sessions = [Session() for _ in range(n)]
        toks = [login_token(s) for s in sessions]
        out = fire_all([lambda s=s, t=t: s.post("authenticate.php", {"username": "s2player", "password": "wrong-guess",
                                                                        "verf": t, "save": "OFF"}) for s, t in zip(sessions, toks)])
        too_many = sum(1 for r in out if isinstance(r, tuple) and "Too many" in r[1])
        rows = int(one("select count(*) c from login_attempts where login_name='s2player'")["c"])
        # Every try must have reached the game: none failed on the way, and each was either checked against the
        # password (and recorded) or refused, so a burst where every request errored can't pass as "none got through"
        failed = [r for r in out if not isinstance(r, tuple) or r[0] != 200]
        assert not failed, f"{len(failed)} of {n} tries failed on the way: {failed[:2]}"
        assert rows + too_many == n, f"{n} parallel tries: {rows} recorded, {too_many} refused, the rest unaccounted for"
        # the next try, one at a time, is refused too
        s = Session()
        st, b = s.post("authenticate.php", {"username": "s2player", "password": "wrong-guess", "verf": login_token(s), "save": "OFF"})
        assert rows <= 3, f"{n} parallel tries: {rows} were checked against the password (limit 3), {too_many} refused"
        assert "Too many" in b, f"the next try was not refused: {body(b, 160)}"
    finally:
        sql("delete from login_attempts")
        for k, v in olds.items():
            conf(k, v)
    return f"{n} parallel tries: {rows} checked, {too_many} refused; the next try refused"


@steps("A16 / B13: with X-Forwarded-For as the visitor IP header, the last entry (the proxy's) counts")
def _():
    olds = {k: conf(k) for k in ("login_max_account", "login_max_ip", "client_ip_header")}
    conf("login_max_account", 3), conf("login_max_ip", 1000), conf("client_ip_header", "HTTP_X_FORWARDED_FOR")
    sql("delete from login_attempts")
    try:
        refused = 0
        for i in range(6):
            s = Session()
            tok = login_token(s)
            st, h, raw = s.raw("authenticate.php", {"username": "s2player", "password": "wrong-guess", "verf": tok, "save": "OFF"},
                               {"X-Forwarded-For": f"198.51.100.{i + 1}, 203.0.113.9"})
            refused += b"Too many" in raw
        ips = sorted({r["ip"] for r in sql("select ip from login_attempts where login_name='s2player'")})
        assert ips == ["203.0.113.9"], f"recorded addresses {ips}: the visitor's own first entry was used"
        assert refused == 3, f"6 tries with a new first entry each time: {refused} refused (limit 3)"
    finally:
        sql("delete from login_attempts")
        for k, v in olds.items():
            conf(k, v)
    return "the proxy's address (last entry) was recorded; changing the first entry didn't dodge the limit"


# ---------------------------------------------------------------- A23, A24

@steps("A23: Basic Settings saves only the settings the form shows")
def _():
    before = {r["conf_name"]: r["conf_value"] for r in sql("select conf_name, conf_value from settings")}
    st, b = A.submit("staff.php?action=basicset", "basicset", login_max_ip="7", use_timestamps_over_crons="1'")
    clean(b, "basic settings")
    after = {r["conf_name"]: r["conf_value"] for r in sql("select conf_name, conf_value from settings")}
    for k in ("login_max_ip", "use_timestamps_over_crons"):
        sql(f"update settings set conf_value='{before[k]}' where conf_name='{k}'")
    assert after["login_max_ip"] == before["login_max_ip"], f"login_max_ip changed to {after['login_max_ip']}"
    assert after["use_timestamps_over_crons"] in ("0", "1"), f"use_timestamps_over_crons = {after['use_timestamps_over_crons']!r}"
    changed = {k: (before.get(k), v) for k, v in after.items()
               if html.unescape(before.get(k) or "") != html.unescape(v or "") and k not in ("hospital_count", "jail_count")}
    changed.pop("use_timestamps_over_crons", None)
    changed.pop("willp_item", None)
    assert not changed, f"the form changed {changed}"
    return "an extra key was ignored and the cron switch was stored as 0 or 1"


@steps("A24: deleting a player also removes their staff roles")
def _():
    uid = make_player(A, "s2gone", player_pw("s2gone"), money=10)
    assistant = int(one("select id from staff_roles where name='Assistant'")["id"])
    sql(f"delete from users_roles where userid={uid}")
    sql(f"insert into users_roles (userid, staff_role) values ({uid}, {assistant})")
    st, b = A.submit("staff_users.php?action=deluser", "step=2", user=uid)
    st, b = post_form(A, "staff_users.php?action=deluser&step=2", page_form(b, "step=3"), yesorno="Yes")
    clean(b, "delete user")
    gone = not one(f"select userid from users where userid={uid}")
    left = int(one(f"select count(*) c from users_roles where userid={uid}")["c"])
    sql(f"delete from users_roles where userid={uid}")
    assert gone, f"the player was not deleted: {body(b)}"
    assert left == 0, f"{left} staff role rows left behind"
    return "player and staff role rows gone"


# ---------------------------------------------------------------- K4 (v2.5), L7

if GAME == "v2.5":
    @steps("K4 (v2.5): the installer only accepts the name of an SQL file in sql/")
    def _():
        repo_installer = os.path.join(HERE, "..", "installer.php")
        work = os.path.join(SITE, "s2_k4")
        web("rm -rf s2_k4")
        os.makedirs(work, exist_ok=True)
        os.chmod(work, 0o777)
        rc, out = web("cp -r global_func.php lib sql class s2_k4/ 2>&1")
        assert rc == 0, out
        try:
            # the finished install moved the installer's own files away, so take them from the checkout
            for name in ("installer_head.php", "installer_foot.php"):
                open(os.path.join(work, name), "w", newline="").write(open(os.path.join(HERE, "..", name), newline="").read())
            open(os.path.join(work, "installer.php"), "w", newline="").write(
                open(repo_installer, newline="").read())
            runner = ("<?php $_GET['code'] = 'install'; $_POST = ['sqlname' => $argv[1], 'hostname' => '', "
                      "'username' => '', 'database' => '']; chdir(__DIR__); include 'installer.php';")
            open(os.path.join(work, "run.php"), "w").write(runner)
            rc1, bad = web("cd s2_k4 && php run.php ../../etc/hostname 2>&1")
            rc2, good = web("cd s2_k4 && php run.php mccodes 2>&1")
        finally:
            web("rm -rf s2_k4")
        msg = "Invalid SQL file name"
        assert msg in bad, f"a path outside sql/ was not refused: {mcclib.text(bad)[-300:]}"
        assert msg not in good and "No Database hostname" in good, f"the stock name was refused: {mcclib.text(good)[-300:]}"
        return "'../../etc/hostname' refused before anything ran; 'mccodes' accepted (the probe stops at the empty database fields)"


@steps("L7: log-in, logout, logged-out and verification redirects don't take the host from the Host header")
def _():
    evil = "s2-host.invalid"
    s = Session()
    st, h, _ = s.raw("index.php", None, {"Host": evil}, follow=False)
    loc1 = h.get("Location", "")
    s = Session()
    tok = login_token(s)
    st2, h2, _ = s.raw("authenticate.php", {"username": "s2player", "password": player_pw("s2player"), "verf": tok, "save": "OFF"},
                       {"Host": evil}, follow=False)
    loc2 = h2.get("Location", "")
    # the "are you human" check: an unverified player sent from a protected page, and a wrong answer
    was = one("select conf_value from settings where conf_name='validate_on'")["conf_value"]
    sql("update settings set conf_value='1' where conf_name='validate_on'")
    setu("verified=0", "s2player")
    try:
        st4, h4, _ = s.raw("gym.php", None, {"Host": evil}, follow=False)
        loc4 = h4.get("Location", "")
        st5, h5, _ = s.raw("macro2.php", {"refer": "gym.php", "captcha": "x"}, {"Host": evil}, follow=False)
        loc5 = h5.get("Location", "")
    finally:
        sql(f"update settings set conf_value='{was}' where conf_name='validate_on'")
        setu("verified=1", "s2player")
    st3, h3, _ = s.raw("logout.php", None, {"Host": evil}, follow=False)
    loc3 = h3.get("Location", "")
    sts = (st, st2, st3, st4, st5)
    assert all(x in (301, 302) for x in sts), f"no redirects: {sts}"
    bad = [l for l in (loc1, loc2, loc3, loc4, loc5) if evil in l]
    assert not bad, f"redirects to the Host header's host: {bad}"
    assert "login.php" in loc1 and "loggedin.php" in loc2 and "login.php" in loc3, (loc1, loc2, loc3)
    assert loc4.startswith("macro1.php") and loc5.startswith("macro1.php"), (loc4, loc5)
    return f"index -> {loc1}, log-in -> {loc2}, check -> {loc4}, wrong answer -> {loc5}, logout -> {loc3}"


# ---------------------------------------------------------------- clean up

@steps("clean up: the test staff role and its grants")
def _():
    sql(f"delete from users_roles where staff_role={LESSER}")
    sql(f"delete from staff_roles where id={LESSER}")
    aid = one("select userid from users where login_name='s2admin'")
    if aid:
        sql(f"delete from users_roles where userid={aid['userid']}")
    return "removed"


steps.done()
