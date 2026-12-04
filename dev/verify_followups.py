#!/usr/bin/env python3
"""Checks for the later fixes: K32 and K33, the sign-up token, and the follow-up checks MCCodes v2.5 added
after its security fixes (gym and school races, the display picture address check, the log-in throttle
behind a proxy, and forms open in two tabs). Runs after the other verify scripts. Writes out/verify-followups.json.
Adapted from the MCCodes v2.5 harness (dev/verify_followups.py)."""
import http.cookiejar, os, re, sys, threading, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import BASE, Session, ENV, sql, one, Steps, clean, body, parse_forms, post_form, make_player, player_pw

steps = Steps("followups")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
RUN = str(int(time.time()))[-5:]
P_USER = "fuplayer"
P_PASS = player_pw(P_USER)
PID = make_player(A, P_USER, P_PASS, money=100000)
sql(f"delete from users_roles where userid={PID}")


def ready():
    sql(f"update users set jail=0, hospital=0, energy=maxenergy, brave=maxbrave, will=maxwill where userid={PID}")


def parallel(jobs):
    gate = threading.Barrier(len(jobs))

    def run(fn):
        gate.wait()
        fn()
    ts = [threading.Thread(target=run, args=(j,)) for j in jobs]
    [t.start() for t in ts]
    [t.join() for t in ts]


@steps("K32: a forum post with [userbox] shows a profile link instead of crashing")
def _():
    # Forum 1 takes new topics from forum staff only, so the admin starts this one
    P = A
    fid = one("select ff_id from forum_forums where ff_auth='public' order by ff_id limit 1")["ff_id"]
    st, b = P.get(f"forums.php?viewforum={fid}"); clean(b, "public forum")
    link = re.findall(r"href=['\"]?(forums\.php\?act=newtopicform[^'\" >]*)", b)
    assert link, f"no new-topic link: {body(b)}"
    st, b = P.submit(link[0].replace("&amp;", "&"), "", ft_name=f"Userbox {RUN}", ft_desc="check",
                     fp_text="Ask [userbox]1[/userbox] about it")
    clean(b, "topic with userbox")
    t = one(f"select ft_id from forum_topics where ft_name='Userbox {RUN}'")
    assert t, f"topic not made: {body(b)}"
    st, b = P.get(f"forums.php?viewtopic={t['ft_id']}"); clean(b, "view topic with userbox")
    assert "viewuser.php?u=1'" in b, f"no profile link: {body(b)}"
    return "the topic shows a link to user 1"


@steps("K33: a manage_roles holder sees Grant/Revoke in the staff menu and the page opens")
def _():
    sql("insert into staff_roles (name, manage_roles) values ('Role keeper', 1)")
    rid = one("select max(id) m from staff_roles")["m"]
    sql(f"insert into users_roles (userid, staff_role) values ({PID}, {rid})")
    try:
        P = Session(P_USER, P_PASS)
        st, b = P.get("staff.php"); clean(b, "staff home as role keeper")
        assert "staff_roles.php?action=grant" in b, "grant link missing for a manage_roles holder"
        st, b = P.get("staff_roles.php?action=grant"); clean(b, "grant page")
        assert "cannot access" not in b.lower(), "grant page refused"
    finally:
        sql(f"delete from users_roles where staff_role={rid}"); sql(f"delete from staff_roles where id={rid}")
    return "link shown and page opens"


@steps("K33: a manage_users holder can use Force User Logout, which the staff menu offers them")
def _():
    sql("insert into staff_roles (name, manage_users) values ('User manager', 1)")
    rid = one("select max(id) m from staff_roles")["m"]
    sql(f"insert into users_roles (userid, staff_role) values ({PID}, {rid})")
    tid = int(one(f"select userid from users where userid not in (1, {PID}) order by userid limit 1")["userid"])
    try:
        sql(f"update users set force_logout=0 where userid={tid}")
        P = Session(P_USER, P_PASS)
        st, b = P.get("staff.php"); clean(b, "staff home as user manager")
        assert "action=forcelogout" in b, "menu has no Force User Logout"
        st, b = P.submit("staff_users.php?action=forcelogout", "forcelogout", userid=tid); clean(b, "forcelogout")
        flag = one(f"select force_logout from users where userid={tid}")["force_logout"]
        assert flag != "0", f"force_logout still {flag}: {body(b, 160)}"
    finally:
        sql(f"update users set force_logout=0 where userid={tid}")
        sql(f"delete from users_roles where staff_role={rid}"); sql(f"delete from staff_roles where id={rid}")
    return f"player {tid} flagged for log-out by a role holder at user level 1"


@steps("M11: sign-up without the form's token makes no account; the form still works")
def _():
    sql("update settings set conf_value='0' where conf_name='regcap_on'")
    anon = Session()
    anon.get("register.php")
    anon.post("register.php", {"username": f"notoken{RUN}", "password": "Passw0rd!x", "cpassword": "Passw0rd!x",
                               "email": f"nt{RUN}@example.test", "gender": "Male"})
    assert not one(f"select userid from users where login_name='notoken{RUN}'"), "account made without a token"
    st, b = Session().submit("register.php", "register.php", username=f"withtoken{RUN}", password="Passw0rd!x",
                             cpassword="Passw0rd!x", email=f"wt{RUN}@example.test", gender="Male")
    assert one(f"select userid from users where login_name='withtoken{RUN}'"), f"normal sign-up failed: {body(b, 200)}"
    return "no token: refused; the real form: account made"


