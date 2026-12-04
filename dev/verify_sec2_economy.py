#!/usr/bin/env python3
"""Second-audit regression checks for the economy group (docs/security-fixes/audit2-economy.md):
A6, A7 / B6, A8 / B7, A9 / B6, A25 / B6, A13 / B18, A14 / B8, A22 / B11, A21, A17 / B20, B14 (v2.5 only)
and the player part of A15 / B12.
Races fire N logged-in sessions of one player at once (each with its own token) and check that no balance or
item count goes past what the player had. Everything runs against the local disposable stack only, with
harmless inputs. Run after verify_seed.py. Writes out/verify-sec2_economy.json."""
import html, itertools, os, re, sys, threading, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import (HERE, Session, ENV, sql, one, Steps, Skip, clean, body, U, setu, parse_forms, post_form,
                    make_player, player_pw, arm, lose_fight)

steps = Steps("sec2_economy")
SITE = os.path.join(os.environ.get("MCC_RUN_DIR") or HERE, "site")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
N = 8
P1 = make_player(A, "ecoplay1", player_pw("ecoplay1"), money=100000, crystals=100)
P2 = make_player(A, "ecoplay2", player_pw("ecoplay2"), money=100000, crystals=100)
P3 = make_player(A, "ecoplay3", player_pw("ecoplay3"), money=100000, crystals=100)
S1, S2, S3 = (Session(n, player_pw(n)) for n in ("ecoplay1", "ecoplay2", "ecoplay3"))
WEAPON = int(one("select itmid from items where weapon > 0 order by itmid limit 1")["itmid"])
ITEM = int(one("select itmid from items where itmsellprice > 0 order by itmid limit 1")["itmid"])
SELL = int(one(f"select itmsellprice p from items where itmid={ITEM}")["p"])


def free(*uids):
    for u in uids:
        sql(f"update users set jail=0, hospital=0, location=1, fedjail=0, attacking=0, hp=maxhp, energy=maxenergy, "
            f"brave=maxbrave, will=maxwill, gang=0 where userid={u}")


def link(page_html, pattern):
    """The first href on the page matching pattern (regex), unescaped."""
    m = re.search(r"href=['\"]?(" + pattern + r"[^'\" >]*)", page_html)
    return html.unescape(m.group(1)) if m else None


def link_on(s, page, pattern):
    st, b = s.get(page)
    href = link(b, pattern)
    assert href, f"no link ~ {pattern} on {page}: {body(b, 200)}"
    return href


def form_on(s, page, action):
    st, b = s.get(page)
    f = next((f for f in parse_forms(b) if action in f["action"]), None)
    assert f, f"no {action} form on {page}: {body(b, 200)}"
    return f


