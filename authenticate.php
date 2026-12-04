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
// Check CSRF input
if (!isset($_POST['verf'])
        || !verify_csrf_code('login', stripslashes($_POST['verf'])))
{
    die(
            "<h3>{$set['game_name']} Error</h3>
Your request has expired for security reasons! Please try again.<br />
<a href='login.php'>&gt; Back</a>");
}
// Check username and password input
$username =
        (array_key_exists('username', $_POST) && is_string($_POST['username']))
                ? $_POST['username'] : '';
$password =
        (array_key_exists('password', $_POST) && is_string($_POST['password']))
                ? $_POST['password'] : '';
if (empty($username) || empty($password))
{
    die(
            "<h3>{$set['game_name']} Error</h3>
	You did not fill in the login form!<br />
	<a href='login.php'>&gt; Back</a>");
}
$form_username = $db->escape(stripslashes($username));
$raw_password = stripslashes($password);

// Log-in throttling: too many failed attempts from one address, or for one login name from
// one address, in the last 15 minutes blocks further tries until the older ones age out.
// The per-name count is per address too, so nobody can lock another player out of their account.
// Limits: settings login_max_ip and login_max_account. A game that has not run
// upgrade/login_attempts.sql yet has no table, and logs in without the throttle.
// Each attempt is recorded before the counts are taken, so a burst of parallel requests
// sees itself and can't slip past the limit; a refused attempt takes its own record out again,
// a failed one keeps it, and a log-in that works clears this address's failures for the name.
$throttle_window = 900;
$throttle_on = $db->num_rows($db->query("SHOW TABLES LIKE 'login_attempts'")) > 0;
$e_ip = $db->escape(client_ip());
$attempt_id = 0;
if ($throttle_on)
{
    $since = time() - $throttle_window;
    $max_ip = max(1, (int)($set['login_max_ip'] ?? 30));
    $max_account = max(1, (int)($set['login_max_account'] ?? 10));
    $db->query(
            "DELETE FROM `login_attempts`
             WHERE `attempt_time` <= {$since}");
    $db->query(
            "INSERT INTO `login_attempts` (`ip`, `login_name`, `attempt_time`)
             VALUES ('{$e_ip}', '{$form_username}', " . time() . ")");
    $attempt_id = (int)$db->insert_id();
    $fails_ip = (int)$db->fetch_single($db->query(
            "SELECT COUNT(*) FROM `login_attempts`
             WHERE `ip` = '{$e_ip}' AND `attempt_time` > {$since}"));
    $fails_account = (int)$db->fetch_single($db->query(
            "SELECT COUNT(*) FROM `login_attempts`
             WHERE `login_name` = '{$form_username}' AND `ip` = '{$e_ip}'
             AND `attempt_time` > {$since}"));
    // Both counts include this attempt
    if ($fails_ip > $max_ip || $fails_account > $max_account)
    {
        $db->query("DELETE FROM `login_attempts` WHERE `id` = {$attempt_id}");
        die(
                "<h3>{$set['game_name']} Error</h3>
	Too many failed log-in attempts. Please wait 15 minutes and try again.<br />
	<a href='login.php'>&gt; Back</a>");
    }
}

/**
 * Show the error page. The attempt is already recorded for the throttle, and stays.
 * @return never
 */
function login_failed(): never
{
    global $set;
    die(
            "<h3>{$set['game_name']} Error</h3>
	Invalid username or password!<br />
	<a href='login.php'>&gt; Back</a>");
}
$uq =
        $db->query(
                "SELECT `userid`, `userpass`, `pass_salt`
                 FROM `users`
                 WHERE `login_name` = '$form_username'");
if ($db->num_rows($uq) == 0)
{
    $db->free_result($uq);
    login_failed();
}
else
{
    $mem = $db->fetch_row($uq);
    $db->free_result($uq);
    // Checks password_hash() hashes, and the legacy salted md5 and plain md5 hashes
    if (!verify_user_password($raw_password, (string)$mem['pass_salt'], (string)$mem['userpass']))
    {
        login_failed();
    }
    // Upgrade a legacy hash (or an outdated password_hash) now that we have the password
    if (user_password_needs_rehash((string)$mem['userpass']))
    {
        $e_encpsw = $db->escape(hash_user_password($raw_password));
        $db->query(
                "UPDATE `users`
        		 SET `pass_salt` = '', `userpass` = '{$e_encpsw}'
        		 WHERE `userid` = {$mem['userid']}");
    }
    if ($throttle_on)
    {
        // Clear only this address's failures for the name, so an owner's log-in
        // doesn't reset the count for someone guessing from elsewhere
        $db->query(
                "DELETE FROM `login_attempts`
                 WHERE `login_name` = '{$form_username}' AND `ip` = '{$e_ip}'");
    }
    session_regenerate_id();
    $_SESSION['loggedin'] = 1;
    $_SESSION['userid'] = $mem['userid'];
    $IP = $db->escape($_SERVER['REMOTE_ADDR']);
    $db->query(
            "UPDATE `users`
             SET `lastip_login` = '$IP', `last_login` = "
                    . $_SERVER['REQUEST_TIME']
                    . "
             WHERE `userid` = {$mem['userid']}");
    if ($set['validate_period'] == 'login' && $set['validate_on'])
    {
        $db->query(
                "UPDATE `users`
                 SET `verified` = 0
                 WHERE `userid` = {$mem['userid']}");
    }
    // A relative address: the Host header a visitor sends never ends up in a redirect
    $loggedin_url = 'loggedin.php';
    header("Location: {$loggedin_url}");
    exit;
}
