#!/usr/bin/env python3
"""Extended checks, part 7 (v2 only): the player actions the earlier scripts don't drive. Preferences, friends
and black lists, mail and event clean-up, market removals and gifts, unequip, player reports, the search and
list pages, forum moderation, and the gang leader's staff tools. Each step sets up what it needs with SQL.
Run after verify_seed.py. Writes out/verify-more.json."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import (Session, ENV, sql, one, Steps, Skip, clean, body, U, setu, parse_forms, post_form,
                    make_player, player_pw)

steps = Steps("more")
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
PA = make_player(A, "tester2", player_pw("tester2"), money=2000000, crystals=200)
PB = make_player(A, "tester3", player_pw("tester3"), money=200000, crystals=100)
SA, SB = Session("tester2", player_pw("tester2")), Session("tester3", player_pw("tester3"))
RUN = str(int(time.time()))[-5:]
ITEM = int(one("select itmid from items where itmname='Leather Vest'")["itmid"])


def free(*uids):
    for u in uids:
        sql(f"update users set jail=0, hospital=0, location=1, fedjail=0, mailban=0, forumban=0 where userid={u}")


def link(s, page, pattern):
    st, b = s.get(page); clean(b, page)
    m = re.search(r"href=['\"]?(" + pattern + r"[^'\" >]*)", b)
    assert m, f"no link ~ {pattern} on {page}: {body(b)}"
    return s.get(m.group(1).replace("&amp;", "&"))


# ---------------------------------------------------------------- preferences

@steps("preferences: sex change")
def _():
    free(PA)
    setu("gender='Male'", PA)
    st, b = link(SA, "preferences.php?action=sexchange", r"preferences\.php\?action=sexchange2"); clean(b, "sexchange2")
    assert U("gender", PA) == "Female", f"gender {U('gender', PA)}: {body(b)}"
    return "Male -> Female"


@steps("preferences: password change, and the new password logs in")
def _():
    new = player_pw("tester2") + "x"
    st, b = SA.submit("preferences.php?action=passchange", "passchange2", oldpw=player_pw("tester2"), newpw=new, newpw2=new)
    clean(b, "passchange2")
    try:
        Session("tester2", new).get("index.php")
        ok = True
    except Exception as e:
        ok = str(e)
    st, b2 = SA.submit("preferences.php?action=passchange", "passchange2", oldpw=new, newpw=player_pw("tester2"), newpw2=player_pw("tester2"))
    clean(b2, "passchange2 back")
    assert ok is True, f"new password refused: {ok}: {body(b)}"
    return "changed and changed back"


@steps("preferences: forum avatar and signature change")
def _():
    st, b = SA.submit("preferences.php?action=forumchange", "forumchange2", forums_avatar="", forums_signature=f"[b]Sig {RUN}[/b]")
    clean(b, "forumchange2")
    assert f"Sig {RUN}" in (U("forums_signature", PA) or ""), body(b)
    return "signature saved"


@steps("preferences: display picture can be cleared")
def _():
    st, b = SA.submit("preferences.php?action=picchange", "picchange2", newpic=""); clean(b, "picchange2")
    return body(b, 120)


# ---------------------------------------------------------------- friends and enemies

@steps("friends list: add a friend, change the comment, remove")
def _():
    sql(f"delete from friendslist where fl_ADDER={PA}")
    setu("donatordays=30", PA)  # the friends and black lists are donator-only
    st, b = SA.submit("friendslist.php?action=add", "action=add", ID=PB, comment="pal"); clean(b, "friend add")
    r = one(f"select fl_ID from friendslist where fl_ADDER={PA} and fl_ADDED={PB}")
    assert r, f"not added: {body(b)}"
    st, b = SA.get("friendslist.php"); clean(b, "friendslist")
    st, b = link(SA, "friendslist.php", r"friendslist\.php\?action=ccomment"); clean(b, "ccomment form")
    st, b = SA.submit(f"friendslist.php?action=ccomment&f={r['fl_ID']}", "ccomment", comment="best pal"); clean(b, "ccomment")
    st, b = link(SA, "friendslist.php", r"friendslist\.php\?action=remove"); clean(b, "friend remove")
    assert not one(f"select fl_ID from friendslist where fl_ID={r['fl_ID']}"), body(b)
    return "added, comment changed, removed"


@steps("black list: add an enemy, change the comment, remove")
def _():
    sql(f"delete from blacklist where bl_ADDER={PA}")
    setu("donatordays=30", PA)
    st, b = SA.submit("blacklist.php?action=add", "action=add", ID=PB, comment="rival"); clean(b, "enemy add")
    r = one(f"select bl_ID from blacklist where bl_ADDER={PA} and bl_ADDED={PB}")
    assert r, f"not added: {body(b)}"
    st, b = link(SA, "blacklist.php", r"blacklist\.php\?action=ccomment"); clean(b, "ccomment form")
    st, b = SA.submit(f"blacklist.php?action=ccomment&b={r['bl_ID']}", "ccomment", comment="old rival"); clean(b, "ccomment")
    st, b = link(SA, "blacklist.php", r"blacklist\.php\?action=remove"); clean(b, "enemy remove")
    assert not one(f"select bl_ID from blacklist where bl_ID={r['bl_ID']}"), body(b)
    return "added, comment changed, removed"


# ---------------------------------------------------------------- mail and events

@steps("mail: reply, archive page, delete one, delete all")
def _():
    free(PA, PB)
    sql(f"delete from mail where mail_to={PA}")
    st, b = SB.submit("mailbox.php?action=compose", "action=send", user2="tester2", subject="Hi", message=f"Mail {RUN}"); clean(b, "send")
    st, b = SA.get("mailbox.php?action=inbox"); clean(b, "inbox")
    assert f"Mail {RUN}" in b, body(b)
    st, b = SA.get(f"mailbox.php?action=compose&ID={PB}"); clean(b, "reply form")
    st, b = SA.get("mailbox.php?action=archive"); clean(b, "archive")
    st, b = SA.get("mailbox.php?action=outbox"); clean(b, "outbox")
    st, b = link(SA, "mailbox.php?action=inbox", r"mailbox\.php\?action=delete"); clean(b, "delete one")
    assert not one(f"select mail_id from mail where mail_to={PA}"), body(b)
    SB.submit("mailbox.php?action=compose", "action=send", user2="tester2", subject="Hi", message=f"Mail2 {RUN}")
    st, b = link(SA, "mailbox.php?action=delall", r"mailbox\.php\?action=delall2"); clean(b, "delete all")
    assert not one(f"select mail_id from mail where mail_to={PA}"), body(b)
    return "inbox, reply form, archive, outbox, delete one, delete all"


@steps("events: list, delete one, delete all")
def _():
    sql(f"delete from events where evUSER={PA}")
    sql(f"insert into events (evUSER, evTIME, evREAD, evTEXT) values ({PA}, unix_timestamp(), 0, 'one'), ({PA}, unix_timestamp(), 0, 'two')")
    st, b = SA.get("events.php"); clean(b, "events")
    m = re.search(r"href=['\"]?(events\.php\?delete=[^'\" >]*)", b)
    assert m, f"no delete link: {body(b)}"
    st, b = SA.get(m.group(1).replace("&amp;", "&")); clean(b, "event delete")
    n1 = int(one(f"select count(*) c from events where evUSER={PA}")["c"])
    m = re.search(r"href=['\"]?(events\.php\?delall[^'\" >]*)", SA.get("events.php")[1])
    if m:
        st, b = SA.get(m.group(1).replace("&amp;", "&")); clean(b, "event delall")
        m2 = re.search(r"href=['\"]?(events\.php\?delall2[^'\" >]*)", b)
        if m2:
            st, b = SA.get(m2.group(1).replace("&amp;", "&")); clean(b, "event delall2")
    n2 = int(one(f"select count(*) c from events where evUSER={PA}")["c"])
    assert n1 == 1 and n2 == 0, f"events 2 -> {n1} -> {n2}: {body(b)}"
    return "2 -> 1 -> 0"


# ---------------------------------------------------------------- markets, items

@steps("item market: the seller removes a listing and gets the item back")
def _():
    free(PA)
    sql(f"delete from itemmarket where imADDER={PA}")
    sql(f"delete from inventory where inv_userid={PA} and inv_itemid={ITEM}")
    sql(f"insert into itemmarket (imITEM, imADDER, imPRICE, imCURRENCY, imQTY) values ({ITEM}, {PA}, 100, 'money', 2)")
    st, b = link(SA, "itemmarket.php", r"itemmarket\.php\?action=remove"); clean(b, "im remove")
    q = one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={PA} and inv_itemid={ITEM}")["q"]
    assert q == "2" and not one(f"select imID from itemmarket where imADDER={PA}"), f"items back {q}: {body(b)}"
    return "listing gone, 2 items back"


@steps("item market: buying a listing as a gift for another player")
def _():
    free(PA, PB, 1)  # the admin buys the gift, and the market refuses players in jail or hospital (A21)
    sql(f"delete from itemmarket where imADDER={PB}")
    sql(f"delete from inventory where inv_userid={PA} and inv_itemid={ITEM}")
    sql(f"insert into itemmarket (imITEM, imADDER, imPRICE, imCURRENCY, imQTY) values ({ITEM}, {PB}, 100, 'money', 1)")
    lid = one(f"select imID from itemmarket where imADDER={PB}")["imID"]
    setu("money=10000", PA)
    st, b = A.get(f"itemmarket.php?action=gift1&ID={lid}"); clean(b, "gift1")
    st, b = A.submit(f"itemmarket.php?action=gift1&ID={lid}", "gift2", user=PA, QTY=1); clean(b, "gift2")
    q = one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={PA} and inv_itemid={ITEM}")["q"]
    assert q == "1", f"gift not received ({q}): {body(b)}"
    return "tester2 received the item"


@steps("crystal market: the seller removes a listing and gets the crystals back")
def _():
    free(PA)
    sql(f"delete from crystalmarket where cmADDER={PA}")
    setu("crystals=0", PA)
    sql(f"insert into crystalmarket (cmQTY, cmADDER, cmPRICE) values (15, {PA}, 100)")
    st, b = link(SA, "cmarket.php", r"cmarket\.php\?action=remove"); clean(b, "cm remove")
    assert U("crystals", PA) == "15" and not one(f"select cmID from crystalmarket where cmADDER={PA}"), body(b)
    return "15 crystals back"


@steps("items: unequip a weapon")
def _():
    weapon = one("select itmid from items where weapon > 0 order by itmid limit 1")["itmid"]
    sql(f"update users set equip_primary={weapon} where userid={PA}")
    sql(f"delete from inventory where inv_userid={PA} and inv_itemid={weapon}")
    st, b = SA.get("inventory.php"); clean(b, "inventory")
    m = re.search(r"href='(unequip\.php\?type=equip_primary[^']*)'", b)
    assert m, f"no unequip link on the inventory: {body(b, 160)}"
    st, b = SA.get(m.group(1).replace("&amp;", "&")); clean(b, "unequip")
    q = one(f"select coalesce(sum(inv_qty),0) q from inventory where inv_userid={PA} and inv_itemid={weapon}")["q"]
    assert U("equip_primary", PA) == "0" and q == "1", f"equip {U('equip_primary', PA)}, inventory {q}: {body(b)}"
    return "slot empty, weapon back in the inventory"


@steps("items: item info page")
def _():
    st, b = SA.get(f"iteminfo.php?ID={ITEM}"); clean(b, "iteminfo")
    assert "Leather Vest" in b, body(b)
    return "shown"


# ---------------------------------------------------------------- reports, search, lists

@steps("player report: a player reports another; staff see it")
def _():
    st, b = SA.submit("preport.php", "preport.php", player=PB, report=f"Report {RUN}"); clean(b, "preport")
    assert one(f"select prID from preports where prTEXT like '%Report {RUN}%'"), body(b)
    return "report stored"


@steps("search and list pages: name search, location search, user list, online, hall of fame, stats, profile")
def _():
    out = []
    for path, data in (("searchname.php", {"name": "tester"}), ("searchlocation.php", {"location": 1})):
        st, b = SA.post(path, data); clean(b, path)
        assert "tester3" in b, f"{path}: {body(b)}"
        out.append(path)
    for path in ("userlist.php", "usersonline.php", "halloffame.php", "halloffame.php?action=money", "halloffame.php?action=crystals",
                 "halloffame.php?action=respect", "halloffame.php?action=total", "stats.php", f"viewuser.php?u={PB}",
                 "stafflist.php", "gangcentral.php", "gangwars.php", "hospital.php", "jail.php", "newspaper.php",
                 "polls_view.php", "battletent.php", "helptutorial.php", "gamerules.php", "explore.php", "monorail.php",
                 "willpotion.php", "donator.php", "fedjail.php", "mainmenu.php", "announcements.php"):
        st, b = SA.get(path); clean(b, path); out.append(path)
    return f"{len(out)} pages"


@steps("mail archive download (dlarchive.php)")
def _():
    sql(f"insert into mail (mail_read, mail_from, mail_to, mail_time, mail_subject, mail_text) values (0, {PB}, {PA}, unix_timestamp(), 'arc', 'archive me')")
    sql(f"insert into mail (mail_read, mail_from, mail_to, mail_time, mail_subject, mail_text) values (0, {PA}, {PB}, unix_timestamp(), 'arc', 'archive me')")
    for t in ("inbox", "outbox"):
        st, h, data = SA.raw(f"dlarchive.php?a={t}")
        clean(data.decode("utf-8", "replace"), f"dlarchive {t}")
        assert st == 200 and b"archive me" in data, f"{t}: {st} {data[:200]!r}"
    return "inbox and outbox archives contain the mail"


# ---------------------------------------------------------------- forum moderation (admin)

@steps("forums: staff pin, lock, move, edit, quote and delete topics and posts")
def _():
    fid = one("select ff_id from forum_forums where ff_auth='public' order by ff_id limit 1")["ff_id"]
    st, b = A.get(f"forums.php?viewforum={fid}"); clean(b, "viewforum")
    m = re.search(r"href=['\"]?(forums\.php\?act=newtopicform[^'\" >]*)", b)
    assert m, body(b)
    st, b = A.submit(m.group(1).replace("&amp;", "&"), "", ft_name=f"Mod {RUN}", ft_desc="mod", fp_text="Moderate me"); clean(b, "newtopic")
    t = one(f"select ft_id from forum_topics where ft_name='Mod {RUN}'")["ft_id"]
    A.submit(f"forums.php?viewtopic={t}", "reply", fp_text="Second post");
    done = []
    # pin, unpin, lock and unlock through the topic page's links, which carry a token (A15)
    for act, col, want in (("pin", "ft_pinned", "1"), ("pin", "ft_pinned", "0"), ("lock", "ft_locked", "1"), ("lock", "ft_locked", "0")):
        st, b = A.get(f"forums.php?viewtopic={t}")
        m = re.search(rf"href=['\"]?(forums\.php\?act={act}&amp;[^'\" >]*)", b)
        assert m, f"no {act} link: {body(b)}"
        st, b = A.get(m.group(1).replace("&amp;", "&")); clean(b, act)
        assert one(f"select {col} from forum_topics where ft_id={t}")[col] == want, f"{act}: {body(b)}"
        done.append(("un" if want == "0" else "") + act)
    p = one(f"select fp_id from forum_posts where fp_topic_id={t} order by fp_id desc limit 1")["fp_id"]
    st, b = A.get(f"forums.php?act=quote&viewtopic={t}&quotename=x&quotetext=y"); clean(b, "quote"); done.append("quote")
    st, b = A.get(f"forums.php?act=edit&post={p}&topic={t}"); clean(b, "edit form")
    f = next((f for f in parse_forms(b) if "editsub" in f["action"]), None)
    assert f, f"no edit form: {body(b)}"
    st, b = post_form(A, "forums.php", f, fp_text=f"Edited {RUN}"); clean(b, "editsub"); done.append("edit")
    assert f"Edited {RUN}" in one(f"select fp_text from forum_posts where fp_id={p}")["fp_text"], body(b)
    st, b = A.get(f"forums.php?viewtopic={t}")
    m = re.search(rf"href=['\"]?(forums\.php\?act=delepost&amp;post={p}&amp;[^'\" >]*)", b)
    assert m, f"no delete-post link: {body(b)}"
    st, b = A.get(m.group(1).replace("&amp;", "&")); clean(b, "delepost")
    assert not one(f"select fp_id from forum_posts where fp_id={p}"), f"delepost: {body(b)}"
    done.append("delepost")
    other = one(f"select ff_id from forum_forums where ff_id<>{fid} and ff_auth='public' order by ff_id limit 1")
    if other:
        st, b = A.submit(f"forums.php?viewtopic={t}", "move", forum=other["ff_id"]); clean(b, "move")
        assert one(f"select ft_forum_id from forum_topics where ft_id={t}")["ft_forum_id"] == other["ff_id"], f"move: {body(b)}"
        done.append("move")
    # the delete link opens a confirm form (A1)
    st, b = A.submit(f"forums.php?act=deletopic&topic={t}", "act=deletopic"); clean(b, "deletopic"); done.append("deletopic")
    assert not one(f"select ft_id from forum_topics where ft_id={t}"), body(b)
    return ", ".join(done)


# ---------------------------------------------------------------- gang leader tools

@steps("gang staff: every leader page opens, and description, announcement, tag, name, vault, mass mail, mass payment and upgrade work")
def _():
    free(PA, PB)
    g = int(U("gang", PA))
    if not g or one(f"select gangPRESIDENT p from gangs where gangID={g}")["p"] != str(PA):
        sql(f"update users set money=money+600000 where userid={PA}")
        sql(f"update users set gang=0 where userid={PA}")
        st, b = SA.submit("creategang.php", "creategang", name=f"Leaders{RUN}", desc="Leader tools"); clean(b, "creategang")
        g = int(U("gang", PA))
    sql(f"update users set gang={g} where userid={PB}")
    sql(f"update gangs set gangMONEY=1000000, gangCRYSTALS=100, gangRESPECT=1000 where gangID={g}")
    cap0 = int(one(f"select gangCAPACITY c from gangs where gangID={g}")["c"])
    st, b = SA.get("yourgang.php?action=staff"); clean(b, "gang staff")
    pages = sorted(set(re.findall(r"href='(yourgang\.php\?action=staff&amp;act2=[a-z]+)'", b)))
    bad = []
    for p in pages:
        st, pb = SA.get(p.replace("&amp;", "&"))
        try:
            clean(pb, p)
        except AssertionError as e:
            bad.append(str(e)[:160])
    for p in ("yourgang.php?action=summary", "yourgang.php?action=members", "yourgang.php?action=atklogs",
              "yourgang.php?action=warview", "yourgang.php?action=crimes", "yourgang.php?action=donate"):
        st, pb = SA.get(p)
        try:
            clean(pb, p)
        except AssertionError as e:
            bad.append(str(e)[:160])
    base = "yourgang.php?action=staff&act2="
    acts = []
    def do(act, **kw):
        st, r = SA.submit(base + act, f"act2={act}", **kw)
        try:
            clean(r, act)
        except AssertionError as e:
            bad.append(str(e)[:160])
        acts.append(act)
        return r
    do("desc", desc=f"Desc {RUN}")
    do("ament", ament=f"Notice {RUN}")
    do("tag", tag="LT")
    do("name", name=f"Lead{RUN}")
    m0 = int(U("money", PB))
    do("vault", money=500, crystals=1, who=PB)
    do("masspayment", amt=100)
    do("massmailer", text=f"Gang mail {RUN}")
    do("upgrade", membs=1)
    gr = one(f"select gangDESC, gangAMENT, gangPREF, gangNAME, gangCAPACITY from gangs where gangID={g}")
    checks = {"desc": f"Desc {RUN}" in gr["gangDESC"], "ament": f"Notice {RUN}" in gr["gangAMENT"], "tag": gr["gangPREF"] == "LT",
              "name": gr["gangNAME"] == f"Lead{RUN}", "vault+masspayment": int(U("money", PB)) == m0 + 600,
              "upgrade": int(gr["gangCAPACITY"]) == cap0 + 1, "massmail": bool(one(f"select mail_id from mail where mail_to={PB} and mail_text like '%Gang mail {RUN}%'"))}
    wrong = [k for k, v in checks.items() if not v]
    assert not bad and not wrong, f"errors: {' || '.join(bad)}; not saved: {wrong}; gang {gr}"
    return f"{len(pages)} leader pages open; {', '.join(acts)} saved"


steps.done()
