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
echo '<h3>Lucky Boxes</h3><hr />';
$box_cost = 1000;
$bc_format = money_formatter($box_cost);
$lucky_code = request_csrf_code('lucky');
if (isset($_GET['open']) && $_GET['open'])
{
    // Opening a box is a link, so it carries a token (A15 / B12)
    if (!isset($_GET['verf']) || !is_string($_GET['verf'])
            || !verify_csrf_code('lucky', $_GET['verf']))
    {
        echo "This action has been blocked for your security.<br />
        &gt; <a href='lucky.php'>Back</a>";
        $h->endpage();
        exit;
    }
    if ($ir['boxes_opened'] >= 5)
    {
        die(
        'Sorry, you have already opened 5 boxes today. Come back tomorrow.');
    }
    if ($ir['money'] < $box_cost)
    {
        die(
                "Sorry, it costs {$bc_format} to open a box. Come back when you have enough.");
    }
    $num = rand(1, 5);
    // Pay and count the box in one statement, only while under the daily cap (A25 / B6)
    $db->query(
            "UPDATE `users`
             SET `boxes_opened` = `boxes_opened` + 1,
             `money` = `money` - {$box_cost}
             WHERE `userid` = $userid AND `money` >= {$box_cost}
             AND `boxes_opened` < 5");
    if ($db->affected_rows() < 1)
    {
        die('Sorry, you have either opened all your boxes for today or cannot pay for one.');
    }
    $ir['money'] -= 1000;
    switch ($num)
    {
    case 1:
        $tokens = rand(1, 5);
        echo "First outcome here (gained {$tokens} crystals)";
        $db->query(
                "UPDATE `users`
                 SET `crystals` = `crystals` + {$tokens}
                 WHERE `userid` = {$userid}");
        break;
    case 2:
        $money = rand(330, 3300);
        echo 'Second outcome here (gained ' . money_formatter($money) . ')';
        $db->query(
                "UPDATE `users`
                 SET `money` = `money` + {$money}
                 WHERE `userid` = {$userid}");
        break;
    case 3:
        $stole = min(rand((int)($ir['money'] / 10), (int)($ir['money'] / 5)), 5000);
        echo 'Third outcome here (lost ' . money_formatter($stole) . ')';
        $db->query(
                "UPDATE `users`
                 SET `money` = IF(`money` > {$stole}, `money` - {$stole}, 0)
                 WHERE `userid` = {$userid}");
        break;
    case 4:
        echo 'Fourth outcome here (nothing)';
        break;
    case 5:
        echo 'Fifth outcome here (nothing)';
        break;
    }
    echo "<hr />
	<a href='lucky.php?open=1&amp;verf={$lucky_code}'>Open Another</a><br />
	<a href='explore.php'>Back to Town</a>";
}
else
{
    echo "A man comes up to you and whispers, \"I have magical boxes, I let you open one for {$bc_format}. You can open a maximum of 5 a day. Deal or no deal?<hr />
	<a href='lucky.php?open=1&amp;verf={$lucky_code}'>Okay, open one.</a><br />
	<a href='explore.php'>No thanks.</a>";
}
$h->endpage();
