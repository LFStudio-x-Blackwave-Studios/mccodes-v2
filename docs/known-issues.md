# Known issues in MCCodes v2 (as shipped)

Found during the first verification pass on 2026-12-04 ([verification-2026-12-04.md](verification-2026-12-04.md)) against `main` at `e911980`, the MIT release exactly as published. Every item was seen on a running install, on PHP 8.3 with MySQL 8.0, MariaDB 10.11 or MariaDB 10.6. Each fix is a separate commit on top of the as-shipped code, so you can see what changed.

Security findings are not listed here. See [security-fixes/](security-fixes/) for those.

Where [MCCodes v2.5](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5) had the same bug in the same code, we used its fix, so the two stay close.

## Summary

| # | Severity | Issue | Status |
|---|---|---|---|
| K1 | Blocker | The installer fails on MariaDB 10.5 and later (`users_roles` foreign key) | Fixed |
| K2 | Blocker | Strict SQL mode (the MySQL 8 and MariaDB default) breaks sign-up, staff Create user and creating a gang | Fixed |
| K3 | Major | Log-in, logout, logged-out bounces, the gang forum link and the PayPal URLs are hard-coded to `https://` | Fixed |
| K4 | Major | Fatal type errors when database values reach `event_add()` and `item_add()` (attacks, markets, jail, gang mass payment, course completion) | Fixed |
| K5 | Major | Organised crimes never pay out | Fixed |
| K6 | Major | Staff edit forms for items, crimes, jobs, job ranks and users crash | Fixed |
| K7 | Major | Staff mail ban crashes | Fixed |
| K8 | Major | Losing a fight crashes on `attacklost.php` | Fixed |
| K9 | Minor | Beating a battle tent bot never pays its bounty | Fixed |
| K10 | Major | Accepting a gang application crashes | Fixed |
| K11 | Major | Staff Fire Cron says "Access denied" unless timestamp mode is on | Fixed |
| K12 | Minor | Staff can't create a job rank with a requirement of 0 | Fixed |
| K13 | Minor | `contactlist.php` crashes when opened from the menu | Fixed |
| K14 | Minor | `imadd.php` without an ID gives an SQL error | Fixed |
| K15 | Minor | `captcha_verify.php` crashes when the session has no captcha | Fixed |
| K16 | Major | The `staff_polls.php` permission check is the wrong way round | Fixed |
| K17 | Major | A player who has never voted can't open the polling booth | Fixed |
| K18 | Minor | `polls_view.php` crashes on closed polls, and closing a poll never records the winner | Fixed |
| K19 | Minor | The cyber bank's 7.5% withdrawal fee is never taken | Fixed |
| K20 | Minor | The daily tick never counts forum bans down | Fixed |
| K21 | Minor | Donator pack 3 gives 50 IQ; the page promises 120 | Fixed |
| K22 | Major | Will potions are sold, and paid for, when no will potion item is set | Fixed |
| K23 | Minor | `donatordone.php` and `willpdone.php` crash without a `tx` | Fixed |
| K24 | Minor | Saving Basic Settings sets the will potion item to the first item in the list | Fixed |
| K25 | Minor | The staff delete crime and delete crime group pages crash | Fixed |
| K26 | Minor | Saving a house in staff Edit house crashes | Fixed |
| K27 | Minor | Deleting from a player's inventory checks a permission that doesn't exist, so nobody can | Fixed |
| K28 | Minor | Staff can't clear player reports | Fixed |
| K29 | Minor | Changing a friend's comment in the friends list crashes | Fixed |
| K30 | Minor | The failed-crons log never shows its first page | Fixed |
| K31 | Minor | Staff Edit crime refuses a crime that pays 0 crystals, 0 jail time or 0 XP | Fixed |
| K32 | Minor | A forum post with `[userbox]` crashes the topic page | Fixed |
| K33 | Minor | The staff menu offers Grant/Revoke Staff Role and Force User Logout to staff whose role can't use them | Fixed |

