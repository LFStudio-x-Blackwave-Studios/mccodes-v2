#!/usr/bin/env python3
"""Stage 2 of the functional pass: a player (tester1) uses the content staff created in stage 1.
Each step drives the real pages/forms and checks the database moved the way the feature says it should.
Writes out/verify-play.json. Adapted from the MCCodes v2.5 harness (dev/verify_play.py)."""
import os, re, sys
from urllib.parse import urljoin  # redirects are relative now (L7): resolve them like a browser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import BASE, Session, ENV, sql, one, text, parse_forms, Steps, clean, body as _body, HTTPS_BOUNCES

steps = Steps("play")
step = steps
P_USER, P_PASS = "tester1", ENV["ADMIN_PASS"][::-1]

def body(page):
    return _body(page, 300)

def U(col, who=P_USER):
    return one(f"select u.*, s.* from users u join userstats s using(userid) where login_name='{who}'")[col]

def setu(sqlset, who=P_USER):
    sql(f"update users set {sqlset} where login_name='{who}'")

def follow(page, pattern):
    """Open page, then the first link on it matching pattern (once fixed, action links carry a CSRF token)."""
    st, b = P.get(page); clean(b, page)
    m = re.search(r"href=['\"]?(" + pattern + r"[^'\" >]*)", b)
    assert m, f"no link ~ {pattern} on {page}: {body(b)}"
    return P.get(m.group(1).replace("&amp;", "&"))

A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
P = Session(P_USER, P_PASS)
PID = int(U("userid"))

@step("player: index/home shows stats")
def _():
    st, b = P.get("index.php"); clean(b, "index")
    assert P_USER in b, "username not on home"
    return body(b)[:120]

@step("player: gym trains strength, spends energy")
def _():
    s0, e0 = float(U("strength")), int(U("energy"))
    st, b = P.submit("gym.php", "gym.php", stat="Strength", amnt=2); clean(b, "gym")
    s1, e1 = float(U("strength")), int(U("energy"))
    assert s1 > s0 and e1 == e0 - 2, f"strength {s0}->{s1}, energy {e0}->{e1}: {body(b)}"
    return f"strength {s0}->{s1}, energy {e0}->{e1}"

@step("player: crime runs, spends brave, pays or jails")
def _():
    b0, m0, x0 = int(U("brave")), int(U("money")), float(U("exp"))
    st, b = follow("criminal.php", r"docrime\.php\?c=1\b"); clean(b, "docrime")
    b1, m1, x1, j1 = int(U("brave")), int(U("money")), float(U("exp")), int(U("jail"))
    assert b1 == b0 - 1, f"brave {b0}->{b1}: {body(b)}"
    assert m1 > m0 or j1 > 0 or "fail" in b.lower(), f"no outcome: money {m0}->{m1} jail {j1}: {body(b)}"
    return f"brave {b0}->{b1}, money {m0}->{m1}, exp {x0}->{x1}, jail {j1}: {body(b)[:100]}"

@step("player: education enrol")
def _():
    setu("jail=0, hospital=0")
    m0 = int(U("money"))
    st, b = follow("education.php", r"education\.php\?cstart=1\b"); clean(b, "education")
    c, d, m1 = U("course"), U("cdays"), int(U("money"))
    assert c == "1" and m1 == m0 - 100, f"course {c} days {d} money {m0}->{m1}: {body(b)}"
    return f"course {c}, cdays {d}, money {m0}->{m1}"

@step("player: job interview/hire")
def _():
    st, b = follow("job.php", r"job\.php\?interview=1\b"); clean(b, "job")
    j, r = U("job"), U("jobrank")
    assert j == "1", f"job {j} rank {r}: {body(b)}"
    st, b = P.get("job.php"); clean(b, "job view")
    return f"job {j} rank {r}"

@step("player: bank buy account, deposit, withdraw")
def _():
    m0 = int(U("money"))
    st, b = follow("bank.php", r"bank\.php\?buy"); clean(b, "bank buy")
    bm = int(U("bankmoney"))
    assert bm >= 0 and int(U("money")) == m0 - 50000, f"bankmoney {bm} money {m0}->{U('money')}: {body(b)}"
    st, b = P.submit("bank.php", "deposit", deposit=10000); clean(b, "deposit")
    bm1 = int(U("bankmoney"))
    st, b = P.submit("bank.php", "withdraw", withdraw=5000); clean(b, "withdraw")
    bm2 = int(U("bankmoney"))
    assert bm1 > bm and bm2 == bm1 - 5000, f"bank {bm}->{bm1}->{bm2}"
    return f"bank {bm}->{bm1} (deposit 10000, fee?) ->{bm2}"

