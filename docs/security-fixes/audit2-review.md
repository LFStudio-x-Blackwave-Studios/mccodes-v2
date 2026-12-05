# Second audit: fixes after the reviews

The second audit's fixes had two independent reviews on 4 December 2026, before they went to the main branch. This page covers what the reviews found and what we changed. Most of it is code that v2 and v2.5 share, so each fix went into both games the same way; where a fix applies to one game only, the section says so. The checks are in `dev/verify_sec2_review.py`, which `dev/run_all.sh` runs before the crawl, and a few existing checks got stronger (the last section).

## 1. Roulette bets

A bet was checked against the money the page read at its start and then settled with an add that had no condition, so several bets sent at once could take a player well below zero. The bet is now settled the way the slot machine's is: one statement that only changes the row if the stake is still there, and the page stops if it changed nothing. The bet form and the "same bet again" form carry a single-use token.

## 2. Founding a gang from jail

creategang.php had no jail or hospital check, so a jailed player could found a gang. It now refuses jailed and hospitalised players the way the pages explore.php links to do. We went through the other pages gang central links to: applying to a gang (gangs.php) is an action too and gets the same refusal, while viewing a gang and a player's profile stay open, since they change nothing and other pages link to them as well.

## 3. Staff edit forms

The job edit form printed the job description into a single-quoted `value` attribute through `addslashes()`, which means nothing to HTML, so a quote in the saved text ended the attribute. It now uses `htmlspecialchars()` with `ENT_QUOTES`, and leaves entities that are already in the saved text alone, so a name that was stored encoded (as gang names are when a player founds the gang) shows once-decoded rather than as `&amp;#039;`. Looking through the other staff edit forms we found the same raw printing of saved text, without `addslashes()`, in the job rank, house, city and course forms and in the gang name and prefix forms. They all escape the same way now.

## 4. The fallback site address

With Site address (`site_url`) empty, the game builds its absolute links from the server's own name and port. Behind a proxy that ends TLS, the game sees https from `X-Forwarded-Proto` but port 80, and the address came out as `https://host:80`, which doesn't work. The port is now added only when it is neither 80 nor 443, and never when a proxy named the scheme, because the port is then the proxy's way in to the server and not the one players use. Setting Site address avoids the fallback altogether, so the upgrade notes now say to set it straight after upgrading.

## 5. upgrade/site_url.sql run twice

The upgrade file added a `site_url` row every time it ran, so running it twice, or on a game installed from this code (which already has the row), left two. It is now one statement that adds the row only when there is none, and it works the same on MySQL 8 and MariaDB 10.6 and 10.11, strict or not.

## 6. Tokens kept in the session

Forms and links that have their own form id per player, topic or post (fights, forum staff tools and more since fix 7) each kept an entry in the session that was never removed, so a long session kept growing. The token helper now keeps the 100 forms it issued most recently and drops older ones, and a form whose last token has been used no longer leaves an empty entry behind. The limit has a cost we accept: a page with more than 100 such links, such as a jail holding more than 50 players with a Bust and a Bail link each, loses the tokens of its first links, and those links ask the player to try again from a fresh page.

## 7. One token per link

Pages with a list of links that change something gave every link the same single-use token, so the first link a player followed used it up and a second link opened from the same page, for example in another tab, was refused. Each link now has its own form id that includes what it acts on: forum post delete, jail bust and bail, event and mail delete, removing a contact, friend or enemy, removing an item or crystal market listing, using an item, unequipping, each crime, each shop item's buy form, each poll's vote form, and the staff page's cron failure flags. Fix 6 keeps the session from growing with them. Pages where a player picks one of several options (houses, courses, jobs, monorail tickets) keep one shared token, because only one choice can go through anyway.

## 8. Declaring the same war twice

Nothing stopped a gang declaring war on a gang it was already at war with, so duplicate war rows were possible. A declaration is now refused when the two gangs are already at war, whichever of them declared. The war table is MyISAM, so there is no transaction to lean on; the check and the insert run under a database lock named after the two gangs, as demo sign-ups do in v2.5, and declarations sent at once make one war.

## 9. Mail and the notepad

Sending a mail and saving the notepad on the home page were form posts with no token. The compose form and the notepad form now carry single-use tokens, and both actions do nothing without one.

## 10. EXP lost in a fight

