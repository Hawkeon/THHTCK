-- Target warehouse schema for the ETL demo.
-- This file is mounted into the MySQL container and runs once on first init.
-- For a clean reset: docker compose down -v && docker compose up -d

CREATE DATABASE IF NOT EXISTS edu_dw
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE edu_dw;

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS stg_sinh_vien (
  stg_id BIGINT NOT NULL AUTO_INCREMENT,
  batch_id CHAR(36) NOT NULL,
  row_no INT NOT NULL,
  ma_sv_raw VARCHAR(100) NULL,
  ho_ten_raw VARCHAR(255) NULL,
  ngay_sinh_raw VARCHAR(50) NULL,
  email_raw VARCHAR(255) NULL,
  lop_raw VARCHAR(50) NULL,
  khoa_raw VARCHAR(100) NULL,
  updated_at_raw VARCHAR(50) NULL,
  raw_line TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (stg_id),
  KEY idx_stg_sv_batch (batch_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS stg_thanh_toan (
  stg_id BIGINT NOT NULL AUTO_INCREMENT,
  batch_id CHAR(36) NOT NULL,
  row_no INT NOT NULL,
  ma_giao_dich_raw VARCHAR(100) NULL,
  ma_sv_raw VARCHAR(100) NULL,
  so_tien_raw VARCHAR(50) NULL,
  ngay_thanh_toan_raw VARCHAR(50) NULL,
  hoc_ky_raw VARCHAR(50) NULL,
  trang_thai_raw VARCHAR(50) NULL,
  updated_at_raw VARCHAR(50) NULL,
  raw_json TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (stg_id),
  KEY idx_stg_tt_batch (batch_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- SCD Type 2 history. One row per student version; ``ma_sv`` is the business
-- key and ``student_sk`` stays the surrogate key referenced by the fact table.
-- Exactly one open version per ``ma_sv`` (``is_current = 1``, ``valid_to``
-- NULL) is maintained by ``etl.load.load_students`` and asserted by the tests.
CREATE TABLE IF NOT EXISTS dim_sinh_vien (
  student_sk BIGINT NOT NULL AUTO_INCREMENT,
  ma_sv VARCHAR(10) NOT NULL,
  ho_ten VARCHAR(100) NOT NULL,
  ngay_sinh DATE NOT NULL,
  email VARCHAR(100) NULL,
  lop VARCHAR(20) NULL,
  khoa VARCHAR(100) NULL,
  source_updated_at DATETIME NULL,
  valid_from DATETIME(6) NOT NULL,
  valid_to DATETIME(6) NULL,
  is_current TINYINT(1) NOT NULL DEFAULT 1,
  version INT NOT NULL DEFAULT 1,
  etl_batch_id CHAR(36) NOT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (student_sk),
  UNIQUE KEY uq_dim_sv_ma_sv_version (ma_sv, version),
  KEY idx_dim_sv_ma_sv_current (ma_sv, is_current),
  KEY idx_dim_sv_validity (ma_sv, valid_from, valid_to),
  KEY idx_dim_sv_source_updated (source_updated_at),
  CONSTRAINT chk_dim_sv_version CHECK (version >= 1),
  CONSTRAINT chk_dim_sv_is_current CHECK (is_current IN (0, 1)),
  CONSTRAINT chk_dim_sv_open_has_no_end CHECK (is_current = 0 OR valid_to IS NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS fact_thanh_toan (
  payment_sk BIGINT NOT NULL AUTO_INCREMENT,
  ma_giao_dich VARCHAR(20) NOT NULL,
  student_sk BIGINT NOT NULL,
  so_tien BIGINT NOT NULL,
  ngay_thanh_toan DATE NOT NULL,
  hoc_ky VARCHAR(10) NOT NULL,
  trang_thai VARCHAR(20) NOT NULL,
  source_updated_at DATETIME NULL,
  etl_batch_id CHAR(36) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (payment_sk),
  UNIQUE KEY uq_fact_tt_ma_giao_dich (ma_giao_dich),
  KEY idx_fact_tt_student (student_sk),
  KEY idx_fact_tt_hoc_ky (hoc_ky),
  CONSTRAINT fk_fact_tt_student
    FOREIGN KEY (student_sk) REFERENCES dim_sinh_vien (student_sk),
  CONSTRAINT chk_fact_tt_so_tien CHECK (so_tien > 0),
  CONSTRAINT chk_fact_tt_trang_thai
    CHECK (trang_thai IN ('SUCCESS', 'PENDING', 'FAILED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS etl_batch (
  batch_id CHAR(36) NOT NULL,
  run_mode VARCHAR(20) NOT NULL DEFAULT 'FULL',
  status VARCHAR(20) NOT NULL DEFAULT 'RUNNING',
  source_file_hash VARCHAR(64) NULL,
  started_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  finished_at DATETIME NULL,
  extracted INT NOT NULL DEFAULT 0,
  valid INT NOT NULL DEFAULT 0,
  rejected INT NOT NULL DEFAULT 0,
  inserted INT NOT NULL DEFAULT 0,
  updated INT NOT NULL DEFAULT 0,
  skipped INT NOT NULL DEFAULT 0,
  error_message TEXT NULL,
  PRIMARY KEY (batch_id),
  KEY idx_batch_status (status),
  KEY idx_batch_started (started_at),
  CONSTRAINT chk_batch_status
    CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
  CONSTRAINT chk_batch_run_mode
    CHECK (run_mode IN ('FULL', 'DRY_RUN', 'INCREMENTAL'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Durable per-source watermark for incremental extraction (contracts §7.1).
-- One row per source, advanced only in the SUCCESS transaction of a batch.
CREATE TABLE IF NOT EXISTS etl_watermark (
  source_name VARCHAR(50) NOT NULL,
  watermark_at DATETIME(6) NULL,
  last_batch_id CHAR(36) NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (source_name),
  CONSTRAINT chk_watermark_source
    CHECK (source_name IN ('students', 'payments'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS etl_reject (
  reject_id BIGINT NOT NULL AUTO_INCREMENT,
  batch_id CHAR(36) NOT NULL,
  source VARCHAR(20) NOT NULL,
  row_no INT NULL,
  raw_record TEXT NOT NULL,
  rule_code VARCHAR(50) NOT NULL,
  reason VARCHAR(255) NOT NULL,
  disposition VARCHAR(20) NOT NULL DEFAULT 'REJECTED',
  -- Stable identity for load-time stale rejects so a transient retry cannot
  -- insert the same reject twice. Transform rejects leave it NULL.
  dedup_key VARCHAR(64) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (reject_id),
  UNIQUE KEY uq_reject_batch_dedup (batch_id, dedup_key),
  KEY idx_reject_batch (batch_id),
  KEY idx_reject_rule (rule_code),
  KEY idx_reject_source (source),
  CONSTRAINT fk_reject_batch
    FOREIGN KEY (batch_id) REFERENCES etl_batch (batch_id)
    ON DELETE CASCADE,
  CONSTRAINT chk_reject_source CHECK (source IN ('CSV', 'MYSQL')),
  CONSTRAINT chk_reject_disposition
    CHECK (disposition IN ('REJECTED', 'SUPERSEDED', 'SKIPPED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
