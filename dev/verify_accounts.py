#!/usr/bin/env python3
"""Extended checks, part 1: sign-up and PayPal IPN. Adapted from the MCCodes v2.5 harness (dev/verify_accounts.py);
v2 has no demo accounts, registration switch or currency setting, so those steps are gone.
Run after verify_seed.py (needs the items it creates). Writes out/verify-accounts.json.
The IPN steps need the fake PayPal (MCC_PAYPAL_MOCK=1, compose.paypal.yml); without it they are skipped.
The captcha is never solved or read: sign-up is tested with regcap_on=0, and with regcap_on=1 we only
check that the captcha is shown."""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import (Session, ENV, sql, one, text, Steps, Skip, clean, body, U, setu, setting, set_settings,
                    parse_forms, HERE, BASE, OUT)

steps = Steps("accounts")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
P_USER, P_PASS = "tester1", ENV["ADMIN_PASS"][::-1]
PID = int(one(f"select userid from users where login_name='{P_USER}'")["userid"])
RUN = str(int(time.time()))[-5:]
NEW_USER, NEW_PASS = f"newbie{RUN}", ENV["ADMIN_PASS"][::-1] + "n"

# ---------------------------------------------------------------- sign-up

@steps("register: staff Basic Settings turns the captcha off and changes nothing else")
def _():
    return set_settings(A, strict=True, regcap_on=0)

@steps("register: login page offers Register")
def _():
    st, b = Session().get("login.php")
    assert "register.php" in b, "no register link on login.php"
    return "register.php linked from login.php"

@steps("register: sign-up through the real register.php form (captcha off)")
def _():
    s = Session()
    st, b = s.get("register.php"); clean(b, "register form")
    assert "captcha" not in b.lower(), "captcha shown although regcap_on=0"
    st, b = s.submit("register.php", "register.php", username=NEW_USER, password=NEW_PASS, cpassword=NEW_PASS,
                     email=f"{NEW_USER}@example.test", gender="Female")
    clean(b, "register submit")
    assert "You have signed up" in b, f"no success text: {body(b)}"
    r = one(f"select u.userid, u.money, u.bankmoney, u.gender, u.user_level, s.strength "
            f"from users u join userstats s using(userid) where login_name='{NEW_USER}'")
    assert r, "no users/userstats row"
    assert r["user_level"] == "1" and r["gender"] == "Female", r
    assert r["money"] == "100" and r["bankmoney"] == "-1", r
    return f"userid {r['userid']}: {r}"

@steps("register: the same username is refused")
def _():
    st, b = Session().submit("register.php", "register.php", username=NEW_USER, password="x1234567", cpassword="x1234567",
                             email=f"other{RUN}@example.test", gender="Male")
    clean(b, "register duplicate")
    assert "Username already in use" in b, body(b)
    n = one(f"select count(*) c from users where login_name='{NEW_USER}'")["c"]
    assert n == "1", f"{n} rows"
    return "Username already in use, still 1 row"

@steps("register: mismatched passwords are refused")
def _():
    st, b = Session().submit("register.php", "register.php", username=f"mis{RUN}", password="abc12345", cpassword="abc12346",
                             email=f"mis{RUN}@example.test", gender="Male")
    clean(b, "register mismatch")
    assert "did not match" in b and not one(f"select userid from users where login_name='mis{RUN}'"), body(b)
    return "refused, no row"

@steps("register: the new player logs in and lands on loggedin.php")
def _():
    s = Session(NEW_USER, NEW_PASS)
    st, b = s.get("loggedin.php"); clean(b, "loggedin")
    st, b = s.get("index.php"); clean(b, "index")
    assert NEW_USER in b, f"name not on home: {body(b)}"
    return f"index shows {NEW_USER}"

@steps("register: with regcap_on=1 the form shows a captcha and captcha_verify.php returns a PNG (not submitted)")
def _():
    set_settings(A, regcap_on=1)
    try:
        s = Session()
        st, b = s.get("register.php"); clean(b, "register with captcha")
        assert "captcha_verify.php" in b and "name='captcha'" in b, "no captcha image/input"
        img = re.search(r"src='(captcha_verify\.php[^']*)'", b).group(1)
        st, h, data = s.raw(img)
        ct = h.get("Content-Type", "")
        assert st == 200 and data[:8] == b"\x89PNG\r\n\x1a\n", f"status {st} type {ct} first bytes {data[:20]!r}"
        return f"captcha input shown; {img} -> {st} {ct} {len(data)} bytes PNG"
    finally:
        set_settings(A, regcap_on=0)

