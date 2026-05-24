CREATE TABLE `blocklist` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `type` enum('IP','DOMAIN','ASN') NOT NULL DEFAULT 'IP',
  `value` varchar(255) NOT NULL,
  `creator` enum('MANUAL','MISP','UABLOCKLIST','ASN_EXPANDER','OTHER') NOT NULL DEFAULT 'MANUAL',
  `comment` text DEFAULT NULL,
  `is_active` tinyint(1) DEFAULT 1,
  `policy` enum('BLOCK','WHITE','REVIEW') NOT NULL DEFAULT 'BLOCK',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `unique_value` (`value`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;