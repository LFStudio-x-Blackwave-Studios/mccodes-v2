#!/usr/bin/env python3
"""Security regression checks for the forum group of the second audit (docs/security-fixes/audit2-forum.md):
A1, A2, A3, A4, A5, A20, the forum part of A15, and the sign-up captcha check.
Every check runs against the local disposable stack only, with harmless inputs: a made-up attribute name
(mccprobe) stands in for anything a browser would run, and saved picture addresses point at 127.0.0.1, which
the game refuses before any fetch. Run after verify_seed.py. Writes out/verify-sec2_forum.json."""
import html, itertools, os, re, sys, time, urllib.parse
from html.parser import HTMLParser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import HERE, Session, ENV, sql, one, Steps, clean, body, parse_forms, make_player, player_pw

steps = Steps("sec2_forum")
RUNDIR = os.environ.get("MCC_RUN_DIR") or HERE
LOG = os.path.join(RUNDIR, "logs", "php_errors.log")
RUN = str(int(time.time()))[-5:]
A = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
PL = make_player(A, "f2player", player_pw("f2player"), money=1000)
sql(f"delete from users_roles where userid={PL}")
S = Session("f2player", player_pw("f2player"))
PROBE = "mccprobe"
# Attributes the forum's own markup and the BBCode tags may produce
BB_ATTRS = {"href", "style", "face", "size", "color", "align", "class", "src", "title", "alt"}