# ---------------------------------------------------------------- PayPal IPN (against the local fake PayPal)

MOCK = os.environ.get("MCC_PAYPAL_MOCK") == "1"
STATE = os.path.join(OUT, "paypal")
P = Session(P_USER, P_PASS)

def mock_mode(word):
    with open(os.path.join(STATE, "mode"), "w") as f:
        f.write(word)

def mock_log():
    try:
        return [json.loads(l) for l in open(os.path.join(STATE, "ipn.log"))]
    except OSError:
        return []

def pack_fields(page, kind, pack):
    """The hidden fields of the PayPal button for one pack, read from donator.php / willpotion.php."""
    st, b = P.get(page); clean(b, page)
    for f in parse_forms(b):
        d = {x["name"]: x["value"] for x in f["fields"]}
        if d.get("item_name", "").split("|")[1:3] == [kind, str(pack)]:
            return f["action"], d
    raise AssertionError(f"no {kind} pack {pack} button on {page}")

def ipn(handler, item_name, amount, txn, receiver=None, currency=None, status="Completed"):
    data = {"mc_gross": amount, "protection_eligibility": "Eligible", "payer_id": "TESTPAYER01", "payment_date": "12:00:00 Dec 03, 2026 GMT",
            "payment_status": status, "charset": "windows-1252", "first_name": "Test", "mc_fee": "0.40", "notify_version": "3.9",
            "payer_status": "verified", "business": receiver or setting("paypal"), "quantity": "1", "verify_sign": "local-test",
            "payer_email": "buyer@example.test", "txn_id": txn, "payment_type": "instant", "last_name": "Buyer",
            "receiver_email": receiver or setting("paypal"), "payment_fee": "", "receiver_id": "TESTRECEIVER", "txn_type": "web_accept",
            "item_name": item_name, "mc_currency": currency or "USD", "item_number": "", "residence_country": "GB", "handling_amount": "0.00",
            "transaction_subject": "", "payment_gross": amount, "shipping": "0.00", "ipn_track_id": "local" + txn[-6:]}
    n0 = len(mock_log())
    st, h, b = Session().raw(handler, data)
    page = b.decode("utf-8", "replace")
    clean(page, handler)
    assert st == 200, f"{handler} answered {st}: {text(page)[:200]}"
    new = mock_log()[n0:]
    assert new, "the handler did not post back to (fake) PayPal"
    assert new[-1]["body"].startswith("cmd=_notify-validate") and f"txn_id={txn}" in new[-1]["body"], new[-1]
    return new[-1]

def snap(uid):
    r = one(f"select u.money, u.crystals, u.donatordays, s.IQ from users u join userstats s using(userid) where userid={uid}")
    return {k: float(v) for k, v in r.items()}

def need_mock():
    if not MOCK:
        raise Skip("fake PayPal not enabled (run with MCC_PAYPAL_MOCK=1)")
    mock_mode("VERIFIED")

@steps("paypal: donator.php buttons carry the PayPal fields the IPN handler expects")
def _():
    need_mock()
    action, d = pack_fields("donator.php", "DP", 1)
    assert action == "https://www.paypal.com/cgi-bin/webscr", action
    assert d["business"] == setting("paypal") and d["amount"] == "3.00", d
    assert d["item_name"].split("|")[0] == BASE.split("//", 1)[1], d["item_name"]
    assert d["notify_url"].endswith("/ipn_donator.php"), d["notify_url"]
    return (f"item_name {d['item_name']}, amount {d['amount']} {d['currency_code']}, "
            f"notify_url {d['notify_url']}, return {d['return']}")

@steps("paypal: notify_url / return URLs work on a plain-http install")
def _():
    need_mock()
    _, d = pack_fields("donator.php", "DP", 1)
    scheme = BASE.split(":", 1)[0]
    assert d["notify_url"].startswith(scheme + "://"), f"game is on {scheme} but notify_url is {d['notify_url']}"
    return d["notify_url"]

