-- Upgrade for existing games: staff roles left behind by players deleted before the fix
-- (deleting a player in Staff, Users now removes them too). Fresh installs don't need it.
-- Run once against your game's database (phpMyAdmin, or: mysql yourdb < upgrade/orphan_staff_roles.sql). Safe to run again.
DELETE FROM `users_roles` WHERE `userid` NOT IN (SELECT `userid` FROM `users`);