@step("player: shop buy 3 items")
def _():
    m0 = int(U("money"))
    for i in (1, 2, 3):
        st, b = P.submit("shops.php?shop=1", f"itembuy.php?ID={i}", qty=1); clean(b, f"itembuy {i}")
    inv = sql(f"select inv_itemid, inv_qty from inventory where inv_userid={PID}")
    assert len(inv) == 3, f"inventory {inv}"
    return f"money {m0}->{U('money')}, inventory {[(r['inv_itemid'], r['inv_qty']) for r in inv]}"

@step("player: equip weapon and armour")
def _():
    st, b = P.get("inventory.php"); clean(b, "inventory")
    links = re.findall(r"href=['\"]?(equip_(?:weapon|armor)\.php\?ID=\d+)", b)
    assert links, f"no equip links: {body(b)}"
    for l in links:
        st, b = P.get(l); clean(b, l)
        fs = [f for f in parse_forms(b) if "equip" in f["action"]]
        if fs:
            st, b = P.submit(l, "equip"); clean(b, l + " submit")
    e = one(f"select equip_primary, equip_secondary, equip_armor from users where userid={PID}")
    assert e["equip_primary"] != "0" or e["equip_secondary"] != "0", f"nothing equipped {e}"
    assert e["equip_armor"] != "0", f"armour not equipped {e}"
    return str(e)

@step("player: use will potion")
def _():
    setu("will=10")
    inv = one(f"select inv_id from inventory i join items t on t.itmid=i.inv_itemid where inv_userid={PID} and itmname='Will Potion'")
    assert inv, "no potion in inventory"
    st, b = follow("inventory.php", f"itemuse\\.php\\?ID={inv['inv_id']}\\b"); clean(b, "itemuse")
    w = int(U("will")); mw = int(U("maxwill"))
    assert w > 10, f"will still {w}: {body(b)}"
    return f"will 10->{w} (max {mw})"

@step("player: send cash to admin")
def _():
    m0, a0 = int(U("money")), int(U("money", ENV["ADMIN_USER"]))
    st, b = P.submit("sendcash.php?ID=1", "sendcash", money=1234); clean(b, "sendcash")
    m1, a1 = int(U("money")), int(U("money", ENV["ADMIN_USER"]))
    assert m1 == m0 - 1234 and a1 == a0 + 1234, f"player {m0}->{m1} admin {a0}->{a1}: {body(b)}"
    return f"player {m0}->{m1}, admin {a0}->{a1}"

@step("player: send crystals to admin")
def _():
    c0 = int(U("crystals"))
    st, b = P.submit("sendcrys.php?ID=1", "sendcrys", crystals=7); clean(b, "sendcrys")
    c1 = int(U("crystals"))
    assert c1 == c0 - 7, f"crystals {c0}->{c1}: {body(b)}"
    return f"crystals {c0}->{c1}"

@step("player: mail to admin; admin sees it")
def _():
    st, b = P.submit("mailbox.php?action=compose", "action=send", user2=ENV["ADMIN_USER"], subject="Hello", message="Test mail body"); clean(b, "mail send")
    r = one("select * from mail order by mail_id desc limit 1")
    assert r and r["mail_to"] == "1", f"mail row {r}"
    st, b = A.get("mailbox.php?action=inbox"); clean(b, "admin inbox")
    assert "Test mail body" in b or "Hello" in b, "not in admin inbox"
    return f"mail {r['mail_id']} from {r['mail_from']} to {r['mail_to']}"

