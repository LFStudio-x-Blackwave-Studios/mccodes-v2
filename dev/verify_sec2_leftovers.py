#!/usr/bin/env python3
"""Second-audit regression checks for the leftovers the three fix groups noticed
(docs/security-fixes/audit2-leftovers.md): the cron-failure log's text, absolute links and PayPal
addresses built from the site address instead of the Host header, the first-turn energy cost of an
attack, the forum signature box, and in v2.5 only the side panel picture, the currency words in Basic
Settings, inventory delete, crime edit with 0 values and the lucky box text.

Every probe is harmless: rows and accounts the steps make themselves, a made-up host name under .test,
and requests that must be refused. Run after verify_seed.py. Writes out/verify-sec2_leftovers.json."""
import html, os, re, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mcclib
from mcclib import (Session, ENV, HERE, BASE, sql, one, Steps, Skip, clean, body, U, setu, parse_forms, post_form,
                    make_player, player_pw, arm)

steps = Steps("sec2_leftovers")
RUNDIR = getattr(mcclib, "RUN", HERE)
SITE = os.path.join(RUNDIR, "site")
GAME = "v2.5" if os.path.isdir(os.path.join(HERE, "..", "sql")) else "v2"
RUN = str(int(time.time()))[-5:]
MARK = "s2f" + RUN          # a harmless tag: if it shows up unescaped, the page printed stored text raw
OTHER = f"s2f{RUN}.test"    # a made-up host name a visitor might send in the Host header
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
P1 = make_player(A, "s2fplay1", player_pw("s2fplay1"), money=1000, crystals=10)
P2 = make_player(A, "s2fplay2", player_pw("s2fplay2"), money=1000, crystals=10)
S1 = Session("s2fplay1", player_pw("s2fplay1"))
WEAPON = int(one("select itmid from items where weapon > 0 order by itmid limit 1")["itmid"])
N = 8


def free(*uids):
    for u in uids:
        sql(f"update users set jail=0, hospital=0, location=1, fedjail=0, attacking=0, hp=maxhp, energy=maxenergy, "
            f"brave=maxbrave, will=maxwill, gang=0 where userid={u}")


def site_file(name):
    with open(os.path.join(SITE, name), encoding="latin-1") as f:
        return f.read()


def raw_page(s, path, headers=None, data=None):
    st, h, b = s.raw(path, data, headers or {})
    page = b.decode("latin-1")
    clean(page, path)
    return st, page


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


# ---------------------------------------------------------------- staff_logs.php: cron failures

@steps("leftover: the cron failure log prints the cron, method and message as text")
def _():
    sql("insert into logs_cron_fails (cron, method, message, time_started, time_finished) values "
        f"('<i>{MARK}c</i>', '<i>{MARK}m</i>', '<i>{MARK}x</i>', now(), now())")
    try:
        st, b = raw_page(A, "staff_logs.php?action=cron-fails&page=1")
    finally:
        sql(f"delete from logs_cron_fails where cron like '%{MARK}%'")
    raw = [f for f in ("c", "m", "x") if f"<i>{MARK}{f}</i>" in b]
    assert not raw, f"printed as markup: {raw}"
    assert f"&lt;i&gt;{MARK}c&lt;/i&gt;" in b, f"the row is not on the page: {body(b, 200)}"
    return "cron, method and message shown as escaped text"


# ---------------------------------------------------------------- absolute links and the Host header

def own_host():
    url = (mcclib.one("select conf_value v from settings where conf_name='site_url'") or {}).get("v") or ""
    return url.split("//", 1)[1] if "//" in url else BASE.split("//", 1)[1]


@steps("leftover: referral link and PayPal return and notify addresses ignore the Host header a visitor sends")
def _():
    free(P1)
    found = []
    for page in ("donator.php", "explore.php"):
        st, b = raw_page(S1, page, {"Host": OTHER})
        if OTHER in b:
            found.append(page)
            continue
        assert own_host() in b, f"{page}: the game's own address is not on the page: {body(b, 200)}"
    assert not found, f"the Host header ended up in the links on {found}"
    st, b = raw_page(S1, "donator.php")
    notify = re.search(r"name=\"notify_url\"\s+value=\"([^\"]+)\"", b)
    assert notify and notify.group(1).split("//", 1)[1].startswith(own_host() + "/"), \
        f"notify_url {notify.group(1) if notify else None} is not on {own_host()}"
    return f"donator.php and explore.php link to {own_host()} whatever the Host header says"


