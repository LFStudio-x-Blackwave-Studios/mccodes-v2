<?php
// Fake www.paypal.com for the IPN post-back (POST /cgi-bin/webscr with cmd=_notify-validate).
// Answers with the word in /state/mode (VERIFIED by default, or INVALID), the way PayPal does:
// a bare word, no trailing newline. Every request is appended to /state/ipn.log as one JSON line.
$mode = trim((string) @file_get_contents('/state/mode')) ?: 'VERIFIED';
$body = file_get_contents('php://input');
@file_put_contents('/state/ipn.log', json_encode([
    'time' => time(), 'method' => $_SERVER['REQUEST_METHOD'], 'uri' => $_SERVER['REQUEST_URI'],
    'host' => $_SERVER['HTTP_HOST'] ?? '', 'body' => $body, 'answer' => $mode,
]) . "\n", FILE_APPEND);
if ($_SERVER['REQUEST_METHOD'] !== 'POST' || parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH) !== '/cgi-bin/webscr'
    || !str_starts_with($body, 'cmd=_notify-validate')) {
    http_response_code(400);
    echo 'INVALID';
    return true;
}
header('Content-Type: text/plain');
echo $mode;
return true;
