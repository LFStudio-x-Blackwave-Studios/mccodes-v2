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
                ? abs(intval($_GET['ID'])) : '';
if (!$_GET['ID'])
{
    echo 'Invalid use of file';
}
elseif (!isset($_GET['verf']) || !is_string($_GET['verf'])
        || !verify_csrf_code("itemuse_{$_GET['ID']}", $_GET['verf']))
{
    echo 'This action has been blocked for your security.<br />&gt; <a href="inventory.php">Back to your inventory</a>';
}
else
{
    $i =
            $db->query(
                    "SELECT `effect1`, `effect2`, `effect3`,
                     `effect1_on`, `effect2_on`, `effect3_on`,
                     `itmname`, `inv_itemid`
                     FROM `inventory` AS `iv`
                     INNER JOIN `items` AS `i`
                     ON `iv`.`inv_itemid` = `i`.`itmid`
                     WHERE `iv`.`inv_id` = {$_GET['ID']}
                     AND `iv`.`inv_userid` = $userid");
    if ($db->num_rows($i) == 0)
    {
        $db->free_result($i);
        echo 'Invalid item ID';
    }
    else
    {
        $r = $db->fetch_row($i);
        $db->free_result($i);
        if (!$r['effect1_on'] && !$r['effect2_on'] && !$r['effect3_on'])
        {
            echo 'Sorry, this item cannot be used as it has no effect.';
            $h->endpage();
            exit;
        }
        // Use up the item first, then apply its effects as changes to the current
        // values, so a request running at the same time can't be undone (A6)
        if (!item_remove($userid, (int) $r['inv_itemid'], 1, (int) $_GET['ID']))
        {
            echo 'Invalid item ID';
            $h->endpage();
            exit;
        }
        for ($enum = 1; $enum <= 3; $enum++)
        {
            if ($r["effect{$enum}_on"])
            {
                $einfo = unserialize($r["effect{$enum}"]);
                if ($einfo['inc_type'] == 'percent')
                {
                    if (in_array($einfo['stat'],
                            ['energy', 'will', 'brave', 'hp']))
                    {
                        $inc =
                                round(
                                        $ir['max' . $einfo['stat']] / 100
                                                * $einfo['inc_amount']);
                    }
                    else
                    {
                        $inc =
                                round(
                                        $ir[$einfo['stat']] / 100
                                                * $einfo['inc_amount']);
                    }
                }
                else
                {
                    $inc = $einfo['inc_amount'];
                }
                $inc = (float) $inc;
                $col = "`{$einfo['stat']}`";
                if ($einfo['dir'] == 'pos')
                {
                    if (in_array($einfo['stat'],
                            ['energy', 'will', 'brave', 'hp']))
                    {
                        $set_sql = "{$col} = LEAST({$col} + {$inc}, `max{$einfo['stat']}`)";
                    }
                    else
                    {
                        $set_sql = "{$col} = {$col} + {$inc}";
                    }
                }
                else
                {
                    $set_sql = "{$col} = IF({$col} > {$inc}, {$col} - {$inc}, 0)";
                }
                if (in_array($einfo['stat'],
                        ['strength', 'agility', 'guard', 'labour', 'IQ']))
                {
                    $db->query(
                            "UPDATE `userstats`
                             SET {$set_sql}
                             WHERE `userid` = {$userid}");
                }
                else
                {
                    $db->query(
                            "UPDATE `users`
                             SET {$set_sql}
                             WHERE `userid` = {$userid}");
                }
            }
        }
        echo $r['itmname'] . ' used successfully!';
    }
}
$h->endpage();
