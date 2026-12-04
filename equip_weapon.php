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
$_GET['ID'] =
        (isset($_GET['ID']) && is_numeric($_GET['ID']))
                ? abs((int) $_GET['ID']) : 0;
$id =
        $db->query(
                "SELECT `weapon`, `itmid`, `itmname`
                FROM `inventory` AS `iv`
                LEFT JOIN `items` AS `it`
                ON `iv`.`inv_itemid` = `it`.`itmid`
                WHERE `iv`.`inv_id` = {$_GET['ID']}
                AND `iv`.`inv_userid` = $userid
        		LIMIT 1");
if ($db->num_rows($id) == 0)
{
    $db->free_result($id);
    echo 'Invalid item ID';
    $h->endpage();
    exit;
}
else
{
    $r = $db->fetch_row($id);
    $db->free_result($id);
}
if (!$r['weapon'])
{
    echo 'This item cannot be equipped to this slot.';
    $h->endpage();
    exit;
}
if (isset($_POST['type']))
{
    if (!isset($_POST['verf']) || !is_string($_POST['verf'])
            || !verify_csrf_code('equip_weapon_' . $_GET['ID'], $_POST['verf']))
    {
        echo "This action has been blocked for your security.<br />
&gt; <a href='equip_weapon.php?ID={$_GET['ID']}'>Try again</a>";
        $h->endpage();
        exit;
    }
    if (!in_array($_POST['type'], ['equip_primary', 'equip_secondary'],
            true))
    {
        echo 'This slot ID is not valid.';
        $h->endpage();
        exit;
    }
    // Take the item from the inventory first, then fill the slot only if it still
    // holds what this request saw, and only then return the old item (A8 / B7)
    $old = (int) $ir[$_POST['type']];
    if ($old != $r['itmid'])
    {
        if (!item_remove($userid, (int) $r['itmid'], 1, (int) $_GET['ID']))
        {
            echo 'You no longer have this item.';
            $h->endpage();
            exit;
        }
        $db->query(
                "UPDATE `users`
                SET `{$_POST['type']}` = {$r['itmid']}
                WHERE `userid` = {$userid} AND `{$_POST['type']}` = {$old}");
        if ($db->affected_rows() < 1)
        {
            item_add($userid, (int) $r['itmid'], 1);
            echo 'Your equipment changed while you were doing this. Please try again.';
            $h->endpage();
            exit;
        }
        if ($old > 0)
        {
            item_add($userid, $old, 1);
        }
    }
    echo "Item {$r['itmname']} equipped successfully.";
}
else
{
    echo "<h3>Equip Weapon</h3><hr />
<form action='equip_weapon.php?ID={$_GET['ID']}' method='post'>
" . request_csrf_html('equip_weapon_' . $_GET['ID']) . "
Please choose the slot to equip {$r['itmname']} to,
 if there is already a weapon in that slot,
 it will be removed back to your inventory.<br />
<input type='radio' name='type' value='equip_primary' checked='checked' />
	Primary<br />
<input type='radio' name='type' value='equip_secondary' />
	Secondary<br />
<input type='submit' value='Equip Weapon' />
</form>";
}
$h->endpage();
