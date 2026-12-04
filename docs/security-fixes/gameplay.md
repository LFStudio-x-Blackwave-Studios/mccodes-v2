# Security fixes: gameplay, money and output

This covers M4, M5, M6, M10, M11 and L7 from the review (see [README.md](README.md)). The checks are in `dev/verify_sec_gameplay.py`, plus the gym, school, sign-up and display picture checks in `dev/verify_followups.py`. Where the code is the same as MCCodes v2.5's, we applied v2.5's fix.

## M4 Error output

v2's error page already hid file paths for warnings when `DEBUG` is off. Uncaught exceptions, such as a failed query or a type error, were left to PHP, which prints the query, the file path and a stack trace when `display_errors` is on.

`lib/basic_error_handler.php` now has an exception handler, `error_exception()`, which `globals.php`, `sglobals.php` and `globals_nonauth.php` each register. It writes the exception in full to the PHP error log and shows the normal generic error page. With `DEBUG` on, staff still see the details. The warning page also writes its file and line to the error log, so nothing is lost.

Live servers should still keep `display_errors` off. Our dev image turns it on so the checks can see every warning.

## M5 Shipped files on the web

`dbdata.sql` (the schema), the markdown notes, cron logs, `docker-compose.yml` (with the database root password) and, on a git checkout, `.git` could all be downloaded.

A root `.htaccess` now refuses `*.sql`, `*.md`, `*.log`, `docker-compose.yml` and anything under `.git`. `upgrade/`, `dev/` and `docs/` each have their own `.htaccess` that refuses the whole folder, which keeps working when the game sits in a subfolder. The rules use Apache 2.4 syntax and need `AllowOverride All`, which cPanel-style hosting has. The installer reads `dbdata.sql` from disk, so it still works.

nginx ignores `.htaccess`. On nginx, add matching rules to the server block, for example:

```nginx
location ~* ^/(upgrade|dev|docs|\.git)(/|$) { deny all; }
location ~* \.(sql|md|log)$ { deny all; }
location ~* /docker-compose\.yml$ { deny all; }
```

The shipped `docker-compose.yml` also published MySQL and the web server on every network interface. It now binds them to this machine only, and builds an image with `mysqli` and `gd` already in it (`dev/Dockerfile`), so the extensions no longer have to be added by hand.

## M6 BBCode in forum posts and signatures

Posts went through a single pass that removed `javascript:` and a list of event handler names, so other spellings of a script link still got through to `[url]`, and `[style]` could cover the whole page.

`[url]` now decodes the address and makes a link only if it is an absolute http or https URL; anything else is left as the poster typed it, with no link (changed by the second audit's A3 fix, see [audit2-forum.md](audit2-forum.md)). `[style]` keeps text styling only (colour, background colour, weight, italics, decoration and font family), so a post can't position or resize itself. The other tags are unchanged.

## M10 Balance races

The money pages checked the balance loaded at the start of the request and then subtracted without a condition, so several requests at once could all pass and push a balance below zero.

In `sendcash.php`, `sendbank.php`, `sendcrys.php`, `sendcyber.php`, `bank.php`, `cyberbank.php`, `cmarket.php` and `itemmarket.php` the debit is now one `UPDATE ... WHERE balance >= amount`, and the page credits anyone only if that update changed a row. Market purchases also take the items off the listing with a conditional update or delete, and refund the buyer if someone else got there first. Removing your own listing deletes it before returning the items, so it can't happen twice.

The same guard went into the estate agent (buying or selling a house twice at once), the shop (`itembuy.php` now takes the money before adding the items), the gym (energy) and the school (the course fee).

These tables are MyISAM, which has no transactions. Each step is a single statement, which MyISAM runs atomically, and the order (take the money, claim the listing, refund on failure, then credit) means no request can create money or items. We changed no table engines.

## M11 CSRF on player actions

Banking, the crystal and item markets, the estate agent, attacking, shop purchases, using and equipping items, the friends and black lists, voting, jobs, courses, the gym and crimes all acted on a plain link or form, so another site could make a logged-in player do them. Sign-up had no token either.

Each of these actions now needs a token from the game's own `request_csrf_code()` and `verify_csrf_code()`. Forms carry it as a hidden field. Action links (crimes, courses, jobs, houses, item use, unequip, listing and friend removal, bank sign-up, attack turns) carry it in the URL; we kept them as links so play feels the same. The pages that show those links, such as `criminal.php`, `inventory.php` and `shops.php`, add the token.

A request without a valid token does nothing and shows a short message with a link back; for crimes, a fresh "Try Again" link. Mid-fight, an expired attack link shows the weapon choices again and the fight carries on.

## L7 Server-side image fetches

The forum checked every `[img]` address by fetching it from the server, and the display picture and forum avatar settings do the same through `get_filesize_remote()`. Neither looked at where the address pointed.

Both now refuse anything except https on the standard port to a host whose addresses are all public, which rules out private, loopback, link-local and reserved ranges and unusual spellings of IP addresses. They connect to the address that was checked and don't follow redirects. The check is `remote_url_public_ip()` in `global_func.php`, and `remote_image_size()` does the fetch.

As shipped, the forum's `check_image()` was handed the whole regex match instead of the URL, so any post with `[img]` crashed the topic page. The fixed callback reads the URL from the match, so `[img]` works again for public https images.