K30 to K33 came after the first pass. We found K30 while writing a check for the logs page, and K31 once K6 was fixed and the edit form could open. K32 and K33 are bugs MCCodes v2.5 found in its follow-up checks, which we ran against v2 too.

## Details

### K1: the installer fails on MariaDB 10.5 and later

`dbdata.sql` declares `users_roles.userid` with an inline `REFERENCES users(userid)`. MySQL ignores inline references, but MariaDB 10.5 and later turn them into real foreign keys. `users` is a MyISAM table, so the statement fails (`errno: 150 "Foreign key constraint is incorrectly formed"`). The installer stops there, and nothing works on any current MariaDB.

Evidence: on MariaDB 10.11 and 10.6 the install never finished, so no check could run. With only this fix applied to a copy, the same checks ran and gave the same results as MySQL.

Fix: the inline reference is gone and `userid` has a plain index. Existing installs that got past the installer don't need anything.

### K2: strict SQL mode breaks sign-up, Create user and creating a gang

The inserts in `register.php`, staff Create user (`staff_users.php`) and `creategang.php` leave out `TEXT` columns that have no default (`display_pic`, `staffnotes`, `voted`, `user_notepad`, `gangAMENT`). Strict mode refuses that, so on a default MySQL 8 or MariaDB server nobody can sign up.

Evidence: under strict mode, staff Create user, sign-up and creating a gang all failed (`Field 'display_pic' doesn't have a default value`). Everything that needs a second player or a gang then failed or was skipped too: 59 failures in strict mode against 48 in loose mode.

Fix: the inserts give those columns `''`.

### K3: hard-coded `https://`

`authenticate.php`, `logout.php`, the logged-out bounce in `globals.php` and `sglobals.php`, `macro2.php`, `explore.php`, the gang forum link in `yourgang.php`, and the PayPal `notify_url` and `return` URLs in `donator.php` and `willpotion.php` all build `https://` links. On a plain-http install, log-in and logout send the player to a page that doesn't answer, and PayPal can't reach the IPN handler.

Evidence: log-in redirected to `https://127.0.0.1:4577/loggedin.php` on an http install. The PayPal buttons sent `notify_url=https://…/ipn_donator.php`.

Fix: a new `game_url_scheme()` in `global_func.php` uses the scheme the request came in on, including behind a TLS proxy that sets `X-Forwarded-Proto`. Since the second audit, the log-in, logout, logged-out and verification redirects are relative and need no scheme at all ([audit2-staff.md](security-fixes/audit2-staff.md)).

### K4: type errors from database values

v2 runs with `declare(strict_types=1)`. `event_add()`, `item_add()` and `item_remove()` take `int`, but the callers pass values straight from database rows, which are strings. Each call ends the page with a fatal error, often after money or items have already moved.

Evidence: fatal `event_add(): Argument #1 ($userid) must be of type int, string given` on winning an attack, buying on the item market and crystal market, buying a gift, bail, bust and gang mass payment. `item_add(): Argument #3 ($qty) must be of type int` when removing an item market listing. The daily tick logged the same error from `processCourses` in `logs_cron_fails`, so finished courses never paid out.

Fix: the helpers accept `int|string` and cast.

### K5: organised crimes never pay out

The hourly tick's `processGangCrimes` calls `rand()` with values from the database. Under strict types this throws, the cron logs the failure, and the gang's crime is never resolved.

Evidence: the gang had `gangCRIME=1, gangCHOURS=0` after the tick and no `oclogs` row. `logs_cron_fails` held a `rand(): Argument #1 ($min) must be of type int` entry.

Fix: the values are cast. The success and failure events now reach the gang members as well.

### K6: staff edit forms crash

The drop-down helpers (`item_dropdown()`, `itemtype_dropdown()`, `job_dropdown()`, `jobrank_dropdown()`, `house2_dropdown()` and the rest, 19 in all) declare `int $selected`, and the edit pages pass the stored value, which is a string.