@steps("paypal: VERIFIED donator pack 1 credits money, crystals, IQ and 30 donator days")
def _():
    need_mock()
    _, d = pack_fields("donator.php", "DP", 1)
    b0 = snap(PID)
    txn = f"DP1{RUN}A"
    ipn("ipn_donator.php", d["item_name"], "3.00", txn)
    b1 = snap(PID)
    diff = {k: b1[k] - b0[k] for k in b0}
    assert diff == {"money": 5000, "crystals": 50, "donatordays": 30, "IQ": 50}, diff
    r = one(f"select dpFOR, dpTYPE from dps_accepted where dpTXN='{txn}'")
    assert r and r["dpFOR"] == str(PID) and r["dpTYPE"] == "standard", r
    ev = one(f"select evTEXT from events where evUSER={PID} order by evID desc limit 1")
    return f"{diff}; dps_accepted {r}; event: {ev and ev['evTEXT'][:80]}"

@steps("paypal: VERIFIED donator pack 4 ($5) credits its bundle")
def _():
    need_mock()
    _, d = pack_fields("donator.php", "DP", 4)
    b0 = snap(PID)
    ipn("ipn_donator.php", d["item_name"], "5.00", f"DP4{RUN}A")
    diff = {k: snap(PID)[k] - b0[k] for k in b0}
    assert diff == {"money": 15000, "crystals": 75, "donatordays": 55, "IQ": 80}, diff
    return str(diff)

@steps("paypal: donator pack 3 gives the IQ the page promises")
def _():
    need_mock()
    st, page = P.get("donator.php")
    promised = re.search(r"3rd Offer:.*?<li>(\d+) IQ", page, re.S)
    _, d = pack_fields("donator.php", "DP", 3)
    b0 = snap(PID)
    ipn("ipn_donator.php", d["item_name"], "3.00", f"DP3{RUN}A")
    got = snap(PID)["IQ"] - b0["IQ"]
    assert promised and got == float(promised.group(1)), f"donator.php promises {promised and promised.group(1)} IQ, the IPN gave {got}"
    return f"IQ +{got}"

def rejected(title, handler, kind, pack, amount, **kw):
    @steps(title)
    def _():
        need_mock()
        _, d = pack_fields("donator.php" if kind == "DP" else "willpotion.php", kind, pack)
        item_name = kw.pop("item_name", d["item_name"])
        mode = kw.pop("mode", "VERIFIED")
        txn = kw.pop("txn", None) or f"X{abs(hash(title)) % 10**8}{RUN}"
        mock_mode(mode)
        try:
            b0, i0 = snap(PID), one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={PID}")["q"]
            n0 = one("select (select count(*) from dps_accepted) + (select count(*) from willps_accepted) n")["n"]
            ipn(handler, item_name, amount, txn, **kw)
            b1, i1 = snap(PID), one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={PID}")["q"]
            n1 = one("select (select count(*) from dps_accepted) + (select count(*) from willps_accepted) n")["n"]
            assert b0 == b1 and i0 == i1 and n0 == n1, f"credited anyway: {b0} -> {b1}, items {i0}->{i1}, accepted rows {n0}->{n1}"
            return f"nothing credited (fake PayPal said {mode})"
        finally:
            mock_mode("VERIFIED")

rejected("paypal: duplicate txn_id is not credited twice", "ipn_donator.php", "DP", 1, "3.00", txn=f"DP1{RUN}A")
rejected("paypal: wrong receiver_email is refused", "ipn_donator.php", "DP", 1, "3.00", receiver="someone-else@example.test")
rejected("paypal: wrong amount (pack 1 for 1.00) is refused", "ipn_donator.php", "DP", 1, "1.00")
rejected("paypal: a currency other than USD is refused", "ipn_donator.php", "DP", 1, "3.00", currency="GBP")
rejected("paypal: payment_status Pending is refused", "ipn_donator.php", "DP", 1, "3.00", status="Pending")
rejected("paypal: item_name for another host is refused", "ipn_donator.php", "DP", 1, "3.00", item_name=f"evil.example|DP|1|{PID}")
rejected("paypal: INVALID from PayPal is refused", "ipn_donator.php", "DP", 1, "3.00", mode="INVALID")

