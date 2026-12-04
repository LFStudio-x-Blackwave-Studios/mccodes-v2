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
// gangcentral.php links here and explore.php links there, so the same rule applies:
// not while in jail or hospital (A21)
if ($ir['jail'] > 0 || $ir['hospital'] > 0)
{
    echo 'This page cannot be accessed while in jail or hospital.';
    $h->endpage();
    exit;
}
$cg_price = 500000;
if ($ir['money'] < $cg_price)
{
    echo "You don't have enough money. You need " . money_formatter($cg_price)
            . '.';
    $h->endpage();
    exit;
}
if ($ir['gang'])
{
    echo "You're already in a gang!";
    $h->endpage();
    exit;
}
if (isset($_POST['submit']) && isset($_POST['desc'])
        && !empty($_POST['name']))
{
    if (!isset($_POST['verf'])
            || !verify_csrf_code('creategang', stripslashes($_POST['verf'])))
    {
        echo '<h3>Error</h3><hr />
    This transaction has been blocked for your security.<br />
    Please create your gang quickly after you open the form - do not leave it open in tabs.<br />
    &gt; <a href="creategang.php">Try Again</a>';
        $h->endpage();
        exit;
    }
    $name =
            $db->escape(
                    htmlentities(stripslashes($_POST['name']), ENT_QUOTES,
                            'ISO-8859-1'));
    $desc =
            $db->escape(
                    htmlentities(stripslashes($_POST['desc']), ENT_QUOTES,
                            'ISO-8859-1'));
    $db->query(
            "INSERT INTO `gangs`
                    (`gangNAME`, `gangDESC`, `gangRESPECT`, `gangPRESIDENT`, `gangVICEPRES`, `gangCAPACITY`, `gangAMENT`)
                     VALUES('$name', '$desc', 100, $userid, $userid, 5, '')");
    $i = $db->insert_id();
    // Join and pay in one statement, only if the player still has the money and no
    // gang; otherwise take the new gang away again (A9 / A25 / B6)
    $db->query(
            "UPDATE `users` SET `gang` = $i, `money` = `money` - {$cg_price}
             WHERE `userid` = $userid AND `gang` = 0 AND `money` >= {$cg_price}");
    if ($db->affected_rows() < 1)
    {
        $db->query("DELETE FROM `gangs` WHERE `gangID` = $i");
        echo "You either don't have enough money or are already in a gang.";
        $h->endpage();
        exit;
    }
    echo 'Gang created!';
}
else
{
    $code = request_csrf_code('creategang');
    echo "<h3> Create A Gang </h3>
    <form action='creategang.php' method='post'>
    <input type='hidden' name='submit' value='1' />
    Name:<input type='text' name='name' /><br />
    Description:<br />
    <textarea name='desc' cols='40' rows='7'></textarea>
    <br />
    <input type='hidden' name='verf' value='{$code}' />
    <input type='submit' value='Create Gang for " . money_formatter($cg_price)
            . "' />
    </form>";
}
$h->endpage();
