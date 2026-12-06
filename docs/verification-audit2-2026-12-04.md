# Verification of the second audit's fixes, 2026-12-04

After the first round of fixes ([verification-2026-12-04.md](verification-2026-12-04.md)) we had a second private audit done of v2 (ids A1 to A25) and of MCCodes v2.5 (ids B1 to B20). The audit stays private for now. This page says what it covered, what we changed and how we checked it. [security-fixes/](security-fixes/) has the notes for each finding.

## What the audit covered

The second audit read the code that players and staff reach every day, with the first round's fixes in place. It looked at the forum and BBCode, profile pictures and player reports, everything that moves money, crystals or items, fights and gangs, links that change data, the staff panel and its permissions, staff forms, the log-in throttle, and redirects. Most findings were in code the two games share, so each one went into both.

## What changed

We split the findings into three groups and fixed each group on its own branch, in both games:

- Forum ([audit2-forum.md](security-fixes/audit2-forum.md)): topic and post actions need forum staff and a token, nested BBCode can't add attributes, avatar and picture addresses are checked and escaped, the player report page escapes what it echoes, and the sign-up captcha fails cleanly.
- Economy ([audit2-economy.md](security-fixes/audit2-economy.md)): every debit of money, crystals or items is a conditional update, so requests sent at once can't spend the same thing twice. Player links that change data carry a token. Fights check location and gang on every turn, and health and energy when a fight starts, with an attack token tied to the target. Gang vice-presidents can't declare war, surrender or mass mail. The slot machine returns about 95% over time. Pages linked from the explore page refuse players in jail or hospital.
- Staff ([audit2-staff.md](security-fixes/audit2-staff.md)): crime formulas are worked out by a small calculator instead of being run as code, staff can't act on an administrator without the administrator permission, staff pages take only numbers where they expect numbers, staff forms escape what they print, the log-in throttle holds under a burst, Basic Settings saves only its own keys, and deleting a player removes their staff roles.

Then we merged the three branches and fixed the problems the groups had noticed outside their own areas ([audit2-leftovers.md](security-fixes/audit2-leftovers.md)): the cron failure log, absolute links and PayPal addresses that followed the Host header (now a `site_url` setting), the first turn of a fight, the signature box, and the harness's fail-first switch.

Existing games run two new upgrade files: `upgrade/orphan_staff_roles.sql` and `upgrade/site_url.sql`. [security-fixes/README.md](security-fixes/README.md) has the steps.

## Each check failed without its fix

Every fix has a check in `dev/verify_sec2_forum.py`, `dev/verify_sec2_economy.py`, `dev/verify_sec2_staff.py` or `dev/verify_sec2_leftovers.py`, and the review round's fixes have theirs in `dev/verify_sec2_review.py` (below). Each fix was kept as a patch. We took it out of the site copy with `git apply -R`, installed and seeded a fresh game, ran the checks, and put it back.

| Group | Steps | Without the fixes | With the fixes |
|---|---|---|---|
| Forum | 13 | One run per fix (11 patches). Every run failed that fix's own step or steps, and nothing else | 13 of 13 pass |
| Economy | 30 | With all fixes out, 28 of 30 fail. The other two are races (vault capacity upgrades, slot bets) that didn't land in that run; both failed in the run with only their own fix out | 30 of 30 pass |
| Staff | 24 | With all fixes out, 20 of 24 fail. The four that pass: the check that the new calculator gives the stock formula's old numbers, the clean-up step, and two that v2 already met (the cron log's page number and the staff notes token) | 24 of 24 pass |
| Loose ends | 6 (5 more run in v2.5 only) | One run per fix (4 patches). Each failed its own steps: the cron log 1, the site address 3, the first turn 1 (energy 6 of 12 went to -30 after 8 turns at once), the signature box 1 | 6 of 6 pass |

The loose-ends runs also showed that `MCC_SITE_UNPATCH` had been doing nothing when `MCC_RUN_DIR` sat inside the checkout. The groups had kept their run folders outside it or set `GIT_CEILING_DIRECTORIES` themselves, so their results stand; `dev/reset.sh` now sets it.

## Integration

The three branches merged without conflicts. The first full pass on the merged code, before the loose ends, passed everything, so the groups' fixes didn't break each other:

```
TOTAL        300 steps: 300 pass, 0 fail, 0 expected-fail, 0 unexpectedly pass, 0 skip
```

with 0 problems in the crawl (511 requests logged in, 97 logged out).