@steps("leftover: a PayPal notification whose pack names the request's Host header, not the game, is refused")
def _():
    if os.environ.get("MCC_PAYPAL_MOCK") != "1":
        raise Skip("fake PayPal not enabled (run with MCC_PAYPAL_MOCK=1)")
    mode = os.path.join(RUNDIR, "out", "paypal", "mode")
    with open(mode, "w") as f:
        f.write("VERIFIED")
    setu("donatordays=0", P1)
    paypal = one("select conf_value v from settings where conf_name='paypal'")["v"]
    currency = "USD"
    if GAME == "v2.5":
        currency = one("select conf_value v from settings where conf_name='currcode'")["v"]
    txn = f"S2F{RUN}H"
    data = {"mc_gross": "3.00", "payment_status": "Completed", "business": paypal, "receiver_email": paypal,
            "txn_id": txn, "txn_type": "web_accept", "item_name": f"{OTHER}|DP|1|{P1}", "mc_currency": currency,
            "quantity": "1", "payer_email": "buyer@example.test", "verify_sign": "local-test"}
    st, b = raw_page(Session(), "ipn_donator.php", {"Host": OTHER}, data)
    days = U("donatordays", P1)
    logged = one(f"select count(*) c from dps_accepted where dpTXN='{txn}'")["c"]
    setu("donatordays=0", P1)
    assert days == "0" and logged == "0", f"credited: donatordays {days}, dps_accepted rows {logged}"
    return "not credited, nothing recorded"


@steps("leftover: Basic Settings saves a plain site address and refuses anything else")
def _():
    before = (one("select conf_value v from settings where conf_name='site_url'") or {}).get("v")
    assert before is not None, "there is no site_url setting"
    try:
        st, b = A.submit("staff.php?action=basicset", "basicset", site_url=f"http://{OTHER}/x'\"><i>{MARK}</i>")
        clean(b, "basic settings (bad address)")
        bad = one("select conf_value v from settings where conf_name='site_url'")["v"]
        st, b = A.submit("staff.php?action=basicset", "basicset", site_url=f"https://{OTHER}/game/")
        clean(b, "basic settings (good address)")
        good = one("select conf_value v from settings where conf_name='site_url'")["v"]
    finally:
        sql(f"update settings set conf_value='{before}' where conf_name='site_url'")
    assert bad == "", f"saved {bad!r}"
    assert good == f"https://{OTHER}/game", f"a plain address was saved as {good!r}"
    return f"refused markup in the address; saved https://{OTHER}/game; put back {before!r}"


# ---------------------------------------------------------------- attack.php: first-turn energy

@steps("leftover: parallel first turns can't take the attack energy more than once or below zero")
def _():
    free(P1, P2)
    arm(P1, WEAPON)
    sql(f"update users set maxenergy=12, energy=6 where userid={P1}")
    sessions = [Session("s2fplay1", player_pw("s2fplay1")) for _ in range(N)]
    links = []
    for s in sessions:
        st, b = s.get(f"attack.php?ID={P2}")
        m = re.search(r"href=['\"]?(attack\.php\?nextstep=[^'\" >]*)", b)
        assert m, f"no weapon link on the attack page: {body(b, 200)}"
        links.append(html.unescape(m.group(1)))
    out = fire_all([lambda s=s, l=l: s.get(l) for s, l in zip(sessions, links)])
    errs = [o for o in out if isinstance(o, Exception)]
    energy = int(U("energy", P1))
    free(P1, P2)
    sql(f"update users set maxenergy=12, energy=12, equip_primary=0 where userid={P1}")
    assert not errs, f"request errors: {errs[:2]}"
    # One charge takes 6. A 5-minute tick can land during the burst and add a little back, so the check is that
    # energy never went below zero and was charged (a second charge would need 6 more).
    assert 0 <= energy < 6, f"energy 6 of 12 -> {energy} after {N} first turns at once"
    return f"energy 6 -> {energy} after {N} first turns at once"


