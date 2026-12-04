#!/usr/bin/env python3
"""Extended checks, part 4: staff tools. Roles, punishments (and the daily tick releasing them), log pages,
mass mail, credit user / credit all / give item. Run after verify_seed.py. Writes out/verify-staff.json.
Adapted from the MCCodes v2.5 harness (dev/verify_staff.py)."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import (Session, ENV, sql, one, Steps, Skip, clean, body, U, setu, make_player, player_pw)

steps = Steps("staff")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
T = make_player(A, "tester3", player_pw("tester3"), money=200000, crystals=100)
ST = Session("tester3", player_pw("tester3"))
ITEM = int(one("select itmid from items where itmname='Rusty Pipe'")["itmid"])
ROLE = int(one("select id from staff_roles where name='Assistant'")["id"])
RUN = str(int(time.time()))[-5:]

def day_tick(who=None):
    """Make the daily tick due (timestamps mode) and load a page so it runs."""
    sql("update cron_times set last_run = now() - interval 25 hour where name='day-1'")
    (who or A).get("index.php")

def unpunish():
    sql(f"update users set fedjail=0, mailban=0, forumban=0, jail=0, hospital=0 where userid={T}")
    sql(f"delete from fedjail where fed_userid={T}")

# ---------------------------------------------------------------- roles

@steps("roles: a non-staff player can't open staff pages")
def _():
    sql(f"delete from users_roles where userid={T}")
    st, b = ST.get("staff_logs.php?action=stafflogs")
    assert "This page cannot be accessed" in b, body(b)
    return "This page cannot be accessed"

@steps("roles: staff_roles.php grants the Assistant role; the player gains the logs page")
def _():
    sql(f"delete from users_roles where userid={T}")
    st, b = A.get("staff_roles.php?action=grant"); clean(b, "grant form")
    assert f"value=\"{T}\"" in b or f"value='{T}'" in b, "player not in the user menu"
    st, b = A.submit("staff_roles.php?action=grant", "action=grant", submit=("submit", ""), user=T, role=ROLE); clean(b, "grant")
    r = one(f"select staff_role from users_roles where userid={T}")
    assert r and int(r["staff_role"]) == ROLE, f"users_roles {r}: {body(b)}"
    st, b = ST.get("staff_logs.php?action=stafflogs"); clean(b, "logs as assistant")
    assert "This page cannot be accessed" not in b and "You cannot access" not in b, body(b)
    st, b = ST.get("staff_items.php?action=giveitem")
    assert "You cannot access this area" in b, "Assistant can give items (no credit_item permission)"
    return "users_roles row added; staff_logs.php opens; staff_items.php still refused"

@steps("roles: staff_roles.php revokes the role; the page is closed again")
def _():
    if not one(f"select id from users_roles where userid={T} and staff_role={ROLE}"):
        sql(f"insert into users_roles (userid, staff_role) values ({T}, {ROLE})")
    st, b = A.submit("staff_roles.php?action=revoke", "action=revoke", submit=("submit", ""), user=T, role=ROLE); clean(b, "revoke")
    assert not one(f"select id from users_roles where userid={T}"), f"row still there: {body(b)}"
    st, b = ST.get("staff_logs.php?action=stafflogs")
    assert "This page cannot be accessed" in b, body(b)
    return "users_roles row removed; staff page refused"

# ---------------------------------------------------------------- punishments

@steps("punishments: mail ban through staff_punit.php")
def _():
    unpunish()
    st, b = A.submit("staff_punit.php?action=mailform", "mailsub", user=T, days=2, reason="Spam")
    mb = int(U("mailban", T))
    clean(b, "mailsub")
    assert mb == 2, f"mailban {mb}: {body(b)}"
    return "mailban 2"

@steps("punishments: a mail-banned player can't use the mailbox")
def _():
    unpunish()
    setu("mailban=2, mb_reason='Spam'", T)
    st, b = ST.get("mailbox.php"); clean(b, "mailbox banned")
    assert "mail banned" in b, body(b)
    return "mailbox says banned"

@steps("punishments: the daily tick counts a mail ban down")
def _():
    unpunish()
    setu("mailban=2", T)
    day_tick()
    assert int(U("mailban", T)) == 1, f"mailban 2->{U('mailban', T)}"
    return "mailban 2->1"

@steps("punishments: forum ban through staff_punit.php blocks the forums")
def _():
    unpunish()
    st, b = A.submit("staff_punit.php?action=forumform", "forumsub", user=T, days=1, reason="Flaming"); clean(b, "forumsub")
    assert int(U("forumban", T)) == 1, f"forumban {U('forumban', T)}: {body(b)}"
    st, b = ST.get("forums.php"); clean(b, "forums banned")
    assert "forum banned" in b, body(b)
    return "forumban 1, forums.php says banned"

@steps("punishments: the daily tick counts a forum ban down")
def _():
    unpunish()
    setu("forumban=1", T)
    day_tick()
    fb = int(U("forumban", T))
    setu("forumban=0", T)
    assert fb == 0, f"forumban still {fb} after a day"
    return "forumban 1->0"

@steps("punishments: federal jail through staff_punit.php locks the player out")
def _():
    unpunish()
    st, b = A.submit("staff_punit.php?action=fedform", "fedsub", user=T, days=1, reason="Multi accounts"); clean(b, "fedsub")
    r = one(f"select fed_days, fed_reason from fedjail where fed_userid={T}")
    assert U("fedjail", T) == "1" and r and r["fed_days"] == "1", f"users.fedjail {U('fedjail', T)}, row {r}: {body(b)}"
    st, b = ST.get("index.php")
    assert "Federal Jail" in b and "Multi accounts" in b, body(b)
    return f"fedjail row {r}; index.php shows the Federal Jail notice"

@steps("punishments: the daily tick releases federal jail after the days pass")
def _():
    if not one(f"select fed_id from fedjail where fed_userid={T}"):
        unpunish()
        setu("fedjail=1", T)
        sql(f"insert into fedjail (fed_userid, fed_days, fed_jailedby, fed_reason) values ({T}, 1, 1, 'verify')")
    day_tick()
    assert U("fedjail", T) == "0" and not one(f"select fed_id from fedjail where fed_userid={T}"), (U("fedjail", T))
    st, b = ST.get("index.php"); clean(b, "index after release")
    assert "Federal Jail" not in b, body(b)
    return "fedjail 1->0, row deleted, index.php loads"

# ---------------------------------------------------------------- logs

LOGS = {"atklogs": "attacklogs", "cashlogs": "cashxferlogs", "cryslogs": "crystalxferlogs", "banklogs": "bankxferlogs",
        "itmlogs": "itemxferlogs", "maillogs": "mail", "stafflogs": "stafflog", "cron-fails": "logs_cron_fails"}

@steps("logs: every staff log page loads, and pages with data show rows")
def _():
    out, bad = [], []
    for act, table in LOGS.items():
        st, b = A.get(f"staff_logs.php?action={act}")
        try:
            clean(b, act)
        except AssertionError as e:
            bad.append(f"{act}: {str(e)[:160]}")
            continue
        n = int(one(f"select count(*) c from {table}")["c"])
        rows = len(re.findall(r"<tr", b, re.I))
        if n and rows < 2:
            bad.append(f"{act}: {n} rows in {table} but the page shows none")
        out.append(f"{act} {n}")
    assert not bad, "; ".join(bad)
    return ", ".join(out)

# ---------------------------------------------------------------- mass mail, credits, give item

@steps("mass mail: staff_special.php sends to all players")
def _():
    users = int(one("select count(*) c from users where user_level > 0")["c"])  # NPCs get no mail, by design
    nm0 = {r["userid"]: int(r["new_mail"]) for r in sql("select userid, new_mail from users")}
    m0 = int(one("select count(*) c from mail")["c"])
    st, b = A.submit("staff_special.php?action=massmailer", "massmailer", text=f"Hello everyone {RUN}", recipients="all")
    clean(b, "massmailer")
    m1 = int(one("select count(*) c from mail")["c"])
    nm1 = {r["userid"]: int(r["new_mail"]) for r in sql("select userid, new_mail from users")}
    got = int(one(f"select count(*) c from mail where mail_text like '%Hello everyone {RUN}%'")["c"])
    assert got == users and m1 - m0 == users, f"{got} mails for {users} users: {body(b)}"
    players = {r["userid"] for r in sql("select userid from users where user_level > 0")}
    assert all(nm1[u] == nm0[u] + 1 for u in players), "new_mail not bumped for every player"
    st, b = ST.get("mailbox.php?action=inbox"); clean(b, "inbox")
    assert f"Hello everyone {RUN}" in b, "not in the player's inbox"
    return f"{got} mails, new_mail +1 each, shown in inbox"

@steps("credit: staff_users.php credits one player")
def _():
    m0, c0 = int(U("money", T)), int(U("crystals", T))
    st, b = A.submit("staff_users.php?action=creditform", "creditsub", user=T, money=1234, crystals=5); clean(b, "creditsub")
    assert (int(U("money", T)) - m0, int(U("crystals", T)) - c0) == (1234, 5), (U("money", T), U("crystals", T), body(b))
    return "money +1234, crystals +5"

@steps("credit: staff_users.php credits all players")
def _():
    before = {r["userid"]: (int(r["money"]), int(r["crystals"])) for r in sql("select userid, money, crystals from users")}
    st, b = A.submit("staff_users.php?action=masscredit", "masscreditsub", money=10, crystals=1); clean(b, "masscreditsub")
    after = {r["userid"]: (int(r["money"]), int(r["crystals"])) for r in sql("select userid, money, crystals from users")}
    wrong = {u: (before[u], after[u]) for u in before if (after[u][0] - before[u][0], after[u][1] - before[u][1]) != (10, 1)}
    assert not wrong, f"{len(wrong)} of {len(before)} not credited +10/+1: {list(wrong.items())[:3]}: {body(b, 120)}"
    return f"{len(after)} users +10 money, +1 crystal"

@steps("give item: staff_items.php gives an item")
def _():
    q0 = int(one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={T} and inv_itemid={ITEM}")["q"])
    st, b = A.submit("staff_items.php?action=giveitem", "giveitemsub", user=T, item=ITEM, qty=2); clean(b, "giveitemsub")
    q1 = int(one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={T} and inv_itemid={ITEM}")["q"])
    assert q1 == q0 + 2, f"{q0}->{q1}: {body(b)}"
    return f"Rusty Pipe {q0}->{q1}"

unpunish()
steps.done()
