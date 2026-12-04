# Security fixes, December 2026

In December 2026 we had a private security review done of [MCCodes v2.5](https://github.com/LFStudio-x-Blackwave-Studios/mccodes-v2.5), which is built on this code. We then checked each of its 27 findings against v2. Ten of them apply to v2 as well, and all ten are fixed here: M4 to M11, L3 and L7. We kept the review's ids so the two repositories can be compared. The rest are in files or features that only v2.5 has, or v2 already had the protection.

Each area's notes say what was wrong in a sentence and what changed, without exploit steps:

- [accounts.md](accounts.md): the remember-me and session cookies (M7), password storage and the log-in throttle (M8), the PayPal post-back (M9).
- [staff.md](staff.md): the cron failure log and poll flag (L3), and CSRF on staff role grants, Fire Cron and staff notes (M11, staff side).
- [gameplay.md](gameplay.md): error output (M4), shipped files on the web (M5), BBCode links and styles (M6), balance races (M10), CSRF on player actions (M11), server-side image fetches (L7).

Every fix has a regression check in `dev/verify_sec_accounts.py`, `dev/verify_sec_staff.py`, `dev/verify_sec_gameplay.py` or `dev/verify_followups.py`. Each one failed against the code without its fix first; [verification-2026-12-04.md](../verification-2026-12-04.md) has the results.

## Upgrading an existing v2 game

1. Back up your database and game folder.
2. Copy the new game files over yours, keeping your `config.php`.
3. Run the two files in `upgrade/` once against your game's database, in phpMyAdmin or with `mysql yourdb < upgrade/login_attempts.sql`:
   - `login_attempts.sql` adds the log-in throttle table and its three settings.
   - `ipn_txn_unique.sql` adds a unique key on the PayPal transaction id. It fails if a table already holds the same transaction id twice; remove the extra row and run it again.
4. If the game is behind Cloudflare or another reverse proxy, tell it which header holds the visitor's real address. Otherwise the log-in throttle sees every player as the proxy. For Cloudflare:
   ```sql
   UPDATE settings SET conf_value = 'HTTP_CF_CONNECTING_IP' WHERE conf_name = 'client_ip_header';
   ```
   Leave it empty when there is no proxy, or visitors could fake their address.
5. On nginx, add the deny rules from [gameplay.md](gameplay.md); the `.htaccess` files only cover Apache.
6. Turn PHP's `display_errors` off on a live server.

Existing passwords keep working. Each one moves to the new hashing the next time that player logs in. Until `login_attempts.sql` has run, log-ins work as before, without the throttle.
