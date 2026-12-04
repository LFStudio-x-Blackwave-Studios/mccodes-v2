#!/usr/bin/env python3
"""Extended checks, part 5: real crontab mode. Switches use_timestamps_over_crons to 0 through staff Basic
Settings, checks page loads stop ticking, then runs each cron exactly as the installer printed it
(out/03-install.html) inside the web container and checks its effects. Switches back to 1 at the end.
Run last. Writes out/verify-crons.json. Adapted from the MCCodes v2.5 harness (dev/verify_crons.py)."""
import html, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import (Session, ENV, sql, one, Steps, Skip, clean, body, U, setu, setting, set_settings, make_player,
                    player_pw, web, HERE, OUT)

steps = Steps("crons")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
T = make_player(A, "tester3", player_pw("tester3"), money=200000, crystals=100)
ST = Session("tester3", player_pw("tester3"))

def installer_lines():
    """The four crontab lines the installer printed, as {cron: command} (schedule stripped)."""
    page = html.unescape(open(os.path.join(OUT, "03-install.html"), encoding="utf-8", errors="replace").read())
    out = {}
    for m in re.finditer(r"^\s*(\S+ \S+ \S+ \S+ \S+) (php \S+CronHandler\.php cron=(\S+) code=\S+)\s*$", page, re.M):
        out[m.group(3)] = m.group(2)
    return out

LINES = installer_lines()

def run_cron(name, code=None):
    cmd = LINES[name]
    if code is not None:
        cmd = re.sub(r"code=\S+", f"code={code}", cmd)
    rc, out = web(cmd)
    return rc, out

def last_run(name):
    return one(f"select last_run from cron_times where name='{name}'")["last_run"]

def stale(name, minutes):
    sql(f"update cron_times set last_run = now() - interval {minutes} minute where name='{name}'")

@steps("crontab: the installer printed four cron lines with the config.php code")
def _():
    assert set(LINES) == {"minute-1", "minute-5", "hour-1", "day-1"}, LINES
    rc, cfg = web("php -r 'include \"config.php\"; echo $_CONFIG[\"code\"];'")
    code = cfg.strip()
    assert code and all(c.endswith(f"code={code}") for c in LINES.values()), f"config code {code!r} vs {LINES}"
    return f"{len(LINES)} lines, code matches config.php"

@steps("crontab: staff Basic Settings switches the game to real cron jobs")
def _():
    return set_settings(A, use_timestamps_over_crons=0)

@steps("crontab: with real cron jobs, page loads no longer tick")
def _():
    if setting("use_timestamps_over_crons") != "0":
        raise Skip("still in timestamps mode")
    setu("jail=5, jail_reason='verify', hospital=0", T)
    stale("minute-1", 3)
    lr = last_run("minute-1")
    ST.get("index.php"); A.get("staff.php")
    j = int(U("jail", T))
    assert j == 5 and last_run("minute-1") == lr, f"jail 5->{j}, minute-1 last_run {lr} -> {last_run('minute-1')}"
    return "jail stayed 5, cron_times untouched"

@steps("crontab: a wrong code prints 'Access denied' and changes nothing")
def _():
    setu("jail=5, hospital=0", T)
    rc, out = run_cron("minute-1", code="wrongcode123")
    assert "Access denied" in out and int(U("jail", T)) == 5, f"{out[:200]!r}, jail {U('jail', T)}"
    return "Access denied, jail still 5"

@steps("crontab: minute-1 lowers jail and hospital time")
def _():
    setu("jail=5, jail_reason='verify', hospital=5, hospreason='verify'", T)
    n0 = int(one("select count(*) c from logs_cron_runtimes where cron='minute-1'")["c"])
    rc, out = run_cron("minute-1")
    j, h = int(U("jail", T)), int(U("hospital", T))
    n1 = int(one("select count(*) c from logs_cron_runtimes where cron='minute-1'")["c"])
    assert rc == 0 and "Complete: minute-1" in out, out[-300:]
    assert (j, h) == (4, 4) and n1 == n0 + 1, f"jail {j}, hospital {h}, runtime rows {n0}->{n1}"
    setu("jail=0, hospital=0", T)
    return "jail 5->4, hospital 5->4, logs_cron_runtimes +1, log file says Complete"

@steps("crontab: minute-5 refills the bars")
def _():
    setu("energy=0, will=0, brave=0, hp=10, hospital=0, jail=0", T)
    rc, out = run_cron("minute-5")
    r = one(f"select energy, will, brave, hp from users where userid={T}")
    assert "Complete: minute-5" in out, out[-300:]
    assert all(int(v) > (10 if k == "hp" else 0) for k, v in r.items()), f"bars after minute-5: {r}"
    return f"energy/will/brave/hp now {r}"