After a lost fight, attacklost.php wrote the player's EXP back as the value the page read at its start, less the loss, so EXP gained at the same moment elsewhere was wiped. It now takes the loss from the current value in the same statement, and still never goes below zero.

## 11. A fight turn from a second session

A fight's log and damage total live in the session that started the fight. A turn played from another session, such as a second device or first turns sent at once, added to totals that weren't there, which PHP logged as warnings. They now start empty when missing. The fight itself was never affected.

## 12. Votes in two polls at once

A vote is saved only if the player's voting record is still the one the page read, so a burst of votes in one poll counts once. Because that compares the whole record, votes in two different polls sent at the same moment made the second say "already voted". When the record has changed, the page now reads it again and tries once more, and refuses only if this poll's vote is already in it.

## 13. The slots bet token

Sections 13 and 14 came on 5 December, after the merge, and close the two small items the review round had left open.

After the review round, roulette's bet forms carried a single-use token but the slot machine's didn't. Its only guard was the old anti-refresh number in the link, which says nothing about where the request came from. The bet form and the "Another time, same bet" form now carry a single-use token like roulette's, and a bet without one is refused before any money moves.

## 14. upgrade/login_attempts.sql run twice

The file created the throttle table and added its settings with no check, so a second run stopped on "table already exists" or added the settings again. The table is now created only if it is missing, and each setting is added only if there is none, so the file is safe to run again, like `site_url.sql`.

With 13 and 14 in, `dev/run_all.sh` passes 323 of 323 steps with no crawl problems on MySQL 8.0, MariaDB 10.11 and MariaDB 10.6, each loose and strict. One MariaDB 10.11 strict run in v2 stopped before the installer because the web container was not answering yet; it passed on a rerun, and `dev/install.sh` now waits for the web server before it starts.

## v2.5 only: the job edit forms

In v2.5 the job and job rank edit forms passed the saved job rank and job, which come back from the database as text, to dropdown functions that only take a number, so both forms ended in a PHP error before they were shown. We found this while checking fix 3, and cast the values to numbers.

## Checks we strengthened

- The first fight step (A14 / B8) now takes its attack token from the target's own page while the fight is still allowed, then moves the target to another city, puts the two players in one gang or lowers the target's health, and only then plays the turn. Before, the token came from a fight with a different player, so the step passed on the token's target alone and never reached the location, gang or health check.
- The attacklost.php step (A22 / B11) now really loses a fight first, so the session holds the lost-fight flag, and shows that the page still does nothing without the Continue button's token and works with it.
- The log-in throttle burst (A16 / B13) now fails if any request in the burst failed on the way, and needs every try to be either counted or refused. Before, a burst where every request errored passed.
- The nested BBCode step (A3) no longer uses hand-written strings. A small generator builds 624 nested cases from every pair of tags that take an option, and the plain tags, with a made-up attribute name in the places a broken-out attribute would land, and checks that no tag gets an attribute the BBCode tags don't make. The list is the same on every run. The signature step uses three of those cases, chosen because the parser without the fix broke out on them.
- The polls step that sends a second vote in the same poll took its ballot from another poll. With one token per poll, fix 7, that ballot is now refused for its token before the booth looks at the vote, so the step gets the poll's own ballot and checks the booth still says the vote is already in.
- `dev/matrix.sh` now runs six combinations, adding MariaDB 10.6 in strict mode.

## Checking the fixes

Each fix was kept as a patch. We took it out of a fresh site copy with `git apply -R`, installed and seeded the game, ran `dev/verify_sec2_review.py`, and put it back. [verification-audit2-2026-12-04.md](../verification-audit2-2026-12-04.md) has which steps failed without each fix. The two race steps that need requests to read the same row before either writes (fixes 10 and 12) hold a read lock on the players table from a database connection of their own until the requests are lined up, so they don't depend on timing. Two checks passed with their fix out at first, and we changed them until they failed: the jail part of the one-page links step used a bail link and a bust link, which already had different form ids, so it now uses two of each; the second-session fight step opened the home page in the second session first, which ends a fight for running away, so the second session now opens the fight page before the fight starts and plays its turn after.

## Upgrading

Run `upgrade/site_url.sql` if you haven't yet; running it again is safe. Then set Site address in Basic Settings. `upgrade/login_attempts.sql` changed only so that it is safe to run again; if you ran it before, there is nothing more to do. Nothing else in this round changes the database.
