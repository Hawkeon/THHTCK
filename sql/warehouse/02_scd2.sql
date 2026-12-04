-- Upgrade an existing SCD1 edu_dw warehouse to SCD Type 2 history.
-- Fresh volumes already get the SCD2 layout from 01_schema.sql.
--
-- Apply once to a volume created before SCD2 (safe to run again; every step
-- checks information_schema first):
--
--   docker exec -i etl_mysql mysql -uroot -p"$MYSQL_ROOT_PASSWORD" edu_dw \
--     < sql/warehouse/02_scd2.sql
--
-- What it does, without deleting any row:
--   1. adds valid_from / valid_to / is_current / version;
--   2. backfills every existing SCD1 row as version 1, open (valid_to NULL);
--   3. replaces the old UNIQUE(ma_sv) with UNIQUE(ma_sv, version);
--   4. adds the (ma_sv, is_current) and (ma_sv, valid_from, valid_to) indexes
--      used by the open-version lookup and the as-of payment resolution.
--
-- valid_from is backfilled from source_updated_at, then updated_at, then the
-- migration clock. Existing fact rows keep their student_sk and therefore
-- stay attached to that version.

USE edu_dw;

SET @schema = DATABASE();

-- 1. Columns ---------------------------------------------------------------

SET @sql = (
  SELECT IF(
    COUNT(*) = 0,
    'ALTER TABLE dim_sinh_vien ADD COLUMN valid_from DATETIME(6) NULL AFTER source_updated_at',
    'DO 0'
  )
  FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND COLUMN_NAME = 'valid_from'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = (
  SELECT IF(
    COUNT(*) = 0,
    'ALTER TABLE dim_sinh_vien ADD COLUMN valid_to DATETIME(6) NULL AFTER valid_from',
    'DO 0'
  )
  FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND COLUMN_NAME = 'valid_to'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = (
  SELECT IF(
    COUNT(*) = 0,
    'ALTER TABLE dim_sinh_vien ADD COLUMN is_current TINYINT(1) NOT NULL DEFAULT 1 AFTER valid_to',
    'DO 0'
  )
  FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND COLUMN_NAME = 'is_current'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = (
  SELECT IF(
    COUNT(*) = 0,
    'ALTER TABLE dim_sinh_vien ADD COLUMN version INT NOT NULL DEFAULT 1 AFTER is_current',
    'DO 0'
  )
  FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND COLUMN_NAME = 'version'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 2. Backfill existing rows as the first, open version ---------------------

UPDATE dim_sinh_vien
SET valid_from = COALESCE(valid_from, source_updated_at, updated_at,
                          CURRENT_TIMESTAMP(6))
WHERE valid_from IS NULL;

UPDATE dim_sinh_vien
SET valid_to = NULL
WHERE is_current = 1 AND valid_to IS NOT NULL;

UPDATE dim_sinh_vien
SET is_current = 1
WHERE is_current IS NULL;

UPDATE dim_sinh_vien
SET version = 1
WHERE version IS NULL;

SET @sql = (
  SELECT IF(
    MAX(IS_NULLABLE) = 'YES',
    'ALTER TABLE dim_sinh_vien MODIFY COLUMN valid_from DATETIME(6) NOT NULL',
    'DO 0'
  )
  FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND COLUMN_NAME = 'valid_from'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 3. Keys and indexes ------------------------------------------------------

SET @sql = (
  SELECT IF(
    COUNT(*) > 0,
    'ALTER TABLE dim_sinh_vien DROP INDEX uq_dim_sv_ma_sv',
    'DO 0'
  )
  FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND INDEX_NAME = 'uq_dim_sv_ma_sv'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = (
  SELECT IF(
    COUNT(*) = 0,
    'ALTER TABLE dim_sinh_vien ADD UNIQUE KEY uq_dim_sv_ma_sv_version (ma_sv, version)',
    'DO 0'
  )
  FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND INDEX_NAME = 'uq_dim_sv_ma_sv_version'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = (
  SELECT IF(
    COUNT(*) = 0,
    'ALTER TABLE dim_sinh_vien ADD KEY idx_dim_sv_ma_sv_current (ma_sv, is_current)',
    'DO 0'
  )
  FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND INDEX_NAME = 'idx_dim_sv_ma_sv_current'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = (
  SELECT IF(
    COUNT(*) = 0,
    'ALTER TABLE dim_sinh_vien ADD KEY idx_dim_sv_validity (ma_sv, valid_from, valid_to)',
    'DO 0'
  )
  FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND INDEX_NAME = 'idx_dim_sv_validity'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 4. Constraints (MySQL 8.0.16+) ------------------------------------------

SET @sql = (
  SELECT IF(
    COUNT(*) = 0,
    'ALTER TABLE dim_sinh_vien ADD CONSTRAINT chk_dim_sv_version CHECK (version >= 1)',
    'DO 0'
  )
  FROM information_schema.TABLE_CONSTRAINTS
  WHERE CONSTRAINT_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND CONSTRAINT_NAME = 'chk_dim_sv_version'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = (
  SELECT IF(
    COUNT(*) = 0,
    'ALTER TABLE dim_sinh_vien ADD CONSTRAINT chk_dim_sv_is_current CHECK (is_current IN (0, 1))',
    'DO 0'
  )
  FROM information_schema.TABLE_CONSTRAINTS
  WHERE CONSTRAINT_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND CONSTRAINT_NAME = 'chk_dim_sv_is_current'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql = (
  SELECT IF(
    COUNT(*) = 0,
    'ALTER TABLE dim_sinh_vien ADD CONSTRAINT chk_dim_sv_open_has_no_end CHECK (is_current = 0 OR valid_to IS NULL)',
    'DO 0'
  )
  FROM information_schema.TABLE_CONSTRAINTS
  WHERE CONSTRAINT_SCHEMA = @schema AND TABLE_NAME = 'dim_sinh_vien'
    AND CONSTRAINT_NAME = 'chk_dim_sv_open_has_no_end'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