@steps("crontab: hour-1 counts an organised crime down and pays it out")
def _():
    g = one("select gangID from gangs order by gangID limit 1")
    if not g:
        raise Skip("no gang to test with (verify_social.py makes them)")
    gid = g["gangID"]
    oc = one("select ocID from orgcrimes order by ocID limit 1")
    if not oc:
        sql("insert into orgcrimes (ocNAME, ocUSERS, ocSTARTTEXT, ocSUCCTEXT, ocFAILTEXT, ocMINMONEY, ocMAXMONEY) "
            "values ('Bank Job', 1, 'Start. ', 'Got {muny}.', 'Failed.', 1000, 2000)")
        oc = one("select ocID from orgcrimes order by ocID limit 1")
    sql(f"update gangs set gangCRIME={oc['ocID']}, gangCHOURS=2 where gangID={gid}")
    n0 = int(one(f"select count(*) c from oclogs where oclGANG={gid}")["c"])
    rc, out = run_cron("hour-1")
    h1 = one(f"select gangCRIME, gangCHOURS from gangs where gangID={gid}")
    assert "Complete: hour-1" in out and h1["gangCHOURS"] == "1" and h1["gangCRIME"] == oc["ocID"], f"after one run {h1}: {out[-200:]}"
    rc, out = run_cron("hour-1")
    h2 = one(f"select gangCRIME, gangCHOURS from gangs where gangID={gid}")
    n1 = int(one(f"select count(*) c from oclogs where oclGANG={gid}")["c"])
    assert h2["gangCRIME"] == "0" and n1 == n0 + 1, f"after two runs {h2}, oclogs {n0}->{n1}"
    return f"hours 2->1->0, crime paid out (oclogs +1)"

@steps("crontab: day-1 does the daily work (bank interest, job pay, days old)")
def _():
    job = one("select jID, jFIRST from jobs limit 1")
    setu("bankmoney=1000000, boxes_opened=4, mailban=2, course=0, jail=0, hospital=0", T)
    if job:
        setu(f"job={job['jID']}, jobrank={job['jFIRST']}", T)
    b0 = one(f"select money, daysold from users where userid={T}")
    rc, out = run_cron("day-1")
    r = one(f"select money, bankmoney, boxes_opened, mailban, daysold from users where userid={T}")
    assert "Complete: day-1" in out, out[-300:]
    problems = []
    if int(r["bankmoney"]) <= 1000000: problems.append(f"no interest ({r['bankmoney']})")
    if r["boxes_opened"] != "0": problems.append(f"boxes {r['boxes_opened']}")
    if r["mailban"] != "1": problems.append(f"mailban {r['mailban']}")
    if int(r["daysold"]) != int(b0["daysold"]) + 1: problems.append(f"daysold {b0['daysold']}->{r['daysold']}")
    if job and int(r["money"]) <= int(b0["money"]): problems.append(f"no job pay ({b0['money']}->{r['money']})")
    assert not problems, "; ".join(problems)
    setu("mailban=0, job=0, jobrank=0", T)
    return f"bank 1000000->{r['bankmoney']}, boxes 4->0, mailban 2->1, daysold +1, job pay {int(r['money']) - int(b0['money'])}"

@steps("crontab: no cron failures were logged")
def _():
    rows = sql("select * from logs_cron_fails")
    assert not rows, rows[:3]
    return "logs_cron_fails empty"

@steps("crontab: staff 'Fire Cron' runs a cron on demand")
def _():
    setu("jail=5, hospital=0", T)
    st, b = A.submit("staff.php?action=fire-cron", "fire-cron", cron="minute-1", submit=("submit", ""))
    clean(b, "fire cron")
    j = int(U("jail", T))
    setu("jail=0", T)
    assert "cron fired" in b and j == 4, f"jail 5->{j}: {body(b, 160)}"
    return "minute-1 fired, jail 5->4"

@steps("crontab: switching back to timestamps mode ticks on page loads again")
def _():
    set_settings(A, use_timestamps_over_crons=1)
    setu("jail=5, jail_reason='verify', hospital=0", T)
    stale("minute-1", 3)
    ST.get("index.php")
    j = int(U("jail", T))
    setu("jail=0", T)
    assert j < 5, f"jail still {j}"
    return f"jail 5->{j} from a page load"

if setting("use_timestamps_over_crons") != "1":
    sql("update settings set conf_value='1' where conf_name='use_timestamps_over_crons'")
steps.done()