@steps("paypal: with willp_item unset (install default 0) a will potion payment is not taken for nothing")
def _():
    need_mock()
    set_settings(A, willp_item=0)
    st, page = P.get("willpotion.php"); clean(page, "willpotion.php with willp_item 0")
    assert "item_name" not in page and "not on sale" in page, f"buy buttons still shown: {body(page, 160)}"
    item_name = f"{BASE.split('//', 1)[1]}|WP|1|{PID}"
    txn = f"WP0{RUN}A"
    ipn("ipn_wp.php", item_name, "1.00", txn)
    acc = one(f"select dpAMNT from willps_accepted where dpTXN='{txn}'")
    ghost = one(f"select inv_id, inv_qty from inventory where inv_userid={PID} and inv_itemid=0")
    assert not acc and not ghost, (f"payment recorded as accepted ({acc}) and the buyer got inventory row {ghost} "
                                   f"for item 0, which doesn't exist")
    logged = one(f"select action from stafflog where action like '%txn {txn}%'")
    assert logged, "the refused payment was not logged with its txn"
    return f"no buttons; not credited; logged: {logged['action'][:90]}"

@steps("paypal: staff Basic Settings sets willp_item to the Will Potion")
def _():
    need_mock()
    wid = one("select itmid from items where itmname='Will Potion'")["itmid"]
    return set_settings(A, willp_item=wid)

def inv_qty(item):
    return int(one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={PID} and inv_itemid={item}")["q"])

@steps("paypal: VERIFIED will potion pack 1 puts one potion in the inventory")
def _():
    need_mock()
    wid = int(setting("willp_item"))
    assert wid, "willp_item not set"
    _, d = pack_fields("willpotion.php", "WP", 1)
    q0 = inv_qty(wid)
    ipn("ipn_wp.php", d["item_name"], "1.00", f"WP1{RUN}A")
    q1 = inv_qty(wid)
    r = one(f"select dpFOR, dpAMNT from willps_accepted where dpTXN='WP1{RUN}A'")
    assert q1 == q0 + 1 and r and r["dpAMNT"] == "1", f"potions {q0}->{q1}, row {r}"
    return f"potions {q0}->{q1}, willps_accepted {r}"

@steps("paypal: VERIFIED will potion pack 5 ($4.50) gives five")
def _():
    need_mock()
    wid = int(setting("willp_item"))
    _, d = pack_fields("willpotion.php", "WP", 5)
    q0 = inv_qty(wid)
    ipn("ipn_wp.php", d["item_name"], "4.50", f"WP5{RUN}A")
    q1 = inv_qty(wid)
    assert q1 == q0 + 5, f"potions {q0}->{q1}"
    return f"potions {q0}->{q1}"

rejected("paypal: will potion duplicate txn_id is not credited twice", "ipn_wp.php", "WP", 1, "1.00", txn=f"WP1{RUN}A")
rejected("paypal: a donator txn_id can't be replayed as a will potion", "ipn_wp.php", "WP", 1, "1.00", txn=f"DP1{RUN}A")
rejected("paypal: will potion wrong amount is refused", "ipn_wp.php", "WP", 5, "1.00")
rejected("paypal: will potion INVALID is refused", "ipn_wp.php", "WP", 1, "1.00", mode="INVALID")

@steps("paypal: donatordone.php / willpdone.php thank-you and cancel pages")
def _():
    out = []
    for p in ("donatordone.php", "willpdone.php"):
        st, b = P.get(f"{p}?action=done&tx=LOCALTX1"); clean(b, p + " done")
        assert "Thank you for your payment" in b, body(b)
        st, b = P.get(f"{p}?action=cancel"); clean(b, p + " cancel")
        assert "cancelled" in b, body(b)
        out.append(f"{p} ok")
    return ", ".join(out)

@steps("paypal: donatordone.php?action=done without tx answers cleanly")
def _():
    st, b = P.get("donatordone.php?action=done")
    clean(b, "donatordone without tx")
    assert st == 200, f"status {st}: {body(b, 160)}"
    return body(b, 80)

steps.done()
