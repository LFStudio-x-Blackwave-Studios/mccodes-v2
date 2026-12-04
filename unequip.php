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
if (!isset($_GET['type'])
        || !in_array($_GET['type'],
                ['equip_primary', 'equip_secondary', 'equip_armor'],
                true))
{
    echo 'This slot ID is not valid.';
    $h->endpage();
    exit;
}
if (!isset($_GET['verf']) || !is_string($_GET['verf'])
        || !verify_csrf_code("unequip_{$_GET['type']}", $_GET['verf']))
{
    echo 'This action has been blocked for your security.<br />&gt; <a href="inventory.php">Back to your inventory</a>';
    $h->endpage();
    exit;
}
// Empty the slot first, and only if it still holds the item this request saw;
// the item goes back to the inventory only if that worked (A8 / B7)
$item = (int) $ir[$_GET['type']];
if ($item > 0)
{
    $db->query(
            "UPDATE `users`
            SET `{$_GET['type']}` = 0
            WHERE `userid` = {$ir['userid']} AND `{$_GET['type']}` = {$item}");
}
if ($item == 0 || $db->affected_rows() < 1)
{
    echo 'You do not have anything equipped in this slot.';
    $h->endpage();
    exit;
}
item_add($userid, $item, 1);
$names =
        ['equip_primary' => 'Primary Weapon',
                'equip_secondary' => 'Secondary Weapon',
                'equip_armor' => 'Armor'];
echo 'The item in your ' . $names[$_GET['type']]
        . ' slot was successfully unequipped.';
$h->endpage();
