# Second audit: forum, profile pictures, player reports and sign-up

These are the forum group's fixes from the second security audits of December 2026. Each heading gives the v2 audit's id and then the MCCodes v2.5 audit's id for the same hole, so the two repositories can be compared. The same fixes went into v2.5. The checks are in `dev/verify_sec2_forum.py`, which `dev/run_all.sh` runs before the crawl. Each check failed on the code without its fix.

## A1 / B1 Deleting a topic

Any player could delete any topic and its posts, because `deletopic()` in `forums.php` never checked for forum staff and acted on a plain link.

It now needs the `manage_forums` permission. The staff link opens a confirm page, and the topic is deleted only when that page's form is posted with its token.

## A2 / B2 Moving a topic

The permission check in `move()` was inverted, so players could move any topic, including staff and gang ones, while forum staff were refused.

The check is the right way round, and the move form on the topic page now carries a token that `move()` verifies.

## A3 Nested BBCode

This was reported for v2 only, but `class/bbcode_engine.php` and `class/class_bbcode.php` are the same in both games. Tags nested inside each other could match across markup an earlier tag had generated, and a rejected `[url]` or `[style]` then removed the quote that closed a link's address, so text from the post ended up as attributes of the tag. The same thing could happen with the plain option tags such as `[size=]` and `[color=]` nested inside each other, without any `[url]`.

Option captures (`[url=`, `[style=`, `[img=`, `[font=`, `[size=`, `[color=`, `[email=`, `[quote=`) and bodies that become an attribute (`[img]...[/img]`, `[email]...[/email]`) no longer accept `]`, `<`, `>` or `'`. The post is HTML-escaped before parsing, so those characters can only come from generated markup. A `[url]` or `[style]` that fails its check is now left exactly as the poster typed it, instead of being cut down to its inner text. Normal posts render as before. The check posts several nested combinations, in a post and in a signature, and fails if any generated tag carries an attribute the BBCode doesn't make.

## A4 / B3 Forum avatar and display picture

The avatar in forum topics and the display picture on profiles were printed into `src="..."` without escaping, and the preferences forms printed the saved address raw too. The save checks never looked for quotes, so an address could close the attribute.

All four places now escape the address. When a player saves an avatar or display picture, `preferences.php` also refuses any address that the forum's own `[img]` check (`bbcode_engine::safe_url()`) refuses, before it fetches anything.

## A5 Post subject in the edit form

The subject was printed raw into the edit form's `value='...'`, so a quote in a subject ended the attribute for anyone who opened Edit, forum staff included. It is escaped now.

## A15 / B12, forum part: lock, pin, delete post, delete topic, edit

These staff actions ran from plain links with no token. The lock, pin and delete-post links on a topic page now carry a token, and each page action checks it. Each token works once. Deleting a topic uses the confirm form from A1. Saving a post edit now also checks the token its form already sent; before, the form had one but `editsub` never looked at it.

## A20 / B17 Player report

When a report was too long, `preport.php` printed the `player` value from the address bar into its Go Back link. The link now uses the player id from the form, which is already a number.

## Sign-up captcha

With the captcha on, a sign-up posted without a captcha in the session (an expired session, or the form never loaded) read `$_SESSION['captcha']` without checking it was set, and PHP raised a warning. The check now treats a missing session captcha as a wrong answer, so the player sees "Captcha Test Failed" and nothing is logged.
