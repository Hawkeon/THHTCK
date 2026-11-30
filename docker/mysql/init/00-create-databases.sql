-- Creates the two schemas and grants the application user access.
-- The MySQL entrypoint already creates MYSQL_DATABASE and MYSQL_USER.
-- This script runs after the user exists.

CREATE DATABASE IF NOT EXISTS edu_dw
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS payment_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

GRANT ALL PRIVILEGES ON edu_dw.* TO 'etl'@'%';
GRANT ALL PRIVILEGES ON payment_db.* TO 'etl'@'%';
FLUSH PRIVILEGES;