@steps("M10: parallel gym training can't spend more energy than the player has")
def _():
    ready()
    sql(f"update users set energy=2, maxenergy=12 where userid={PID}")
    jobs = []
    for _ in range(6):
        s = Session(P_USER, P_PASS)
        st, b = s.get("gym.php")
        f = next((f for f in parse_forms(b) if "gym.php" in f["action"]), None)
        assert f, f"no gym form: {body(b)}"
        jobs.append(lambda s=s, f=f: post_form(s, "gym.php", f, stat="Strength", amnt=2))
    parallel(jobs)
    e = int(one(f"select energy from users where userid={PID}")["energy"])
    assert e >= 0, f"energy went to {e}"
    return f"6 parallel trains of 2 with 2 energy: energy ends at {e}"


@steps("M10: parallel course enrolment can't take the fee twice")
def _():
    ready()
    c = one("select crID, crCOST from courses order by crID limit 1")
    sql(f"update users set money={c['crCOST']}, course=0, cdays=0 where userid={PID}")
    sql(f"delete from coursesdone where userid={PID}")
    jobs = []
    for _ in range(6):
        s = Session(P_USER, P_PASS)
        st, b = s.get("education.php")
        m = re.search(r"href=['\"]?(education\.php\?cstart=" + c["crID"] + r"[^'\" >]*)", b)
        assert m, f"no Take link: {body(b)}"
        jobs.append(lambda s=s, l=m.group(1).replace("&amp;", "&"): s.get(l))
    parallel(jobs)
    m = int(one(f"select money from users where userid={PID}")["money"])
    assert m >= 0, f"money went to {m}"
    return f"6 parallel enrolments with money = fee ({c['crCOST']}): money ends at {m}"


@steps("L7: a display picture at a private address is refused")
def _():
    sql(f"update users set display_pic='' where userid={PID}")
    P = Session(P_USER, P_PASS)
    st, b = P.submit("preferences.php?action=picchange", "picchange2", newpic="https://127.0.0.1/pic.png")
    clean(b, "picchange private")
    r = one(f"select display_pic from users where userid={PID}")["display_pic"]
    assert r != "https://127.0.0.1/pic.png", "private address saved"
    return "refused, not saved"


def login_as(name, pw, xff):
    """Log in through the real form, sending X-Forwarded-For; True if the game lets the player in."""
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    hdr = {"X-Forwarded-For": xff, "User-Agent": "mcc2-verify/1"}
    b = op.open(urllib.request.Request(BASE + "/login.php", headers=hdr)).read().decode("utf-8", "replace")
    tok = re.search(r"name='verf' value='([^']+)'", b).group(1)
    data = urllib.parse.urlencode({"username": name, "password": pw, "verf": tok, "save": "OFF"}).encode()
    try:
        r = op.open(urllib.request.Request(BASE + "/authenticate.php", data=data, headers=hdr))
        return "loggedin.php" in r.geturl()
    except Exception:
        return False


@steps("M8: failures from one address don't lock the player out from another (behind a proxy)")
def _():
    sql("delete from login_attempts")
    sql("update settings set conf_value='HTTP_X_FORWARDED_FOR' where conf_name='client_ip_header'")
    try:
        for _ in range(12):
            login_as(P_USER, "wrong-password", "203.0.113.5")
        blocked = not login_as(P_USER, P_PASS, "203.0.113.5")
        rows = one("select count(*) c, min(ip) ip from login_attempts")
        owner_ok = login_as(P_USER, P_PASS, "198.51.100.7")
        left = int(one("select count(*) c from login_attempts where ip='203.0.113.5'")["c"])
    finally:
        sql("update settings set conf_value='' where conf_name='client_ip_header'")
        sql("delete from login_attempts")
    assert owner_ok, "the owner was locked out from another address"
    assert blocked, "the failing address was not throttled"
    assert rows["ip"] == "203.0.113.5", f"recorded address {rows['ip']} (expected the proxy header's address)"
    assert left == int(rows["c"]), f"the owner's log-in cleared the other address's failures ({rows['c']} -> {left})"
    return f"failing address blocked after {rows['c']} failures; the owner logs in from another address"


@steps("M8: without a proxy header setting, a forged X-Forwarded-For is ignored")
def _():
    sql("delete from login_attempts")
    sql("update settings set conf_value='' where conf_name='client_ip_header'")
    login_as(P_USER, "wrong-password", "192.0.2.99")
    r = one("select ip from login_attempts order by id desc limit 1")
    sql("delete from login_attempts")
    assert r and r["ip"] != "192.0.2.99", f"stored {r}"
    return f"stored the connection address {r['ip']}"


@steps("M8: a second tab's link still works after the first was used, and each works once")
def _():
    ready()
    P = Session(P_USER, P_PASS)
    st, b1 = P.get("criminal.php")
    st, b2 = P.get("criminal.php")
    pat = r"href=['\"]?(docrime\.php\?c=\d+&amp;verf=[0-9a-f]+)"
    l1 = re.search(pat, b1).group(1).replace("&amp;", "&")
    l2 = re.search(pat, b2).group(1).replace("&amp;", "&")
    st, r2 = P.get(l2); clean(r2, "tab 2 crime")
    ready()
    st, r1 = P.get(l1); clean(r1, "tab 1 crime")
    assert "blocked" not in r1.lower(), "the older tab's link was refused"
    ready()
    st, r1b = P.get(l1)
    assert "blocked" in r1b.lower(), "a used link worked twice"
    ready()
    return "both tabs' links work once each; reusing one is refused"


steps.done()
