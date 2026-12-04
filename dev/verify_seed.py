#!/usr/bin/env python3
"""Stage 1 of the functional pass: staff tools create game content and a test player.
Every step goes through the real staff forms (CSRF tokens included) and is checked in the DB.
Writes out/verify-seed.json. Run after reset.sh + install.sh.
Adapted from the MCCodes v2.5 harness (dev/verify_seed.py)."""
import os, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import BASE, Session, ENV, sql, one, text, Steps, clean, body, sql_player

steps = Steps("seed")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
P_USER, P_PASS = "tester1", ENV["ADMIN_PASS"][::-1]


def anon_get(path):
    try:
        r = urllib.request.urlopen(BASE + "/" + path, timeout=30)
        return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


@steps("installer: removed itself after install, and its header and footer")
def _():
    out = {p: anon_get(p)[0] for p in ("installer.php", "installer_head.php", "installer_foot.php")}
    assert all(v == 404 for v in out.values()), f"still answering: {out}"
    return f"{out}"


@steps("installer: config.php written and the admin can log in")
def _():
    st, b = A.get("index.php"); clean(b, "index")
    assert ENV["ADMIN_USER"] in b, f"admin name not on the home page: {body(b)}"
    r = one(f"select userid, user_level from users where login_name='{ENV['ADMIN_USER']}'")
    assert r and r["user_level"] == "2", r
    return f"admin userid {r['userid']}, user_level 2"


@steps("staff: home page loads on a fresh install")
def _():
    st, b = A.get("staff.php"); clean(b, "staff home")
    assert st == 200, f"status {st}"
    return "staff.php 200, no errors"


@steps("staff: create player tester1 (staff Create user)")
def _():
    st, b = A.submit("staff_users.php?action=newuser", "newusersub", username=P_USER, login_name=P_USER,
                     email="tester1@example.test", userpass=P_PASS, user_level=1, level=1, money=2000000,
                     crystals=500, donatordays=0, gender="Female", strength=10, agility=10, guard=10, labour=10, iq=10)
    clean(b, "newusersub")
    r = one(f"select u.userid,u.money,u.crystals,u.user_level,s.strength from users u join userstats s using(userid) where login_name='{P_USER}'")
    assert r, f"no users row: {body(b)}"
    assert r["user_level"] == "1", r
    return f"userid {r['userid']} money {r['money']} crystals {r['crystals']}"


# Strict SQL mode stops staff Create user (K2). Every later check needs tester1, so if the form failed,
# make the same row with the insert loose mode would have done, and say so.
if not one(f"select userid from users where login_name='{P_USER}'"):
    sql_player(P_USER, P_PASS, money=2000000, crystals=500, gender="Female")
    print("NOTE        tester1 made with SQL (staff Create user failed); its plain md5 password moves to a salted hash on first log-in")


@steps("staff: item types + 3 items (weapon, armour, will potion)")
def _():
    for n in ("Weapons", "Armour", "Potions"):
        st, b = A.submit("staff_items.php?action=newitemtype", "newitemtype", name=n); clean(b, "newitemtype")
    types = {r["itmtypename"]: r["itmtypeid"] for r in sql("select * from itemtypes")}
    assert len(types) >= 3, f"itemtypes {types}"
    st, b = A.submit("staff_items.php?action=newitem", "newitemsub", itmname="Rusty Pipe", itmdesc="A pipe.",
                     itmtype=types["Weapons"], itmbuyable="on", itmbuyprice=1000, itmsellprice=500, weapon=12, armor=0); clean(b, "newitem weapon")
    st, b = A.submit("staff_items.php?action=newitem", "newitemsub", itmname="Leather Vest", itmdesc="A vest.",
                     itmtype=types["Armour"], itmbuyable="on", itmbuyprice=1500, itmsellprice=700, weapon=0, armor=8); clean(b, "newitem armour")
    st, b = A.submit("staff_items.php?action=newitem", "newitemsub", itmname="Will Potion", itmdesc="Refills will.",
                     itmtype=types["Potions"], itmbuyable="on", itmbuyprice=200, itmsellprice=50, weapon=0, armor=0,
                     effect1on=1, effect1stat="will", effect1dir="pos", effect1amount=100, effect1type="percent"); clean(b, "newitem potion")
    rows = sql("select itmid,itmname,itmbuyprice,weapon,armor,effect1_on,effect1 from items")
    assert len(rows) == 3, rows
    return "; ".join(f"{r['itmid']}:{r['itmname']} w{r['weapon']} a{r['armor']} e1={r['effect1_on']}" for r in rows)


@steps("staff: city + shop + stock")
def _():
    st, b = A.submit("staff_cities.php?action=addcity", "addcity", name="Harbour", desc="Second city", minlevel=1); clean(b, "addcity")
    st, b = A.submit("staff_shops.php?action=newshop", "newshopsub", sn="General Store", sd="Sells stuff", sl=1); clean(b, "newshop")
    shop = one("select shopID from shops")["shopID"]
    for itm in sql("select itmid from items"):
        st, b = A.submit("staff_shops.php?action=newstock", "newstocksub", shop=shop, item=itm["itmid"]); clean(b, "newstock")
    n = one("select count(*) c from shopitems")["c"]
    assert n == "3", f"shopitems {n}"
    return f"cities {one('select count(*) c from cities')['c']}, shop {shop}, stock rows {n}"


