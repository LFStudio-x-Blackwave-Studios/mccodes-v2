#!/usr/bin/env python3
"""Security regression checks for the staff group (L3, and the staff side of M11: role grants, Fire Cron,
staff notes). See docs/security-fixes/staff.md. Run after verify_seed.py. Writes out/verify-sec_staff.json.

Every probe is harmless: rows the step inserts itself, and requests that must be refused.
Adapted from the MCCodes v2.5 harness (dev/verify_sec_staff.py and verify_sec_gameplay.py)."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import Session, ENV, sql, one, Steps, clean, body, make_player, player_pw

steps = Steps("sec_staff")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
RUN = str(int(time.time()))[-5:]
ASSISTANT = int(one("select id from staff_roles where name='Assistant'")["id"])
PID = make_player(A, "secplayer", player_pw("secplayer"), money=1000, crystals=10)
sql(f"delete from users_roles where userid={PID}")
BLOCKED = "blocked"


# ---------------------------------------------------------------- L3

@steps("L3: staff_logs.php marks only the given cron failure as handled")
def _():
    sql("insert into logs_cron_fails (cron, method, message, handled) values ('sec-test', 'a', 'one', 0), ('sec-test', 'b', 'two', 0)")
    ids = [r["id"] for r in sql("select id from logs_cron_fails where cron='sec-test' order by id")]
    try:
        A.get(f"staff_logs.php?action=cron-fails&handled=1&id={ids[0]}%20OR%201=1")
        h = {r["id"]: r["handled"] for r in sql("select id, handled from logs_cron_fails where cron='sec-test'")}
        assert h[ids[1]] == "0", f"other rows marked handled: {h}"
        return f"only row {ids[0]} touched: {h}"
    finally:
        sql("delete from logs_cron_fails where cron='sec-test'")


@steps("L3: staff_polls.php stores 'hidden' only as 0 or 1")
def _():
    q = f"Sec poll {RUN}"
    st, b = A.submit("staff_polls.php?action=spoll", "startpoll", question=q, choice1="a", choice2="b", hidden="1'")
    p = one(f"select id, hidden from polls where question='{q}'")
    sql(f"delete from polls where question='{q}'")
    assert p and p["hidden"] in ("0", "1"), f"{p}: {body(b)}"
    return f"poll stored with hidden={p['hidden']}"


# ---------------------------------------------------------------- M11, staff side

@steps("M11 (staff_roles): grant and revoke need the CSRF token")
def _():
    sql(f"delete from users_roles where userid={PID}")
    try:
        A.post("staff_roles.php?action=grant", {"user": PID, "role": ASSISTANT, "submit": ""})
        assert not one(f"select id from users_roles where userid={PID}"), "role granted without a token"
        st, b = A.submit("staff_roles.php?action=grant", "action=grant", submit=("submit", ""), user=PID, role=ASSISTANT)
        clean(b, "grant")
        assert one(f"select id from users_roles where userid={PID} and staff_role={ASSISTANT}"), f"grant with token failed: {body(b)}"
        A.post("staff_roles.php?action=revoke", {"user": PID, "role": ASSISTANT, "submit": ""})
        assert one(f"select id from users_roles where userid={PID}"), "role revoked without a token"
        st, b = A.submit("staff_roles.php?action=revoke", "action=revoke", submit=("submit", ""), user=PID, role=ASSISTANT)
        clean(b, "revoke")
        assert not one(f"select id from users_roles where userid={PID}"), f"revoke with token failed: {body(b)}"
        return "tokenless grant and revoke refused; with the token both work"
    finally:
        sql(f"delete from users_roles where userid={PID}")


@steps("M11 (Fire Cron): staff.php fires a cron only with the form's token")
def _():
    # Count manual fires in the staff log: in timestamp mode any page load can also run the minute
    # cron when one is due, so the runtime log alone can grow without Fire Cron doing anything.
    fired = lambda: int(one("select count(*) c from stafflog where action='Manually fired cron: minute-1'")["c"])
    n0 = fired()
    st, b = A.post("staff.php?action=fire-cron", {"cron": "minute-1", "submit": ""})
    n1 = fired()
    assert n1 == n0 and "cron fired" not in b, f"fired without a token (manual fires {n0}->{n1}): {body(b, 160)}"
    r0 = int(one("select count(*) c from logs_cron_runtimes where cron='minute-1'")["c"])
    st, b = A.submit("staff.php?action=fire-cron", "fire-cron", cron="minute-1", submit=("submit", ""))
    clean(b, "fire-cron")
    n2 = fired()
    r1 = int(one("select count(*) c from logs_cron_runtimes where cron='minute-1'")["c"])
    assert "cron fired" in b and n2 == n1 + 1 and r1 > r0, \
        f"form with token did not fire (manual fires {n1}->{n2}, runtimes {r0}->{r1}): {body(b, 160)}"
    return f"tokenless post refused; the form fires (manual fires {n0}->{n1}->{n2}, runtimes {r0}->{r1})"


@steps("M11 (staff notes): staffnotes.php saves only with the profile form's token")
def _():
    note = f"Sec note {RUN}"
    st, b = A.post("staffnotes.php", {"ID": PID, "staffnotes": note + " forged"})
    r = one(f"select staffnotes from users where userid={PID}")
    assert "forged" not in r["staffnotes"], f"saved without a token: {r}"
    st, b = A.get(f"viewuser.php?u={PID}"); clean(b, "viewuser")
    st, b = A.submit(f"viewuser.php?u={PID}", "staffnotes.php", staffnotes=note)
    clean(b, "staffnotes")
    r = one(f"select staffnotes from users where userid={PID}")
    assert r["staffnotes"] == note, f"form with token did not save: {r}: {body(b, 160)}"
    return "tokenless post refused; the profile form saves"


steps.done()