# ---------------------------------------------------------------- preferences.php: signature box

@steps("leftover: the forum signature box prints the stored signature as text")
def _():
    sig = f"</textarea><i>{MARK}</i>"
    setu(f"forums_signature='{sig}'", P1)
    try:
        st, b = raw_page(S1, "preferences.php?action=forumchange")
    finally:
        setu("forums_signature=''", P1)
    assert f"<i>{MARK}</i>" not in b, "the signature closed the text box and printed markup"
    assert f"&lt;i&gt;{MARK}" in b, f"the signature is not in the box: {body(b, 200)}"
    return "signature shown escaped inside the text box"


# ---------------------------------------------------------------- v2.5 only

# These run in v2.5 only: v2 has no side panel picture or currency words, and its K27 and K31 checks cover the rest
v25_steps = steps if GAME == "v2.5" else (lambda title: (lambda fn: fn))


@v25_steps("leftover (v2.5): the side panel prints the player's picture name and username as text")
def _():
    name0 = U("username", P1)
    setu(f"attack_image='a.png'' data-{MARK}=''1', username='s2f''{MARK}'", P1)
    try:
        st, b = raw_page(S1, "index.php")
    finally:
        setu(f"attack_image='', username='{name0}'", P1)
    assert f"a.png' data-{MARK}=" not in b, "the picture name broke out of its attribute"
    assert f"a.png&#039; data-{MARK}=" in b, f"the escaped picture name is not on the page: {body(b, 200)}"
    assert f"alt='s2f'{MARK}" not in b, "the username broke out of its attribute"
    assert f"s2f&#039;{MARK}" in b, f"the escaped username is not on the page: {body(b, 200)}"
    return "picture name and username stay inside their attributes"


@v25_steps("leftover (v2.5): Basic Settings saves the money and crystals words")
def _():
    before = {r["conf_name"]: r["conf_value"] for r in sql("select conf_name, conf_value from settings "
                                                             "where conf_name in ('money', 'crystals')")}
    try:
        st, b = A.submit("staff.php?action=basicset", "basicset", money=f"Gold{RUN}", crystals=f"<i>{MARK}</i>")
        clean(b, "basic settings")
        after = {r["conf_name"]: r["conf_value"] for r in sql("select conf_name, conf_value from settings "
                                                                "where conf_name in ('money', 'crystals')")}
    finally:
        for k, v in before.items():
            sql(f"update settings set conf_value='{v}' where conf_name='{k}'")
    assert after.get("money") == f"Gold{RUN}", f"money word: {after.get('money')!r}"
    assert after.get("crystals") == f"&lt;i&gt;{MARK}&lt;/i&gt;", f"crystals word: {after.get('crystals')!r}"
    return f"money -> Gold{RUN}, crystals saved encoded like the installer does; put back"