Evidence: fatal `itemtype_dropdown(): Argument #2 ($selected) must be of type int, string given` on staff Edit item; the same for Edit crime, Edit job, Edit job rank and Edit user.

Fix: the helpers accept `int|string|null` and cast.

### K7: staff mail ban crashes

`staff_punit.php` calls `check_access('manage_punishments', false)`, but the second argument is the target user id (`?int`).

Evidence: fatal `check_access(): Argument #2 ($target_id) must be of type ?int, false given`.

Fix: the extra argument is gone, and `check_access()` accepts a string id from a row.

### K8: losing a fight crashes

`attacklost.php` reads `$r['userid']` from a query that doesn't select it.

Evidence: `Undefined array key "userid"` on every lost fight, including a lost battle tent fight.

Fix: the query selects `userid`.

### K9: the battle tent bounty is never paid

`attackwon.php`, `attackbeat.php` and `attacktake.php` check whether the player has beaten this bot before, but the check is the wrong way round: only a repeat win would pay.

Evidence: after beating a bot for the first time, the player's money didn't change and `challengesbeaten` had no row (once K4 was out of the way).

Fix: the check is the right way round, so the first win pays and is recorded.

### K10: accepting a gang application crashes

The accept branch in `yourgang.php` reads `gang` from a query that selects only the applicant's name and id.

Evidence: `Undefined array key "gang"` and the applicant stayed outside the gang.

Fix: the query selects `u.gang`.

### K11: Fire Cron says "Access denied"

The cron classes refuse to run unless `CRON_OVERRIDE` is defined. Cronless mode defines it; the staff Fire Cron action doesn't.

Evidence: "Access denied" and no new `logs_cron_runtimes` row with timestamp mode off, and in crontab mode.

Fix: Fire Cron defines `CRON_OVERRIDE` before it runs a cron.

### K12: job ranks with a 0 requirement

`staff_jobs.php` uses `empty()` on the requirement fields, so 0 counts as missing and the form reloads with no message.

Fix: 0 is allowed; only a missing or non-numeric value is refused.

### K13: `contactlist.php` crashes

The menu link has no `action`, and the page reads `$_GET['action']` without a default. The add form also reads `$_GET['ID']` without checking it.

Evidence: `Undefined array key "action"` from the menu link, also seen by the crawl.

Fix: a default action, and the add form fills in the ID only when one is given, as a number.

### K14: `imadd.php` without an ID

The page builds `WHERE userid = ` with nothing after it.

Evidence: `mysqli_sql_exception: You have an error in your SQL syntax`, also seen by the crawl.

Fix: a missing ID shows "Invalid Item ID".

### K15: `captcha_verify.php` crashes

With no captcha in the session, the page passes `null` to the image functions.

Evidence: a `TypeError` from `imagestring()`, seen by the crawl when the page is opened directly.

Fix: an empty string is drawn instead.

### K16: `staff_polls.php` lets the wrong people in

The permission check is missing its `!`, so staff with `manage_polls` are refused and everyone else with staff access gets in.

Evidence: the Administrator got "You cannot access this area".

Fix: the check is the right way round.

### K17: the polling booth crashes for players who never voted

`polling.php` unserializes `voted`, which is `''` for a new player, and then indexes the result as an array.

Evidence: `Trying to access array offset on false` for a player with no votes.

Fix: an empty `voted` is an empty array. The page was later replaced by v2.5's version, which also has the CSRF and race fixes (see [security-fixes/gameplay.md](security-fixes/gameplay.md)).

### K18: closed polls

Closing a poll in `staff_polls.php` sets `active = 0` but never writes `winner`, and `polls_view.php` then reads `choice0`.

Evidence: `Undefined array key "choice0"` on `polls_view.php` for every closed poll.

Fix: closing a poll records the choice with the most votes; `polls_view.php` shows "None" when there is no winner.

### K19: the cyber bank fee is never taken

A withdrawal of 10,000 with a 7.5% fee gave the player 9,250 and took only 9,250 from the account.

