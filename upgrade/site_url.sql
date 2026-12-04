-- Upgrade for existing games: the game's own address for absolute links.
-- Run once against your game's database (phpMyAdmin, or: mysql yourdb < upgrade/site_url.sql).
-- Fresh installs already have this row in dbdata.sql, and the installer fills it in.
--
-- site_url: the address players use, such as https://example.com or https://example.com/game.
-- The referral link, the gang forum link and the PayPal return and notify addresses are built
-- from it. Set it in Staff, Basic Settings after running this. While it is empty the game uses
-- the server's own name, which on many hosts still follows the visitor's Host header.

INSERT INTO `settings` (`conf_name`, `conf_value`, `data_type`) VALUES ('site_url', '', 'string');
