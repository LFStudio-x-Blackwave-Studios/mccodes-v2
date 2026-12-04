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
if ($ir['energy'] < 10)
{
    echo 'Sorry, it costs 10 energy to bust someone. '
            . "You only have {$ir['energy']} energy. " . 'Come back later.';
    $h->endpage();
    exit;
}
if ($ir['jail'])
{
    echo 'You cannot bust out people while in jail.';
    $h->endpage();
    exit;
}
$_GET['ID'] =
        (isset($_GET['ID']) && is_numeric($_GET['ID']))
                ? abs(intval($_GET['ID'])) : 0;
// The jail's links carry a token (A15 / B12)
if (!isset($_GET['verf']) || !is_string($_GET['verf'])
        || !verify_csrf_code("jailbust_{$_GET['ID']}", $_GET['verf']))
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
$mult = $r['level'] * $r['level'];
$chance = min(($ir['crimexp'] / $mult) * 50 + 1, 95);
// The 10 energy is taken first, and only if it is still there
$db->query(
        "UPDATE `users`
         SET `energy` = `energy` - 10
         WHERE `userid` = $userid AND `energy` >= 10");
if ($db->affected_rows() < 1)
{
    echo 'Sorry, it costs 10 energy to bust someone. Come back later.';
    $h->endpage();
    exit;
}
if (rand(1, 100) < $chance)
{
    $gain = $r['level'] * 5;
    $db->query(
            "UPDATE `users`
    		 SET `jail` = 0
    		 WHERE `userid` = {$r['userid']} AND `jail` > 0");
    if ($db->affected_rows() < 1)
    {
        echo 'That user is not in jail!';
        $h->endpage();
        exit;
    }
    echo "You successfully busted {$r['username']} out of jail.<br />
  	&gt; <a href='jail.php'>Back</a>";
    $db->query(
            "UPDATE `users`
    		 SET `crimexp` = `crimexp` + {$gain}
    		 WHERE `userid` = $userid");
    event_add($r['userid'],
        "<a href='viewuser.php?u={$ir['userid']}'>{$ir['username']}</a> busted you out of jail.");
}
else
{
    echo "While trying to bust out your friend, a guard spotted you and dragged you into jail yourself. Unlucky!<br />
  	&gt; <a href='jail.php'>Back</a>";
    $time = min($mult, 100);
    $jail_reason = $db->escape("Caught trying to bust out {$r['username']}");
    $db->query(
            "UPDATE `users`
             SET `jail` = $time, `jail_reason` = '{$jail_reason}'
             WHERE `userid` = $userid");
    event_add($r['userid'],
        "<a href='viewuser.php?u={$ir['userid']}'>{$ir['username']}</a> was caught trying to bust you out of jail.");
}
$h->endpage();
