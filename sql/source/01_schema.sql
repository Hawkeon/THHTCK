-- Source schema for payment_db (Finance). Owner: stream A.
-- Raw VARCHAR columns keep dirty source values on purpose; stream B normalizes.
-- Applied by docker/mysql/init/20-source.sh on a fresh volume, or manually:
--   docker exec -i etl_mysql mysql -uetl -petl_password payment_db < sql/source/01_schema.sql

CREATE DATABASE IF NOT EXISTS payment_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE payment_db;

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS thanh_toan (
  id BIGINT NOT NULL AUTO_INCREMENT,
  ma_giao_dich VARCHAR(20) NOT NULL,
  ma_sinh_vien VARCHAR(20) NOT NULL,
  so_tien VARCHAR(30) NOT NULL,
  ngay_thanh_toan VARCHAR(20) NOT NULL,
  hoc_ky VARCHAR(20) NOT NULL,
  trang_thai VARCHAR(20) NOT NULL,
  updated_at DATETIME NOT NULL,
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