Fix: the account goes down by the full amount asked for; the player gets it less the fee.

### K20: forum bans never expire

The daily tick counts `mailban` and `donatordays` down but not `forumban`.

Evidence: a 1-day forum ban was still 1 after the daily tick.

Fix: the tick counts `forumban` down too, and none of the three can go below 0 when several days are caught up at once.

### K21: donator pack 3

`donator.php` promises 120 IQ for pack 3; `ipn_donator.php` gave 50.

Fix: the IPN gives 120.

### K22: will potions with no item set

A fresh install has `willp_item = 0`. `willpotion.php` still shows the PayPal buttons, and `ipn_wp.php` takes the payment and gives nothing.

Evidence: the buy buttons showed on a fresh install.

Fix: with no item set, the page says will potions aren't on sale. The IPN handler now logs such a payment without crediting it; that half came with the PayPal rewrite in the security fixes (M9), since it is the same file.

### K23: thank-you pages without `tx`

`donatordone.php` and `willpdone.php` read `$_GET['tx']` without checking it.

Evidence: `Undefined array key "tx"` on `donatordone.php?action=done`.

Fix: a missing `tx` shows the normal page.

### K24: Basic Settings changes the will potion item

The will potion drop-down has no "None" option, so saving the form for any other reason sets `willp_item` to the first item.

Evidence: turning the captcha off also moved `willp_item` from 0 to 2.

Fix: the drop-down has a "None" option.

### K25: staff delete crime pages crash

`staff_crimes.php` switches on `$_GET['step']` without a default, so the menu links crash.

Evidence: `Undefined array key "step"` from both links in the staff menu.

Fix: the first step is the default.

### K26: staff Edit house save

The save step reads `$_POST['ID']`; the form posts `id`.

Evidence: `Undefined array key "ID"` on save.

Fix: the save reads `id`.

### K27: staff can't delete from a player's inventory

The delete action checks a permission name that isn't in the roles table, so even the Administrator is refused.

Evidence: "You cannot access this area" for the Administrator.

Fix: it checks `manage_users`, like the rest of the page.

### K28: player reports can't be cleared

The clear form is sent as GET, but its CSRF check reads POST.

Evidence: "Your action has been blocked for security reasons" on every clear. The action also checked the old user levels instead of a staff permission.

Fix: the form posts, and the action checks `manage_player_reports`.

### K29: friends list comment

The change-comment form crashes on `Undefined array key "comment"` when it first opens, and the save looks the friend up with a value the form doesn't send.

Fix: the form checks for the field before it reads it, and the save uses the posted friend id.

### K30: the failed-crons log skips page 1

The pager in `staff_logs.php` starts at the second page of 25.

Evidence: with two failures logged, the page showed neither.

Fix: the pager starts at page 1 and shows the last page too.

### K31: staff Edit crime refuses 0 values

`staff_crimes.php` uses `empty()` on the crystal reward, jail time and XP, so 0 is refused even though Create crime allows it.

Evidence: editing the seeded crime (0 crystals) gave "One or more of the inputs seems to be of the wrong format".

Fix: only a missing or non-numeric value is refused, as in Create crime.

### K32: `[userbox]` crashes the topic page

The BBCode engine passes the regex match to `userBox()`, which takes a single id and returns it unchanged.

Evidence: a `TypeError` on the topic page for any post containing `[userbox]1[/userbox]`.

Fix: `userBox()` reads the id from the match and returns a link to that player's profile, or "[unknown user]".

### K33: staff menu links the role can't use

`smenu.php` shows Grant and Revoke Staff Role to `manage_staff` holders, but `staff_roles.php` needs `manage_roles` for every action. It shows Force User Logout to `manage_users` holders, but the page only lets in `user_level` 2.

Evidence: a player with only `manage_roles` got no Grant link. A player with only `manage_users` saw Force User Logout and was refused by the page.

Fix: the menu shows Grant and Revoke under `manage_roles`, and Force User Logout checks `manage_users`.