@step("player: contact list add, list and remove")
def _():
    st, b = P.get("contactlist.php"); clean(b, "contactlist")
    assert st == 200, f"contactlist.php {st}"
    st, b = P.get("contactlist.php?action=add&ID=1"); clean(b, "contactlist add form")
    st, b = P.submit("contactlist.php?action=add&ID=1", "action=add", ID=1); clean(b, "contactlist add")
    r = one(f"select cl_ID from contactlist where cl_ADDER={PID} and cl_ADDED=1")
    assert r, f"contact not added: {body(b)}"
    st, b = P.get("contactlist.php"); clean(b, "contactlist list")
    assert ENV["ADMIN_USER"] in b, "admin not shown in the list"
    st, b = follow("contactlist.php", r"contactlist\.php\?action=remove"); clean(b, "contactlist remove")
    assert not one(f"select cl_ID from contactlist where cl_ID={r['cl_ID']}"), "contact not removed"
    st, b = P.get("mailbox.php"); clean(b, "mailbox")
    return "added admin, listed, removed; mailbox link target exists"

@step("pages opened without their usual input don't crash")
def _():
    out = []
    for path in ("imadd.php",):
        st, b = P.get(path); clean(b, path); out.append(f"{path} {st}")
    anon = Session()
    st, b = anon.get("captcha_verify.php"); clean(b, "captcha_verify")
    out.append(f"captcha_verify.php {st} ({'png' if b.startswith(chr(0xfffd)+'PNG') or 'PNG' in b[:8] else 'not png'})")
    return ", ".join(out)

@step("player: events page")
def _():
    st, b = P.get("events.php"); clean(b, "events")
    n = one(f"select count(*) c from events where evUSER={PID}")["c"]
    return f"{n} events for player"

@step("player: travel by monorail")
def _():
    l0 = U("location")
    st, b = follow("monorail.php", r"monorail\.php\?to=2&"); clean(b, "monorail")
    assert U("location") == "2", f"location {l0}->{U('location')}: {body(b)}"
    st, b = follow("monorail.php", r"monorail\.php\?to=1&"); clean(b, "monorail back")
    return f"location {l0}->2->{U('location')}"

@step("player: estate list shows houses better than yours")
def _():
    st, b = P.get("estate.php"); clean(b, "estate list")
    assert st == 200 and "Flat" in b, f"status {st}: {body(b)}"
    return "estate.php 200, Flat listed"

@step("player: buy house via estate.php?property=2")
def _():
    st, b = follow("estate.php", r"estate\.php\?property=2\b"); clean(b, "estate buy")
    assert U("maxwill") == "150", f"maxwill {U('maxwill')}: {body(b)}"
    return f"maxwill now {U('maxwill')}"

@step("player: forum new topic + reply (forum 1 is staff-post only by design, so staff adds forum 2)")
def _():
    st, b = A.submit("staff_forums.php?action=addforum", "addforum", name="Players", desc="Player chat", auth="public"); clean(b, "addforum 2")
    fid = one("select max(ff_id) m from forum_forums")["m"]
    st, b = P.get(f"forums.php?viewforum={fid}"); clean(b, "viewforum")
    links = re.findall(r"href=['\"]?(forums\.php\?act=newtopicform[^'\" >]*)", b) or re.findall(r"href=['\"]?(forums\.php\?[^'\" >]*new[^'\" >]*)", b)
    assert links, f"no new-topic link: {body(b)}"
    st, b = P.submit(links[0].replace("&amp;", "&"), "", ft_name="Hi all", ft_desc="first", fp_text="First post text"); clean(b, "newtopic")
    t = one("select * from forum_topics order by ft_id desc limit 1")
    assert t, f"no topic: {body(b)}"
    st, b = P.get(f"forums.php?viewtopic={t['ft_id']}"); clean(b, "viewtopic")
    st, b = P.submit(f"forums.php?viewtopic={t['ft_id']}", "reply", fp_text="A reply"); clean(b, "reply")
    n = one(f"select count(*) c from forum_posts where fp_topic_id={t['ft_id']}")["c"]
    assert int(n) >= 2, f"posts in topic {n}: {body(b)}"
    return f"topic {t['ft_id']} {t['ft_name']}, {n} posts"

@step("player: crystal market add listing")
def _():
    c0 = int(U("crystals"))
    st, b = P.submit("cmarket.php?action=add", "cmarket.php?action=add", amnt=10, price=100); clean(b, "cmarket add")
    r = one("select * from crystalmarket order by cmID desc limit 1")
    assert r and int(U("crystals")) == c0 - 10, f"listing {r} crystals {c0}->{U('crystals')}"
    return f"listing {r['cmID']} qty {r['cmQTY']}"

