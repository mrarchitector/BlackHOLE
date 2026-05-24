-- Таблица заявок
CREATE TABLE `partner_requests` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `request_uuid` char(36) NOT NULL,
  `provider_name` varchar(255) NOT NULL,
  `admin_name` varchar(255) NOT NULL,
  `contacts` varchar(255) NOT NULL,
  `asn` varchar(20) NOT NULL,
  `router_ip` varchar(45) NOT NULL,
  `dns_ips` text NOT NULL,
  `status` enum('PENDING','APPROVED','REJECTED') NOT NULL DEFAULT 'PENDING',
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_uuid` (`request_uuid`)
) ENGINE=InnoDB

-- Таблица одобренных партнеров (для генераторов конфигов)
CREATE TABLE `partners` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `asn` int(11) NOT NULL,           -- Храним как число (без AS)
  `router_ip` varchar(45) NOT NULL,
  `description` varchar(255) DEFAULT NULL,
  `dns_acl` text DEFAULT NULL,      -- IP для allow-notify/transfer
  `is_active` tinyint(1) DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_unique_asn` (`asn`)
) ENGINE=InnoDB;