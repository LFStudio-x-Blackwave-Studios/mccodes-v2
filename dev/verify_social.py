#!/usr/bin/env python3
"""Extended checks, part 2: gangs, combat, battle tent, polls / newspaper / announcements.
Run after verify_seed.py. Writes out/verify-social.json. Adapted from the MCCodes v2.5 harness
(dev/verify_social.py); v2 has no search areas, themes, image uploader or avatar maker, so those steps are gone.
Players tester2 and tester3 are made through staff "Create user"; each step sets its own preconditions."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import (Session, ENV, sql, one, text, Steps, Skip, clean, body, U, setu, setting, set_settings, parse_forms,
                    post_form, make_player, player_pw, arm, fight, web, HERE)

steps = Steps("social")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
AID = int(one(f"select userid from users where login_name='{ENV['ADMIN_USER']}'")["userid"])
P1 = int(one("select userid from users where login_name='tester1'")["userid"])
P2 = make_player(A, "tester2", player_pw("tester2"), money=2000000, crystals=200)
P3 = make_player(A, "tester3", player_pw("tester3"), money=200000, crystals=100)
S1, S2, S3 = (Session(n, player_pw(n)) for n in ("tester1", "tester2", "tester3"))
WEAPON = int(one("select itmid from items where weapon > 0 order by itmid limit 1")["itmid"])
RUN = str(int(time.time()))[-5:]

def ready(*uids, strong=None, weak=None):
    """Fight preconditions: healthy, free, same city, full energy, armed; optional strong/weak stats."""
    for u in uids:
        sql(f"update users set hp=maxhp, hospital=0, jail=0, location=1, energy=maxenergy, attacking=0 where userid={u}")
        arm(u, WEAPON)
    for u in strong or ():
        sql(f"update userstats set strength=1000000, agility=1000000, guard=1000000 where userid={u}")
    for u in weak or ():
        sql(f"update userstats set strength=1, agility=1, guard=1 where userid={u}")
        sql(f"update users set equip_armor=0 where userid={u}")

def gang_of(uid):
    return int(U("gang", uid))

def make_gang(s, uid, name):
    if gang_of(uid):
        return gang_of(uid)
    setu("money=money+600000", uid)
    st, b = s.submit("creategang.php", "creategang", name=name, desc=f"{name} gang"); clean(b, "creategang")
    g = gang_of(uid)
    assert g, f"{name} not created: {body(b)}"
    return g

# ---------------------------------------------------------------- gangs

G = {}

@steps("gangs: tester2 founds gang Alpha through creategang.php")
def _():
    sql(f"update users set gang=0 where userid in ({P2},{P3})")
    G["alpha"] = make_gang(S2, P2, f"Alpha{RUN}")
    g = one(f"select gangNAME, gangPRESIDENT, gangCAPACITY, gangRESPECT from gangs where gangID={G['alpha']}")
    assert g["gangPRESIDENT"] == str(P2), g
    return f"gang {G['alpha']}: {g}"

@steps("gangs: tester3 applies through gangs.php")
def _():
    sql(f"update users set gang=0 where userid={P3}")
    sql(f"delete from applications where appUSER={P3}")
    st, b = S3.submit(f"gangs.php?action=apply&ID={G['alpha']}", "applys", application="Let me in please")
    clean(b, "apply")
    a = one(f"select appID, appGANG, appTEXT from applications where appUSER={P3}")
    assert a and a["appGANG"] == str(G["alpha"]), f"no application row: {body(b)}"
    G["app"] = a["appID"]
    return f"application {a}"

@steps("gangs: the president accepts the application")
def _():
    if "app" not in G:
        raise Skip("no application")
    st, b = S2.get("yourgang.php?action=staff&act2=apps")
    f = next((f for f in parse_forms(b) if "act2=apps" in f["action"] and any(x["value"] == "accept" for x in f["fields"])), None)
    assert f, f"no Accept button: {body(b)}"
    st, b = post_form(S2, "yourgang.php?action=staff&act2=apps", f)
    g = gang_of(P3)
    assert g == G["alpha"], f"tester3 gang {g} after Accept: {body(b, 200)}"
    clean(b, "accept")
    return f"tester3 now in gang {g}"

def join(uid, gang):
    """Precondition for later steps (accept can fail, see above)."""
    sql(f"update users set gang={gang}, daysingang=0 where userid={uid}")
    sql(f"delete from applications where appUSER={uid}")

@steps("gangs: a member donates money and crystals to the vault")
def _():
    join(P3, G["alpha"])
    setu("money=money+5000, crystals=crystals+10", P3)
    g0 = one(f"select gangMONEY, gangCRYSTALS from gangs where gangID={G['alpha']}")
    m0, c0 = int(U("money", P3)), int(U("crystals", P3))
    st, b = S3.submit("yourgang.php?action=donate", "donate2", money=1500, crystals=4); clean(b, "donate")
    g1 = one(f"select gangMONEY, gangCRYSTALS from gangs where gangID={G['alpha']}")
    m1, c1 = int(U("money", P3)), int(U("crystals", P3))
    assert (int(g1["gangMONEY"]) - int(g0["gangMONEY"]), int(g1["gangCRYSTALS"]) - int(g0["gangCRYSTALS"])) == (1500, 4), (g0, g1)
    assert (m0 - m1, c0 - c1) == (1500, 4), f"player money {m0}->{m1} crystals {c0}->{c1}"
    return f"vault {g0} -> {g1}; player -1500 money, -4 crystals"

@steps("gangs: gang forum opens from yourgang.php (redirect)")
def _():
    join(P3, G["alpha"])
    st, loc = S3.peek("yourgang.php?action=forums")
    G["forum"] = one(f"select ff_id from forum_forums where ff_auth='gang' and ff_owner={G['alpha']}")
    assert st in (301, 302) and loc and loc.startswith("http://"), f"{st} -> {loc}"
    return f"{st} -> {loc}"

@steps("gangs: members post in the gang forum; outsiders can't read it")
def _():
    join(P3, G["alpha"])
    S3.peek("yourgang.php?action=forums")  # creates the board on first visit
    r = one(f"select ff_id from forum_forums where ff_auth='gang' and ff_owner={G['alpha']}")
    assert r, "gang forum not created"
    fid = r["ff_id"]
    st, b = S3.get(f"forums.php?viewforum={fid}"); clean(b, "gang forum")
    link = re.findall(r"href=['\"]?(forums\.php\?act=newtopicform[^'\" >]*)", b)
    assert link, f"no new-topic link: {body(b)}"
    st, b = S3.submit(link[0].replace("&amp;", "&"), "", ft_name=f"Plans {RUN}", ft_desc="secret", fp_text="Meet at the docks")
    clean(b, "gang topic")
    t = one(f"select ft_id from forum_topics where ft_forum_id={fid} and ft_name='Plans {RUN}'")
    assert t, f"no topic: {body(b)}"
    st, b = S1.get(f"forums.php?viewtopic={t['ft_id']}")
    assert "Meet at the docks" not in b, "a non-member can read the gang topic"
    return f"forum {fid}, topic {t['ft_id']}; tester1 (other gang) can't read it: {body(b, 80)}"

@steps("gangs: president starts an organised crime (orgcrimes row made with sql, there is no staff tool)")
def _():
    sql(f"update gangs set gangCRIME=0, gangCHOURS=0 where gangID={G['alpha']}")
    if not one("select ocID from orgcrimes where ocNAME='Bank Job'"):
        sql("insert into orgcrimes (ocNAME, ocUSERS, ocSTARTTEXT, ocSUCCTEXT, ocFAILTEXT, ocMINMONEY, ocMAXMONEY) "
            "values ('Bank Job', 1, 'The gang hits the bank. ', 'They got away with {muny}!', 'The alarm went off.', 1000, 2000)")
    oc = one("select ocID from orgcrimes where ocNAME='Bank Job'")["ocID"]
    G["oc"] = oc
    st, b = S2.submit("yourgang.php?action=staff&act2=crimes", "act2=crimes", crime=oc); clean(b, "start oc")
    g = one(f"select gangCRIME, gangCHOURS from gangs where gangID={G['alpha']}")
    assert g == {"gangCRIME": oc, "gangCHOURS": "24"}, f"{g}: {body(b)}"
    return f"gang crime {g}"

@steps("gangs: the hourly tick pays out the organised crime")
def _():
    oc = G.get("oc") or one("select ocID from orgcrimes limit 1")["ocID"]
    join(P3, G["alpha"])
    sql(f"update gangs set gangCRIME={oc}, gangCHOURS=1 where gangID={G['alpha']}")
    m0 = int(one(f"select gangMONEY from gangs where gangID={G['alpha']}")["gangMONEY"])
    n0 = int(one(f"select count(*) c from oclogs where oclGANG={G['alpha']}")["c"])
    e0 = int(one(f"select count(*) c from events where evUSER={P3}")["c"])
    sql("update cron_times set last_run = now() - interval 61 minute where name='hour-1'")
    S2.get("index.php")
    g = one(f"select gangCRIME, gangCHOURS, gangMONEY from gangs where gangID={G['alpha']}")
    log = one(f"select oclID, oclRESULT, oclMONEY from oclogs where oclGANG={G['alpha']} order by oclID desc limit 1")
    assert int(one(f"select count(*) c from oclogs where oclGANG={G['alpha']}")["c"]) == n0 + 1, f"no oclogs row; gang {g}"
    assert g["gangCRIME"] == "0", g
    gain = int(g["gangMONEY"]) - m0
    if log["oclRESULT"] == "success":
        assert 1000 <= gain <= 2000 and gain == int(log["oclMONEY"]), f"success but gang money +{gain}, log {log}"
    else:
        assert gain == 0, f"failure but gang money +{gain}"
    assert int(one(f"select count(*) c from events where evUSER={P3}")["c"]) > e0, "member got no event"
    st, b = S3.get(f"oclog.php?ID={log['oclID']}"); clean(b, "oclog")
    return f"{log['oclRESULT']}, gang money +{gain}, oclog {log['oclID']} readable"

@steps("gangs: tester1's gang declares war on Alpha")
def _():
    G["testers"] = make_gang(S1, P1, f"Testers{RUN}")
    sql(f"delete from gangwars where warDECLARER in ({G['testers']},{G['alpha']}) or warDECLARED in ({G['testers']},{G['alpha']})")
    st, b = S1.submit("yourgang.php?action=staff&act2=declare", "act2=declare", gang=G["alpha"]); clean(b, "declare")
    w = one(f"select warID from gangwars where warDECLARER={G['testers']} and warDECLARED={G['alpha']}")
    assert w, f"no gangwars row: {body(b)}"
    G["war"] = w["warID"]
    st, b = S3.get("yourgang.php"); clean(b, "yourgang at war")
    assert "war(s)" in b, "Alpha's gang page doesn't show the war"
    return f"war {w['warID']}"

@steps("gangs: a war attack moves 3 respect between the gangs")
def _():
    if "war" not in G:
        raise Skip("no war")
    join(P3, G["alpha"])
    sql(f"update gangs set gangRESPECT=100 where gangID in ({G['alpha']},{G['testers']})")
    ready(P1, P3, strong=[P1], weak=[P3])
    end, b = fight(S1, P3, "attackbeat.php")
    r = {x["gangID"]: int(x["gangRESPECT"]) for x in sql(f"select gangID, gangRESPECT from gangs where gangID in ({G['alpha']},{G['testers']})")}
    assert end == "attackbeat.php", f"ended {end}: {body(b, 200)}"
    assert r[str(G["alpha"])] == 97 and r[str(G["testers"])] == 103, f"respect {r}: {body(b, 200)}"
    return f"tester1 beat tester3; respect Alpha 100->97, Testers 100->103"

@steps("gangs: Alpha surrenders and Testers accept, ending the war")
def _():
    if "war" not in G:
        raise Skip("no war")
    st, b = S2.submit("yourgang.php?action=staff&act2=surrender", "act2=surrender", war=G["war"], msg="We give up"); clean(b, "surrender")
    s = one(f"select surID from surrenders where surWAR={G['war']}")
    assert s, f"no surrenders row: {body(b)}"
    st, b = S1.submit("yourgang.php?action=staff&act2=viewsurrenders", "act2=viewsurrenders", sur=s["surID"]); clean(b, "accept surrender")
    assert not one(f"select warID from gangwars where warID={G['war']}"), f"war still there: {body(b)}"
    assert not one(f"select surID from surrenders where surWAR={G['war']}"), "surrender row left behind"
    return f"surrender {s['surID']} accepted, war {G['war']} gone"

@steps("gangs: a member leaves the gang")
def _():
    join(P3, G["alpha"])
    st, b = S3.submit("yourgang.php?action=leave", "action=leave", submit=("submit", "Yes, leave!")); clean(b, "leave")
    assert gang_of(P3) == 0, f"still in gang {gang_of(P3)}: {body(b)}"
    return "tester3 gang -> 0"

@steps("gangs: the president kicks a member")
def _():
    join(P3, G["alpha"])
    st, b = S2.get("yourgang.php?action=members")
    f = next((f for f in parse_forms(b) if "action=kick" in f["action"] and any(x["name"] == "ID" and x["value"] == str(P3) for x in f["fields"])), None)
    assert f, f"no kick button for tester3: {body(b)}"
    st, b = post_form(S2, "yourgang.php?action=members", f); clean(b, "kick")
    assert gang_of(P3) == 0, f"still in gang: {body(b)}"
    return "tester3 kicked, gang -> 0"

@steps("combat: losing a fight ends on attacklost.php and is logged")
def _():
    sql(f"update users set gang=0 where userid in ({P2},{P3})")
    ready(P3, P2, strong=[P2], weak=[P3])
    n0 = int(one(f"select count(*) c from attacklogs where attacker={P3}")["c"])
    end, b = fight(S3, P2)
    n1 = int(one(f"select count(*) c from attacklogs where attacker={P3}")["c"])
    assert end == "attacklost.php" and n1 == n0 + 1, f"{end}, attacklogs {n0}->{n1}"
    return "lost, attacklogs row written"

# ---------------------------------------------------------------- battle tent

BOT = {}

@steps("battle tent: staff adds an NPC bot through staff_battletent.php")
def _():
    bid = make_player(A, "tentbot", "botpass123", user_level=0, money=0)
    assert U("user_level", bid) == "0", U("user_level", bid)
    if not one(f"select cb_npcid from challengebots where cb_npcid={bid}"):
        st, b = A.submit("staff_battletent.php?action=addbot", "addbot", userid=bid, money=750); clean(b, "addbot")
    r = one(f"select cb_npcid, cb_money from challengebots where cb_npcid={bid}")
    assert r and r["cb_money"] == "750", f"{r}"
    BOT["id"] = bid
    return f"bot {bid}: {r}"

@steps("battle tent: the bot is listed and challengeable")
def _():
    if not BOT:
        raise Skip("no bot")
    ready(P2, BOT["id"])
    sql(f"delete from challengesbeaten where userid={P2}")
    st, b = S2.get("battletent.php"); clean(b, "battletent")
    assert f"attack.php?ID={BOT['id']}" in b, body(b)
    return "Challenge link shown"

@steps("battle tent: a player loses to the bot; nothing is recorded")
def _():
    if not BOT:
        raise Skip("no bot")
    ready(P3, BOT["id"], strong=[BOT["id"]], weak=[P3])
    sql(f"update users set gang=0 where userid={P3}")
    m0 = int(U("money", P3))
    end, b = fight(S3, BOT["id"])
    n = one(f"select count(*) c from challengesbeaten where userid={P3}")["c"]
    assert end == "attacklost.php" and n == "0" and int(U("money", P3)) == m0, f"{end}, beaten rows {n}: {body(b, 200)}"
    return "lost; no challengesbeaten row, no bounty"

@steps("battle tent: beating the bot pays the bounty and records challengesbeaten")
def _():
    if not BOT:
        raise Skip("no bot")
    ready(P2, BOT["id"], strong=[P2], weak=[BOT["id"]])
    sql(f"delete from challengesbeaten where userid={P2}")
    sql(f"update users set gang=0 where userid={BOT['id']}")
    m0 = int(U("money", P2))
    end, b = fight(S2, BOT["id"], "attackbeat.php")
    n = one(f"select count(*) c from challengesbeaten where userid={P2} and npcid={BOT['id']}")["c"]
    m1 = int(U("money", P2))
    assert end == "attackbeat.php", f"ended {end}: {body(b, 200)}"
    assert n == "1" and m1 - m0 == 750, f"beaten rows {n}, money {m0}->{m1}: {body(b, 200)}"
    st, b = S2.get("battletent.php")
    assert "<i>Already</i>" in b, "battle tent still offers the challenge"
    return f"bounty +750, challengesbeaten 1, list says Already"

# ---------------------------------------------------------------- polls, newspaper, announcements

@steps("polls: staff with the manage_polls permission can open staff_polls.php")
def _():
    st, b = A.get("staff_polls.php?action=spoll")
    assert "You cannot access this area" not in b and "name='question'" in b, f"Administrator refused: {body(b, 120)}"
    uid = make_player(A, "pollstaff", player_pw("pollstaff"))
    if not one(f"select id from users_roles where userid={uid}"):
        sql(f"insert into users_roles (userid, staff_role) values ({uid}, 3)")
    st, b = Session("pollstaff", player_pw("pollstaff")).get("staff_polls.php?action=spoll")
    assert "You cannot access this area" in b, f"an Assistant (no manage_polls) got in: {body(b, 120)}"
    return "Administrator sees the form; an Assistant without manage_polls is refused"

_POLL_STAFF = []


def poll_staff():
    """Staff who can open staff_polls.php: the Administrator. As shipped the check is inverted (K16) and lets
    in only staff without manage_polls, so then the poll steps run as an Assistant, which is what a game would
    have to do."""
    if not _POLL_STAFF:
        st, b = A.get("staff_polls.php?action=spoll")
        if "You cannot access this area" in b:
            uid = make_player(A, "pollstaff", player_pw("pollstaff"))
            if not one(f"select id from users_roles where userid={uid}"):
                sql(f"insert into users_roles (userid, staff_role) values ({uid}, 3)")
            _POLL_STAFF.append(Session("pollstaff", player_pw("pollstaff")))
        else:
            _POLL_STAFF.append(A)
    return _POLL_STAFF[0]

@steps("polls: staff starts a poll through staff_polls.php")
def _():
    sql("update polls set active='0'")
    st, b = poll_staff().submit("staff_polls.php?action=spoll", "startpoll", question=f"Best city {RUN}?", choice1="Harbour", choice2="Downtown", hidden=0)
    clean(b, "startpoll")
    p = one(f"select id, active, choice1, choice2 from polls where question='Best city {RUN}?'")
    assert p and p["active"] == "1", f"{p}: {body(b)}"
    return str(p)

POLL = lambda: one(f"select * from polls where question='Best city {RUN}?'")

@steps("polls: a player votes once")
def _():
    p = POLL()
    if not p:
        raise Skip("no poll")
    setu("voted=''", P2)
    st, b = S2.get("polling.php"); clean(b, "polling booth")
    st, b = S2.submit("polling.php", "polling.php", poll=p["id"], choice=2); clean(b, "vote")
    p1 = POLL()
    assert p1["voted2"] == "1" and p1["votes"] == "1", f"{p1}: {body(b)}"
    return f"voted2 {p1['voted2']}, votes {p1['votes']}"

@steps("polls: a second vote in the same poll is refused")
def _():
    p = POLL()
    if not p or p["votes"] == "0":
        raise Skip("the first vote did not land (K17), so a second vote can't be tried")
    # A vote needs its poll's ballot token, and the booth only shows a ballot for a poll you haven't voted in.
    # Hide this player's vote for a moment to get this poll's ballot, put the vote back, then send the ballot:
    # the booth must refuse it for the vote already recorded.
    saved = one(f"select voted from users where userid={P2}")["voted"]
    sql(f"update users set voted='' where userid={P2}")
    try:
        st, b = S2.get("polling.php")
    finally:
        sql("update users set voted='" + saved.replace("\\", "\\\\").replace("'", "''") + f"' where userid={P2}")
    f = next((f for f in parse_forms(b) if f["action"] == "polling.php"
              and any(x["name"] == "poll" and x["value"] == p["id"] for x in f["fields"])), None)
    assert f, f"no ballot for the poll on the booth: {body(b)}"
    assert one(f"select voted from users where userid={P2}")["voted"] == saved, "the vote record was not put back"
    st, b = post_form(S2, "polling.php", f, poll=p["id"], choice=1); clean(b, "second vote")
    p1 = POLL()
    assert "already voted" in b and p1["votes"] == p["votes"], f"{p} -> {p1}: {body(b)}"
    return "You've already voted"

@steps("polls: staff ends the poll")
def _():
    p = POLL()
    if not p:
        raise Skip("no poll")
    st, b = poll_staff().submit("staff_polls.php?action=endpoll", "endpoll", poll=p["id"]); clean(b, "endpoll")
    assert POLL()["active"] == "0", body(b)
    st, b = S3.post("polling.php", {"poll": p["id"], "choice": 1})
    assert POLL()["votes"] == p["votes"], "a vote landed in a closed poll"
    return "active 0, no more votes counted"

@steps("polls: the closed poll shows on polls_view.php")
def _():
    if not POLL():
        raise Skip("no poll")
    st, b = S2.get("polls_view.php"); clean(b, "polls_view")
    assert f"Best city {RUN}?" in b, "closed poll not on polls_view.php"
    return "listed"

@steps("newspaper: staff edits the paper through staff_special.php and players see it")
def _():
    st, b = A.submit("staff_special.php?action=editnews", "subnews", newspaper=f"Extra! Extra! Run {RUN}"); clean(b, "subnews")
    r = one("select content from papercontent")
    assert r and f"Run {RUN}" in r["content"], r
    st, b = S2.get("newspaper.php"); clean(b, "newspaper")
    assert f"Extra! Extra! Run {RUN}" in b, body(b)
    return "papercontent updated, shown on newspaper.php"

@steps("announcements: staff announcement shows up and bumps every player's counter")
def _():
    before = {r["userid"]: int(r["new_announcements"]) for r in sql("select userid, new_announcements from users")}
    st, b = A.submit("staff.php?action=announce", "announce", text=f"Server maintenance {RUN}"); clean(b, "announce")
    after = {r["userid"]: int(r["new_announcements"]) for r in sql("select userid, new_announcements from users")}
    assert all(after[u] == before[u] + 1 for u in before), "not every player's counter went up by one"
    st, b = S2.get("index.php")
    assert "Announcements (" in b and f"Announcements ({after[str(P2)]})" in b, "menu counter not shown"
    st, b = S2.get("announcements.php"); clean(b, "announcements")
    assert f"Server maintenance {RUN}" in b, body(b)
    n = int(U("new_announcements", P2))
    assert n == 0, f"counter not cleared after reading ({n})"
    return f"counter +1 for {len(after)} users, shown, cleared to 0 after reading"

steps.done()
