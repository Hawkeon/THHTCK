# Kiến trúc — Auditable ETL (phase 2)

Tài liệu này bổ sung cho `README.md` §1 và `docs/superpowers/specs/2026-12-01-auditable-etl-design.md`.
Sơ đồ dùng Mermaid, dán trực tiếp vào báo cáo/slide.

## 1. Luồng ETL

```mermaid
flowchart LR
    CSV["data/raw/sinh_vien.csv"] --> EXS["extract_students"]
    SRC[("payment_db.thanh_toan")] --> EXP["extract_payments"]
    EXS --> LAND["Landing<br/>artifacts/run_&lt;batch&gt;/landing"]
    EXP --> LAND
    LAND --> STG[("staging<br/>stg_sinh_vien<br/>stg_thanh_toan")]
    STG --> TRS["transform_students"]
    STG --> TRP["transform_payments"]
    TRS --> REJ[("etl_reject")]
    TRP --> REJ
    TRS --> CAN["Canonical records"]
    TRP --> CAN
    CAN --> LOAD["load_students + load_payments<br/>(one transaction)"]
    LOAD --> DIM[("dim_sinh_vien")]
    LOAD --> FACT[("fact_thanh_toan")]
    LOAD --> ART["Artifacts<br/>dq_report.json<br/>rejects.csv<br/>counts.json"]
    REJ --> ART
    BATCH[("etl_batch<br/>RUNNING → SUCCESS/FAILED")] -.audit.-> EXS
    BATCH -.audit.-> LOAD
    ART --> TRACE["trace / dq-trend<br/>(read-only)"]
    TRACE --> DIM
    TRACE --> FACT
    TRACE --> REJ
```

Ghi chú:

- Reject của transform được ghi bằng connection autocommit **trước** transaction
  dim/fact, nên sống sót khi load rollback (D16).
- `etl_batch` được commit trước mọi thao tác dữ liệu; lỗi về sau vẫn để lại
  một dòng audit `FAILED`.
- Chaos flags (`--chaos ...`) chỉ chèn điểm lỗi trong các nhánh `if chaos`;
  luồng thường không đi qua code đó (D19).

## 2. ERD — 6 bảng kho đích

```mermaid
erDiagram
    etl_batch ||--o{ etl_reject : "batch_id (FK, ON DELETE CASCADE)"
    dim_sinh_vien ||--o{ fact_thanh_toan : "student_sk (FK)"
    etl_batch ||--o{ dim_sinh_vien : "etl_batch_id (audit, no FK)"
    etl_batch ||--o{ fact_thanh_toan : "etl_batch_id (audit, no FK)"

    etl_batch {
        char batch_id PK
        varchar run_mode "FULL | DRY_RUN"
        varchar status "RUNNING | SUCCESS | FAILED"
        char source_file_hash
        datetime started_at
        datetime finished_at
        int extracted
        int valid
        int rejected
        int inserted
        int updated
        int skipped
        text error_message
    }

    etl_reject {
        bigint reject_id PK
        char batch_id FK
        varchar source "CSV | MYSQL"
        int row_no
        text raw_record
        varchar rule_code
        varchar reason
        varchar disposition "REJECTED | SUPERSEDED | SKIPPED"
        datetime created_at
    }

    stg_sinh_vien {
        bigint stg_id PK
        char batch_id
        int row_no
        varchar ma_sv_raw
        varchar ho_ten_raw
        varchar ngay_sinh_raw
        varchar email_raw
        varchar lop_raw
        varchar khoa_raw
        varchar updated_at_raw
        text raw_line
    }

    stg_thanh_toan {
        bigint stg_id PK
        char batch_id
        int row_no
        varchar ma_giao_dich_raw
        varchar ma_sv_raw
        varchar so_tien_raw
        varchar ngay_thanh_toan_raw
        varchar hoc_ky_raw
        varchar trang_thai_raw
        varchar updated_at_raw
        text raw_json
    }

    dim_sinh_vien {
        bigint student_sk PK
        varchar ma_sv UK
        varchar ho_ten
        date ngay_sinh
        varchar email
        varchar lop
        varchar khoa
        datetime source_updated_at
        char etl_batch_id
        datetime updated_at
    }

    fact_thanh_toan {
        bigint payment_sk PK
        varchar ma_giao_dich UK
        bigint student_sk FK
        bigint so_tien
        date ngay_thanh_toan
        varchar hoc_ky
        varchar trang_thai
        datetime source_updated_at
        char etl_batch_id
        datetime created_at
    }
```

`stg_sinh_vien` / `stg_thanh_toan` không có FK tới `etl_batch` (giữ DDL hiện có);
chúng được liên kết logic bằng `batch_id`.

## 3. Sequence — chứng minh idempotency hai lần chạy

```mermaid
sequenceDiagram
    actor Op as Operator
    participant CLI as python -m etl run
    participant P as pipeline.run
    participant B as etl_batch
    participant S as staging
    participant T as transform
    participant W as dim/fact

    Op->>CLI: run (lần 1)
    CLI->>P: run(settings)
    P->>B: INSERT batch (RUNNING)
    P->>S: extract students + payments
    P->>T: transform + dedup
    T-->>P: canonical records + rejects
    P->>W: load_rejects (autocommit), then dim/fact (transaction)
    W-->>P: inserted=N, updated=0
    P->>B: UPDATE counts, status=SUCCESS
    P-->>Op: exit 0, counts.json inserted=N

    Op->>CLI: run (lần 2, cùng dữ liệu nguồn)
    CLI->>P: run(settings)
    P->>B: INSERT batch mới (RUNNING)
    P->>S: extract lại (batch id mới)
    P->>T: transform + dedup
    T-->>P: cùng canonical records
    P->>W: upsert theo unique key (ma_sv / ma_giao_dich)
    W-->>P: inserted=0, updated=0 (hoặc updated=1 nếu nguồn đổi)
    P->>B: UPDATE counts, status=SUCCESS
    P-->>Op: exit 0, counts.json inserted=0
    Note over W: COUNT(dim), COUNT(fact) không đổi giữa hai lần chạy
```

Bằng chứng chạy thật: `docs/evidence/acceptance-report.md` (T03/T04) và
`tests/test_idempotency.py`.

## 4. Điểm kiểm chứng

| Thành phần | Bằng chứng |
|---|---|
| Extract + drift | `tests/test_schema_drift.py` (stream A) |
| Transform + DQ | `tests/test_dq_scorecard.py` (stream B), `artifacts/run_*/dq_report.json` |
| Load + rollback | `tests/test_failure.py`, `tests/test_chaos.py` |
| Trace chỉ đọc | `tests/test_trace.py` (COUNT 5 bảng trước/sau) |
| Acceptance | `scripts/acceptance.py`, `docs/evidence/*.md` |