@steps("staff: crime group + crime")
def _():
    st, b = A.submit("staff_crimes.php?action=newcrimegroup", "newcrimegroupsub", cgNAME="Petty", cgORDER=1); clean(b, "crimegroup")
    g = one("select cgID from crimegroups")["cgID"]
    st, b = A.submit("staff_crimes.php?action=newcrime", "newcrimesub", name="Pickpocket", brave=1,
                     percform="((WILL*0.8)/2.5)+(LEVEL/4)", money=100, crys=0, group=g,
                     itext="You try a pocket.", stext="You got {money}!", ftext="You failed.", jtext="Caught!",
                     jailtime=2, jailreason="Pickpocketing", crimexp=5); clean(b, "newcrime")
    r = one("select crimeID,crimeNAME,crimeBRAVE,crimeGROUP from crimes")
    assert r, "no crime row"
    return str(r)


@steps("staff: course")
def _():
    st, b = A.submit("staff_courses.php?action=addcourse", "addcourse", name="Basic Fitness", desc="Train up", cost=100,
                     energy=1, days=1, str=5, agil=5, gua=5, lab=5, iq=5); clean(b, "addcourse")
    r = one("select * from courses"); assert r, "no course"
    return f"course {r.get('crID')} {r.get('crNAME')} days {r.get('crDAYS')}"


@steps("staff: job + rank")
def _():
    st, b = A.submit("staff_jobs.php?action=newjob", "newjob", jNAME="Dock Worker", jDESC="Lift boxes", jOWNER="Harbour Co",
                     jrNAME="Loader", jrPAY=50, jrSTRG=1, jrLABOURG=1, jrIQG=0, jrSTRN=1, jrLABOURN=1, jrIQN=1); clean(b, "newjob")
    j = one("select * from jobs"); r = one("select * from jobranks")
    assert j and r, f"job {j} rank {r}"
    return f"job {j['jID']} firstrank {j.get('jFIRST')} rank {r['jrID']}"


@steps("staff: house")
def _():
    st, b = A.submit("staff_houses.php?action=addhouse", "addhouse", name="Flat", price=1000, will=150); clean(b, "addhouse")
    r = one("select hID from houses where hNAME='Flat'")
    assert r, f"no house row: {body(b)}"
    return str(sql("select hID,hNAME,hPRICE,hWILL from houses"))


@steps("staff: forum")
def _():
    st, b = A.submit("staff_forums.php?action=addforum", "addforum", name="General", desc="Chat", auth="public"); clean(b, "addforum")
    r = one("select * from forum_forums"); assert r, "no forum"
    return f"forum {r['ff_id']} {r['ff_name']} auth {r['ff_auth']}"


@steps("installer: cron clock starts at install time")
def _():
    rows = sql("select name, last_run, TIMESTAMPDIFF(HOUR, last_run, NOW()) h from cron_times")
    old = [r for r in rows if int(r["h"]) > 24]
    assert len(rows) == 4 and not old, f"cron_times: {rows}"
    return "all four crons start within the last day: " + ", ".join(f"{r['name']} {r['last_run']}" for r in rows)


@steps("staff: job rank with 0 requirements can be created")
def _():
    st, b = A.submit("staff_jobs.php?action=newjob", "newjob", jNAME="Courier", jDESC="Deliver parcels", jOWNER="Harbour Co",
                     jrNAME="Runner", jrPAY=20, jrSTRG=0, jrLABOURG=1, jrIQG=0, jrSTRN=0, jrLABOURN=0, jrIQN=0); clean(b, "newjob 0 reqs")
    r = one("select jID from jobs where jNAME='Courier'")
    assert r, f"job with zero requirements was not created: {body(b, 160)}"
    return f"job {r['jID']} created with requirements 0/0/0"


@steps("staff: Fire Cron runs a cron while timestamp mode is on")
def _():
    n0 = int(one("select count(*) c from logs_cron_runtimes where cron='minute-1'")["c"])
    st, b = A.submit("staff.php?action=fire-cron", "fire-cron", cron="minute-1", submit=("submit", "")); clean(b, "fire-cron")
    n1 = int(one("select count(*) c from logs_cron_runtimes where cron='minute-1'")["c"])
    assert "cron fired" in b and n1 >= n0 + 1, f"fired? {'cron fired' in b}, runtimes {n0}->{n1}: {body(b, 200)}"
    return f"minute-1 fired, runtimes {n0}->{n1}"


@steps("staff: Fire Cron runs a cron when timestamp mode is off")
def _():
    sql("update settings set conf_value='0' where conf_name='use_timestamps_over_crons'")
    try:
        n0 = int(one("select count(*) c from logs_cron_runtimes where cron='minute-1'")["c"])
        st, b = A.submit("staff.php?action=fire-cron", "fire-cron", cron="minute-1", submit=("submit", "")); clean(b, "fire-cron")
        n1 = int(one("select count(*) c from logs_cron_runtimes where cron='minute-1'")["c"])
        assert "cron fired" in b and n1 == n0 + 1, f"fired? {'cron fired' in b}, runtimes {n0}->{n1}: {body(b, 200)}"
    finally:
        sql("update settings set conf_value='1' where conf_name='use_timestamps_over_crons'")
    return f"fired minute-1 (runtimes {n0}->{n1})"


steps.done()
