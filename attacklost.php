<?php
declare(strict_types=1);
/**
 * MCCodes v2 by Dabomstew & ColdBlooded
 * 
 * Repository: https://github.com/davemacaulay/mccodesv2
 * License: MIT License
 */

$atkpage = 1;
global $db, $ir, $userid, $h;
require_once('globals.php');

$_GET['ID'] =
        (isset($_GET['ID']) && is_numeric($_GET['ID']))
                ? abs((int) $_GET['ID']) : 0;
// Only for a fight this session has just lost against this player, posted from the
// fight's own Continue button with its token (A22 / B11). The flag is used up here.
$lost_to = (!empty($_SESSION['attacklost']) && isset($_SESSION['attacklost_id']))
        ? (int) $_SESSION['attacklost_id'] : 0;
if (!$_GET['ID'] || $lost_to !== $_GET['ID'])
{
    echo 'There is no lost fight to finish here.<br />&gt; <a href="index.php">Go Home</a>';
    $h->endpage();
    exit;
}
if ($_SERVER['REQUEST_METHOD'] !== 'POST'
        || !isset($_POST['verf']) || !is_string($_POST['verf'])
        || !verify_csrf_code('attacklost_' . $_GET['ID'], $_POST['verf']))
{
    echo "That link has expired.<br />
    <form action='attacklost.php?ID={$_GET['ID']}' method='post'>"
            . request_csrf_html('attacklost_' . $_GET['ID'])
            . "<input type='submit' value='Continue' /></form>";
    $h->endpage();
    exit;
}
$_SESSION['attacking'] = 0;
$_SESSION['attacklost'] = 0;
unset($_SESSION['attacklost_id']);
$od =
        $db->query(
                "SELECT `userid`, `username`, `level`, `gang` FROM `users` WHERE `userid` = {$_GET['ID']}");
if ($db->num_rows($od) > 0)
{
    $r = $db->fetch_row($od);
    $db->free_result($od);
    echo "You lost to {$r['username']}";
    $expgain = abs(($ir['level'] - $r['level']) ^ 3);
    $expgainp = $expgain / $ir['exp_needed'] * 100;
    echo " and lost $expgainp% EXP!";
    // Take the EXP from what the player has now, not from what this page read at its
    // start, so EXP gained meanwhile (a crime in another tab) isn't lost. Never below 0.
    $db->query(
            "UPDATE `users` SET `exp` = GREATEST(`exp` - {$expgain}, 0), `attacking` = 0 WHERE `userid` = $userid");
    event_add($r['userid'],
        "<a href='viewuser.php?u=$userid'>{$ir['username']}</a> attacked you and lost.");
    $atklog = $db->escape($_SESSION['attacklog'] ?? '');
    $db->query(
            "INSERT INTO `attacklogs` VALUES(NULL, $userid, {$_GET['ID']},
                    'lost', " . time() . ", 0, '$atklog')");
    if ($ir['gang'] > 0 && $r['gang'] > 0)
    {
        $warq =
                $db->query(
                        "SELECT * FROM `gangwars`
                            WHERE (`warDECLARER` = {$ir['gang']} AND `warDECLARED` = {$r['gang']})
                            OR (`warDECLARED` = {$ir['gang']} AND `warDECLARER` = {$r['gang']})");
        if ($db->num_rows($warq) > 0)
        {
            $war = $db->fetch_row($warq);
            $db->query(
                    "UPDATE `gangs` SET `gangRESPECT` = `gangRESPECT` + 1 WHERE `gangID` = {$r['gang']}");
            $db->query(
                    "UPDATE `gangs` SET `gangRESPECT` = `gangRESPECT` - 1 WHERE `gangID` = {$ir['gang']}");
            echo '<br />You lost 1 respect for your gang!';
        }
        $db->free_result($warq);
    }
}
else
{
    $db->free_result($od);
    echo 'You lost to Mr. Non-existent! =O';
}
$h->endpage();
