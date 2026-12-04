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
// explore.php links here, so the same rule applies: not while in jail or hospital (A21)
if ($ir['jail'] > 0 || $ir['hospital'] > 0)
{
    echo 'This page cannot be accessed while in jail or hospital.';
    $h->endpage();
    exit;
}
$mpq =
        $db->query(
                "SELECT *
				 FROM `houses`
				 WHERE `hWILL` = {$ir['maxwill']}
				 LIMIT 1");
$mp = $db->fetch_row($mpq);
$db->free_result($mpq);
// Buying and selling are links, so they carry a token (M11)
if ((isset($_GET['property']) || isset($_GET['sellhouse']))
        && (!isset($_GET['verf']) || !is_string($_GET['verf'])
            || !verify_csrf_code('estate', $_GET['verf'])))
{
    echo "This action has been blocked for your security.<br />
&gt; <a href='estate.php'>Back to the Estate Agent</a>";
    $h->endpage();
    exit;
}
if (isset($_GET['property']) && is_numeric($_GET['property']))
{
    $_GET['property'] = abs((int) $_GET['property']);
    $npq =
            $db->query(
                    "SELECT `hWILL`, `hPRICE`, `hNAME`
    				 FROM `houses`
    				 WHERE `hID` = {$_GET['property']}");
    if ($db->num_rows($npq) == 0)
    {
        $db->free_result($npq);
        echo "That house doesn't exist.";
        $h->endpage();
        exit;
    }
    $np = $db->fetch_row($npq);
    $db->free_result($npq);
    if ($np['hWILL'] < $mp['hWILL'])
    {
        echo 'You cannot go backwards in houses!';
    }
    elseif ($np['hPRICE'] > $ir['money'])
    {
        echo "You do not have enough money to buy the {$np['hNAME']}.";
    }
    else
    {
        $db->query(
                "UPDATE `users`
                 SET `money` = `money` - {$np['hPRICE']},
                 `will` = 0, `maxwill` = {$np['hWILL']}
                 WHERE `userid` = $userid AND `money` >= {$np['hPRICE']}
                 AND `maxwill` = {$ir['maxwill']}");
        if ($db->affected_rows() < 1)
        {
            echo "You do not have enough money to buy the {$np['hNAME']}.";
            $h->endpage();
            exit;
        }
        echo "Congrats, you bought the {$np['hNAME']} for "
                . money_formatter($np['hPRICE']) . '!';
    }
}
elseif (isset($_GET['sellhouse']))
{
    if ($ir['maxwill'] == 100)
    {
        echo 'You already live in the lowest property!';
    }
    else
    {
        // Only sells once, even if two requests arrive together
        $db->query(
                "UPDATE `users`
                SET `money` = `money` + {$mp['hPRICE']},
                `will` = 0, `maxwill` = 100
                WHERE `userid` = $userid AND `maxwill` = {$ir['maxwill']}");
        if ($db->affected_rows() < 1)
        {
            echo 'You already live in the lowest property!';
            $h->endpage();
            exit;
        }
        echo "You sold your {$mp['hNAME']} and went back to your shed.";
    }
}
else
{
    echo "Your current property: <b>{$mp['hNAME']}</b><br />
The houses you can buy are listed below. Click a house to buy it.<br />";
    $estate_code = request_csrf_code('estate');
    if ($ir['maxwill'] > 100)
    {
        echo "<a href='estate.php?sellhouse&amp;verf={$estate_code}'>Sell Your House</a><br />";
    }
    $hq =
            $db->query(
                    "SELECT *
                     FROM `houses`
                     WHERE `hWILL` > {$ir['maxwill']}
                     ORDER BY `hWILL` ASC");
    while ($r = $db->fetch_row($hq))
    {
        echo "<a href='estate.php?property={$r['hID']}&amp;verf={$estate_code}'>{$r['hNAME']}</a>"
                . '&nbsp;&nbsp - Cost: ' . money_formatter($r['hPRICE'])
                . "&nbsp;&nbsp - Will Bar: {$r['hWILL']}<br />";
    }
    $db->free_result($hq);
}
$h->endpage();
