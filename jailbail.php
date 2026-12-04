<?php
declare(strict_types=1);
/**
 * MCCodes v2 by Dabomstew & ColdBlooded
 * 
 * Repository: https://github.com/davemacaulay/mccodesv2
 * License: MIT License
 */

global $db, $ir, $userid, $h;
require_once('globals.php');

if ($ir['jail'])
{
    echo 'You cannot bail out people while in jail.';
    $h->endpage();
    exit;
}
$_GET['ID'] =
        (isset($_GET['ID']) && is_numeric($_GET['ID']))
                ? abs(intval($_GET['ID'])) : 0;
// The jail's links carry a token (A15 / B12)
if (!isset($_GET['verf']) || !is_string($_GET['verf'])
        || !verify_csrf_code("jailbail_{$_GET['ID']}", $_GET['verf']))
{
    echo 'This action has been blocked for your security.<br />
    &gt; <a href="jail.php">Back to the jail</a>';
    $h->endpage();
    exit;
}
$jail_q =
        $db->query(
                "SELECT `userid`, `jail`, `level`, `username`
				 FROM `users`
				 WHERE `userid` = {$_GET['ID']}");
if ($db->num_rows($jail_q) == 0)
{
    $db->free_result($jail_q);
    echo 'Invalid user';
    $h->endpage();
    exit;
}
$r = $db->fetch_row($jail_q);
$db->free_result($jail_q);
if (!$r['jail'])
{
    echo 'That user is not in jail!';
    $h->endpage();
    exit;
}
$cost = $r['level'] * 2000;
$cf = money_formatter($cost);
if ($ir['money'] < $cost)
{
    echo "Sorry, you do not have enough money to bail out {$r['username']}."
            . " You need {$cf}.";
    $h->endpage();
    exit;
}

// Take the money only if it is still there, then free the prisoner only if they
// are still in jail, and give the money back if someone else freed them first (A9 / A25 / B6)
$db->query(
        "UPDATE `users`
		 SET `money` = `money` - {$cost}
		 WHERE `userid` = $userid AND `money` >= {$cost}");
if ($db->affected_rows() < 1)
{
    echo "Sorry, you do not have enough money to bail out {$r['username']}."
            . " You need {$cf}.";
    $h->endpage();
    exit;
}
$db->query(
        "UPDATE `users`
		 SET `jail` = 0
		 WHERE `userid` = {$r['userid']} AND `jail` > 0");
if ($db->affected_rows() < 1)
{
    $db->query(
            "UPDATE `users`
    		 SET `money` = `money` + {$cost}
    		 WHERE `userid` = $userid");
    echo 'That user is not in jail!';
    $h->endpage();
    exit;
}
echo "You successfully bailed {$r['username']} out of jail for $cf.<br />
  &gt; <a href='jail.php'>Back</a>";
event_add($r['userid'],
    "<a href='viewuser.php?u={$ir['userid']}'>{$ir['username']}</a> bailed you out of jail.");
$h->endpage();
