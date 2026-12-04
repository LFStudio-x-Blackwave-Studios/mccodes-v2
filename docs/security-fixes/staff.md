# Security fixes: staff tools

This covers L3 and the staff side of M11 from the review (see [README.md](README.md)). The checks are in `dev/verify_sec_staff.py`. No upgrade file is needed.

v2 already had CSRF tokens on Basic Settings, announcements, the staff notepad and most staff forms, so M2 from the v2.5 review doesn't apply here.

## L3 staff_logs.php and staff_polls.php

The id in the failed-crons "mark as handled" action went into SQL as it came. It is cast to a number now.

The `hidden` value in the new poll form went into SQL as it came too. It is stored as 0 or 1 now.

## M11 (staff side) role grants, Fire Cron and staff notes

Three staff actions changed data on a plain request with no token, so another site could get a logged-in member of staff to do them:

- `staff_roles.php`: granting and revoking roles, and adding, editing and removing them. Each form now carries a token and each action checks it.
- `staff.php` Fire Cron: the form carries a token and the cron runs only with it.
- `staffnotes.php`: the staff notes box on a player's profile carries a token, and the save checks it.

A request without a valid token changes nothing and shows the usual "blocked for security reasons" page.
