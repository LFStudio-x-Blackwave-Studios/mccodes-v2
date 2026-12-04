<?php
declare(strict_types=1);
/**
 * MCCodes v2 by Dabomstew & ColdBlooded
 * 
 * Repository: https://github.com/davemacaulay/mccodesv2
 * License: MIT License
 */

global $db, $ir, $userid, $h, $set;
require_once('globals.php');
// explore.php links here, so the same rule applies: not while in jail or hospital (A21)
if ($ir['jail'] > 0 || $ir['hospital'] > 0)
{
    echo 'This page cannot be accessed while in jail or hospital.';
    $h->endpage();
    exit;
}

/**
 * @param $goBackTo
 * @return void
 */
function csrf_error($goBackTo): void
{
    global $h;
    echo '<h3>Error</h3><hr />
    Your purchase has been blocked for your security.<br />
    Please make crystal purchases quickly after you open the form
     - do not leave it open in tabs.<br />
    &gt; <a href="crystaltemple.php?spend=' . $goBackTo . '">Try Again</a>';
    $h->endpage();
    exit;
}
if (!isset($_GET['spend']))
{
    $refill_code = request_csrf_code('ctemple_refill');
    echo "Welcome to the crystal temple!<br />
You have <b>{$ir['crystals']}</b> crystals.<br />
What would you like to spend your crystals on?<br />
<br />
<a href='crystaltemple.php?spend=refill&amp;verf={$refill_code}'>
Energy Refill - {$set['ct_refillprice']} Crystals
</a><br />
<a href='crystaltemple.php?spend=IQ'>
IQ - {$set['ct_iqpercrys']} IQ per crystal
</a><br />
<a href='crystaltemple.php?spend=money'>
Money - " . money_formatter($set['ct_moneypercrys'])
            . ' per crystal</a><br />';
} elseif ($_GET['spend'] == 'refill') {
    // The refill link carries a token (A15 / B12), and the crystals are taken only
    // if they are still there and energy isn't already full (A7 / B6)
    if (!isset($_GET['verf']) || !is_string($_GET['verf'])
        || !verify_csrf_code('ctemple_refill', $_GET['verf'])) {
        echo 'Your purchase has been blocked for your security.<br />
        &gt; <a href="crystaltemple.php">Try Again</a>';
        $h->endpage();
        exit;
    }
    $refill_price = (int)$set['ct_refillprice'];
    if ($ir['crystals'] < $set['ct_refillprice']) {
        echo "You don't have enough crystals!";
    } elseif ($ir['energy'] == $ir['maxenergy']) {
        echo 'You already have full energy.';
    } else {
        $db->query(
            "UPDATE `users`
                    SET `energy` = `maxenergy`,
                    `crystals` = `crystals` - {$refill_price}
                    WHERE `userid` = $userid
                    AND `crystals` >= {$refill_price}
                    AND `energy` < `maxenergy`");
        if ($db->affected_rows() < 1) {
            echo 'You either do not have enough crystals or already have full energy.';
            $h->endpage();
            exit;
        }
        echo "You have paid {$set['ct_refillprice']} crystals to
                  refill your energy bar.";
    }
} elseif ($_GET['spend'] == 'IQ') {
    $iq_csrf = request_csrf_code('ctemple_iq');
    echo "Type in the amount of crystals you want to swap for IQ.<br />
			  You have <b>{$ir['crystals']}</b> crystals.<br />
		      One crystal = {$set['ct_iqpercrys']} IQ.
		      <form action='crystaltemple.php?spend=IQ2' method='post'>
		      <input type='text' name='crystals' /><br />
		      <input type='hidden' name='verf' value='{$iq_csrf}' />
		      <input type='submit' value='Swap' />
		      </form>";
} elseif ($_GET['spend'] == 'IQ2') {
    if (!isset($_POST['verf'])
        || !verify_csrf_code('ctemple_iq',
            stripslashes($_POST['verf']))) {
        csrf_error('IQ');
    }
    $_POST['crystals'] =
        isset($_POST['crystals']) ? (int)$_POST['crystals'] : 0;
    if ($_POST['crystals'] <= 0 || $_POST['crystals'] > $ir['crystals']) {
        echo "Error, you either do not have enough crystals
                  or did not fill out the form.<br />
			      <a href='crystaltemple.php?spend=IQ'>Back</a>";
    } else {
        $iqgain = (int)($_POST['crystals'] * $set['ct_iqpercrys']);
        // Take the crystals only if they are still there, then add the IQ (A7 / B6)
        $db->query(
            "UPDATE `users`
                     SET `crystals` = `crystals` - {$_POST['crystals']}
                     WHERE `userid` = $userid
                     AND `crystals` >= {$_POST['crystals']}");
        if ($db->affected_rows() < 1) {
            echo "Error, you do not have enough crystals.<br />
			      <a href='crystaltemple.php?spend=IQ'>Back</a>";
            $h->endpage();
            exit;
        }
        $db->query(
            "UPDATE `userstats`
                    SET `IQ` = `IQ` + $iqgain
            		WHERE `userid` = $userid");
        echo "You traded {$_POST['crystals']} crystals for $iqgain IQ.";
    }
} elseif ($_GET['spend'] == 'money') {
    $m_csrf = request_csrf_code('ctemple_money');
    echo "Type in the amount of crystals you want to swap for money.<br />
			  You have <b>{$ir['crystals']}</b> crystals.<br />
			  One crystal = " . money_formatter($set['ct_moneypercrys'])
        . ".
              <form action='crystaltemple.php?spend=money2' method='post'>
              <input type='text' name='crystals' /><br />
              <input type='hidden' name='verf' value='{$m_csrf}' />
              <input type='submit' value='Swap' />
              </form>";
} elseif ($_GET['spend'] == 'money2') {
    if (!isset($_POST['verf'])
        || !verify_csrf_code('ctemple_money',
            stripslashes($_POST['verf']))) {
        csrf_error('money');
    }
    $_POST['crystals'] =
        isset($_POST['crystals']) ? (int)$_POST['crystals'] : 0;
    if ($_POST['crystals'] <= 0 || $_POST['crystals'] > $ir['crystals']) {
        echo "Error, you either do not have enough crystals or did not
                  fill out the form.<br />
				  <a href='crystaltemple.php?spend=money'>Back</a>";
    } else {
        $iqgain = $_POST['crystals'] * $set['ct_moneypercrys'];
        // One statement: the money is paid only if the crystals are still there (A7 / B6)
        $db->query(
            "UPDATE `users`
                     SET `crystals` = `crystals` - {$_POST['crystals']},
                     `money` = `money` + $iqgain
            		 WHERE `userid` = $userid
            		 AND `crystals` >= {$_POST['crystals']}");
        if ($db->affected_rows() < 1) {
            echo "Error, you do not have enough crystals.<br />
				  <a href='crystaltemple.php?spend=money'>Back</a>";
            $h->endpage();
            exit;
        }
        echo "You traded {$_POST['crystals']} crystals for "
            . money_formatter($iqgain) . '.';
    }
}

$h->endpage();
