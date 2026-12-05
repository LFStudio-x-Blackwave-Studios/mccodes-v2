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
$tresder = rand(100, 999);
$maxbet = $ir['level'] * 250;
$_GET['tresde'] =
        (isset($_GET['tresde']) && is_numeric($_GET['tresde']))
                ? abs(intval($_GET['tresde'])) : 0;
if (!isset($_SESSION['tresde']))
{
    $_SESSION['tresde'] = 0;
}
if (($_SESSION['tresde'] == $_GET['tresde']) || $_GET['tresde'] < 100)
{
    die(
            "Error, you cannot refresh or go back on the slots,
            	please use a side link to go somewhere else.<br />
			<a href='slotsmachine.php?tresde=$tresder'>&gt; Back</a>");
}
$_SESSION['tresde'] = $_GET['tresde'];
echo '<h3>Slots</h3>';
if (isset($_POST['bet']) && is_numeric($_POST['bet']))
{
    // A bet is a form post, so it carries the form's token
    if (!isset($_POST['verf']) || !is_string($_POST['verf'])
            || !verify_csrf_code('slots', $_POST['verf']))
    {
        die(
                "This bet has been blocked for your security.<br />
		<a href='slotsmachine.php?tresde=$tresder'>&gt; Back</a>");
    }
    $_POST['bet'] = abs((int) $_POST['bet']);
    if ($_POST['bet'] > $ir['money'])
    {
        die(
                "You are trying to bet more than you have.<br />
		<a href='slotsmachine.php?tresde=$tresder'>&gt; Back</a>");
    }
    elseif ($_POST['bet'] > $maxbet)
    {
        die(
                "You have gone over the max bet.<br />
		<a href='slotsmachine.php?tresde=$tresder'>&gt; Back</a>");
    }

    // Payouts (A13 / B18): three of a kind returns 14x the bet, a pair 3x, so over
    // the 1,000 equally likely spins the machine returns 10 x 14 + 270 x 3 = 950
    // bets for every 1,000 staked, about 95%.
    $slot[1] = rand(0, 9);
    $slot[2] = rand(0, 9);
    $slot[3] = rand(0, 9);
    if ($slot[1] == $slot[2] && $slot[2] == $slot[3])
    {
        $won = $_POST['bet'] * 14;
    }
    elseif ($slot[1] == $slot[2] || $slot[2] == $slot[3]
            || $slot[1] == $slot[3])
    {
        $won = $_POST['bet'] * 3;
    }
    else
    {
        $won = 0;
    }
    $gain = $won - $_POST['bet'];
    // Settle the bet only if the player still has the stake (A25 / B18)
    if ($gain != 0)
    {
        $db->query(
                "UPDATE `users`
        		 SET `money` = `money` + ({$gain})
        		 WHERE `userid` = $userid AND `money` >= {$_POST['bet']}");
        if ($db->affected_rows() < 1)
        {
            die(
                    "You are trying to bet more than you have.<br />
			<a href='slotsmachine.php?tresde=$tresder'>&gt; Back</a>");
        }
    }
    echo 'You place ' . money_formatter($_POST['bet'])
            . " into the slot and pull the pole.<br />
	You see the numbers: <b>$slot[1] $slot[2] $slot[3]</b><br />
	You bet " . money_formatter($_POST['bet']) . ' ';
    if ($slot[1] == $slot[2] && $slot[2] == $slot[3])
    {
        echo 'and won ' . money_formatter($won)
                . ' by lining up 3 numbers pocketing you '
                . money_formatter($gain) . ' extra.';
    }
    elseif ($slot[1] == $slot[2] || $slot[2] == $slot[3]
            || $slot[1] == $slot[3])
    {
        echo 'and won ' . money_formatter($won)
                . ' by lining up 2 numbers pocketing you '
                . money_formatter($gain) . ' extra.';
    }
    else
    {
        echo 'and lost it.';
    }
    $tresder = rand(100, 999);
    echo "<br />
    <form action='slotsmachine.php?tresde={$tresder}' method='post'>
    	<input type='hidden' name='bet' value='{$_POST['bet']}' />
    	" . request_csrf_html('slots') . "
    	<input type='submit' value='Another time, same bet.' />
    </form>
	&gt; <a href='slotsmachine.php?tresde=$tresder'>I'll continue, but I'm changing my bet.</a><br />
	&gt; <a href='explore.php'>Enough's enough, I'm off.</a>";
}
else
{
    echo 'Ready to try your luck? Play today!<br />
	The maximum bet for your level is ' . money_formatter($maxbet)
            . ".<br />
	<form action='slotsmachine.php?tresde={$tresder}' method='POST'>
		Bet: \$<input type='text' name='bet' value='5' /><br />
		" . request_csrf_html('slots') . "
		<input type='submit' value='Play!!' />
	</form>";
}

$h->endpage();
