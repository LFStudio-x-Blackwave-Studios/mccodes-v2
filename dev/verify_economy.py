#!/usr/bin/env python3
"""Extended checks, part 3: two-player markets and money. Player A (tester2) sells, player B (tester3) buys.
Run after verify_seed.py. Writes out/verify-economy.json. Each step sets its own money/items with sql().
Adapted from the MCCodes v2.5 harness (dev/verify_economy.py)."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import (Session, ENV, sql, one, Steps, Skip, clean, body, U, setu, set_settings, parse_forms, post_form,
                    make_player, player_pw)

steps = Steps("economy")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
PA = make_player(A, "tester2", player_pw("tester2"), money=2000000, crystals=200)
PB = make_player(A, "tester3", player_pw("tester3"), money=200000, crystals=100)
SA, SB = Session("tester2", player_pw("tester2")), Session("tester3", player_pw("tester3"))
ITEM = int(one("select itmid from items where itmname='Leather Vest'")["itmid"])
SELL = int(one(f"select itmsellprice p from items where itmid={ITEM}")["p"])

def qty(uid, item=ITEM):
    return int(one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={uid} and inv_itemid={item}")["q"])

def give(uid, n, item=ITEM):
    sql(f"delete from inventory where inv_userid={uid} and inv_itemid={item}")
    if n:
        sql(f"insert into inventory (inv_itemid, inv_userid, inv_qty) values ({item}, {uid}, {n})")

def inv_id(uid, item=ITEM):
    return one(f"select inv_id from inventory where inv_userid={uid} and inv_itemid={item}")["inv_id"]

def free(*uids):
    for u in uids:
        sql(f"update users set jail=0, hospital=0, location=1, fedjail=0 where userid={u}")

@steps("item market: A lists an item, B buys it; money, inventory and listing all move")
def _():
    free(PA, PB)
    give(PA, 1); give(PB, 0)
    setu("money=100000", PA); setu("money=100000", PB)
    sql(f"delete from itemmarket where imADDER={PA}")
    st, b = SA.submit(f"imadd.php?ID={inv_id(PA)}", "imadd", price=2500, QTY=1, currency="money"); clean(b, "imadd")
    lst = one(f"select imID, imPRICE, imQTY, imCURRENCY from itemmarket where imADDER={PA}")
    assert lst and qty(PA) == 0, f"listing {lst}, seller still holds {qty(PA)}"
    st, b = SB.get("itemmarket.php"); clean(b, "itemmarket")
    assert f"action=buy&ID={lst['imID']}" in b.replace("&amp;", "&"), "listing not on itemmarket.php"
    st, b = SB.submit(f"itemmarket.php?action=buy&ID={lst['imID']}", "action=buy", QTY=1); clean(b, "im buy")
    a1, b1 = int(U("money", PA)), int(U("money", PB))
    assert qty(PB) == 1 and a1 == 102500 and b1 == 97500, f"buyer items {qty(PB)}, seller money {a1}, buyer money {b1}: {body(b)}"
    assert not one(f"select imID from itemmarket where imID={lst['imID']}"), "listing still there"
    return f"listing {lst['imID']} bought: seller 100000->{a1}, buyer 100000->{b1}, item moved, listing gone"

@steps("item market: a crystal-priced listing charges crystals")
def _():
    free(PA, PB)
    give(PA, 2); give(PB, 0)
    setu("crystals=50", PA); setu("crystals=50", PB)
    sql(f"delete from itemmarket where imADDER={PA}")
    st, b = SA.submit(f"imadd.php?ID={inv_id(PA)}", "imadd", price=7, QTY=2, currency="crystals"); clean(b, "imadd crystals")
    lst = one(f"select imID, imQTY, imCURRENCY from itemmarket where imADDER={PA}")
    assert lst and lst["imCURRENCY"] == "crystals" and lst["imQTY"] == "2", lst
    st, b = SB.submit(f"itemmarket.php?action=buy&ID={lst['imID']}", "action=buy", QTY=1); clean(b, "im buy crystals")
    left = one(f"select imQTY from itemmarket where imID={lst['imID']}")
    assert (int(U("crystals", PA)), int(U("crystals", PB)), qty(PB)) == (57, 43, 1), (U("crystals", PA), U("crystals", PB), qty(PB))
    assert left and left["imQTY"] == "1", f"listing after buying 1 of 2: {left}"
    return "1 of 2 bought for 7 crystals; listing left with 1"

@steps("crystal market: A lists crystals, B buys them")
def _():
    free(PA, PB)
    setu("crystals=100, money=0", PA); setu("crystals=0, money=100000", PB)
    sql(f"delete from crystalmarket where cmADDER={PA}")
    st, b = SA.submit("cmarket.php?action=add", "cmarket.php?action=add", amnt=20, price=150); clean(b, "cmarket add")
    lst = one(f"select cmID, cmQTY, cmPRICE from crystalmarket where cmADDER={PA}")
    assert lst and int(U("crystals", PA)) == 80, f"listing {lst}, seller crystals {U('crystals', PA)}"
    st, b = SB.submit(f"cmarket.php?action=buy&ID={lst['cmID']}", "action=buy", QTY=20); clean(b, "cmarket buy")
    total = 20 * int(lst["cmPRICE"])
    got = (int(U("crystals", PB)), int(U("money", PB)), int(U("money", PA)))
    assert got == (20, 100000 - total, total), f"buyer crystals/money, seller money = {got}, price total {total}: {body(b)}"
    assert not one(f"select cmID from crystalmarket where cmID={lst['cmID']}"), "listing still there"
    return f"20 crystals for {total}; listing gone"

@steps("jail: bail another player out")
def _():
    free(PA, PB)
    setu("jail=30, jail_reason='verify', level=2", PB)
    setu("money=100000", PA)
    st, b = SA.get("jail.php"); clean(b, "jail list")
    assert f"jailbail.php?ID={PB}" in b, "no bail link for the jailed player"
    bail = re.search(r"href='(jailbail\.php\?ID=%d&[^']*)'" % PB, b)  # the link carries a token (A15 / B12)
    st, b = SA.get(bail.group(1).replace("&amp;", "&")); clean(b, "bail")
    assert int(U("jail", PB)) == 0 and int(U("money", PA)) == 100000 - 2 * 2000, f"jail {U('jail', PB)}, money {U('money', PA)}: {body(b)}"
    setu("level=1", PB)
    return "jail 30->0, cost level*2000 = 4000"

@steps("jail: bust another player out (success frees them, failure jails the buster)")
def _():
    free(PA, PB)
    setu("jail=30, jail_reason='verify', level=1", PB)
    setu("energy=maxenergy, crimexp=1000", PA)
    sql(f"update users set maxenergy=greatest(maxenergy, 12), energy=greatest(maxenergy, 12) where userid={PA}")
    e0, x0 = int(U("energy", PA)), int(U("crimexp", PA))
    st, b = SA.get("jail.php"); clean(b, "jail list")
    bust = re.search(r"href='(jailbust\.php\?ID=%d&[^']*)'" % PB, b)  # the link carries a token (A15 / B12)
    st, b = SA.get(bust.group(1).replace("&amp;", "&")); clean(b, "bust")
    e1, x1 = int(U("energy", PA)), int(U("crimexp", PA))
    if "successfully busted" in b:
        assert int(U("jail", PB)) == 0 and x1 == x0 + 5 and e1 == e0 - 10, (U("jail", PB), x0, x1, e0, e1)
        out = "busted: target freed, crimexp +5, energy -10"
    else:
        assert int(U("jail", PA)) > 0 and e1 == e0 - 10 and int(U("jail", PB)) > 0, (U("jail", PA), e0, e1)
        out = "caught (5% chance): buster jailed, energy -10"
    free(PA, PB)
    return out

@steps("cyber bank: open an account and deposit (15% fee)")
def _():
    free(PA)
    setu("money=10100000, cybermoney=-1, location=5", PA)  # the cyber bank is in city 5 (A21)
    st, b = SA.get("cyberbank.php")
    buy = re.search(r"href='(cyberbank\.php\?buy[^']*)'", b)
    assert buy, f"no sign-up link: {body(b)}"
    st, b = SA.get(buy.group(1).replace("&amp;", "&")); clean(b, "cyber buy")
    assert U("cybermoney", PA) == "0" and int(U("money", PA)) == 100000, f"cyber {U('cybermoney', PA)}, money {U('money', PA)}: {body(b)}"
    st, b = SA.submit("cyberbank.php", "deposit", deposit=40000); clean(b, "cyber deposit")
    assert int(U("cybermoney", PA)) == 34000 and int(U("money", PA)) == 60000, (U("cybermoney", PA), U("money", PA))
    return "account for 10,000,000; deposit 40000 -> 34000 banked (fee 6000)"

@steps("cyber bank: withdrawing takes the 7.5% fee out of the account")
def _():
    free(PA)
    setu("cybermoney=34000, money=0, location=5", PA)
    st, b = SA.submit("cyberbank.php", "withdraw", withdraw=10000); clean(b, "cyber withdraw")
    c, m = int(U("cybermoney", PA)), int(U("money", PA))
    assert m == 9250, f"money {m}"
    assert c == 24000, f"asked for 10000 with a 750 fee: player got {m} but the account only went 34000->{c}, so the fee was never taken"
    return "account -10000, player +9250"

@steps("bank: send bank money to another player (sendbank.php)")
def _():
    set_settings(A, sendbank_on=1)
    setu("bankmoney=50000", PA); setu("bankmoney=1000", PB)
    st, b = SA.submit(f"sendbank.php?ID={PB}", "sendbank", xfer=12000); clean(b, "sendbank")
    assert (int(U("bankmoney", PA)), int(U("bankmoney", PB))) == (38000, 13000), (U("bankmoney", PA), U("bankmoney", PB), body(b))
    n = one(f"select count(*) c from bankxferlogs where cxFROM={PA} and cxTO={PB}")
    return f"50000->38000, 1000->13000, log rows {n and n['c']}"

@steps("bank: send cyber bank money (sendcyber.php)")
def _():
    setu("cybermoney=50000", PA); setu("cybermoney=0", PB)
    st, b = SA.submit(f"sendcyber.php?ID={PB}", "sendcyber", xfer=7000); clean(b, "sendcyber")
    assert (int(U("cybermoney", PA)), int(U("cybermoney", PB))) == (43000, 7000), (U("cybermoney", PA), U("cybermoney", PB), body(b))
    return "50000->43000, 0->7000"

@steps("bank: sending to a player without an account is refused")
def _():
    setu("bankmoney=50000", PA); setu("bankmoney=-1", PB)
    st, b = SA.post(f"sendbank.php?ID={PB}", {"xfer": 100})
    assert "does not have a bank account" in b and int(U("bankmoney", PA)) == 50000, body(b)
    setu("bankmoney=0", PB)
    return "refused, nothing moved"

@steps("items: send an item to another player (itemsend.php)")
def _():
    give(PA, 3); give(PB, 0)
    st, b = SA.submit(f"itemsend.php?ID={inv_id(PA)}", "itemsend", user=PB, qty=2); clean(b, "itemsend")
    assert (qty(PA), qty(PB)) == (1, 2), (qty(PA), qty(PB), body(b))
    log = one(f"select count(*) c from itemxferlogs where ixFROM={PA} and ixTO={PB}")
    return f"3->1 and 0->2, itemxferlogs {log and log['c']}"

@steps("items: sell an item back to the shop (itemsell.php)")
def _():
    give(PA, 2)
    setu("money=0", PA)
    st, b = SA.submit(f"itemsell.php?ID={inv_id(PA)}", "itemsell", qty=2); clean(b, "itemsell")
    assert qty(PA) == 0 and int(U("money", PA)) == 2 * SELL, (qty(PA), U("money", PA), body(b))
    return f"2 sold for {2 * SELL} (sell price {SELL} each)"

@steps("items: selling more than you hold is refused")
def _():
    give(PA, 1)
    setu("money=0", PA)
    st, b = SA.submit(f"itemsell.php?ID={inv_id(PA)}", "itemsell", qty=5); clean(b, "itemsell too many")
    assert qty(PA) == 1 and int(U("money", PA)) == 0, (qty(PA), U("money", PA))
    return body(b, 80)

steps.done()
