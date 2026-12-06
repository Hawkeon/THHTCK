-- Batch ordering precision and idempotent load-time stale rejects.
--
-- Fresh installs already get both changes from 01_schema.sql. Apply this
-- migration once to an existing warehouse, selecting the target schema:
--
--   docker exec -i etl_mysql mysql -uroot -p"$MYSQL_ROOT_PASSWORD" edu_dw \
--     < sql/warehouse/03_batch_precision_and_reject_dedup.sql
--
-- Safe to run again: every step checks information_schema first and does
-- nothing when the change is already present.
--
--   1. etl_batch.started_at becomes DATETIME(6). Two runs in the same wall
--      clock second previously tied and fell back to batch_id (a random
--      UUID), so "latest batch" was arbitrary. Microseconds keep real order.
--   2. etl_reject gains dedup_key plus UNIQUE(batch_id, dedup_key). The load
--      writes each load-time STALE_RECORD with a stable key and uses
--      ON DUPLICATE KEY UPDATE, so a retried dim/fact unit leaves exactly
--      one reject per stale record. Transform rejects keep dedup_key NULL
--      (MySQL unique indexes allow repeated NULLs).

SET @schema = DATABASE();

-- 1. Microsecond batch start -------------------------------------------------

SET @sql = (
  SELECT IF(
    COUNT(*) = 1 AND MAX(DATETIME_PRECISION) < 6,
    'ALTER TABLE etl_batch MODIFY COLUMN started_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)',
    'DO 0'
  )
  FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'etl_batch'
    AND COLUMN_NAME = 'started_at'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 2. Reject dedup column -----------------------------------------------------

SET @sql = (
  SELECT IF(
    COUNT(*) = 1
    AND (
      SELECT COUNT(*) FROM information_schema.COLUMNS
      WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'etl_reject'
        AND COLUMN_NAME = 'dedup_key'
    ) = 0,
    'ALTER TABLE etl_reject ADD COLUMN dedup_key VARCHAR(64) NULL AFTER disposition',
    'DO 0'
  )
  FROM information_schema.TABLES
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'etl_reject'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 3. Reject dedup unique key -------------------------------------------------

SET @sql = (
  SELECT IF(
    COUNT(*) = 1
    AND (
      SELECT COUNT(*) FROM information_schema.STATISTICS
      WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'etl_reject'
        AND INDEX_NAME = 'uq_reject_batch_dedup'
    ) = 0,
    'ALTER TABLE etl_reject ADD UNIQUE KEY uq_reject_batch_dedup (batch_id, dedup_key)',
    'DO 0'
  )
  FROM information_schema.TABLES
  WHERE TABLE_SCHEMA = @schema AND TABLE_NAME = 'etl_reject'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