class _Attrs(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.attrs = []

    def handle_starttag(self, tag, attrs):
        self.attrs += [(tag, k, v) for k, v in attrs]

    handle_startendtag = handle_starttag


def attrs(fragment):
    p = _Attrs()
    p.feed(fragment)
    p.close()
    return p.attrs


def between(page, start, end):
    """The last start..end span: the rendered post comes after its Quote link, which repeats the raw text."""
    i, j = page.rfind(start), page.rfind(end)
    assert 0 <= i < j, f"markers {start}..{end} not found in order"
    return page[i:j]


def link(page_html, pattern):
    m = re.search(r"href=['\"]?(" + pattern + r"[^'\" >]*)", page_html)
    return html.unescape(m.group(1)) if m else None


def addforum(name, auth):
    st, b = A.submit("staff_forums.php?action=addforum", "addforum", name=name, desc="security checks", auth=auth)
    clean(b, "addforum")
    return int(one(f"select ff_id from forum_forums where ff_name='{name}' order by ff_id desc limit 1")["ff_id"])


PUB = addforum(f"Sec2 public {RUN}", "public")
STAFF = addforum(f"Sec2 staff {RUN}", "staff")
N = [0]


def new_topic(s, fid, text="first post"):
    N[0] += 1
    name = f"s2f{RUN}n{N[0]}"
    st, b = s.get(f"forums.php?viewforum={fid}")
    new = link(b, r"forums\.php\?act=newtopicform")
    assert new, f"no new-topic link: {body(b)}"
    st, b = s.submit(new, "act=newtopic", ft_name=name, ft_desc="x", fp_text=text)
    clean(b, "new topic")
    t = one(f"select ft_id from forum_topics where ft_name='{name}'")
    assert t, f"topic not made: {body(b)}"
    return int(t["ft_id"])


def reply(s, tid, text, **extra):
    st, b = s.submit(f"forums.php?viewtopic={tid}", "reply", fp_text=text, **extra)
    clean(b, "reply")
    return int(one(f"select max(fp_id) m from forum_posts where fp_topic_id={tid}")["m"])


def topic(tid):
    return one(f"select ft_forum_id, ft_locked, ft_pinned from forum_topics where ft_id={tid}")


def nposts(tid):
    return int(one(f"select count(*) c from forum_posts where fp_topic_id={tid}")["c"])


# ---------------------------------------------------------------- A1 / B1: delete topic

@steps("A1/B1: a player can't delete a topic, by link or by post")
def _():
    t = new_topic(A, PUB)
    st, b = S.get(f"forums.php?act=deletopic&topic={t}"); clean(b, "player deletopic")
    offered = [f for f in parse_forms(b) if "act=deletopic" in f["action"]]
    if offered:  # a confirm form shown to a player must not work either
        st, b = S.submit(f"forums.php?act=deletopic&topic={t}", "act=deletopic"); clean(b, "player deletopic form")
    st, b2 = S.post(f"forums.php?act=deletopic&topic={t}", {"verf": "x"}); clean(b2, "player deletopic post")
    assert topic(t) and nposts(t) == 1, f"topic or posts gone after a player's request: {body(b)}"
    assert not offered, "a player was shown the delete form"
    return "topic and its post still there; no delete form for a player"


@steps("A1/B1: forum staff delete a topic only through the confirm form and its token")
def _():
    t = new_topic(A, PUB)
    st, b = A.get(f"forums.php?viewtopic={t}"); clean(b, "viewtopic")
    assert link(b, r"forums\.php\?act=deletopic"), "no delete-topic link for staff"
    st, b = A.get(f"forums.php?act=deletopic&topic={t}"); clean(b, "deletopic link")
    assert topic(t), "the link alone deleted the topic"
    st, b = A.post(f"forums.php?act=deletopic&topic={t}", {"verf": "0" * 32}); clean(b, "deletopic bad token")
    assert topic(t), "a post with a made-up token deleted the topic"
    st, b = A.submit(f"forums.php?act=deletopic&topic={t}", "act=deletopic"); clean(b, "deletopic confirm")
    assert not topic(t) and nposts(t) == 0, f"confirm form did not delete: {body(b)}"
    return "link shows a confirm form; a made-up token is refused; the form deletes the topic and its posts"


# ---------------------------------------------------------------- A2 / B2: move topic

@steps("A2/B2: a player can't move a topic out of a staff forum; forum staff can, with the form's token")
def _():
    t = new_topic(A, STAFF, "staff only text")
    st, b = S.post(f"forums.php?act=move&topic={t}", {"forum": PUB}); clean(b, "player move")
    assert int(topic(t)["ft_forum_id"]) == STAFF, f"player moved the topic: {body(b)}"
    st, b = S.get(f"forums.php?viewtopic={t}")
    assert "staff only text" not in b, "player can read the staff topic"
    st, b = A.post(f"forums.php?act=move&topic={t}", {"forum": PUB}); clean(b, "staff move without token")
    assert int(topic(t)["ft_forum_id"]) == STAFF, "staff move went through without a token"
    st, b = A.submit(f"forums.php?viewtopic={t}", "act=move", forum=PUB); clean(b, "staff move form")
    assert int(topic(t)["ft_forum_id"]) == PUB, f"staff move form did not move the topic: {body(b)}"
    return "player refused; tokenless staff post refused; the topic page's form moves it"


# ---------------------------------------------------------------- A15 / B12: lock, pin, delete post, edit save

@steps("A15/B12: lock and pin need the link's token, and each link works once")
def _():
    t = new_topic(A, PUB)
    out = []
    for act, col in (("lock", "ft_locked"), ("pin", "ft_pinned")):
        st, b = A.get(f"forums.php?act={act}&topic={t}"); clean(b, f"{act} without token")
        assert topic(t)[col] == "0", f"{act} worked without a token"
        st, b = A.get(f"forums.php?viewtopic={t}")
        url = link(b, rf"forums\.php\?act={act}&")
        assert url and "verf=" in url, f"{act} link has no token: {url}"
        st, b = A.get(url); clean(b, f"{act} link")
        assert topic(t)[col] == "1", f"{act} link did not work: {body(b)}"
        st, b = A.get(url); clean(b, f"{act} link again")
        assert topic(t)[col] == "1", f"{act} link worked a second time"
        out.append(act)
    return f"{' and '.join(out)}: refused without a token, the page link works once"


@steps("A15/B12: deleting a post needs the link's token")
def _():
    t = new_topic(A, PUB)
    p = reply(A, t, "second post")
    st, b = A.get(f"forums.php?act=delepost&post={p}"); clean(b, "delepost without token")
    assert nposts(t) == 2, "post deleted without a token"
    st, b = A.get(f"forums.php?viewtopic={t}")
    url = link(b, rf"forums\.php\?act=delepost&amp;post={p}&") or link(b, rf"forums\.php\?act=delepost&post={p}&")
    assert url and "verf=" in url, f"delete link has no token: {url}"
    st, b = A.get(url); clean(b, "delepost link")
    assert nposts(t) == 1, f"delete link did not delete: {body(b)}"
    return "refused without a token; the page link deletes the post"


@steps("A15: saving a post edit needs the edit form's token")
def _():
    t = new_topic(S, PUB, "original text")
    p = int(one(f"select max(fp_id) m from forum_posts where fp_topic_id={t}")["m"])
    st, b = S.post(f"forums.php?act=editsub&topic={t}&post={p}", {"fp_subject": "s", "fp_text": "forged edit"})
    clean(b, "editsub without token")
    assert one(f"select fp_text from forum_posts where fp_id={p}")["fp_text"] == "original text", "edit saved without a token"
    st, b = S.submit(f"forums.php?act=edit&post={p}&topic={t}", "act=editsub", fp_text="edited text")
    clean(b, "editsub form")
    assert one(f"select fp_text from forum_posts where fp_id={p}")["fp_text"] == "edited text", f"edit form failed: {body(b)}"
    return "tokenless post refused; the edit form saves"


# ---------------------------------------------------------------- A3: nested BBCode

def nested_cases():
    """Nested BBCode, generated: every pair of tags that take an option, one nested in the other's option or
    body, with the inert marker (a made-up attribute name, PROBE) placed where a broken-out attribute would land.
    The same list every run (no randomness), so a failure names a case that can be repeated."""
    opt = {"url": "http://a.example/", "img": "http://a.example/", "style": "color: red", "size": "2",
           "color": "red", "font": "a", "quote": "q", "email": "e@example.test"}
    plain = ["b", "left", "code", "email"]
    shapes = [
        # an option tag opened inside another's option, closed in the wrong order
        "[{a}={va}[{b}={vb}]x[/{a}]]Q[/{b}] [{a}={va}x/{m}//]z[/{a}]",
        # the marker inside the inner option
        "[{a}={va}[{b}={m}x]y[/{b}]]w[/{a}] Q[/{b}]",
        # the marker in the outer option after the inner tag
        "[{a}=[{b}={vb}]{m}]c[/{a}]d[/{b}]",
    ]
    marks = [" {p}={n} ", "' {p}={n} x='", '" {p}={n} x="']
    cases, n = [], 0
    for a, b in itertools.product(opt, opt):
        for shape in shapes:
            for mark in marks:
                n += 1
                cases.append(shape.format(a=a, b=b, va=opt[a], vb=opt[b], m=mark.format(p=PROBE, n=n)))
    for a, b in itertools.product(plain, plain):
        for mark in marks:
            n += 1
            cases.append(f"[{a}]x[{b}]{mark.format(p=PROBE, n=n)}[/{b}][/{a}]")
    return cases


NESTED = nested_cases()
GOOD = "[url=https://example.test/ok]GOODLINK[/url] [b]BOLD[/b] [style=color: red]RED[/style] [size=3]BIG[/size]"


def check_fragment(frag, where):
    # The probe text may sit inside an attribute's value (harmless); it must never become an attribute
    bad = [(t, k) for t, k, v in attrs(frag) if k not in BB_ATTRS]
    assert not bad, f"{where}: unexpected attributes {bad[:6]}"


@steps("A3: nested BBCode in a post can't add attributes to the generated tags; normal tags still work")
def _():
    t = new_topic(S, PUB, "MCCSTART " + "\n".join(NESTED) + "\n" + GOOD + " MCCEND")
    st, b = A.get(f"forums.php?viewtopic={t}"); clean(b, "viewtopic nested")
    frag = between(b, "MCCSTART", "MCCEND")
    check_fragment(frag, "post")
    assert "<a href='https://example.test/ok'>GOODLINK</a>" in frag, f"normal link lost: {frag[-300:]}"
    assert "<b>BOLD</b>" in frag and "color: red" in frag and "<font size='3'>BIG</font>" in frag, \
        f"normal tags lost: {frag[-300:]}"
    return f"{len(NESTED)} nested cases render with no extra attributes; [url], [b], [style], [size] still work"


@steps("A3: nested BBCode in a signature can't add attributes either")
def _():
    # three of the generated cases (an option tag inside another's option, an image tag inside one, and a quote in
    # a plain tag's body) that the parser without the A3 fix turned into extra attributes; all fit in 250 characters
    sig = "SIGSTART " + " ".join(NESTED[i] for i in (225, 267, 617)) + " SIGEND"
    assert len(sig) <= 250
    st, b = S.submit("preferences.php?action=forumchange", "forumchange2", forums_avatar="", forums_signature=sig)
    clean(b, "signature save")
    assert one(f"select forums_signature from users where userid={PL}")["forums_signature"] == sig, f"not saved: {body(b)}"
    try:
        t = new_topic(S, PUB)
        st, b = A.get(f"forums.php?viewtopic={t}"); clean(b, "viewtopic signature")
        check_fragment(between(b, "SIGSTART", "SIGEND"), "signature")
    finally:
        sql(f"update users set forums_signature='' where userid={PL}")
    return "signature renders with no extra attributes"


# ---------------------------------------------------------------- A4 / B3: avatar and display picture

PLANT = 'https://127.0.0.1/a.png#"' + PROBE + '=6 x="'


def no_probe(page, where):
    bad = [(t, k) for t, k, v in attrs(page) if k == PROBE or k.startswith(PROBE)]
    assert not bad, f"{where}: attribute broken out {bad}"


@steps("A4/B3: a stored avatar or display picture is escaped in topics, profiles and the preferences forms")
def _():
    t = new_topic(S, PUB)
    e = PLANT.replace("\\", "\\\\").replace("'", "''")
    sql(f"update users set forums_avatar='{e}', display_pic='{e}' where userid={PL}")
    try:
        st, b = A.get(f"forums.php?viewtopic={t}"); clean(b, "viewtopic avatar"); no_probe(b, "topic")
        assert html.escape(PLANT, quote=True).replace("&#x27;", "&#039;") in b or "&quot;" + PROBE in b, \
            "avatar not shown escaped in the topic"
        st, b = A.get(f"viewuser.php?u={PL}"); clean(b, "viewuser"); no_probe(b, "profile")
        seen = []
        for act, name in (("forumchange", "forums_avatar"), ("picchange", "newpic")):
            st, b = S.get(f"preferences.php?action={act}"); clean(b, act); no_probe(b, act)
            vals = [f["value"] for fm in parse_forms(b) for f in fm["fields"] if f["name"] == name]
            assert vals == [PLANT], f"{act} form value {vals!r}"
            seen.append(act)
    finally:
        sql(f"update users set forums_avatar='', display_pic='' where userid={PL}")
    return f"topic and profile show it escaped; {', '.join(seen)} forms keep the value intact"


@steps("A4/B3: preferences refuse an avatar or display picture address the [img] check would refuse")
def _():
    out = []
    for act, form, field in (("forumchange", "forumchange2", "forums_avatar"), ("picchange", "picchange2", "newpic")):
        bad = 'https://127.0.0.1/a.png?x="y'
        st, b = S.submit(f"preferences.php?action={act}", form, **{field: bad})
        clean(b, act)
        assert "not allowed" in b, f"{act}: not refused by the address check: {body(b, 200)}"
        r = one(f"select forums_avatar, display_pic from users where userid={PL}")
        assert '"' not in r["forums_avatar"] + r["display_pic"], f"stored: {r}"
        out.append(act)
    return f"{', '.join(out)}: a quote in the address is refused before any fetch"


# ---------------------------------------------------------------- A5: subject in the edit form

@steps("A5: a post subject with quotes stays inside the edit form's value")
def _():
    t = new_topic(S, PUB)
    subj = "it's a " + PROBE + "='7' test"
    p = reply(S, t, "body", fp_subject=subj)
    stored = one(f"select fp_subject from forum_posts where fp_id={p}")["fp_subject"]
    assert stored == subj, f"subject stored as {stored!r}"
    st, b = S.get(f"forums.php?act=edit&post={p}&topic={t}"); clean(b, "edit form")
    no_probe(b, "edit form")
    vals = [f["value"] for fm in parse_forms(b) for f in fm["fields"] if f["name"] == "fp_subject"]
    assert vals == [subj], f"edit form value {vals!r}"
    return f"edit form shows {vals[0]!r}"


# ---------------------------------------------------------------- A20 / B17: preport.php

@steps("A20/B17: preport.php's too-long message doesn't echo the player parameter")
def _():
    q = urllib.parse.quote('"><i ' + PROBE + '="8">x</i>')
    st, b = S.post(f"preport.php?player={q}", {"report": "r" * 600, "player": PL})
    clean(b, "preport long")
    assert "500 characters" in b, f"long-report message not shown: {body(b)}"
    no_probe(b, "preport")
    m = re.search(r"preport\.php\?ID=([^\"']*)", b)
    return f"back link goes to ID={m.group(1) if m else '?'}"


# ---------------------------------------------------------------- register.php captcha

@steps("register: with the captcha on, a sign-up posted without a captcha in the session is refused cleanly")
def _():
    old = one("select conf_value from settings where conf_name='regcap_on'")["conf_value"]
    size = os.path.getsize(LOG) if os.path.exists(LOG) else 0
    sql("update settings set conf_value='1' where conf_name='regcap_on'")
    try:
        st, b = Session().post("register.php", {"username": f"cap{RUN}", "captcha": "abcdef", "password": "x",
                                                "cpassword": "x", "email": f"cap{RUN}@example.test", "gender": "Male"})
        clean(b, "register without session captcha")
        assert "Captcha Test Failed" in b, f"not refused: {body(b)}"
        assert not one(f"select userid from users where login_name='cap{RUN}'"), "account made"
    finally:
        sql(f"update settings set conf_value='{old}' where conf_name='regcap_on'")
    new = ""
    if os.path.exists(LOG):
        with open(LOG, errors="replace") as f:
            f.seek(size)
            new = f.read()
    assert "captcha" not in new, f"PHP logged: {new[-300:]}"
    return "Captcha Test Failed, no warning on the page or in the PHP log"


steps.done()
