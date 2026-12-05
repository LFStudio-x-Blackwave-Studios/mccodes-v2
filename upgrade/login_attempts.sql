-- Upgrade for existing games: log-in throttling.
-- Safe to run more than once. Run it against your game's database (phpMyAdmin, or: mysql yourdb < upgrade/login_attempts.sql).
-- Fresh installs already have all of this in dbdata.sql.
--
-- login_attempts holds failed log-ins for authenticate.php. Until this table
-- exists, log-ins work as before, without the throttle.
-- login_max_ip / login_max_account: failed log-ins allowed per 15 minutes
-- from one address / for one login name from one address.
-- client_ip_header: only behind a proxy such as Cloudflare, the request header that
-- carries the visitor's real address (e.g. HTTP_CF_CONNECTING_IP). Leave it empty otherwise.

CREATE TABLE IF NOT EXISTS `login_attempts` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `ip` varchar(45) NOT NULL DEFAULT '',
  `login_name` varchar(255) NOT NULL DEFAULT '',
  `attempt_time` int(11) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `ip_time` (`ip`, `attempt_time`),
  KEY `login_time` (`login_name`(191), `attempt_time`)
) ENGINE=MyISAM;

INSERT INTO `settings` (`conf_name`, `conf_value`, `data_type`) SELECT 'login_max_ip', '30', 'int' FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM `settings` WHERE `conf_name` = 'login_max_ip');
INSERT INTO `settings` (`conf_name`, `conf_value`, `data_type`) SELECT 'login_max_account', '10', 'int' FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM `settings` WHERE `conf_name` = 'login_max_account');
INSERT INTO `settings` (`conf_name`, `conf_value`, `data_type`) SELECT 'client_ip_header', '', 'string' FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM `settings` WHERE `conf_name` = 'client_ip_header');
