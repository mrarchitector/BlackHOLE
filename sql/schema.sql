CREATE TABLE `blocklist` (
  `id` int(9) NOT NULL AUTO_INCREMENT,
  `type` enum('IP','DOMAIN','ASN') NOT NULL DEFAULT 'IP',
  `value` varchar(255) NOT NULL,
  `creator` enum('MANUAL','MISP','UABLOCKLIST','ASN_EXPANDER','OTHER') NOT NULL DEFAULT 'MANUAL',
  `comment` text DEFAULT NULL,
  `is_active` tinyint(1) DEFAULT 1,
  `policy` enum('BLOCK','WHITE') NOT NULL DEFAULT 'BLOCK',
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL DEFAULT '0000-00-00 00:00:00' ON UPDATE current_timestamp(),
  PRIMARY KEY (`id`,`value`) USING BTREE,
  UNIQUE KEY `unique_value` (`value`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb3 COLLATE=utf8mb3_general_ci