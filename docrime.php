<?php
declare(strict_types=1);
/**
 * MCCodes v2 by Dabomstew & ColdBlooded
 * 
 * Repository: https://github.com/davemacaulay/mccodesv2
 * License: MIT License
 */

if (!isset($_GET['c']))
{
    $_GET['c'] = 0;
}
$_GET['c'] = abs((int) $_GET['c']);
$macropage = "docrime.php?c={$_GET['c']}";
global $db, $ir, $userid, $h;
$sucrate = 0;
require_once('globals.php');
require_once __DIR__ . '/lib/crime_formula.php';
if ($ir['jail'] > 0 || $ir['hospital'] > 0)
{
    die('This page cannot be accessed while in jail or hospital.');
}
if ($_GET['c'] <= 0)
{
    echo 'Invalid crime';
}
elseif (!isset($_GET['verf']) || !is_string($_GET['verf'])
        || !verify_csrf_code("docrime_{$_GET['c']}", $_GET['verf']))
{
    // A crime link the game didn't just give this player (M11): ask before doing it
    echo "This crime was blocked for your security.<br />
<a href='docrime.php?c={$_GET['c']}&amp;verf=" . request_csrf_code("docrime_{$_GET['c']}") . "'>Try Again</a><br />
<a href='criminal.php'>Crimes</a>";
}
else
{
    $q =
            $db->query(
                    "SELECT *
    				 FROM `crimes`
    				 WHERE `crimeID` = {$_GET['c']}
    				 LIMIT 1");
    if ($db->num_rows($q) == 0)
    {
        echo 'Invalid crime.';
        $h->endpage();
        exit;
    }
    $r = $db->fetch_row($q);
    $db->free_result($q);
    $brave_cost = max(0, (int)$r['crimeBRAVE']);
    if ($ir['brave'] < $brave_cost)
    {
        echo 'You do not have enough Brave to perform this crime.';
    }
    else
    {
        // Take the brave first, only if the player still has it (another tab may have spent it since
        // this page loaded), and change every balance relative to its current value
        if ($brave_cost > 0)
        {
            $db->query(
                    "UPDATE `users`
                     SET `brave` = `brave` - {$brave_cost}
                     WHERE `userid` = $userid AND `brave` >= {$brave_cost}");
            if ($db->affected_rows() < 1)
            {
                echo 'You do not have enough Brave to perform this crime.';
                $h->endpage();
                exit;
            }
        }
        // The formula is worked out as plain arithmetic, never run as code. One that doesn't
        // parse (saved before staff_crimes.php checked formulas) counts as 0% and is logged.
        $sucrate = crime_formula_rate((string)$r['crimePERCFORM'], $ir);
        if ($sucrate === null)
        {
            error_log("docrime.php: crime {$_GET['c']} has a success formula that is not plain arithmetic, or divides by zero; treated as 0%. Fix it in Staff, Crimes.");
            $sucrate = 0;
        }
        print $r['crimeITEXT'];
        if (rand(1, 100) <= $sucrate)
        {
            print
                    str_replace('{money}', $r['crimeSUCCESSMUNY'],
                            $r['crimeSTEXT']);
            $gain_money = (int)$r['crimeSUCCESSMUNY'];
            $gain_crystals = (int)$r['crimeSUCCESSCRYS'];
            $gain_exp = (int) ($r['crimeSUCCESSMUNY'] / 8);
            $gain_crimexp = (int)$r['crimeXP'];
            $db->query(
                    "UPDATE `users`
                    SET `money` = `money` + {$gain_money},
                    `crystals` = `crystals` + {$gain_crystals},
                    `exp` = `exp` + {$gain_exp},
                    `crimexp` = `crimexp` + {$gain_crimexp}
                    WHERE `userid` = $userid");
            if ($r['crimeSUCCESSITEM'])
            {
                item_add($userid, (int) $r['crimeSUCCESSITEM'], 1);
            }
        } elseif (rand(1, 2) == 1) {
            print $r['crimeFTEXT'];
        } else {
            print $r['crimeJTEXT'];
            $db->query(
                "UPDATE `users`
                        SET `jail` = '{$r['crimeJAILTIME']}',
                        `jail_reason` = '" . $db->escape((string)$r['crimeJREASON']) . "'
                        WHERE `userid` = $userid");
        }

        echo "<br /><a href='docrime.php?c={$_GET['c']}&amp;verf=" . request_csrf_code("docrime_{$_GET['c']}") . "'>Try Again</a><br />
<a href='criminal.php'>Crimes</a>";
    }
}

$h->endpage();
