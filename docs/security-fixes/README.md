# Security fixes, December 2026

In December 2026 we had a private security review done of [MCCodes v2.5](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5), which is built on this code. We then checked each of its 27 findings against v2. Ten of them apply to v2 as well, and all ten are fixed here: M4 to M11, L3 and L7. We kept the review's ids so the two repositories can be compared. The rest are in files or features that only v2.5 has, or v2 already had the protection.

Each area's notes say what was wrong in a sentence and what changed, without exploit steps:

- [accounts.md](accounts.md): the remember-me and session cookies (M7), password storage and the log-in throttle (M8), the PayPal post-back (M9).
- [staff.md](staff.md): the cron failure log and poll flag (L3), and CSRF on staff role grants, Fire Cron and staff notes (M11, staff side).
- [gameplay.md](gameplay.md): error output (M4), shipped files on the web (M5), BBCode links and styles (M6), balance races (M10), CSRF on player actions (M11), server-side image fetches (L7).

Every fix has a regression check in `dev/verify_sec_accounts.py`, `dev/verify_sec_staff.py`, `dev/verify_sec_gameplay.py` or `dev/verify_followups.py`. Each one failed against the code without its fix first; [verification-2026-12-04.md](../verification-2026-12-04.md) has the results.

## Second audit, December 2026

The same day, 4 December, we had a second private audit done of v2 (ids A1 to A25) and of v2.5 (ids B1 to B20), and then two independent reviews of our fixes for it. All of the audit's findings that apply to v2 are fixed here, along with what the reviews found, and the notes give both audits' ids so the two repositories can be compared:

- [audit2-forum.md](audit2-forum.md): forum topic and post actions, nested BBCode, avatar and picture addresses, player reports and the sign-up captcha.
- [audit2-economy.md](audit2-economy.md): races on money, crystals and items, tokens on player links, fights, gang vice-presidents, the slot machine's odds and the jail and hospital gate.
- [audit2-staff.md](audit2-staff.md): the crime formula, the administrator guard, staff SQL injection and form escaping, the log-in throttle, Basic Settings and deleted players' staff roles.
- [audit2-leftovers.md](audit2-leftovers.md): problems the fix groups noticed on the way, such as the cron failure log and absolute links that followed the Host header.
- [audit2-review.md](audit2-review.md): what the two reviews found: roulette and slots bets, gangs founded from jail, staff edit forms, the fallback site address, the upgrade files, the session's tokens, one token per link, duplicate gang wars, mail and notepad tokens, EXP after a lost fight, and votes in two polls at once.

Their checks are in `dev/verify_sec2_forum.py`, `dev/verify_sec2_economy.py`, `dev/verify_sec2_staff.py`, `dev/verify_sec2_leftovers.py` and `dev/verify_sec2_review.py`. [verification-audit2-2026-12-04.md](../verification-audit2-2026-12-04.md) has the fail-first results.

One limit stays, and we state it plainly rather than call it fixed: behind a proxy, the log-in throttle can only be as good as the visitor address it is given. It uses a proxy's header only when staff name one in `client_ip_header`. With `X-Forwarded-For` it takes the last entry, the one the nearest proxy added, so behind two proxies in a row it sees the outer proxy, not the player. With Cloudflare's header it trusts that header, so the game must only be reachable through Cloudflare.

## Upgrading an existing v2 game

1. Back up your database and game folder.
2. Copy the new game files over yours, keeping your `config.php`.
3. Run the files in `upgrade/` once against your game's database, in phpMyAdmin or with `mysql yourdb < upgrade/login_attempts.sql`:
   - `login_attempts.sql` adds the log-in throttle table and its three settings. It is safe to run again.
   - `ipn_txn_unique.sql` adds a unique key on the PayPal transaction id. It fails if a table already holds the same transaction id twice; remove the extra row and run it again.
   - `orphan_staff_roles.sql` (second audit) removes staff role grants left behind by players who were deleted earlier. It is safe to run again.
   - `site_url.sql` (second audit) adds the site address setting. It is safe to run again. Set it in Staff, Basic Settings straight away, to the address players use, such as `https://example.com`. Until it is set, the game builds its links and PayPal addresses from the server's own name, which may not be the one players use.
   - A PayPal payment a player started before the upgrade, under a different host name than the one you set, may come back to an address the game no longer uses. Check PayPal for payments around the upgrade that the game didn't credit, and credit those by hand.
4. If the game is behind Cloudflare or another reverse proxy, tell it which header holds the visitor's real address. Otherwise the log-in throttle sees every player as the proxy. For Cloudflare:
   ```sql
   UPDATE settings SET conf_value = 'HTTP_CF_CONNECTING_IP' WHERE conf_name = 'client_ip_header';
   ```
   Leave it empty when there is no proxy, or visitors could fake their address.
5. On nginx, add the deny rules from [gameplay.md](gameplay.md); the `.htaccess` files only cover Apache.
6. Turn PHP's `display_errors` off on a live server.

Existing passwords keep working. Each one moves to the new hashing the next time that player logs in. Until `login_attempts.sql` has run, log-ins work as before, without the throttle.