@step("player: item market add listing")
def _():
    inv = one(f"select inv_id from inventory where inv_userid={PID} limit 1")
    if not inv:
        P.submit("shops.php?shop=1", "itembuy.php?ID=3", qty=1)
        inv = one(f"select inv_id from inventory where inv_userid={PID} limit 1")
    st, b = P.get(f"imadd.php?ID={inv['inv_id']}"); clean(b, "imadd form")
    st, b = P.submit(f"imadd.php?ID={inv['inv_id']}", "imadd", price=500, QTY=1, currency="money"); clean(b, "imadd submit")
    r = one("select * from itemmarket order by imID desc limit 1")
    assert r, f"no item market row: {body(b)}"
    return f"listing {r['imID']} item {r['imITEM']} price {r['imPRICE']}"

@step("player: create gang")
def _():
    st, b = P.submit("creategang.php", "creategang", name="Testers", desc="We test"); clean(b, "creategang")
    g = one("select * from gangs order by gangID desc limit 1")
    assert g and U("gang") == g["gangID"], f"gang {g} user gang {U('gang')}: {body(b)}"
    st, b = P.get("yourgang.php"); clean(b, "yourgang")
    return f"gang {g['gangID']} {g['gangNAME']}"

@step("player: crystal temple refill energy")
def _():
    setu("energy=1")
    st, b = follow("crystaltemple.php", r"crystaltemple\.php\?spend=refill"); clean(b, "temple refill")
    if "Are you sure" in b or "confirm" in b.lower():
        st, b = P.get("crystaltemple.php?spend=refill2"); clean(b, "temple refill2")
    return f"energy {U('energy')}/{U('maxenergy')}: {body(b)[:120]}"

@step("player: slots / roulette / lucky box")
def _():
    out = []
    for p in ("slotsmachine.php", "roulette.php", "lucky.php"):
        st, b = P.get(p); clean(b, p)
        fs = parse_forms(b)
        if fs:
            st, b = P.submit(p, fs[0]["action"] or "", bet=10, number=5)
            clean(b, p + " play")
        elif p == "lucky.php":
            st, b = follow("lucky.php", r"lucky\.php\?open=1"); clean(b, "lucky open")
        out.append(f"{p}: {body(b)[:60]}")
    return " / ".join(out)

@step("player: attack admin (win/lose flow)")
def _():
    setu("energy=maxenergy, hp=maxhp, hospital=0, jail=0, location=1")
    setu("hp=maxhp, hospital=0, jail=0, location=1", ENV["ADMIN_USER"])
    st, b = P.get("attack.php?ID=1"); clean(b, "attack start")
    turns, ending, nxt_url = 0, None, "attack.php?ID=1"
    while turns < 80:
        if "attackbeat.php" in b:  # win screen offers forms: mug (attackwon), beat up (attackbeat), leave (attacktake)
            ending = "attackbeat.php"
            # post the form on this page; reloading the turn link would replay it (its token is spent)
            f = next(f for f in parse_forms(b) if "attackbeat.php" in f["action"])
            st, b = P.post(f["action"].replace("&amp;", "&"), {}); clean(b, ending); break
        end = re.findall(r"href=['\"]?(attack(?:won|lost|beat|take)\.php\?[^'\" >]+)", b)
        if end:
            ending = end[0].replace("&amp;", "&")
            st, b = P.get(ending); clean(b, ending); break
        nxt = re.findall(r"href=['\"]?(attack\.php\?nextstep=[^'\" >]+)", b)
        if not nxt:
            break
        nxt_url = nxt[0].replace("&amp;", "&")
        st, b = P.get(nxt_url); clean(b, f"attack turn {turns}")
        turns += 1
    assert ending, f"fight did not finish after {turns} turns: {body(b)}"
    if ending == "attackbeat.php":
        assert int(U("hospital", ENV["ADMIN_USER"])) > 0, f"admin not hospitalised: {body(b)}"
    return f"{turns} turns, ended via {ending.split('?')[0]}; player hp {U('hp')}, admin hp {U('hp', ENV['ADMIN_USER'])}, admin hospital {U('hospital', ENV['ADMIN_USER'])}: {body(b)[:120]}"

