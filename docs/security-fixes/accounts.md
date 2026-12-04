# Security fixes: accounts and payments

This covers M7, M8 and M9 from the review (see [README.md](README.md)). The checks are in `dev/verify_sec_accounts.py`, plus the throttle and second-tab checks in `dev/verify_followups.py`. The fixes follow MCCodes v2.5's, which were written for the same code.

Existing games need both upgrade files: `upgrade/login_attempts.sql` and `upgrade/ipn_txn_unique.sql`. Fresh installs get the same schema from `dbdata.sql`.

## M7 Password cookie and session cookie flags

"Remember me" on the log-in page saved the password itself in a year-long cookie that page scripts could read. `js/login.js` now saves only the username, and clears any password cookie an older version left behind.

The session cookie had no HttpOnly, SameSite or Secure flag. Every place that starts a session now sets HttpOnly and SameSite=Lax first, and adds Secure when the request came over HTTPS, directly or through a proxy that says so. That covers `globals.php`, `sglobals.php`, `globals_nonauth.php`, `captcha_verify.php`, `installer.php` and `logout.php`. Those files now load `global_func.php` with `require_once` before the session starts, so the helper is there in time.

## M8 Password storage, log-in throttle and CSRF tokens

Passwords were stored as fast salted md5 hashes, and log-ins had no attempt limit.

New passwords are now stored with PHP's `password_hash()` and checked with `password_verify()`. The new hashes carry their own salt, so `pass_salt` is saved as an empty string. That applies to sign-up, the installer's admin account, staff Create user and the password change in preferences.

Old hashes keep working. Both the salted md5 hashes and the plain md5 hashes of early v2 are still checked, and they are replaced with a `password_hash()` hash at the next successful log-in.

Failed log-ins go into a new `login_attempts` table. A log-in is refused once there have been too many failures in 15 minutes:

- from one address (setting `login_max_ip`, default 30)
- for one login name from one address (`login_max_account`, default 10)

Counting the name per address means nobody can lock a player out of their own account from somewhere else. A successful log-in clears that name's failures from that address only. Behind a proxy, the address comes from the header named in the `client_ip_header` setting; it is empty by default, so a forged header is ignored.

CSRF tokens now come from `random_bytes()`, and the check compares them in constant time. Each form keeps its last 10 tokens, so a second tab or the Back button still works. Each token works once, for 15 minutes as before.

## M9 PayPal IPN post-back

The IPN handlers posted the notification back to PayPal over plain HTTP, which PayPal no longer accepts, so packs never credited on a live game.

Both `ipn_donator.php` and `ipn_wp.php` now use one helper, `lib/paypal_ipn.php`. It posts the notification back unchanged to `https://ipnpb.paypal.com/cgi-bin/webscr` with certificate checks on, and accepts only an answer of exactly `VERIFIED`. The environment variable `MCC_PAYPAL_IPN_URL` can point it somewhere else, such as PayPal's sandbox; our test stack points it at a local stand-in.

As before, the handlers check the receiver email, the amount for the pack, the currency (USD, which is what the buttons charge), the payment status and the game's host before they credit anything. What changed is the order: the transaction is recorded first, and `dpTXN` has a unique key in both tables. A repeated or simultaneous notification can only be credited once, and a transaction id already used in either table is refused. If crediting fails after the record was written, the handler removes the record so PayPal's retry can credit it; the shipped tables are MyISAM, which can't roll back, so this is done by hand.

With no will potion item set (K22 in [known-issues](../known-issues.md)), a will potion notification is logged with its transaction id and not credited, so staff can sort it out by hand.