def race(login, prepare, fire, n=N):
    """n sessions of one player each prepare a request (page, form or link with its token) first, then all fire at
    once. Returns the pages they got back."""
    sessions = [Session(login, player_pw(login)) for _ in range(n)]
    prepared = [prepare(s) for s in sessions]
    gate = threading.Barrier(n)
    out, errs = [None] * n, []

    def run(i, s, p):
        try:
            gate.wait()
            out[i] = fire(s, p)
        except Exception as e:
            errs.append(e)
    ts = [threading.Thread(target=run, args=(i, s, p)) for i, (s, p) in enumerate(zip(sessions, prepared))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errs, f"request errors: {errs[:2]}"
    for r in out:
        if r:
            clean(r[1], "raced request")
    return out


def rounds(k):
    """Run a race step k times (each sets up its own state): a race that only sometimes lands still shows up."""
    def deco(fn):
        def run():
            out = None
            for i in range(k):
                out = fn()
            return f"{k} rounds: {out}"
        return run
    return deco


def qty(uid, item):
    return int(one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={uid} and inv_itemid={item}")["q"])


def give(uid, item, n):
    sql(f"delete from inventory where inv_userid={uid} and inv_itemid={item}")
    if n:
        sql(f"insert into inventory (inv_itemid, inv_userid, inv_qty) values ({item}, {uid}, {n})")
    r = one(f"select inv_id from inventory where inv_userid={uid} and inv_itemid={item}")
    return r["inv_id"] if r else None


def gang_for(pres, vp=None, money=0, crystals=0, members=()):
    sql(f"delete from gangs where gangNAME='EcoGang{pres}'")
    sql("insert into gangs (gangNAME, gangDESC, gangPREF, gangSUFF, gangMONEY, gangCRYSTALS, gangRESPECT, gangPRESIDENT, "
        f"gangVICEPRES, gangCAPACITY, gangCRIME, gangCHOURS, gangAMENT) values ('EcoGang{pres}', 'x', '', '', {money}, "
        f"{crystals}, 100, {pres}, {vp or pres}, 10, 0, 0, '')")
    g = int(one(f"select gangID from gangs where gangNAME='EcoGang{pres}'")["gangID"])
    for u in (pres, vp, *members):
        if u:
            sql(f"update users set gang={g} where userid={u}")
    return g


def site_file(name):
    return open(os.path.join(SITE, name), encoding="utf-8", errors="replace").read()


# ---------------------------------------------------------------- A6: no absolute write-backs

@steps("A6: six parallel gym sessions each use up will (the write-back no longer restores the snapshot)")
def _():
    free(P1)
    setu("energy=30, maxenergy=30, will=100, maxwill=100", P1)
    race("ecoplay1", lambda s: form_on(s, "gym.php", "gym.php"),
         lambda s, f: post_form(s, "gym.php", f, stat="Strength", amnt=5), n=6)
    trained = (30 - int(U("energy", P1))) // 5
    will = int(U("will", P1))
    assert trained >= 2, f"only {trained} sessions trained"
    # each set of training costs 1 to 3 will, so k sessions of 5 sets cost at least 5k
    assert will <= 100 - 5 * trained, f"{trained} sessions trained but will is {will}"
    return f"{trained} sessions trained 5 times each; will 100 -> {will}"


EFFECT = 'a:4:{s:4:"stat";s:8:"crystals";s:3:"dir";s:3:"pos";s:8:"inc_type";s:6:"figure";s:10:"inc_amount";i:10;}'


def tonic():
    r = one("select itmid from items where itmname='Eco Tonic'")
    if not r:
        sql("insert into items (itmtype, itmname, itmdesc, itmbuyprice, itmsellprice, itmbuyable, effect1_on, effect1, "
            f"effect2_on, effect2, effect3_on, effect3, weapon, armor) values (1, 'Eco Tonic', 'x', 0, 0, 0, 1, '{EFFECT}', "
            "0, '', 0, '', 0, 0)")
        r = one("select itmid from items where itmname='Eco Tonic'")
    return int(r["itmid"])


@steps("A6: eight parallel uses of eight items apply all eight effects; eight uses of one item apply one")
def _():
    free(P1)
    t = tonic()
    sql(f"delete from inventory where inv_userid={P1}")
    give(P1, t, 8)
    setu("crystals=0", P1)
    race("ecoplay1", lambda s: link_on(s, "inventory.php", r"itemuse\.php\?ID="), lambda s, l: s.get(l))
    c8, left8 = int(U("crystals", P1)), qty(P1, t)
    give(P1, t, 1)
    setu("crystals=0", P1)
    race("ecoplay1", lambda s: link_on(s, "inventory.php", r"itemuse\.php\?ID="), lambda s, l: s.get(l))
    c1, left1 = int(U("crystals", P1)), qty(P1, t)
    assert (c8, left8) == (80, 0), f"8 items used at once: crystals 0 -> {c8}, {left8} left"
    assert (c1, left1) == (10, 0), f"1 item used 8 times at once: crystals 0 -> {c1}, {left1} left"
    return "8 items: +80 crystals, none left; 1 item: +10 crystals, none left"


# ---------------------------------------------------------------- A7 / B6: crystal temple

@steps("A7 / B6: parallel crystal-to-money swaps can't spend the same crystals twice")
def _():
    free(P1)
    per = int(one("select conf_value v from settings where conf_name='ct_moneypercrys'")["v"])
    setu("crystals=10, money=0", P1)
    race("ecoplay1", lambda s: form_on(s, "crystaltemple.php?spend=money", "money2"),
         lambda s, f: post_form(s, "crystaltemple.php?spend=money", f, crystals=10))
    got = (int(U("crystals", P1)), int(U("money", P1)))
    assert got == (0, 10 * per), f"crystals 10 -> {got[0]}, money 0 -> {got[1]} (one swap is {10 * per})"
    return f"crystals 10 -> 0, money 0 -> {10 * per}"


@steps("A7 / B6: parallel crystal-to-IQ swaps can't spend the same crystals twice")
def _():
    free(P1)
    per = int(one("select conf_value v from settings where conf_name='ct_iqpercrys'")["v"])
    setu("crystals=10", P1)
    iq0 = float(U("IQ", P1))
    race("ecoplay1", lambda s: form_on(s, "crystaltemple.php?spend=IQ", "IQ2"),
         lambda s, f: post_form(s, "crystaltemple.php?spend=IQ", f, crystals=10))
    c, iq = int(U("crystals", P1)), float(U("IQ", P1))
    assert c == 0 and abs(iq - iq0 - 10 * per) < 0.01, f"crystals 10 -> {c}, IQ +{iq - iq0} (one swap is {10 * per})"
    return f"crystals 10 -> 0, IQ +{10 * per}"


@steps("A7 / B6 + A15 / B12: the energy refill needs the temple's token, and parallel refills pay once")
def _():
    free(P1)
    price = int(one("select conf_value v from settings where conf_name='ct_refillprice'")["v"])
    setu(f"crystals={price}, energy=0", P1)
    S1.get("crystaltemple.php?spend=refill")
    assert (int(U("crystals", P1)), int(U("energy", P1))) == (price, 0), "a bare refill link without a token worked"
    race("ecoplay1", lambda s: link_on(s, "crystaltemple.php", r"crystaltemple\.php\?spend=refill"),
         lambda s, l: s.get(l))
    c, e, me = int(U("crystals", P1)), int(U("energy", P1)), int(U("maxenergy", P1))
    assert (c, e) == (0, me), f"crystals {price} -> {c}, energy 0 -> {e}"
    return f"bare link refused; {N} parallel refills: crystals {price} -> 0, energy full"


# ---------------------------------------------------------------- A8 / B7: items

@steps("A8 / B7: selling one item from eight sessions at once pays once")
@rounds(4)
def _():
    free(P1)
    inv = give(P1, ITEM, 1)
    setu("money=0", P1)
    race("ecoplay1", lambda s: form_on(s, f"itemsell.php?ID={inv}", "itemsell"),
         lambda s, f: post_form(s, f"itemsell.php?ID={inv}", f, qty=1))
    got = (int(U("money", P1)), qty(P1, ITEM))
    assert got == (SELL, 0), f"money 0 -> {got[0]} (price {SELL}), items left {got[1]}"
    return f"paid {SELL} once, item gone"


@steps("A8 / B7: unequipping one weapon from eight sessions at once returns one weapon")
@rounds(4)
def _():
    free(P1)
    give(P1, WEAPON, 0)
    setu(f"equip_primary={WEAPON}, equip_secondary=0", P1)
    race("ecoplay1", lambda s: link_on(s, "inventory.php", r"unequip\.php\?type=equip_primary"), lambda s, l: s.get(l))
    got = (qty(P1, WEAPON), U("equip_primary", P1))
    assert got == (1, "0"), f"inventory copies {got[0]}, slot {got[1]}"
    return "one copy back in the inventory, slot empty"


def own_item(name, weapon=0, armor=0):
    r = one(f"select itmid from items where itmname='{name}'")
    if not r:
        sql("insert into items (itmtype, itmname, itmdesc, itmbuyprice, itmsellprice, itmbuyable, effect1_on, effect1, "
            f"effect2_on, effect2, effect3_on, effect3, weapon, armor) values (1, '{name}', 'x', 0, 0, 0, 0, '', 0, '', 0, '', "
            f"{weapon}, {armor})")
        r = one(f"select itmid from items where itmname='{name}'")
    return int(r["itmid"])


def held(uid, item, *slots):
    """Copies of an item across the inventory and the given equipment slots."""
    return qty(uid, item) + sum(U(sl, uid) == str(item) for sl in slots)


@steps("A8 / B7: equipping one weapon from eight sessions at once, over another one, duplicates neither")
@rounds(4)
def _():
    new_w, old_w = own_item("Eco Blade", weapon=5), own_item("Eco Club", weapon=3)
    free(P1)
    give(P1, old_w, 0)
    inv = give(P1, new_w, 1)
    setu(f"equip_primary={old_w}, equip_secondary=0", P1)
    slots = itertools.cycle(["equip_primary", "equip_secondary"])
    race("ecoplay1", lambda s: (form_on(s, f"equip_weapon.php?ID={inv}", "equip_weapon"), next(slots)),
         lambda s, p: post_form(s, f"equip_weapon.php?ID={inv}", p[0], type=p[1]))
    got = (held(P1, new_w, "equip_primary", "equip_secondary"), held(P1, old_w, "equip_primary", "equip_secondary"))
    setu("equip_primary=0, equip_secondary=0", P1)
    assert got == (1, 1), f"copies across inventory and slots: new weapon {got[0]}, old weapon {got[1]}"
    return "one of each weapon"


@steps("A8 / B7: equipping one armour from eight sessions at once, over another one, duplicates neither")
@rounds(4)
def _():
    new_a, old_a = own_item("Eco Plate", armor=5), own_item("Eco Vest", armor=3)
    free(P1)
    give(P1, old_a, 0)
    inv = give(P1, new_a, 1)
    setu(f"equip_armor={old_a}", P1)
    race("ecoplay1", lambda s: form_on(s, f"equip_armor.php?ID={inv}", "equip_armor"),
         lambda s, f: post_form(s, f"equip_armor.php?ID={inv}", f, type="equip_armor"))
    got = (held(P1, new_a, "equip_armor"), held(P1, old_a, "equip_armor"))
    setu("equip_armor=0", P1)
    assert got == (1, 1), f"copies across inventory and slot: new armour {got[0]}, old armour {got[1]}"
    return "one of each armour"


@steps("A8 / B7: sending one item from eight sessions at once delivers one")
@rounds(4)
def _():
    free(P1, P2)
    inv = give(P1, ITEM, 1)
    give(P2, ITEM, 0)
    race("ecoplay1", lambda s: form_on(s, f"itemsend.php?ID={inv}", "itemsend"),
         lambda s, f: post_form(s, f"itemsend.php?ID={inv}", f, qty=1, user=P2))
    got = (qty(P1, ITEM), qty(P2, ITEM))
    assert got == (0, 1), f"sender {got[0]}, recipient {got[1]}"
    return "recipient got 1, sender 0"


@steps("A8 / B7: listing one item from eight sessions at once lists one")
@rounds(4)
def _():
    free(P1)
    inv = give(P1, ITEM, 1)
    sql(f"delete from itemmarket where imADDER={P1}")
    race("ecoplay1", lambda s: form_on(s, f"imadd.php?ID={inv}", "imadd"),
         lambda s, f: post_form(s, f"imadd.php?ID={inv}", f, price=10, QTY=1, currency="money"))
    listed = int(one(f"select coalesce(sum(imQTY),0) q from itemmarket where imADDER={P1}")["q"])
    got = (listed, qty(P1, ITEM))
    sql(f"delete from itemmarket where imADDER={P1}")
    assert got == (1, 0), f"listed {got[0]}, still held {got[1]}"
    return "1 listed, 0 held"


# ---------------------------------------------------------------- A9 / A25 / B6: gangs, jail bail, other debits

@steps("A9 / B6: parallel vault payouts can't take more than the vault holds")
@rounds(4)
def _():
    free(P1)
    g = gang_for(P1, money=1000)
    setu("money=0", P1)
    race("ecoplay1", lambda s: form_on(s, "yourgang.php?action=staff&act2=vault", "act2=vault"),
         lambda s, f: post_form(s, "yourgang.php?action=staff&act2=vault", f, money=1000, crystals=0, who=P1))
    got = (int(one(f"select gangMONEY m from gangs where gangID={g}")["m"]), int(U("money", P1)))
    assert got == (0, 1000), f"vault 1000 -> {got[0]}, member 0 -> {got[1]}"
    return "vault 1000 -> 0, member +1000"


@steps("A9 / B6: parallel donations can't give more than the member has")
@rounds(4)
def _():
    free(P1)
    g = gang_for(P1)
    setu("money=1000, crystals=0", P1)
    race("ecoplay1", lambda s: form_on(s, "yourgang.php?action=donate", "donate2"),
         lambda s, f: post_form(s, "yourgang.php?action=donate", f, money=1000, crystals=0))
    got = (int(one(f"select gangMONEY m from gangs where gangID={g}")["m"]), int(U("money", P1)))
    assert got == (1000, 0), f"vault 0 -> {got[0]}, member 1000 -> {got[1]}"
    return "vault 0 -> 1000, member 1000 -> 0"


@steps("A9 / B6: parallel mass payments pay out what the vault holds, once")
@rounds(4)
def _():
    free(P1)
    g = gang_for(P1, money=1000)
    setu("money=0", P1)
    race("ecoplay1", lambda s: form_on(s, "yourgang.php?action=staff&act2=masspayment", "masspayment"),
         lambda s, f: post_form(s, "yourgang.php?action=staff&act2=masspayment", f, amt=1000))
    got = (int(one(f"select gangMONEY m from gangs where gangID={g}")["m"]), int(U("money", P1)))
    assert got == (0, 1000), f"vault 1000 -> {got[0]}, member 0 -> {got[1]}"
    return "vault 1000 -> 0, member +1000"


@steps("A9 / B6: parallel capacity upgrades can't spend more than the vault holds")
@rounds(4)
def _():
    free(P1)
    g = gang_for(P1, money=100000)
    race("ecoplay1", lambda s: form_on(s, "yourgang.php?action=staff&act2=upgrade", "act2=upgrade"),
         lambda s, f: post_form(s, "yourgang.php?action=staff&act2=upgrade", f, membs=1))
    got = one(f"select gangMONEY m, gangCAPACITY c from gangs where gangID={g}")
    assert (got["m"], got["c"]) == ("0", "11"), f"vault 100000 -> {got['m']}, capacity 10 -> {got['c']}"
    return "vault 100000 -> 0, capacity 10 -> 11"


@steps("A9 / A25 / B6: founding a gang from eight sessions at once makes one gang and charges once")
def _():
    free(P1)
    sql(f"delete from gangs where gangPRESIDENT={P1}")
    setu("money=500000, gang=0", P1)
    race("ecoplay1", lambda s: form_on(s, "creategang.php", "creategang"),
         lambda s, f: post_form(s, "creategang.php", f, name="EcoRace", desc="race"))
    gangs = int(one(f"select count(*) c from gangs where gangPRESIDENT={P1}")["c"])
    got = (int(U("money", P1)), gangs)
    mine = U("gang", P1)
    sql(f"delete from gangs where gangPRESIDENT={P1}")
    free(P1)
    assert got == (0, 1), f"money 500000 -> {got[0]}, gangs founded {got[1]}"
    return f"money 500000 -> 0, one gang ({mine})"


@steps("A9 / A25 / B6 + A15 / B12: bail needs the jail's token, and parallel bails charge once")
def _():
    free(P1, P2)
    setu("jail=30, level=1", P2)
    setu("money=16000", P1)
    S1.get(f"jailbail.php?ID={P2}")
    assert int(U("jail", P2)) > 0 and int(U("money", P1)) == 16000, "a bare bail link without a token worked"
    race("ecoplay1", lambda s: link_on(s, "jail.php", rf"jailbail\.php\?ID={P2}&"), lambda s, l: s.get(l))
    got = (int(U("money", P1)), int(U("jail", P2)))
    assert got == (14000, 0), f"money 16000 -> {got[0]} (bail is 2000), prisoner jail {got[1]}"
    return "bare link refused; parallel bails: one charge of 2000, prisoner free"


@steps("A15 / B12: jail bust needs the jail's token; the jail's own link works")
def _():
    free(P1, P2)
    setu("jail=30, level=1", P2)
    e0 = int(U("energy", P1))
    S1.get(f"jailbust.php?ID={P2}")
    assert int(U("energy", P1)) == e0 and int(U("jail", P2)) > 0, "a bare bust link without a token worked"
    st, b = S1.get(link_on(S1, "jail.php", rf"jailbust\.php\?ID={P2}&"))
    clean(b, "bust")
    assert int(U("energy", P1)) == e0 - 10, f"the jail's bust link did nothing: {body(b, 160)}"
    free(P1, P2)
    return "bare link refused; link from jail.php busts (10 energy used)"


@steps("A25 / B6 + A15 / B12: lucky boxes need a token, and a burst can't pass the daily cap or go below zero")
def _():
    cap = int(re.search(r"boxes_opened'\] >= (\d+)", site_file("lucky.php")).group(1))
    free(P1)
    setu(f"boxes_opened=0, money=5000", P1)
    S1.get("lucky.php?open=1")
    assert U("boxes_opened", P1) == "0", "a bare lucky box link without a token worked"
    setu(f"boxes_opened={cap - 1}, money=1000000", P1)
    race("ecoplay1", lambda s: link_on(s, "lucky.php", r"lucky\.php\?open=1"), lambda s, l: s.get(l))
    opened = int(U("boxes_opened", P1))
    setu("boxes_opened=0, money=1000", P1)
    race("ecoplay1", lambda s: link_on(s, "lucky.php", r"lucky\.php\?open=1"), lambda s, l: s.get(l))
    m = int(U("money", P1))
    setu("boxes_opened=0", P1)
    assert opened == cap, f"daily cap {cap}: boxes opened {cap - 1} -> {opened}"
    assert m >= 0, f"money 1000 -> {m}"
    return f"bare link refused; cap {cap} held; money 1000 -> {m}"


@steps("A25 / B6 + A15 / B12: monorail travel needs a token, and parallel tickets are paid once")
def _():
    r = one("select cityid from cities where cityname='Eco Town'")
    if not r:
        sql("insert into cities (cityname, citydesc, cityminlevel) values ('Eco Town', 'x', 1)")
        r = one("select cityid from cities where cityname='Eco Town'")
    city = r["cityid"]
    free(P1)
    setu("money=1000", P1)
    S1.get(f"monorail.php?to={city}")
    assert U("location", P1) == "1" and U("money", P1) == "1000", "a bare travel link without a token worked"
    race("ecoplay1", lambda s: link_on(s, "monorail.php", rf"monorail\.php\?to={city}&"), lambda s, l: s.get(l))
    got = (int(U("money", P1)), U("location", P1))
    free(P1)
    assert got == (0, city), f"money 1000 -> {got[0]}, location {got[1]}"
    return f"bare link refused; parallel tickets: money 1000 -> 0, now in city {city}"


@steps("A25: eight votes sent at once count once")
def _():
    free(P1)
    sql("delete from polls where question='Eco vote'")
    sql("insert into polls (active, question, choice1, choice2) values ('1', 'Eco vote', 'a', 'b')")
    poll = one("select id from polls where question='Eco vote'")["id"]
    setu("voted=''", P1)
    race("ecoplay1", lambda s: form_on(s, "polling.php", "polling.php"),
         lambda s, f: post_form(s, "polling.php", f, poll=poll, choice=1))
    votes = one(f"select votes, voted1 from polls where id={poll}")
    sql("delete from polls where question='Eco vote'")
    assert votes["votes"] == "1" and votes["voted1"] == "1", f"votes counted: {votes}"
    return "1 vote counted"


@steps("A25 / B18: parallel slot bets can't push money below zero")
@rounds(4)
def _():
    free(P1)
    setu("money=100, level=1", P1)

    def prep(s):
        st, b = s.get(f"slotsmachine.php?tresde={100 + int(time.time() * 1000) % 800}")
        f = next(f for f in parse_forms(b) if "slotsmachine.php" in f["action"])
        return f
    race("ecoplay1", prep, lambda s, f: post_form(s, "slotsmachine.php", f, bet=100))
    m = int(U("money", P1))
    assert m >= 0, f"money 100 -> {m}"
    return f"money 100 -> {m}"


# ---------------------------------------------------------------- A13 / B18: slot machine return

@steps("A13 / B18: by arithmetic over all 1,000 spins, the slot machine returns about 95% of stakes")
def _():
    src = site_file("slotsmachine.php")
    mults = [int(x) for x in re.findall(r"\$won = \$_POST\['bet'\] \* (\d+);", src)]
    assert len(mults) == 2, f"payout table not found: {mults}"
    three, two = mults
    paid = 0
    for a, b, c in itertools.product(range(10), repeat=3):
        if a == b == c:
            paid += three
        elif a == b or b == c or a == c:
            paid += two
    rtp = paid / 1000
    assert three > two > 1, f"table shape changed: three of a kind {three}x, pair {two}x"
    assert 0.93 <= rtp <= 0.97, f"return per unit staked is {rtp:.3f} (three of a kind {three}x, pair {two}x)"
    return f"10 triples x {three} + 270 pairs x {two} = {paid} per 1,000 staked: {rtp:.1%}"


# ---------------------------------------------------------------- A14 / B8 and A22 / B11: attacks

def attack_token(s, target):
    st, b = s.get(f"attack.php?ID={target}")
    m = re.search(r"attack\.php\?nextstep=\d+&(?:amp;)?ID=\d+&(?:amp;)?wepid=\d+&(?:amp;)?verf=(\w+)", b)
    assert m, f"no weapon link on the attack page for {target}: {body(b, 200)}"
    return m.group(1)


@steps("A14 / B8: a weapon turn can't start a fight across cities, with your own gang, or on a player with no health")
def _():
    free(P1, P2, P3)
    for u in (P1, P2, P3):
        arm(u, WEAPON)
    out = []
    for what, setup in (("other city", lambda: setu("location=2", P2)),
                        ("same gang", lambda: gang_for(P1, members=(P2,))),
                        ("low health", lambda: setu("hp=3", P2))):
        free(P1, P2, P3)
        # The token comes from the attack page on this same target while the fight was still allowed (same city,
        # no gang, full health), so the turn below carries a good token and only the check itself can stop it.
        tok = attack_token(S1, P2)
        setup()
        hp2 = U("hp", P2)
        st, b = S1.get(f"attack.php?nextstep=1&ID={P2}&wepid={WEAPON}&verf={tok}")
        clean(b, what)
        assert U("hp", P2) == hp2 and U("attacking", P1) == "0", f"{what}: fight started: {body(b, 200)}"
        out.append(what)
        sql(f"delete from gangs where gangPRESIDENT={P1}")
    free(P1, P2, P3)
    return "refused: " + ", ".join(out)


@steps("A14 / B8: the location check also holds mid-fight")
def _():
    free(P1, P3)
    arm(P1, WEAPON)
    sql(f"update users set maxhp=100000, hp=100000, equip_primary=0, equip_secondary=0 where userid={P3}")
    st, b = S1.get(f"attack.php?ID={P3}")
    nxt = link(b, r"attack\.php\?nextstep=")
    st, b = S1.get(nxt)
    clean(b, "first turn")
    assert U("attacking", P1) == str(P3), f"fight did not start: {body(b, 200)}"
    nxt = link(b, r"attack\.php\?nextstep=")
    setu("location=2", P3)
    hp3 = U("hp", P3)
    st, b = S1.get(nxt)
    clean(b, "turn after the target left")
    left = (U("hp", P3), U("attacking", P1))
    sql(f"update users set maxhp=100, hp=100 where userid={P3}")
    free(P1, P3)
    assert left == (hp3, "0"), f"the fight went on in another city: target hp {hp3} -> {left[0]}, attacking {left[1]}"
    return "turn refused once the target left the city; fight ended"


@steps("A22 / B11 + A15 / B12: attacklost.php does nothing without a lost fight and its token")
def _():
    free(P1, P2)
    setu("level=10, exp=500", P1)
    setu("level=10", P2)

    def counts():
        return (int(one(f"select count(*) c from events where evUSER={P2}")["c"]),
                int(one(f"select count(*) c from attacklogs where attacker={P1}")["c"]), U("exp", P1))
    before = counts()
    # no lost fight at all
    S1.get(f"attacklost.php?ID={P2}")
    S1.post(f"attacklost.php?ID={P2}", {"x": 1})
    fresh = Session("ecoplay1", player_pw("ecoplay1"))
    fresh.get(f"attacklost.php?ID={P2}")
    assert counts() == before, f"without a lost fight: events, logs, exp {before} -> {counts()}"
    # a real lost fight: the session now holds the flag, so only the token stands in the way
    lost = lose_fight(S1, P1, P2, WEAPON)
    cont = next(f for f in parse_forms(lost) if f"attacklost.php?ID={P2}" in f["action"])
    S1.get(f"attacklost.php?ID={P2}")
    S1.post(f"attacklost.php?ID={P2}", {"x": 1})
    S1.post(f"attacklost.php?ID={P2}", {"verf": "0" * 32})
    assert counts() == before, f"lost fight, no or wrong token: events, logs, exp {before} -> {counts()}"
    # the fight's own Continue button still works
    st, b = post_form(S1, "attack.php", cont)
    clean(b, "attacklost")
    after = counts()
    free(P1, P2)
    setu("level=1, exp=0", P1)
    setu("level=1", P2)
    assert after[:2] == (before[0] + 1, before[1] + 1) and float(after[2]) < float(before[2]), \
        f"the Continue button did nothing: events, logs, exp {before} -> {after}"
    return f"no lost fight, or a lost fight without its token: nothing; the Continue button: exp {before[2]} -> {after[2]}"


# ---------------------------------------------------------------- A15 / B12: other player links need a token

@steps("A15 / B12: item listing removal, event delete, mail delete and contact removal need a token; the rendered links work")
def _():
    free(P1, P2)
    out = []
    # item market listing
    sql(f"delete from itemmarket where imADDER={P1}")
    give(P1, ITEM, 0)
    sql(f"insert into itemmarket (imITEM, imADDER, imPRICE, imCURRENCY, imQTY) values ({ITEM}, {P1}, 10, 'money', 1)")
    im = one(f"select imID from itemmarket where imADDER={P1}")["imID"]
    S1.get(f"itemmarket.php?action=remove&ID={im}")
    assert one(f"select imID from itemmarket where imID={im}"), "bare listing removal worked"
    S1.get(link_on(S1, "itemmarket.php", rf"itemmarket\.php\?action=remove&(?:amp;)?ID={im}"))
    assert not one(f"select imID from itemmarket where imID={im}") and qty(P1, ITEM) == 1, "listing link did nothing"
    out.append("listing")
    # event
    sql(f"insert into events (evUSER, evTIME, evREAD, evTEXT) values ({P1}, unix_timestamp(), 0, 'eco event')")
    ev = one(f"select max(evID) m from events where evUSER={P1}")["m"]
    S1.get(f"events.php?delete={ev}")
    assert one(f"select evID from events where evID={ev}"), "bare event delete worked"
    S1.get(link_on(S1, "events.php", rf"events\.php\?delete={ev}"))
    assert not one(f"select evID from events where evID={ev}"), "event delete link did nothing"
    out.append("event")
    # mail
    sql(f"insert into mail (mail_read, mail_from, mail_to, mail_time, mail_subject, mail_text) values "
        f"(0, {P2}, {P1}, unix_timestamp(), 'eco', 'eco mail')")
    ml = one(f"select max(mail_id) m from mail where mail_to={P1}")["m"]
    S1.get(f"mailbox.php?action=delete&ID={ml}")
    assert one(f"select mail_id from mail where mail_id={ml}"), "bare mail delete worked"
    S1.get(link_on(S1, "mailbox.php", rf"mailbox\.php\?action=delete&(?:amp;)?ID={ml}"))
    assert not one(f"select mail_id from mail where mail_id={ml}"), "mail delete link did nothing"
    out.append("mail")
    # contact
    sql(f"delete from contactlist where cl_ADDER={P1}")
    sql(f"insert into contactlist (cl_ADDER, cl_ADDED) values ({P1}, {P2})")
    cl = one(f"select cl_ID from contactlist where cl_ADDER={P1}")["cl_ID"]
    S1.get(f"contactlist.php?action=remove&contact={cl}")
    assert one(f"select cl_ID from contactlist where cl_ID={cl}"), "bare contact removal worked"
    S1.get(link_on(S1, "contactlist.php", r"contactlist\.php\?action=remove"))
    assert not one(f"select cl_ID from contactlist where cl_ID={cl}"), "contact remove link did nothing"
    out.append("contact")
    return "bare links refused, rendered links work: " + ", ".join(out)


# ---------------------------------------------------------------- A21: jail and hospital, cyber bank city

EXPLORE_PAGES = ["shops.php", "itembuy.php", "itemmarket.php", "cmarket.php", "monorail.php", "estate.php", "bank.php",
                 "cyberbank.php", "gangcentral.php", "gangwars.php", "fedjail.php", "slotsmachine.php?tresde=555",
                 "roulette.php?tresde=555", "lucky.php", "userlist.php", "stafflist.php", "halloffame.php", "stats.php",
                 "usersonline.php", "crystaltemple.php", "battletent.php", "polling.php"]


@steps("A21: every page explore.php links to refuses a player in jail or in hospital")
def _():
    let_in = []
    for state in ("jail=20", "hospital=20"):
        free(P1)
        setu(state, P1)
        for p in EXPLORE_PAGES:
            st, b = S1.get(p)
            clean(b, p)
            if "cannot be accessed while in jail or hospital" not in b:
                let_in.append(f"{p} ({state.split('=')[0]})")
    free(P1)
    st, b = S1.get("explore.php")
    assert "cannot be accessed" not in b, "explore.php refuses a free player"
    assert not let_in, f"let in: {let_in}"
    return f"{len(EXPLORE_PAGES)} pages refuse jail and hospital; free players still get in"


@steps("A21: the cyber bank opens only in the city the explore page shows it in")
def _():
    free(P1)
    setu("cybermoney=1000, money=0", P1)
    st, b = S1.get("cyberbank.php")
    clean(b, "cyber bank, wrong city")
    away = "no cyber bank in this city" in b and "deposit" not in b.lower()
    setu("location=5", P1)
    st, b = S1.get("cyberbank.php")
    clean(b, "cyber bank, city 5")
    home = "deposit" in b.lower()
    free(P1)
    setu("cybermoney=-1", P1)
    assert away, f"cyber bank opened outside city 5: {body(b, 200)}"
    assert home, f"cyber bank did not open in city 5: {body(b, 200)}"
    return "closed in city 1, open in city 5"


# ---------------------------------------------------------------- A17 / B20: president-only gang actions

@steps("A17 / B20: the vice-president can't declare war, surrender, accept surrenders or mass mail")
def _():
    free(P1, P2, P3)
    g = gang_for(P1, vp=P2)
    other = gang_for(P3)
    open_forms = []
    for act in ("declare", "surrender", "viewsurrenders", "massmailer"):
        st, b = S2.get(f"yourgang.php?action=staff&act2={act}")
        clean(b, act)
        if "only available to the president" not in b:
            open_forms.append(act)
    # and a declaration through the form (if the page offers one) makes no war
    st, b = S2.get("yourgang.php?action=staff&act2=declare")
    f = next((f for f in parse_forms(b) if "act2=declare" in f["action"]), None)
    if f:
        post_form(S2, "yourgang.php?action=staff&act2=declare", f, gang=other)
    war = one(f"select warID from gangwars where warDECLARER={g}")
    # the president still can
    st, b = S1.get("yourgang.php?action=staff&act2=declare")
    pres_ok = any("act2=declare" in f["action"] for f in parse_forms(b))
    sql(f"delete from gangwars where warDECLARER={g} or warDECLARED={g}")
    sql(f"delete from gangs where gangID in ({g},{other})")
    free(P1, P2, P3)
    assert not open_forms and not war, f"vice-president reached {open_forms}; war declared: {bool(war)}"
    assert pres_ok, "the president no longer sees the declare form"
    return "all four refused for the vice-president; the president still sees them"


# ---------------------------------------------------------------- B14: demo accounts (v2.5 only)

def b14():
    made0 = int(one("select count(*) c from users where account_type='Demo' and signedup > unix_timestamp() - 86400")["c"])
    old = one("select conf_value v from settings where conf_name='demo_ip_limit'")["v"]
    sql(f"update settings set conf_value='{made0 + 3}' where conf_name='demo_ip_limit'")
    demo = (one("select conf_value v from settings where conf_name='game_demo'") or {"v": None})["v"]
    sql("update settings set conf_value='Yes' where conf_name='game_demo'")
    cap = one("select conf_value v from settings where conf_name='regcap_on'")["v"]
    sql("update settings set conf_value='0' where conf_name='regcap_on'")
    try:
        n = 15
        sessions = [Session() for _ in range(n)]
        forms = []
        for s in sessions:
            st, b = s.get("dummy_account.php")
            forms.append(next(f for f in parse_forms(b) if "dummy_account" in f["action"]))
        gate = threading.Barrier(n)

        def run(s, f):
            gate.wait()
            post_form(s, "dummy_account.php", f, password="EcoDemo123!", cpassword="EcoDemo123!")
        ts = [threading.Thread(target=run, args=(s, f)) for s, f in zip(sessions, forms)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        made = int(one("select count(*) c from users where account_type='Demo' and signedup > unix_timestamp() - 86400")["c"]) - made0
    finally:
        sql(f"update settings set conf_value='{old}' where conf_name='demo_ip_limit'")
        sql(f"update settings set conf_value='{cap}' where conf_name='regcap_on'")
        if demo is not None:
            sql(f"update settings set conf_value='{demo}' where conf_name='game_demo'")
    assert 1 <= made <= 3, f"limit 3 more: {n} parallel sign-ups made {made}"
    return f"{n} parallel sign-ups made {made} (limit 3 more)"


if os.path.exists(os.path.join(SITE, "dummy_account.php")):  # demo accounts are v2.5 only
    steps("B14: a burst of demo sign-ups from one address stays within the per-address limit")(b14)

steps.done()
