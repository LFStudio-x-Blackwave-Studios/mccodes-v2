# Security

In December 2026 we had a private security review done of MCCodes v2.5, which is built on this code. Ten of its findings apply to MCCodes v2 as published, and all ten are fixed in this repository. Some could be reached by any logged-in player. The full review stays private for now. [docs/security-fixes/](../docs/security-fixes/) says what changed in each area, without exploit steps.

On 4 December 2026 a second private audit looked at v2 and v2.5 again, and two independent reviews then checked our fixes. All 25 of its v2 findings are fixed here, along with what the reviews found and a few smaller problems we found while fixing them. That audit also stays private for now.

If you run a game on the original v2 release, update it:

1. Back up your database and game folder.
2. Copy this repository's game files over yours, keeping your `config.php`. You don't need `dev/`, `docs/` or `.github/` on your web host.
3. Run `upgrade/login_attempts.sql`, `upgrade/ipn_txn_unique.sql`, `upgrade/orphan_staff_roles.sql` and `upgrade/site_url.sql` once against your game's database (phpMyAdmin, or `mysql yourdb < upgrade/login_attempts.sql`). If `ipn_txn_unique.sql` reports a duplicate entry, remove the extra PayPal row and run it again.
4. Set the site address in Staff, Basic Settings to the address players use, such as `https://example.com`.
5. Behind Cloudflare or another proxy, set the `client_ip_header` setting (see [the upgrade notes](../docs/security-fixes/README.md#upgrading-an-existing-v2-game)).
6. Turn PHP's `display_errors` off on a live server. On nginx, add the deny rules from [docs/security-fixes/gameplay.md](../docs/security-fixes/gameplay.md); Apache uses the `.htaccess` files that come with the game.

Existing passwords keep working. Each one moves to the new hashing the next time that player logs in.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting (Security, then Report a vulnerability, on this repository). Please don't open a public issue.