@v25_steps("leftover (v2.5): staff with manage_users can delete from a player's inventory, but not an administrator's")
def _():
    sql("delete from users_roles where staff_role in (select id from (select id from staff_roles where name='S2F Users') x)")
    sql("delete from staff_roles where name='S2F Users'")
    sql("insert into staff_roles (name, manage_users, view_user_inventory) values ('S2F Users', 1, 1)")
    role = one("select id from staff_roles where name='S2F Users'")["id"]
    sid = make_player(A, "s2fstaff", player_pw("s2fstaff"))
    sql(f"delete from users_roles where userid={sid}")
    sql(f"insert into users_roles (userid, staff_role) values ({sid}, {role})")
    admin_role = one("select id from staff_roles where administrator=1 order by id limit 1")["id"]
    aid = make_player(A, "s2fadmin", player_pw("s2fadmin"))
    if not one(f"select userid from users_roles where userid={aid} and staff_role={admin_role}"):
        sql(f"insert into users_roles (userid, staff_role) values ({aid}, {admin_role})")
    SS = Session("s2fstaff", player_pw("s2fstaff"))
    got = {}
    for who, uid in (("player", P2), ("administrator", aid)):
        sql(f"delete from inventory where inv_userid={uid}")
        sql(f"insert into inventory (inv_itemid, inv_userid, inv_qty) values ({WEAPON}, {uid}, 1)")
        st, b = SS.submit("staff_users.php?action=invbeg", "invuser", user=uid)
        clean(b, f"inventory of the {who}")
        f = next((f for f in parse_forms(b) if "deleinv" in f["action"]), None)
        assert f, f"no Delete button on the {who}'s inventory: {body(b, 200)}"
        st, b = post_form(SS, "staff_users.php", f)
        clean(b, f"delete from the {who}")
        got[who] = one(f"select count(*) c from inventory where inv_userid={uid}")["c"]
        sql(f"delete from inventory where inv_userid={uid}")
    sql(f"delete from users_roles where userid in ({sid}, {aid})")
    assert got["player"] == "0", f"the player's item was not deleted: {body(b, 200)}"
    assert got["administrator"] == "1", "staff without the administrator permission deleted an administrator's item"
    return "player's item deleted; administrator's item kept"


@v25_steps("leftover (v2.5): Edit crime saves 0 crystals, 0 jail time and 0 XP")
def _():
    g = one("select cgID from crimegroups order by cgID limit 1")
    if not g:
        sql("insert into crimegroups (cgNAME, cgORDER) values ('S2F Group', 1)")
        g = one("select cgID from crimegroups order by cgID limit 1")
    name = f"S2Fzero{RUN}"
    sql("insert into crimes (crimeNAME, crimeBRAVE, crimePERCFORM, crimeSUCCESSMUNY, crimeSUCCESSCRYS, crimeSUCCESSITEM, "
        "crimeGROUP, crimeITEXT, crimeSTEXT, crimeFTEXT, crimeJTEXT, crimeJAILTIME, crimeJREASON, crimeXP) values "
        f"('{name}', 1, 'LEVEL*2+5', 10, 1, 0, {g['cgID']}, 'You try.', 'You got it.', 'You failed.', 'Caught.', 1, "
        "'Crime', 1)")
    cid = one(f"select crimeID from crimes where crimeNAME='{name}'")["crimeID"]
    try:
        st, b = A.submit("staff_crimes.php?action=editcrime", "editcrimeform", crime=cid)
        clean(b, "edit crime form")
        f = next((f for f in parse_forms(b) if "editcrimesub" in f["action"]), None)
        assert f, f"no edit form: {body(b, 200)}"
        st, b = post_form(A, "staff_crimes.php?action=editcrimeform", f, crimeSUCCESSCRYS=0, crimeJAILTIME=0, crimeXP=0)
        clean(b, "edit crime")
        r = one(f"select crimeSUCCESSCRYS c, crimeJAILTIME j, crimeXP x from crimes where crimeID={cid}")
    finally:
        sql(f"delete from crimes where crimeID={cid}")
    assert (r["c"], r["j"], r["x"]) == ("0", "0", "0"), f"saved {r}: {body(b, 200)}"
    return "crystals, jail time and XP saved as 0"


@v25_steps("leftover (v2.5): the lucky box text gives the same daily limit as the code")
def _():
    cap = re.search(r"boxes_opened'\] >= (\d+)", site_file("lucky.php")).group(1)
    free(P1)
    setu("boxes_opened=0", P1)
    st, b = raw_page(S1, "lucky.php")
    offer = re.search(r"maximum of (\d+) a day", b)
    used = re.search(r"already opened (\d+) boxes", site_file("lucky.php"))
    assert offer and offer.group(1) == cap, f"the offer says {offer.group(1) if offer else None}, the cap is {cap}"
    assert used and used.group(1) == cap, f"the limit message says {used.group(1) if used else None}, the cap is {cap}"
    return f"offer and limit message both say {cap}"


steps.done()
