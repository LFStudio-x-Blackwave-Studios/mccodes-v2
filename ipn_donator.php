<?php
declare(strict_types=1);
/**
 * MCCodes v2 by Dabomstew & ColdBlooded
 *
 * Repository: https://github.com/davemacaulay/mccodesv2
 * License: MIT License
 */

global $db, $set;
require_once('globals_nonauth.php');
require_once('lib/paypal_ipn.php');

// Post the notification back to PayPal over HTTPS; only a VERIFIED answer counts
if (!paypal_ipn_verify((string) file_get_contents('php://input')))
{
    die('');
}

// assign posted variables to local variables
$item_name = (string) ($_POST['item_name'] ?? '');
$payment_status = (string) ($_POST['payment_status'] ?? '');
$payment_amount = (string) ($_POST['mc_gross'] ?? '');
$payment_currency = (string) ($_POST['mc_currency'] ?? '');
$txn_id = (string) ($_POST['txn_id'] ?? '');
$receiver_email = (string) ($_POST['receiver_email'] ?? '');

$txn_db = $db->escape(stripslashes($txn_id));
// check the payment_status is Completed
if ($payment_status != 'Completed' || $txn_id === '') {
    die('');
}
// check that txn_id has not been previously processed (in either IPN table)
$dp_check =
    $db->query(
        "SELECT (SELECT COUNT(`dpID`) FROM `dps_accepted` WHERE `dpTXN` = '{$txn_db}')
              + (SELECT COUNT(`dpID`) FROM `willps_accepted` WHERE `dpTXN` = '{$txn_db}')");
if ($db->fetch_single($dp_check) > 0) {
    $db->free_result($dp_check);
    die('');
}
$db->free_result($dp_check);
// check that receiver_email is your Primary PayPal email
if ($receiver_email != $set['paypal']) {
    die('');
}
// check that payment_currency is USD, the currency donator.php and willpotion.php charge in
if ($payment_currency != 'USD') {
    die('');
}
// parse for pack
$packr = explode('|', $item_name);
if (count($packr) < 4
    || str_replace('www.', '', $packr[0])
    != str_replace('www.', '', determine_game_urlbase())) {
    die('');
}
if ($packr[1] != 'DP') {
    die('');
}
// pack => [price, money, crystals, IQ, donator days, type] (matches donator.php)
$packs = [
    1 => ['3.00', 5000, 50, 50, 30, 'standard'],
    2 => ['3.00', 0, 100, 0, 30, 'crystals'],
    3 => ['3.00', 0, 0, 120, 30, 'iq'],
    4 => ['5.00', 15000, 75, 80, 55, 'fivedollars'],
    5 => ['10.00', 35000, 160, 180, 115, 'tendollars'],
];
$pack = (int) $packr[2];
if ((string) $pack !== $packr[2] || !isset($packs[$pack])) {
    die('');
}
[$price, $money, $crystals, $iq, $d, $t] = $packs[$pack];
if ($payment_amount != $price) {
    die('');
}
// grab IDs
$buyer = abs((int)$packr[3]);
$for   = $buyer;

// Record the transaction first, then credit it. The unique key on dpTXN lets only one
// request record a txn, so a repeated or simultaneous notification credits nothing.
// The tables ship as MyISAM, where the transaction has no effect; on InnoDB it makes
// the record and the credit one unit.
$recorded = false;
$db->query('START TRANSACTION');
try {
    $db->query(
        "INSERT IGNORE INTO `dps_accepted` (`dpBUYER`, `dpFOR`, `dpTYPE`, `dpTIME`, `dpTXN`)
             VALUES({$buyer}, {$for}, '$t', " . time() . ", '$txn_db')");
    if ($db->affected_rows() < 1) {
        $db->query('ROLLBACK');
        die('');
    }
    $recorded = true;
    // all seems to be in order, credit it.
    $db->query(
        "UPDATE `users` AS `u`
             LEFT JOIN `userstats` AS `us`
             ON `u`.`userid` = `us`.`userid`
             SET `u`.`money` = `u`.`money` + {$money},
             `u`.`crystals` = `u`.`crystals` + {$crystals},
             `us`.`IQ` = `us`.`IQ` + {$iq},
             `u`.`donatordays` = `u`.`donatordays` + {$d}
             WHERE `u`.`userid` = {$for}");
    event_add($for,
        "Your \${$payment_amount} Pack {$pack} Donator Pack has been successfully credited to you.");
    $db->query('COMMIT');
} catch (Throwable $e) {
    $db->query('ROLLBACK');
    // MyISAM ignores ROLLBACK: take back the record this request made, so PayPal's
    // retry of the same notification can still credit it
    if ($recorded) {
        try {
            $db->query("DELETE FROM `dps_accepted` WHERE `dpTXN` = '{$txn_db}'");
        } catch (Throwable $ignored) {
        }
    }
    error_log('IPN credit failed for txn ' . $txn_id . ': ' . $e->getMessage());
    throw $e;
}
