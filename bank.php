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
echo '<h3>Bank</h3>';
$bank_cost = 50000;
$bank_maxfee = 3000;
$bank_feepercent = 15;
if ($ir['bankmoney'] > -1)
{
    if (!isset($_GET['action']))
    {
        $_GET['action'] = '';
    }
    switch ($_GET['action'])
    {
    case 'deposit':
        deposit();
        break;

    case 'withdraw':
        withdraw();
        break;

    default:
        index();
        break;
    }

} elseif (isset($_GET['buy'])) {
    if (!isset($_GET['verf']) || !is_string($_GET['verf'])
            || !verify_csrf_code('bank_buy', $_GET['verf'])) {
        echo "This action has been blocked for your security.<br />
<a href='bank.php?buy&amp;verf=" . request_csrf_code('bank_buy') . "'>&gt; Yes, sign me up!</a>";
    } elseif ($ir['money'] >= $bank_cost) {
        // Take the cost only if the money is still there and no account exists yet
        $db->query(
            "UPDATE `users` SET `money` = `money` - {$bank_cost}, `bankmoney` = 0
             WHERE `userid` = $userid AND `money` >= {$bank_cost} AND `bankmoney` < 0");
        if ($db->affected_rows() > 0) {
            echo 'Congratulations, you bought a bank account for '
                . money_formatter($bank_cost)
                . "!<br />
<a href='bank.php'>Start using my account</a>";
        } else {
            echo "You do not have enough money to open an account.
<a href='explore.php'>Back to town...</a>";
        }
    } else {
        echo "You do not have enough money to open an account.
<a href='explore.php'>Back to town...</a>";
    }
} else {
    echo 'Open a bank account today, just ' . money_formatter($bank_cost)
        . "!<br />
<a href='bank.php?buy&amp;verf=" . request_csrf_code('bank_buy') . "'>&gt; Yes, sign me up!</a>";
}

/**
 * @return void
 */
function index(): void
{
    global $ir, $bank_maxfee, $bank_feepercent;
    echo "\n<b>You currently have" . money_formatter($ir['bankmoney'])
            . " in the bank.</b><br />
At the end of each day, your bank balance will go up by 2%.<br />
<table width='75%' cellspacing=1 class='table'> <tr> <td width='50%'><b>Deposit Money</b><br />
It will cost you {$bank_feepercent}% of the money you deposit, rounded up. The maximum fee is "
            . money_formatter($bank_maxfee)
            . ".<form action='bank.php?action=deposit' method='post'>
" . request_csrf_html('bank_deposit') . "
Amount: <input type='text' name='deposit' value='{$ir['money']}' /><br />
<input type='submit' value='Deposit' /></form></td> <td>
<b>Withdraw Money</b><br />
There is no fee on withdrawals.<form action='bank.php?action=withdraw' method='post'>
" . request_csrf_html('bank_withdraw') . "
Amount: <input type='text' name='withdraw' value='{$ir['bankmoney']}' /><br />
<input type='submit' value='Withdraw' /></form></td> </tr> </table>";
}

/**
 * @return void
 */
function deposit(): void
{
    global $db, $ir, $userid, $bank_maxfee, $bank_feepercent;
    $_POST['deposit'] = abs((int) ($_POST['deposit'] ?? 0));
    if (!isset($_POST['verf']) || !is_string($_POST['verf'])
            || !verify_csrf_code('bank_deposit', $_POST['verf']))
    {
        echo "This action has been blocked for your security.<br />
<a href='bank.php'>&gt; Try again</a>";
    }
    elseif ($_POST['deposit'] > $ir['money'])
    {
        echo 'You do not have enough money to deposit this amount.';
    }
    else
    {
        $fee = ceil($_POST['deposit'] * $bank_feepercent / 100);
        if ($fee > $bank_maxfee)
        {
            $fee = $bank_maxfee;
        }
        $gain = $_POST['deposit'] - $fee;
        // One statement: the money only moves if it is still on hand (M10)
        $db->query(
                "UPDATE `users` SET `bankmoney` = `bankmoney` + $gain,
                        `money` = `money` - {$_POST['deposit']}
                 WHERE `userid` = $userid AND `money` >= {$_POST['deposit']}");
        if ($db->affected_rows() < 1)
        {
            echo 'You do not have enough money to deposit this amount.';
            return;
        }
        $ir['bankmoney'] += $gain;
        echo 'You hand over ' . money_formatter($_POST['deposit'])
                . ' to be deposited, <br />
after the fee is taken (' . money_formatter($fee) . ', '
                . money_formatter($gain)
                . ' is added to your account. <br />
<b>You now have ' . money_formatter($ir['bankmoney'])
                . " in the bank.</b><br />
<a href='bank.php'>&gt; Back</a>";
    }
}

/**
 * @return void
 */
function withdraw(): void
{
    global $db, $ir, $userid;
    $_POST['withdraw'] = abs((int) ($_POST['withdraw'] ?? 0));
    if (!isset($_POST['verf']) || !is_string($_POST['verf'])
            || !verify_csrf_code('bank_withdraw', $_POST['verf']))
    {
        echo "This action has been blocked for your security.<br />
<a href='bank.php'>&gt; Try again</a>";
    }
    elseif ($_POST['withdraw'] > $ir['bankmoney'])
    {
        echo 'You do not have enough banked money to withdraw this amount.';
    }
    else
    {

        $gain = $_POST['withdraw'];
        $db->query(
                "UPDATE `users` SET `bankmoney` = `bankmoney` - $gain,
                        `money` = `money` + $gain
                 WHERE `userid` = $userid AND `bankmoney` >= $gain");
        if ($db->affected_rows() < 1)
        {
            echo 'You do not have enough banked money to withdraw this amount.';
            return;
        }
        $ir['bankmoney'] -= $gain;
        echo 'You ask to withdraw ' . money_formatter($gain)
                . ', <br />
the banking lady grudgingly hands it over. <br />
<b>You now have ' . money_formatter($ir['bankmoney'])
                . " in the bank.</b><br />
<a href='bank.php'>&gt; Back</a>";
    }
}
$h->endpage();
