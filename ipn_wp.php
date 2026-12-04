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
$wp_check =
    $db->query(
        "SELECT (SELECT COUNT(`dpID`) FROM `willps_accepted` WHERE `dpTXN` = '{$txn_db}')
              + (SELECT COUNT(`dpID`) FROM `dps_accepted` WHERE `dpTXN` = '{$txn_db}')");
if ($db->fetch_single($wp_check) > 0) {
    $db->free_result($wp_check);
    die('');
}
$db->free_result($wp_check);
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
if ($packr[1] != 'WP') {
    die('');
}
$pack = $packr[2];
if ($pack != 1 and $pack != 5) {
    die('');
}
if (($pack == 1) && $payment_amount != '1.00') {
    die('');
}
if ($pack == 5 && $payment_amount != '4.50') {
    die('');
}
// grab IDs
$buyer = abs((int)$packr[3]);
$for   = $buyer;
$qty   = ($pack == 5) ? 5 : 1;

// No will potion item is set up (willp_item is 0), so there is nothing to give.
// Credit nothing and leave the txn unclaimed, but log it with the txn id so staff
// can credit the buyer by hand once the item is set.
if ((int) $set['willp_item'] <= 0) {
    $note = "Will potion payment not credited, willp_item is not set: txn {$txn_id}, "
        . "{$payment_amount} {$payment_currency}, pack {$qty} for user {$for}";
    error_log($note);
    $e_note = $db->escape(substr($note, 0, 255));
    $e_ip = $db->escape(substr((string) $_SERVER['REMOTE_ADDR'], 0, 15));
    $db->query(
        "INSERT INTO `stafflog` (`user`, `time`, `action`, `ip`)
             VALUES({$for}, " . time() . ", '{$e_note}', '{$e_ip}')");
    event_add($for,
        "Your {$payment_amount} {$payment_currency} will potion payment (txn " . htmlentities($txn_id, ENT_QUOTES, 'ISO-8859-1')
        . ") could not be credited yet. Staff have been told; please contact an admin.");
    die('');
}

// Record the transaction first, then credit it. The unique key on dpTXN lets only one
// request record a txn, so a repeated or simultaneous notification credits nothing.
// The tables ship as MyISAM, where the transaction has no effect; on InnoDB it makes
// the record and the credit one unit.
$recorded = false;
$db->query('START TRANSACTION');
try {
    $db->query(
        "INSERT IGNORE INTO `willps_accepted` (`dpBUYER`, `dpFOR`, `dpAMNT`, `dpTIME`, `dpTXN`)
             VALUES({$buyer}, {$for}, '{$qty}', " . time() . ", '$txn_db')");
    if ($db->affected_rows() < 1) {
        $db->query('ROLLBACK');
        die('');
    }
    $recorded = true;
    // all seems to be in order, credit it.
    item_add($for, (int) $set['willp_item'], $qty);
    event_add($for,
        "Your \${$payment_amount} worth of Will Potions ($qty) has been successfully credited.");
    $db->query('COMMIT');
} catch (Throwable $e) {
    $db->query('ROLLBACK');
    // MyISAM ignores ROLLBACK: take back the record this request made, so PayPal's
    // retry of the same notification can still credit it
    if ($recorded) {
        try {
            $db->query("DELETE FROM `willps_accepted` WHERE `dpTXN` = '{$txn_db}'");
        } catch (Throwable $ignored) {
        }
    }
    error_log('IPN credit failed for txn ' . $txn_id . ': ' . $e->getMessage());
    throw $e;
}
