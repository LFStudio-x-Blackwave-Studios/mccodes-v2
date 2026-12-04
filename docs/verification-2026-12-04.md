# Verification pass, 2026-12-04

This is the first full check of MCCodes v2 as published, followed by the fixes and the checks after them. The first pass changed no game file; each run works on a copy, and every result below can be repeated with the harness in [`dev/`](../dev).

- Code under test: `main` at `e911980`, the MIT release as published on [`davemacaulay/mccodesv2`](https://github.com/davemacaulay/mccodesv2).
- Stack: PHP 8.3 + Apache (`php:8.3-apache` with `mysqli` and `gd`), with MySQL 8.0, MariaDB 10.11 or MariaDB 10.6. "Strict" keeps the database's default SQL mode; "loose" sets `NO_ENGINE_SUBSTITUTION`, as many shared hosts do.
- Harness: `dev/run_all.sh` for one pass, `dev/matrix.sh` for all five database and mode combinations. PayPal runs against a local stand-in (`MCC_PAYPAL_MOCK=1`).

## Result in one paragraph

MySQL 8.0 installs v2 and most of the game works, but MariaDB 10.5 and later can't install it at all (K1), and under each database's default strict SQL mode nobody can sign up (K2). In non-strict mode 136 of 186 functional checks passed. The failures were mostly fatal type errors from `declare(strict_types=1)` meeting database strings (K4 to K7): winning a fight, both markets, jail bail and bust, course completion, organised crimes and five staff edit forms all crashed. Log-in and logout always redirect to `https://` (K3). The crawl found 4 broken pages, plus the forum topics holding the security checks' `[img]` and `[userbox]` posts. Ten findings from the v2.5 security review apply to v2. We fixed all 33 bugs and all ten findings; each security check fails without its fix, and the final pass is 233 of 233 on all five database combinations with 0 crawl errors.

## 1. Stack and install

- The root `docker-compose.yml` uses `php:8.3-apache`, which needs `mysqli` and `gd` added by hand (its own comments say so). The harness bakes both into a small image, turns on full error reporting so warnings show, and honours `.htaccess` as shared hosting does.
- Ports are bound to `127.0.0.1` only, and the database lives on tmpfs, so every run starts clean.
- `dev/install.sh` runs the web installer the way a person would: the diagnostics page, the config form, then the install.
- On MySQL 8.0 the install completes: `config.php` is written, the 63 tables load, the admin account is made, and the installer deletes itself.
- On MariaDB 10.11 and 10.6 the install stops at `users_roles` with `errno: 150 "Foreign key constraint is incorrectly formed"` (K1), so nothing else can run. To see what else breaks there, we ran the same checks with only the K1 fix applied to the copy (`MCC_SITE_PATCH`).

## 2. What the checks cover

| Script | What it does |
|---|---|
| `verify_seed.py` | Staff create the game's content through the real forms: player, items, city, shop, crime, course, job, house, forum. Fire Cron in both modes |
| `verify_play.py` | One player's day: gym, crimes, school, job, bank, shop, equipment, items, transfers, mail, travel, houses, forums, both markets, gangs, crystal temple, combat, ticks, preferences, log-in and logout |
| `verify_accounts.py` | Sign-up, the captcha, PayPal donator packs and will potions against the local stand-in |
| `verify_social.py` | Gangs (applications, vault, forum, organised crimes, wars), combat between players, the battle tent, polls |
| `verify_economy.py` | Two-player trades: item and crystal markets, jail bail and bust, the cyber bank |
| `verify_staff.py`, `verify_stafftools.py` | Punishments, and every staff edit and delete tool |
| `verify_more.py` | Preferences, friends and black lists, mail, events, market removal and gifts, search and list pages, forum moderation, gang staff pages |
| `verify_crons.py` | Real crontab mode: each tick through `CronHandler.php`, and no logged cron failures |
| `verify_sec_*.py`, `verify_followups.py` | A regression check for each security fix, K32 and K33, and the follow-up checks from MCCodes v2.5 |
| `crawl.py` | Every link reachable as the admin and logged out, looking for PHP errors |

The security checks were added after the first pass. In the table below they show how the published code fares against them; the first-pass findings are the other scripts.

## 3. First pass on the code as published

Checks: 186 functional steps, plus 47 security and follow-up steps (written later, run here to show the published code's state). Crawl: pages with errors / pages fetched.

| Database | Install | Functional checks (pass / fail / skip) | Security and follow-up checks (pass / fail) | Crawl, logged in | Crawl, logged out |
|---|---|---|---|---|---|
| MySQL 8.0, loose | works | 136 / 49 / 1 | 5 / 42 | 10 / 348 | 1 / 97 |
| MySQL 8.0, strict | works | 120 / 60 / 6 | 4 / 43 | 10 / 330 | 1 / 97 |
| MariaDB 10.11, loose | fails (K1) | none ran | none ran | none | none |
| MariaDB 10.11, strict | fails (K1) | none ran | none ran | none | none |
| MariaDB 10.6, loose | fails (K1) | none ran | none ran | none | none |
| MariaDB 10.11, loose, K1 fix only | works | 136 / 49 / 1 | 5 / 42 | 10 / 348 | 1 / 97 |
| MariaDB 10.11, strict, K1 fix only | works | 120 / 60 / 6 | 4 / 43 | 10 / 330 | 1 / 97 |
| MariaDB 10.6, loose, K1 fix only | works | 136 / 49 / 1 | 6 / 41 | 10 / 348 | 1 / 97 |

With K1 out of the way, MariaDB behaves exactly like MySQL. The security checks that pass on the published code are the two M4 checks v2 already met (a warning shows no file path; a logged-out IPN request shows no trace), a clean-up step, and on some runs a race that didn't happen to trigger.

The crawl's logged-in errors are `captcha_verify.php` (K15), `contactlist.php` (K13), `imadd.php` (K14) and `polls_view.php` (K18), and two forum topics, each reached by three links: one with an `[img]` post (L7) and one with a `[userbox]` post (K32). Logged out, `captcha_verify.php` again.

## 4. What failed, and why

Every failed step maps to an entry in [known-issues.md](known-issues.md). The same failures showed on every database; strict mode added the K2 ones and everything that needs a second player or a gang.

| Failed step (loose mode) | Cause |
|---|---|
| staff: job rank with 0 requirements | K12 |
| staff: Fire Cron with timestamp mode off; crontab Fire Cron | K11 |
| contact list add, list and remove | K13 |
| pages opened without their usual input (`imadd.php`) | K14 |
| attack the admin and win; a war attack; beating the battle tent bot | K4, then K9 for the bounty |
| log-in, logout and logged-out redirects; gang forum link; PayPal notify URL | K3 |
| Basic Settings changes nothing else | K24 |
| donator pack 3 | K21 |
| will potions with no item set | K22 |
| `donatordone.php` without `tx` | K23 |
| the president accepts a gang application | K10 |
| the hourly tick pays out the organised crime | K5 |
| losing a fight; losing to the battle tent bot | K8 |
| staff open `staff_polls.php` | K16 |
| a player votes | K17 |
| closed polls on `polls_view.php`; the list pages | K18 |
| item market buy, crystal-priced buy, gift, removal; crystal market buy; bail; bust; gang mass payment | K4 |
| cyber bank withdrawal fee | K19 |
| staff mail ban | K7 |
| the daily tick counts a forum ban down | K20 |
| staff menu links; delete crime; delete crime group | K25 |
| staff edit item, crime, job, job rank, user | K6 |
| staff edit house | K26 |
| staff delete from a player's inventory | K27 |
| staff clear player reports | K28 |
| friends list comment | K29 |
| no cron failures logged (course completion, organised crimes) | K4, K5 |
| the failed-crons log shows page 1 | K30 |
| staff edit crime (once the form opens) | K31 |
| `[userbox]` in a post; staff menu for role holders | K32, K33 |

The crawl errors are listed in section 3.

## 5. Fixes

The fixes are four commits on top of the published code, after the harness commit:

1. Every K issue (K1 to K33). Where MCCodes v2.5 had the same bug in the same code, we used its fix.
2. Security: accounts and payments (M7, M8, M9).
3. Security: staff tools (L3, M11 staff side).
4. Security: gameplay, money and output (M4, M5, M6, M10, M11, L7).

[security-fixes/](security-fixes/) explains each security change.

## 6. Each security check fails without its fix

For each security commit we ran the whole pass on that commit with its own change taken out of the copy: `git diff <commit>^ <commit>` for the game files, removed with `git apply -R` (`MCC_SITE_UNPATCH`). Everything else, including the K fixes, stayed in, so only that group's checks should fail.

| Security commit | How it ran | Its own checks without the fix | Everything else |
|---|---|---|---|
| Accounts (M7, M8, M9) | On that commit, so only the K fixes stay in. Its change doesn't reverse cleanly on the final code, since the later gameplay commit edits the same bootstrap lines | `verify_sec_accounts.py` 15 of 16 fail. The two proxy throttle follow-ups fail | The will potion PayPal check fails (its IPN half is in this commit, K22). The staff and gameplay checks fail too, as those fixes come later |
| Staff (L3, M11 staff) | On the final code | `verify_sec_staff.py` 5 of 5 fail | All 228 other steps pass, crawl 0 errors |
| Gameplay (M4, M5, M6, M10, M11, L7) | On the final code | `verify_sec_gameplay.py` 13 of 16 fail. The sign-up token, gym and school race, display picture and second-tab follow-ups fail | All other steps pass. The crawl finds the `[img]` topic crashing again |

The checks that pass without their fix: in accounts, five IPN notifications at once still credited once (the race didn't trigger; the unique-key check beside it failed). In gameplay, the two M4 checks v2 already met, and the clean-up step.

## 7. Final matrix

All five combinations at the final commit, with the PayPal stand-in:

| Database | Checks (pass / total) | Crawl, logged in | Crawl, logged out |
|---|---|---|---|
| MySQL 8.0, loose | 233 / 233 | 0 / 356 | 0 / 97 |
| MySQL 8.0, strict | 233 / 233 | 0 / 356 | 0 / 97 |
| MariaDB 10.11, loose | 233 / 233 | 0 / 352 | 0 / 97 |
| MariaDB 10.11, strict | 233 / 233 | 0 / 352 | 0 / 97 |
| MariaDB 10.6, loose | 233 / 233 | 0 / 352 | 0 / 97 |

The PHP error log holds only what the checks cause on purpose: the M4 canary page's failed query and warning, and the will potion payment that is refused while no item is set. No cron failures were logged.

## 8. Not covered

- Solving the sign-up captcha. The checks turn it off, and only confirm that the form shows it and the image loads.
- A real PayPal payment. The IPN handlers are checked against a local stand-in that answers like PayPal; the live post-back address and its certificate checks are read from the helper.
- Sending mail. v2 has no outgoing email.
- Browsers. The checks drive the pages over HTTP and parse the HTML; no JavaScript runs, apart from reading `js/login.js`.
