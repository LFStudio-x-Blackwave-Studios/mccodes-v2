# MCCodes v2: how it works

A short code-reading guide for developers joining v2. Most of the engine is shared with MCCodes v2.5, and [v2.5's guide](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5/blob/main/docs/how-it-works.md) covers the shared parts in depth. This page gives the v2 picture, links there for detail, and lists where v2 is different.

- Source read: `main` at `e911980`, the MIT release as published (flat layout, 132 PHP files, 63 tables).
- Since then we have fixed everything in [known-issues.md](known-issues.md) and [security-fixes/](security-fixes/). Where that changed how something works, the text says so, starting with "Now:".

## 1. The picture

- Every page is a flat PHP script with `declare(strict_types=1)`. There is no router and no templates, apart from the staff-roles views in `views/`. The crons have a small autoloader.
- A page starts by including a bootstrap. The bootstrap opens the session, connects to the database, loads the settings into `$set` and the player into `$ir`, and prints the header and side menu.
- The page echoes HTML, runs SQL through the global `$db`, and ends with `$h->endpage()`.
- Game time moves in four ticks (1 minute, 5 minutes, 1 hour, 1 day). They run from the system crontab or "cronless", on page loads.
- Staff rights come from roles (`staff_roles` and `users_roles`) checked with `check_access()`.

## 2. Request lifecycle

The three bootstraps work as in v2.5 ([v2.5 guide §1](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5/blob/main/docs/how-it-works.md#1-request-lifecycle)):

| File | Used by | Logged in? | Menu |
|---|---|---|---|
| `globals.php` | player pages | required | `mainmenu.php` |
| `sglobals.php` | staff pages | required, plus some staff role | `smenu.php` |
| `globals_nonauth.php` | log-in, sign-up, IPN handlers and other public pages | no | none |

In v2 all three set the error handler `error_php` from `lib/basic_error_handler.php`; in v2.5 only `globals.php` does. Now: all three also register `error_exception()` for uncaught exceptions, and set the session cookie flags before the session starts.

`globals.php` in order: session, output buffer, error handler, `global_func.php`, the log-in check (a bounce to `login.php`), `header.php`, `config.php`, the database class from `class/class_db_{driver}.php`, settings, cronless ticks when timestamp mode is on, then the player row (with the job or house joined in when the page sets `$jobquery` or `$housequery`), the force-logout and ban checks, and the header and menu. Now: the bounce uses the request's own scheme instead of `https://`.

CSRF: `request_csrf_code()`, `request_csrf_html()` and `verify_csrf_code()` in `global_func.php`, and `staff_csrf_stdverify()` for staff forms. As shipped a form held one token at a time, made with `md5(mt_rand())`. Now: tokens come from `random_bytes()`, each form keeps its last 10, each works once, and the check is constant-time.

Passwords: as shipped, `md5(salt . md5(password))` in `users.userpass` with the salt in `pass_salt`. Now: `password_hash()`, with the old forms still accepted and rehashed at log-in ([security-fixes/accounts.md](security-fixes/accounts.md)).

## 3. Database layer

`class/class_db_mysqli.php` is the same class as in v2.5 ([v2.5 guide §2](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5/blob/main/docs/how-it-works.md#2-database-layer)). Queries are built as strings, with values cast to int or passed through `$db->escape()`. In v2 a failed query calls `error_critical()`; v2.5 throws an exception instead.

The schema is `dbdata.sql`: hand-written DDL, mostly MyISAM. The installer runs it one statement at a time, where a statement ends at any line containing `;` and lines starting with `--` are skipped. Keep that in mind when you edit it. Upgrade files for existing games go in `upgrade/`.

Values from the database are strings. Under strict types, a helper that takes `int` throws a `TypeError` when it is handed one. That was the cause of most crashes in [known-issues.md](known-issues.md) (K4 to K7). Now: the shared helpers accept `int|string` and cast, but a new helper still needs to think about this.

## 4. Ticks

The same design as v2.5 ([v2.5 guide §3](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5/blob/main/docs/how-it-works.md#3-ticks-crons)), but all four classes work in v2 as shipped, apart from the bugs below.

- `crons/CronHandler.php` runs a cron by name (`minute-1`, `minute-5`, `hour-1`, `day-1`). From the crontab it needs `code=` matching `$_CONFIG['code']`; the installer prints the four crontab lines.
- `crons/cronless_crons.php` runs on page loads in timestamp mode. It reads `cron_times`, works out how many runs were missed and passes that count to each class, so one call catches up.
- The classes are in `crons/classes/`. Each method's failure goes to `logs_cron_fails` and each run to `logs_cron_runtimes`. Staff see both under Logs.
- Staff Fire Cron (`staff.php?action=fire-cron`) runs one cron at once. Now: it works in both modes (K11) and needs its form's token.

What each tick does:

- 1 minute: counts jail and hospital time down.
- 5 minutes: refills energy, will, brave and HP.
- 1 hour: resolves organised crimes (now they pay out, K5) and resets the verified flag.
- 1 day: counts fed jail, mail bans and donator days down (now forum bans too, K20), finishes courses, pays job wages, adds bank and cyber bank interest, and clears the day's votes.

## 5. Staff and permissions

Roles only, as in v2.5 ([v2.5 guide §4](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5/blob/main/docs/how-it-works.md#4-staff-and-permissions)). `check_access('permission')` looks the player's roles up in `users_roles` and `staff_roles`; the `administrator` permission passes every check. `smenu.php` shows each block to the roles that can use it. v2 has none of v2.5's `user_level == 2` admin checks, except in Force User Logout. Now: that page checks `manage_users`, the permission the menu checks (K33).

The staff role pages render from `views/staff-roles/`.

## 6. Game features

The player pages are the same set as v2.5's ([v2.5 guide §5](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5/blob/main/docs/how-it-works.md#5-game-features-player-pages)), less the v2.5 additions in section 7 below. v2 still has `contactlist.php`, which v2.5 removed.

## 7. Where v2 and v2.5 differ

[v2.5 guide §6](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5/blob/main/docs/how-it-works.md#6-what-v25-changed-compared-with-mit-v2) lists every changed file. In short, v2 has none of these v2.5 features:

- search areas
- themes and the theme creator
- the player image uploader and the avatar maker
- demo accounts
- teams ("famchoice")
- renameable currencies
- open or closed registration
- the SQL upgrader

Other differences:

- The installer loads `dbdata.sql` and deletes itself after a complete install. v2.5 moves it into a folder you name.
- `header.php` uses one stylesheet (`css/game.css`) and the bar images in the root folder.
- The schema seeds `cron_times` with the install time; v2.5 shipped fixed dates.
- `staff.php` has the class-style Basic Settings form, and the version check frame to mccodes.com.

Both are MIT. In both, the files that carried the pre-MIT "MCCodes Customer License" notice now carry an MIT notice that keeps the original copyright line.

## 8. Extending it

The recipes in [v2.5 guide §7](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5/blob/main/docs/how-it-works.md#7-extension-points) work in v2 for player pages, settings, staff tools and cron tasks; skip the theme one. Points that matter more in v2:

- Cast database values before you pass them to typed functions (section 3).
- Give any action that changes data a CSRF token: `request_csrf_html()` in forms, or `request_csrf_code()` in an action link, and `verify_csrf_code()` before you act.
- Take money, energy or items with one conditional `UPDATE ... WHERE balance >= amount` and check `$db->affected_rows()` before you credit anything ([security-fixes/gameplay.md](security-fixes/gameplay.md), M10).
- Add a regression check in `dev/` for anything you fix; [local-setup.md](local-setup.md) says how to run them.