## Two checks that depended on timing

The first full matrix on the final code failed once in each of two checks, on different databases, and passed everywhere else. Both came from the cronless ticks, which a page load runs when one is due. The first round's Fire Cron check counted minute-1 runs, and a tick added one while the check's tokenless request was being refused; it now counts the staff log's manual fires instead. The first-turn energy check expected exactly 0 energy, and a 5-minute tick added 1 back during the burst; it now checks that energy was charged and never went below zero. The game code didn't change.

## The review round

Two independent reviews of these fixes found more problems before they went to the main branch, plus two small follow-ups (13 and 14) merged straight after. [security-fixes/audit2-review.md](security-fixes/audit2-review.md) says what they were and what we changed. Each fix has a step in `dev/verify_sec2_review.py`, 17 steps in all, and we took each fix out on its own the same way as above:

| Fix taken out | What failed |
|---|---|
| 1. Roulette | Both roulette steps: a bet without a token was played, and bets sent at once took money below zero |
| 2. Gangs | The jail and hospital step |
| 3. Staff edit forms | The staff forms step: saved text left the job form's attribute |
| 4. Site address | The site address step: `https://game.example:80` behind a proxy that ends TLS |
| 5. Upgrade file | The upgrade step: 3 rows after two runs |
| 6. Tokens in the session | The session step: 151 forms' tokens after 150 links |
| 7. One token per link | Both one-page steps: the second bail link from one jail page was refused, and the second post delete link did nothing |
| 8. Gang wars | The war step: 2 wars |
| 9. Mail and notepad | The mail and notepad step: a mail went without a token |
| 10. Lost fight EXP | The EXP step: 497 at the end instead of 1497 |
| 11. Fight totals | Both fight steps: a PHP warning on the second session's turn |
| 12. Polls | The polls step: the second poll's vote was refused |
| 13. Slots bets | The slots step (R13): a bet without a token was played |
| 14. `upgrade/login_attempts.sql` | The login_attempts upgrade step (R14): failed when run twice |

Every run failed only its own steps, and with every fix in, 17 of 17 pass. Two of the checks passed with their fix out the first time, and we changed them before these runs; audit2-review.md says how.

We also ran the checks we strengthened against the code with their original fix taken out:

| Check | Fix taken out | What failed |
|---|---|---|
| A14 / B8, first fight step | The location check | That step and the mid-fight location step: the fight started, and went on, in another city |
| A22 / B11 | The token check in attacklost.php | The step, after a real lost fight: the page took EXP without the token |
| A16 / B13, the burst | The first round's throttle fix | The burst step: 8 of 15 parallel tries were checked against the password, with a limit of 3 |
| A3, nested BBCode | The A3 fix | Both the post and the signature step. The signature step passed at first, because the two generated cases it used were not ones the parser without the fix broke on; it now uses three that are |

## Final pass

`MCC_PAYPAL_MOCK=1 ./run_all.sh` after the review round (before follow-up steps R13 and R14):

```
TOTAL        321 steps: 321 pass, 0 fail, 0 expected-fail, 0 unexpectedly pass, 0 skip
```

with 0 problems in the crawl (548 requests logged in, 97 logged out), and across all six combinations of `MCC_PAYPAL_MOCK=1 ./matrix.sh`:

| Database | TOTAL | Crawl problems |
|---|---|---|
| MySQL 8.0, loose | 321 of 321 pass | 0 of 518 logged in, 0 of 97 logged out |
| MySQL 8.0, strict | 321 of 321 pass | 0 of 545 logged in, 0 of 97 logged out |
| MariaDB 10.11, loose | 321 of 321 pass | 0 of 546 logged in, 0 of 97 logged out |
| MariaDB 10.11, strict | 321 of 321 pass | 0 of 545 logged in, 0 of 97 logged out |
| MariaDB 10.6, loose | 321 of 321 pass | 0 of 546 logged in, 0 of 97 logged out |
| MariaDB 10.6, strict | 321 of 321 pass | 0 of 546 logged in, 0 of 97 logged out |

With follow-up fixes 13 and 14 (steps R13 and R14 in `dev/verify_sec2_review.py`), `run_all.sh` passes **323 of 323** steps with 0 crawl problems across all six combinations (MySQL 8.0, MariaDB 10.11 and MariaDB 10.6, loose and strict).

Not automated, as before: solving the sign-up captcha, and a real PayPal payment.