@step("ticks: minute-1 (timestamps mode) lowers jail time")
def _():
    setu("jail=5, jail_reason='test'")
    sql("update cron_times set last_run = now() - interval 3 minute where name='minute-1'")
    st, b = P.get("index.php")
    j = int(U("jail"))
    setu("jail=0")
    assert j < 5, f"jail still {j}"
    return f"jail 5 -> {j}"

@step("ticks: minute-5 refills energy (timestamps mode)")
def _():
    setu("energy=0")
    sql("update cron_times set last_run = now() - interval 6 minute where name='minute-5'")
    st, b = P.get("index.php")
    e = int(U("energy"))
    assert e > 0, f"energy still {e}; minute-5 last_run {one(chr(115)+'elect last_run from cron_times where name=' + chr(39) + 'minute-5' + chr(39))}"
    return f"energy 0 -> {e}"

@step("ticks: day-1 runs and does its daily work")
def _():
    setu("course=1, cdays=1, bankmoney=10000000, boxes_opened=5, jail=0, hospital=0")
    sql(f"update userstats set strength=100 where userid={PID}")
    before = one(f"select u.money, u.daysold, s.strength from users u join userstats s using(userid) where userid={PID}")
    done0 = int(one(f"select count(*) c from coursesdone where userid={PID}")["c"])
    sql("update cron_times set last_run = now() - interval 25 hour where name='day-1'")
    P.get("index.php")
    r = one(f"select u.money, u.bankmoney, u.course, u.daysold, u.boxes_opened, s.strength from users u join userstats s using(userid) where userid={PID}")
    done1 = int(one(f"select count(*) c from coursesdone where userid={PID}")["c"])
    last = one("select last_run from cron_times where name='day-1'")["last_run"]
    problems = []
    if r["course"] != "0" or done1 != done0 + 1: problems.append(f"course not completed (course {r['course']}, coursesdone {done0}->{done1})")
    if float(r["strength"]) <= float(before["strength"]): problems.append(f"no course/job stat gain ({before['strength']}->{r['strength']})")
    if int(r["money"]) < int(before["money"]) + 50: problems.append(f"no job pay (money {before['money']}->{r['money']})")
    if int(r["bankmoney"]) <= 10000000: problems.append(f"no bank interest ({r['bankmoney']})")
    if r["boxes_opened"] != "0": problems.append(f"lucky boxes not reset ({r['boxes_opened']})")
    if int(r["daysold"]) != int(before["daysold"]) + 1: problems.append(f"daysold {before['daysold']}->{r['daysold']}")
    assert not problems, "; ".join(problems) + f" (day-1 last_run {last})"
    return f"course done, money {before['money']}->{r['money']}, bank 10000000->{r['bankmoney']}, boxes 5->0, daysold +1"

@step("player: preferences change display name")
def _():
    st, b = P.submit("preferences.php?action=namechange", "namechange", newname="tester_one"); clean(b, "namechange")
    assert U("username") == "tester_one", f"username {U('username')}: {body(b)}"
    return "username -> tester_one"

@step("player: logout and logged-out redirects keep http")
def _():
    st, loc = P.peek("logout.php")
    assert st in (301, 302) and urljoin(BASE + "/", loc or "").startswith(BASE + "/login.php"), f"logout redirect {st} -> {loc} (K3)"
    st, loc = P.peek("index.php")
    out = f"{st} -> {loc}"
    assert st in (301, 302) and urljoin(BASE + "/", loc or "").startswith(BASE + "/login.php"), f"index after logout: {out} (K3)"
    P.login(P_USER, P_PASS)
    st, b = P.get("index.php"); clean(b, "index after relogin")
    return f"after logout index redirects {out}; relogin ok"

@step("player: log-in redirect keeps http")
def _():
    s = Session()
    st, b = s.get("login.php")
    tok = re.search(r"name='verf' value='([^']+)'", b).group(1)
    st, h, _ = s.raw("authenticate.php", {"username": P_USER, "password": P_PASS, "verf": tok, "save": "OFF"}, follow=False)
    loc = h.get("Location", "")
    assert st in (301, 302) and urljoin(BASE + "/", loc).startswith(BASE + "/loggedin.php"), f"log-in redirect {st} -> {loc}"
    return f"{st} -> {loc}"

steps.done()
