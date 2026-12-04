# Second audit: loose ends

While fixing the second audit's findings, the three fix groups noticed a few more problems in code they were not assigned. We fixed them once the groups' work was merged. None of them has an audit id. The checks are in `dev/verify_sec2_leftovers.py`, which `dev/run_all.sh` runs with the other second-audit checks. Each security check failed on the code without its fix.

## Cron failure log

The staff page that lists failed cron runs printed each failure's cron name, method and message as HTML. A message can hold text from outside the game, such as a database error, so the page now escapes all three like the other log pages.

## Absolute links and the Host header

The referral link on the explore page, the gang forum link and the PayPal return and notify addresses were built from the Host header of the request. A visitor chooses that header, so they could make the game print links to another site. These links now come from a new `site_url` setting. The installer fills it in with the address the game was installed at, and Staff, Basic Settings can change it. It only accepts a plain `http://` or `https://` address. While it is empty the game uses the server's own name, which on many hosts still follows the Host header, so set it.

The PayPal notification handlers used to compare the pack's host with the Host header of the notification. They now compare it with the same site address.

Existing games run `upgrade/site_url.sql` once and then set the address in Basic Settings.

## First turn of a fight

The first turn of a fight took half the energy bar without a condition, so first turns sent at the same moment could all pay and push energy below zero. The update now only takes the energy while the player still has half a bar, and the fight starts only if it did.

## Forum signature box

The signature text box in Preferences printed the stored signature as it was. It is now escaped, so the box always shows the signature as text.

## Fail-first runs in the harness

`MCC_SITE_PATCH` and `MCC_SITE_UNPATCH` in `dev/reset.sh` run `git apply` inside the site copy. With `MCC_RUN_DIR` inside the checkout, which is the default, git found the checkout's repository and skipped every file outside `site/`, so the copy never changed and a fail-first run tested the fixed code. `reset.sh` now sets `GIT_CEILING_DIRECTORIES` so git treats the copy as plain files. The second audit's fail-first runs either kept `MCC_RUN_DIR` outside the checkout or set the same variable themselves, so their results stand.
