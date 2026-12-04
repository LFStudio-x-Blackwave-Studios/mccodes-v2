#!/usr/bin/env python3
"""Extended checks, part 6 (v2 only): every staff tool page opens, and the edit, delete and second-step forms
work. The v2.5 harness only drove the "add" forms; MCCodes v2 runs with strict_types, so a form that passes a
database string where a typed helper wants an int crashes, and only driving the real edit forms shows that.
Each tool makes its own throwaway object (through the staff add forms, or SQL where there is no add form),
then edits or deletes it and checks the database. Run after verify_seed.py. Writes out/verify-stafftools.json."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import (Session, ENV, sql, one, Steps, Skip, clean, body, U, setu, parse_forms, post_form,
                    make_player, player_pw)

steps = Steps("stafftools")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
T = make_player(A, "tester3", player_pw("tester3"), money=200000, crystals=100)
RUN = str(int(time.time()))[-5:]


def two_step(page, sel_action, edit_action, sel=None, **edit):
    """Open a staff tool, pick an object in its first form, then submit the edit form that comes back."""
    st, b = A.submit(page, sel_action, **(sel or {}))
    clean(b, f"{page} pick")
    f = next((f for f in parse_forms(b) if edit_action in f["action"]), None)
    assert f, f"{page}: no form ~ {edit_action} after picking: {body(b, 200)}"
    st, b = post_form(A, page, f, **edit)
    clean(b, f"{page} save")
    return b


@steps("staff menu: every link in the staff menu opens without an error")
def _():
    st, b = A.get("staff.php"); clean(b, "staff.php")
    links = sorted(set(re.findall(r"href='((?:staff[_a-z]*)\.php(?:\?[^']*)?)'", b)))
    bad = []
    for l in links:
        st, p = A.get(l.replace("&amp;", "&"))
        try:
            clean(p, l)
            if st >= 500:
                bad.append(f"{l}: HTTP {st}")
        except AssertionError as e:
            bad.append(f"{l}: {str(e)[:150]}")
    assert not bad, f"{len(bad)} of {len(links)}: " + " || ".join(bad)
    return f"{len(links)} pages"


# ---------------------------------------------------------------- items

@steps("items: staff edits an item (edit form shows and saves)")
def _():
    iid = one("select itmid from items where itmname='Rusty Pipe'")["itmid"]
    b = two_step("staff_items.php?action=edititem", "edititemform", "edititemsub", {"item": iid}, itmsellprice=555)
    r = one(f"select itmsellprice, itmname from items where itmid={iid}")
    assert r["itmsellprice"] == "555" and r["itmname"] == "Rusty Pipe", f"{r}: {body(b)}"
    return f"item {iid} sell price -> 555"


@steps("items: staff deletes an item")
def _():
    A.submit("staff_items.php?action=newitem", "newitemsub", itmname=f"Junk{RUN}", itmdesc="Junk", itmtype=1,
             itmbuyable="on", itmbuyprice=1, itmsellprice=1, weapon=0, armor=0)
    iid = one(f"select itmid from items where itmname='Junk{RUN}'")["itmid"]
    sql(f"insert into inventory (inv_itemid, inv_userid, inv_qty) values ({iid}, {T}, 2)")
    st, b = A.submit("staff_items.php?action=killitem", "killitemsub", item=iid); clean(b, "killitemsub")
    assert not one(f"select itmid from items where itmid={iid}"), f"item still there: {body(b)}"
    assert not one(f"select inv_id from inventory where inv_itemid={iid}"), "inventory rows left behind"
    return f"item {iid} and its inventory rows deleted"


# ---------------------------------------------------------------- crimes

@steps("crimes: staff edits a crime")
def _():
    cid = one("select crimeID from crimes order by crimeID limit 1")["crimeID"]
    b = two_step("staff_crimes.php?action=editcrime", "editcrimeform", "editcrimesub", {"crime": cid}, crimeSUCCESSMUNY=150)
    r = one(f"select crimeSUCCESSMUNY from crimes where crimeID={cid}")
    assert r["crimeSUCCESSMUNY"] == "150", f"{r}: {body(b)}"
    return f"crime {cid} money -> 150"


@steps("crimes: staff edits a crime group")
def _():
    gid = one("select cgID from crimegroups order by cgID limit 1")["cgID"]
    b = two_step("staff_crimes.php?action=editcrimegroup", "editcrimegroupform", "editcrimegroupsub",
                 {"crimeGROUP": gid}, cgNAME="Petty Crimes")
    r = one(f"select cgNAME from crimegroups where cgID={gid}")
    assert r["cgNAME"] == "Petty Crimes", f"{r}: {body(b)}"
    return f"group {gid} renamed"


@steps("crimes: staff reorders the crime groups")
def _():
    st, b = A.submit("staff_crimes.php?action=reorder", "reorder"); clean(b, "reorder")
    assert "reordered" in b.lower() or "order" in b.lower(), body(b)
    return body(b, 80)


@steps("crimes: staff deletes a crime")
def _():
    gid = one("select cgID from crimegroups order by cgID limit 1")["cgID"]
    A.submit("staff_crimes.php?action=newcrime", "newcrimesub", name=f"Gone{RUN}", brave=1, percform="50", money=1,
             crys=0, group=gid, itext="a", stext="b", ftext="c", jtext="d", jailtime=1, jailreason="e", crimexp=1)
    cid = one(f"select crimeID from crimes where crimeNAME='Gone{RUN}'")["crimeID"]
    st, b = A.get("staff_crimes.php?action=delcrime"); clean(b, "delcrime form")
    st, b = A.submit("staff_crimes.php?action=delcrime&step=1", "delcrime", crime=cid); clean(b, "delcrime")
    f = next((f for f in parse_forms(b) if "step=3" in f["action"]), None)
    assert f, f"no confirm form: {body(b)}"
    st, b = post_form(A, "staff_crimes.php", f, yesorno="Yes"); clean(b, "delcrime confirm")
    assert not one(f"select crimeID from crimes where crimeID={cid}"), f"crime still there: {body(b)}"
    return f"crime {cid} deleted"


@steps("crimes: staff deletes a crime group, moving its crimes to another group")
def _():
    A.submit("staff_crimes.php?action=newcrimegroup", "newcrimegroupsub", cgNAME=f"Spare{RUN}", cgORDER=100 + int(RUN))
    gid = one(f"select cgID from crimegroups where cgNAME='Spare{RUN}'")["cgID"]
    keep = one(f"select cgID from crimegroups where cgID<>{gid} order by cgID limit 1")["cgID"]
    st, b = A.get("staff_crimes.php?action=delcrimegroup"); clean(b, "delcrimegroup form")
    b = two_step("staff_crimes.php?action=delcrimegroup&step=1", "delcrimegroup", "delcrimegroup",
                 {"crimeGROUP": gid}, crimeGROUP2=keep)
    assert not one(f"select cgID from crimegroups where cgID={gid}"), f"group still there: {body(b)}"
    return f"group {gid} deleted"


# ---------------------------------------------------------------- cities, courses, houses, forums, shops

@steps("cities: staff edits and deletes a city")
def _():
    A.submit("staff_cities.php?action=addcity", "addcity", name=f"Town{RUN}", desc="A test town", minlevel=1)
    cid = one(f"select cityid from cities where cityname='Town{RUN}'")["cityid"]
    b = two_step("staff_cities.php?action=editcity", "editcity", "editcity", {"city": cid}, minlevel=3)
    assert one(f"select cityminlevel from cities where cityid={cid}")["cityminlevel"] == "3", body(b)
    st, b = A.submit("staff_cities.php?action=delcity", "delcity", city=cid); clean(b, "delcity")
    assert not one(f"select cityid from cities where cityid={cid}"), body(b)
    return f"city {cid} minlevel 3, then deleted"


@steps("courses: staff edits and deletes a course")
def _():
    A.submit("staff_courses.php?action=addcourse", "addcourse", name=f"Course{RUN}", desc="A test course", cost=10, energy=1,
             days=2, str=1, agil=1, gua=1, lab=1, iq=1)
    cid = one(f"select crID from courses where crNAME='Course{RUN}'")["crID"]
    b = two_step("staff_courses.php?action=editcourse", "editcourse", "editcourse", {"course": cid}, cost=25)
    assert one(f"select crCOST from courses where crID={cid}")["crCOST"] == "25", body(b)
    st, b = A.submit("staff_courses.php?action=delcourse", "delcourse", course=cid); clean(b, "delcourse")
    assert not one(f"select crID from courses where crID={cid}"), body(b)
    return f"course {cid} cost 25, then deleted"


@steps("houses: staff edits and deletes a house")
def _():
    A.submit("staff_houses.php?action=addhouse", "addhouse", name=f"Hut{RUN}", price=5, will=1000 + int(RUN))
    hid = one(f"select hID from houses where hNAME='Hut{RUN}'")["hID"]
    b = two_step("staff_houses.php?action=edithouse", "edithouse", "edithouse", {"house": hid}, price=9)
    assert one(f"select hPRICE from houses where hID={hid}")["hPRICE"] == "9", body(b)
    st, b = A.submit("staff_houses.php?action=delhouse", "delhouse", house=hid); clean(b, "delhouse")
    assert not one(f"select hID from houses where hID={hid}"), body(b)
    return f"house {hid} price 9, then deleted"


@steps("forums: staff edits and deletes a forum")
def _():
    A.submit("staff_forums.php?action=addforum", "addforum", name=f"Board{RUN}", desc="A test board", auth="public")
    fid = one(f"select ff_id from forum_forums where ff_name='Board{RUN}'")["ff_id"]
    keep = one(f"select ff_id from forum_forums where ff_id<>{fid} and ff_auth='public' order by ff_id limit 1")["ff_id"]
    b = two_step("staff_forums.php?action=editforum", "editforum", "editforum", {"id": fid}, desc="Edited")
    assert one(f"select ff_desc from forum_forums where ff_id={fid}")["ff_desc"] == "Edited", body(b)
    st, b = A.submit("staff_forums.php?action=delforum", "delforum", forum=fid, forum2=keep); clean(b, "delforum")
    assert not one(f"select ff_id from forum_forums where ff_id={fid}"), body(b)
    return f"forum {fid} edited, then deleted"


@steps("shops: staff deletes a shop and its stock")
def _():
    A.submit("staff_shops.php?action=newshop", "newshopsub", sn=f"Stall{RUN}", sd="A small stall", sl=1)
    sid = one(f"select shopID from shops where shopNAME='Stall{RUN}'")["shopID"]
    sql(f"insert into shopitems (sitemSHOP, sitemITEMID) values ({sid}, 1)")
    st, b = A.submit("staff_shops.php?action=delshop", "delshop", shop=sid); clean(b, "delshop")
    assert not one(f"select shopID from shops where shopID={sid}"), body(b)
    assert not one(f"select sitemID from shopitems where sitemSHOP={sid}"), "stock rows left behind"
    return f"shop {sid} and its stock deleted"


# ---------------------------------------------------------------- jobs

@steps("jobs: staff edits a job")
def _():
    jid = one("select jID from jobs order by jID limit 1")["jID"]
    b = two_step("staff_jobs.php?action=jobedit", "jobedit", "jobedit", {"jID": jid}, jOWNER="Harbour Ltd")
    assert one(f"select jOWNER from jobs where jID={jid}")["jOWNER"] == "Harbour Ltd", body(b)
    return f"job {jid} owner changed"


@steps("jobs: staff adds a rank to a job")
def _():
    jid = one("select jID from jobs order by jID limit 1")["jID"]
    st, b = A.submit("staff_jobs.php?action=newjobrank", "newjobrank", jrNAME=f"Foreman{RUN}", jrPAY=80, jrJOB=jid,
                     jrSTRG=1, jrLABOURG=1, jrIQG=1, jrSTRN=2, jrLABOURN=2, jrIQN=2)
    clean(b, "newjobrank")
    assert one(f"select jrID from jobranks where jrNAME='Foreman{RUN}'"), body(b)
    return "rank added"


@steps("jobs: staff edits a job rank")
def _():
    rid = one("select jrID from jobranks order by jrID limit 1")["jrID"]
    b = two_step("staff_jobs.php?action=jobrankedit", "jobrankedit", "jobrankedit", {"jrID": rid}, jrPAY=55)
    assert one(f"select jrPAY from jobranks where jrID={rid}")["jrPAY"] == "55", body(b)
    return f"rank {rid} pay -> 55"


@steps("jobs: staff deletes a job rank and a job")
def _():
    st, b = A.submit("staff_jobs.php?action=newjob", "newjob", jNAME=f"Temp{RUN}", jDESC="Short work", jOWNER="Temp Co", jrNAME="First",
                     jrPAY=1, jrSTRG=1, jrLABOURG=1, jrIQG=1, jrSTRN=1, jrLABOURN=1, jrIQN=1)
    jid = one(f"select jID from jobs where jNAME='Temp{RUN}'")["jID"]
    A.submit("staff_jobs.php?action=newjobrank", "newjobrank", jrNAME=f"Second{RUN}", jrPAY=2, jrJOB=jid,
             jrSTRG=1, jrLABOURG=1, jrIQG=1, jrSTRN=1, jrLABOURN=1, jrIQN=1)
    rid = one(f"select jrID from jobranks where jrNAME='Second{RUN}'")["jrID"]
    st, b = A.submit("staff_jobs.php?action=jobrankdele", "jobrankdele", jrID=rid); clean(b, "jobrankdele")
    assert not one(f"select jrID from jobranks where jrID={rid}"), body(b)
    st, b = A.submit("staff_jobs.php?action=jobdele", "jobdele", jID=jid); clean(b, "jobdele")
    assert not one(f"select jID from jobs where jID={jid}"), body(b)
    return f"rank {rid} and job {jid} deleted"


# ---------------------------------------------------------------- users

@steps("users: staff edits a user (edit form shows and saves)")
def _():
    b = two_step("staff_users.php?action=edituser", "edituserform", "editusersub", {"user": T}, money=123456)
    assert U("money", T) == "123456", body(b)
    return "money -> 123456"


@steps("users: staff views a player's inventory and deletes an item from it")
def _():
    sql(f"delete from inventory where inv_userid={T}")
    sql(f"insert into inventory (inv_itemid, inv_userid, inv_qty) values (1, {T}, 3)")
    st, b = A.submit("staff_users.php?action=invbeg", "invuser", user=T); clean(b, "invuser")
    f = next((f for f in parse_forms(b) if "deleinv" in f["action"]), None)
    assert f, f"no Delete button: {body(b)}"
    st, b = post_form(A, "staff_users.php", f); clean(b, "deleinv")
    assert not one(f"select inv_id from inventory where inv_userid={T}"), body(b)
    return "inventory listed, item removed"


@steps("users: staff forces a player to log out")
def _():
    st, b = A.submit("staff_users.php?action=forcelogout", "forcelogout", userid=T); clean(b, "forcelogout")
    assert U("force_logout", T) == "1", body(b)
    setu("force_logout=0", T)
    return "force_logout 1"


@steps("users: player reports page lists a report and staff clear it")
def _():
    sql(f"insert into preports (prREPORTER, prREPORTED, prTEXT) values ({T}, 1, 'verify report {RUN}')")
    st, b = A.get("staff_users.php?action=reportsview"); clean(b, "reportsview")
    assert f"verify report {RUN}" in b, body(b)
    f = next((f for f in parse_forms(b) if "repclear" in f["action"]), None)
    assert f, "no Clear button"
    st, b = post_form(A, "staff_users.php", f); clean(b, "repclear")
    assert not one(f"select prID from preports where prTEXT='verify report {RUN}'"), body(b)
    return "listed and cleared"


@steps("users: staff deletes a user")
def _():
    uid = make_player(A, f"gone{RUN}", "abc12345")
    b = two_step("staff_users.php?action=deluser", "deluser", "deluser", {"user": uid})
    assert not one(f"select userid from users where userid={uid}"), body(b)
    assert not one(f"select userid from userstats where userid={uid}"), "userstats row left behind"
    return f"user {uid} deleted"


# ---------------------------------------------------------------- punishments, battle tent, gangs, special

@steps("punishments: staff edits a federal jail sentence and lifts it")
def _():
    setu("fedjail=1", T)
    sql(f"delete from fedjail where fed_userid={T}")
    sql(f"insert into fedjail (fed_userid, fed_days, fed_jailedby, fed_reason) values ({T}, 5, 1, 'verify')")
    st, b = A.submit("staff_punit.php?action=fedeform", "fedesub", user=T, days=2, reason="shorter"); clean(b, "fedesub")
    assert one(f"select fed_days from fedjail where fed_userid={T}")["fed_days"] == "2", body(b)
    st, b = A.submit("staff_punit.php?action=unfedform", "unfedsub", user=T); clean(b, "unfedsub")
    assert U("fedjail", T) == "0" and not one(f"select fed_id from fedjail where fed_userid={T}"), body(b)
    return "5 days -> 2, then released"


@steps("punishments: staff lifts a mail ban and a forum ban")
def _():
    setu("mailban=3, mb_reason='x', forumban=3, fb_reason='x'", T)
    st, b = A.submit("staff_punit.php?action=unmailform", "unmailsub", user=T); clean(b, "unmailsub")
    st, b2 = A.submit("staff_punit.php?action=unforumform", "unforumsub", user=T); clean(b2, "unforumsub")
    mb, fb = U("mailban", T), U("forumban", T)
    setu("mailban=0, forumban=0", T)
    assert (mb, fb) == ("0", "0"), f"mailban {mb}, forumban {fb}: {body(b)} / {body(b2)}"
    return "both lifted"


@steps("battle tent: staff edits and removes a bot")
def _():
    bid = make_player(A, f"bot{RUN}", "botpass123", user_level=0, money=0)
    sql(f"insert into challengebots (cb_npcid, cb_money) values ({bid}, 100)")
    b = two_step("staff_battletent.php?action=editbot", "editbot", "editbot", {"userid": bid}, money=250)
    assert one(f"select cb_money from challengebots where cb_npcid={bid}")["cb_money"] == "250", body(b)
    st, b = A.submit("staff_battletent.php?action=delbot", "delbot", userid=bid); clean(b, "delbot")
    assert not one(f"select cb_npcid from challengebots where cb_npcid={bid}"), body(b)
    return f"bot {bid} money 250, then removed"


@steps("gangs: staff opens a gang's record, credits it and edits it")
def _():
    g = one("select gangID from gangs order by gangID limit 1")
    if not g:
        raise Skip("no gang yet (verify_social.py makes them)")
    gid = g["gangID"]
    st, b = A.submit("staff_gangs.php?action=grecord", "grecord", gang=gid, reason="verify"); clean(b, "grecord")
    m0 = int(one(f"select gangMONEY from gangs where gangID={gid}")["gangMONEY"])
    st, b = A.submit("staff_gangs.php?action=gcredit", "gcredit", gang=gid, money=100, crystals=1); clean(b, "gcredit")
    f = next((f for f in parse_forms(b) if "gcredit" in f["action"]), None)
    assert f, f"no confirm form: {body(b)}"
    st, b = post_form(A, "staff_gangs.php", f, reason="verify"); clean(b, "gcredit confirm")
    m1 = int(one(f"select gangMONEY from gangs where gangID={gid}")["gangMONEY"])
    assert m1 == m0 + 100, f"gang money {m0}->{m1}: {body(b)}"
    st, b = A.submit("staff_gangs.php?action=gedit", "gedit", gang=gid); clean(b, "gedit")
    links = re.findall(r"href=['\"]?(staff_gangs\.php\?action=gedit_[^'\" >]*)", b)
    forms = [f["action"] for f in parse_forms(b)]
    bad = []
    for l in links:
        st, p = A.get(l.replace("&amp;", "&"))
        try:
            clean(p, l)
        except AssertionError as e:
            bad.append(str(e)[:150])
    assert not bad, " || ".join(bad)
    return f"record shown, +100 money, edit menu with {len(links) or len(forms)} pages, all open"


@steps("special: staff gives a player a donator pack")
def _():
    d0 = int(U("donatordays", T))
    st, b = A.submit("staff_special.php?action=givedpform", "givedpsub", user=T, type=1); clean(b, "givedpsub")
    assert int(U("donatordays", T)) == d0 + 30, f"donatordays {d0}->{U('donatordays', T)}: {body(b)}"
    return "donator days +30"



@steps("logs: the failed-crons page lists failures from the first page on")
def _():
    sql("insert into logs_cron_fails (cron, method, message, handled) values "
        f"('tools-test', 'a', 'first failure {RUN}', 0), ('tools-test', 'b', 'second failure {RUN}', 0)")
    try:
        st, b = A.get("staff_logs.php?action=cron-fails"); clean(b, "cron-fails")
        shown = [m for m in (f"first failure {RUN}", f"second failure {RUN}") if m in b]
        assert len(shown) == 2, f"page 1 shows {shown}: {body(b, 200)}"
        return "both failures listed on page 1"
    finally:
        sql("delete from logs_cron_fails where cron='tools-test'")

steps.done()
