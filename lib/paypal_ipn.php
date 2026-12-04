<?php
declare(strict_types=1);
/**
 * PayPal IPN verification, shared by ipn_donator.php and ipn_wp.php.
 *
 * The notification is posted back to PayPal over HTTPS (with certificate checks)
 * and only counts when PayPal answers VERIFIED. The address can be overridden
 * with the environment variable MCC_PAYPAL_IPN_URL, for example to point it at
 * PayPal's sandbox (https://ipnpb.sandbox.paypal.com/cgi-bin/webscr) or a local test stand-in.
 */

/**
 * Where the post-back goes.
 */
function paypal_ipn_url(): string
{
    $url = getenv('MCC_PAYPAL_IPN_URL');
    return (is_string($url) && $url !== '') ? $url : 'https://ipnpb.paypal.com/cgi-bin/webscr';
}

/**
 * Post the notification we received back to PayPal, unchanged, and report whether
 * PayPal confirmed it.
 *
 * @param string $raw_post The raw request body PayPal sent (php://input).
 * @return bool true only for an HTTP 200 answer of exactly VERIFIED.
 */
function paypal_ipn_verify(string $raw_post): bool
{
    if ($raw_post === '' || !function_exists('curl_init'))
    {
        return false;
    }
    $ch = curl_init(paypal_ipn_url());
    curl_setopt_array($ch, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => 'cmd=_notify-validate&' . $raw_post,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_HTTP_VERSION => CURL_HTTP_VERSION_1_1,
        CURLOPT_SSL_VERIFYPEER => true,
        CURLOPT_SSL_VERIFYHOST => 2,
        CURLOPT_FORBID_REUSE => true,
        CURLOPT_CONNECTTIMEOUT => 30,
        CURLOPT_TIMEOUT => 60,
        CURLOPT_HTTPHEADER => ['Connection: Close', 'User-Agent: MCCodes-IPN-Verification'],
    ]);
    $answer = curl_exec($ch);
    $status = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
    if ($answer === false)
    {
        error_log('PayPal IPN post-back failed: ' . curl_error($ch));
    }
    curl_close($ch);
    return $status === 200 && is_string($answer) && trim($answer) === 'VERIFIED';
}
