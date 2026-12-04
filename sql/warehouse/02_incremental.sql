-- Apply once to an existing edu_dw volume created before incremental support.
-- Fresh volumes already get both objects from 01_schema.sql.
--
--   docker exec -i etl_mysql mysql -uroot -p"$MYSQL_ROOT_PASSWORD" edu_dw \
--     < sql/warehouse/02_incremental.sql

USE edu_dw;

-- Allow run_mode = INCREMENTAL in the batch audit.
ALTER TABLE etl_batch DROP CHECK chk_batch_run_mode;
ALTER TABLE etl_batch
  ADD CONSTRAINT chk_batch_run_mode
  CHECK (run_mode IN ('FULL', 'DRY_RUN', 'INCREMENTAL'));

-- Durable per-source watermark (contracts §7.1).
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
