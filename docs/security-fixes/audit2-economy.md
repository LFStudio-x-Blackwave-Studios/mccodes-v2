# Second audit: money, items, fights and gangs

This covers the economy group from the second security audits of v2 (A ids) and v2.5 (B ids), 4 December 2026. The code is shared, so each fix went into both games the same way. The checks are in `dev/verify_sec2_economy.py`, which `dev/run_all.sh` runs before the crawl.

The pattern behind most of these is the one M10 fixed on the banking pages: a page compared a balance or item count it read at the start of the request, then changed it without a condition. Two requests at once could both pass the check. We now take the money, crystals or item first, in one statement that only changes the row if the amount is still there, and credit anyone only if that statement changed a row. Many tables are MyISAM, so we don't rely on transactions.

## A6: values written back from the start of the request

The gym and item use wrote will, energy, money and other stats back as absolute values worked out at the start of the request, which undid anything another request had done in the meantime. The gym now lowers will by the amount this training used, from whatever it is now. Using an item now takes the item first, with a conditional update, and then applies each effect as a change to the current value (capped at the maximum for energy, will, brave and HP, and never below zero). The crime page has the same write-back; the staff group fixes it together with the crime formula.

## A7 / B6: crystal temple

The money and IQ swaps and the energy refill checked the crystals from the start of the request and then took them with no condition, so parallel swaps spent the same crystals more than once. Each swap now takes the crystals only if they are still there, and pays out only if that worked. The refill also needs energy below the maximum and a token in its link.

## A8 / B7: item duplication

`item_remove()` read the inventory row and then took whatever was left, and selling, sending, listing, equipping and unequipping all paid or moved the item whether or not it was really taken. `item_remove()` now takes the whole quantity from one row or nothing, each step being one conditional statement, and says whether it worked. It can be pointed at a single inventory row, and the pages pass the row the player chose. Selling, sending and listing on the market now take the item first and stop if it was already gone. Unequipping empties the slot only if it still holds the item, then gives it back. Equipping takes the item from the inventory, fills the slot only if it still holds what the page saw, and puts the item back if not.

## A9 / B6: gang vault, donations, mass payment

Vault payouts paid the member before taking the money from the vault, donations didn't check the member's balance again, and mass payment wrote the vault total back as an absolute number. Payouts now take from the vault first with a condition, donations take from the member first, and mass payment takes each member's share from the vault on its own. The capacity upgrade had the same pattern and got the same guard.

## A9 / A25 / B6: jail bail and founding a gang

Bail took the money with no condition and freed the prisoner even if someone else already had. It now takes the money only if it is still there, frees the prisoner only if they are still in jail, and gives the money back otherwise. Founding a gang now joins and pays in one statement that needs the money and no current gang; if that fails, the new gang row is removed again.

## A25 / B6: lucky boxes, monorail, polls, slot bets

Each of these checked the snapshot and then took money with no condition. Opening a lucky box now pays and counts the box in one statement that also holds the daily limit, and the "lost money" outcome can't go below zero. The monorail ticket is paid and the move made in one conditional statement. A vote is saved only if the player's voting record is still the one the page read, so a burst of votes counts once. A slot bet is settled only if the stake is still there.

## A13 / B18: slot machine payout

Three of a kind paid 25 times the bet and a pair paid twice the bet on top of the stake back, which returned about 107% of stakes. On our call we kept the table's shape (three of a kind, a pair, a loss) and lowered three of a kind to 14 times the bet returned, with a pair still returning 3 times. Over the 1,000 equally likely spins that is 10 × 14 + 270 × 3 = 950 for every 1,000 staked, a 95% return. The check works this out from the payouts in the page.

## A14 / B8: attack checks with a weapon

The location, same-gang, health and energy checks only ran on the first page of a fight, without a weapon, and the attack token wasn't tied to a target. A weapon link with any attack token started a fight with anyone. The token is now issued per target, and the checks run on every request: location and gang on every turn, health and energy when a fight starts. A fight whose target leaves the city ends.

## A22 / B11: attacklost.php

The page sent the "attacked you and lost" event, wrote the log and moved gang respect for anyone named in the link, without a fight. It now works only for the fight this session just lost against that player, only from the fight's own Continue button with its token, and the flag is used up on the first use.

## A21: jail, hospital and the cyber bank

Only explore.php refused players in jail or hospital, so the pages it links to could be opened directly. On our call, every page explore.php links to now refuses jailed or hospitalised players the same way: shops.php (and itembuy.php, which the shop's form posts to), itemmarket.php, cmarket.php, monorail.php, estate.php, bank.php, cyberbank.php, gangcentral.php, gangwars.php, fedjail.php, slotsmachine.php, roulette.php, lucky.php, userlist.php, stafflist.php, halloffame.php, stats.php, usersonline.php, crystaltemple.php, battletent.php and polling.php. The cyber bank also opens only in city 5, the city where the explore page shows it.

## A17 / B20: gang vice-president

The vice-president could reach the president-only actions by typing their address. Declaring war, surrendering, viewing or accepting surrenders and the mass mailer now check for the president, matching the menu.

## A15 / B12: player links without a token

These still acted on a plain link: jail bail and bust, opening a lucky box, monorail travel, the crystal temple refill, removing an item market listing, attacklost.php, deleting an event or a mail, and removing a contact. Each link the game shows now carries a token, the same way as the M11 pages, and a request without one does nothing and shows a link back. attacklost.php takes a POST from the fight's Continue button.

## Checking the fixes

We ran `dev/verify_sec2_economy.py` against the code with all of this group's fixes taken out, and 28 of its 30 steps failed. The other two are races (vault capacity upgrades and slot bets) that didn't land in that run; both failed in runs with only their own fix taken out. The race checks send the same request from several logins of one player at once and look at the totals afterwards, and the ones that depend on timing repeat a few rounds so a lucky ordering can't hide the hole.

## Upgrading

There are no database changes in this group. Copy the changed files over your game.
