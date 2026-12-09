window.ETL_DATA = {
  meta: {
    title: "ETL Explorer",
    subtitle: "Chủ đề 02 — Đồng bộ và chuẩn hóa dữ liệu",
    repo: "https://github.com/Hawkeon/THHTCK",
    branch: "dev",
    commit: "cf2359d",
    updated: "09/12/2026",
    note: "Bấm vào từng mắt xích để đi từ luồng tổng quát xuống hàm, biến và SQL."
  },

  phases: {
    intro: { name: "Bắt đầu", color: "#5eead4" },
    setup: { name: "Nền & điều khiển", color: "#60a5fa" },
    extract: { name: "Extract", color: "#34d399" },
    transform: { name: "Transform & Quality", color: "#fbbf24" },
    load: { name: "Load", color: "#a78bfa" },
    audit: { name: "Audit & vận hành", color: "#f472b6" },
    ref: { name: "Tra cứu", color: "#94a3b8" }
  },

  flow: [
    {
      id: "setup",
      no: "0",
      title: "Khởi động",
      icon: "⚙️",
      phase: "setup",
      desc: "CLI đọc config, lấy lock, tạo batch RUNNING và chuẩn bị mốc watermark.",
      chips: ["cli", "lock", "batch", "watermark"]
    },
    {
      id: "sources",
      no: "1",
      title: "Nguồn dữ liệu",
      icon: "📄",
      phase: "extract",
      desc: "Hai nguồn độc lập: CSV sinh viên và MySQL thanh toán.",
      chips: ["sources"]
    },
    {
      id: "extract",
      no: "2",
      title: "Extract",
      icon: "📥",
      phase: "extract",
      desc: "Đọc nguồn, lưu landing, đẩy dữ liệu thô vào staging.",
      chips: ["extractStudents", "extractPayments", "staging"]
    },
    {
      id: "transform",
      no: "3",
      title: "Transform",
      icon: "🧹",
      phase: "transform",
      desc: "Chuẩn hóa, validate, dedup, tạo canonical và reject.",
      chips: ["transformStudents", "transformPayments", "rejects"]
    },
    {
      id: "quality",
      no: "4",
      title: "Quality gate",
      icon: "🛡️",
      phase: "transform",
      desc: "Tính 5 chiều DQ, quyết định load tiếp hay dừng batch.",
      chips: ["dqGate", "baseline"]
    },
    {
      id: "load",
      no: "5",
      title: "Load",
      icon: "🗄️",
      phase: "load",
      desc: "SCD2 cho dim, fact theo ngày giao dịch, tất cả trong một transaction.",
      chips: ["transaction", "loadStudents", "loadPayments", "stale"]
    },
    {
      id: "audit",
      no: "6",
      title: "Audit & Finish",
      icon: "📊",
      phase: "audit",
      desc: "Ghi artifact, cập nhật batch, verify và tiến watermark.",
      chips: ["idempotency", "artifacts", "finish", "chaos"]
    },
    {
      id: "operate",
      no: "7",
      title: "Vận hành",
      icon: "🧭",
      phase: "audit",
      desc: "Trace, verify, doctor, retention và bộ số liệu để bảo vệ.",
      chips: ["ops", "cheat", "qa"]
    }
  ],

  tour: [
    "cli",
    "lock",
    "batch",
    "watermark",
    "sources",
    "extractStudents",
    "extractPayments",
    "staging",
    "transformStudents",
    "transformPayments",
    "rejects",
    "dqGate",
    "baseline",
    "transaction",
    "loadStudents",
    "loadPayments",
    "stale",
    "idempotency",
    "artifacts",
    "finish",
    "chaos",
    "ops",
    "cheat",
    "qa"
  ],

  nodes: {
    overview: {
      title: "ETL Explorer",
      short: "Tổng quan",
      phase: "intro",
      icon: "🧭",
      tagline: "Một bản đồ tương tác từ nguồn dữ liệu đến kho đích.",
      summary:
        "Dự án minh họa một pipeline ETL nhỏ nhưng đầy đủ: hai nguồn khác định dạng, landing/staging, chuẩn hóa, chống trùng, ghi reject, DQ gate, SCD2, transaction, audit và các lệnh vận hành. Bấm vào từng tầng ở bản đồ để đi sâu.",
      metrics: [
        { label: "Nguồn", value: "60 + 60" },
        { label: "Hợp lệ", value: "51 + 47" },
        { label: "Reject transform", value: "22" },
        { label: "Lần 1", value: "inserted 98" },
        { label: "Lần 2", value: "inserted 0" },
        { label: "Test thuần", value: "319 passed" }
      ],
      io: {
        input: ["data/raw/sinh_vien.csv", "payment_db.thanh_toan"],
        output: ["dim_sinh_vien", "fact_thanh_toan", "etl_batch / etl_reject", "artifacts/run_<id>/"]
      },
      overview: [
        {
          type: "p",
          text: "Đây là <strong>bản đồ đọc code</strong>, không phải slide tóm tắt. Mỗi màn hình được chia thành: tổng quan, các bước, hàm & biến, nếu không có, và liên quan. Các node có lab tương tác sẽ có thêm tab <strong>Thực hành</strong>."
        },
        {
          type: "callout",
          tone: "info",
          title: "Cách đọc",
          text: "Bấm một stage trên bản đồ → bấm một chip (ví dụ <code>Watermark</code>) → đọc tab Các bước → bấm tên hàm để nhảy sang tab Hàm & biến. Dùng thanh bên hoặc nút Tour để đi tuần tự."
        },
        {
          type: "code",
          lang: "text",
          title: "Call stack một lần chạy",
          code: `main()
└─ pipeline.run() -> _run()
   ├─ RunLock.acquire()
   ├─ create_batch()
   ├─ ensure_watermark_table() / read_watermarks() / effective_since()
   ├─ extract_students(since) / extract_payments(since)
   ├─ transform_students() / get_existing_student_ids() / transform_payments()
   ├─ load_rejects()
   ├─ build_dq_report() / evaluate_dq_gate()
   ├─ write_checksum_baseline()
   ├─ _load_dim_fact()
   │  ├─ load_students() -> _apply_students()
   │  └─ load_payments() -> _apply_payments()
   ├─ get_stale_rejects()
   ├─ build_dq_report() -> artifacts
   ├─ update_batch_counts()
   ├─ verify_batch() [optional]
   ├─ batch_source_maxima()
   └─ finish_batch(SUCCESS, watermarks)`
        },
        {
          type: "table",
          headers: ["Lớp", "Câu hỏi nó trả lời", "Bảng / artifact"],
          rows: [
            ["Extract", "Nguồn có gì, nguyên bản ra sao?", "landing, stg_sinh_vien, stg_thanh_toan"],
            ["Transform", "Dữ liệu nào hợp lệ, bản nào thắng khi trùng?", "canonical, etl_reject"],
            ["Quality", "Dữ liệu đủ tốt để nạp không?", "dq_report.json"],
            ["Load", "Ghi dim/fact thế nào để chạy lại không sai?", "dim_sinh_vien, fact_thanh_toan"],
            ["Audit", "Lần chạy này đã làm gì, có chứng minh được không?", "etl_batch, artifacts, verify"]
          ]
        },
        {
          type: "callout",
          tone: "good",
          title: "Con số neo",
          text: "120 dòng nguồn → 98 hợp lệ (51 SV + 47 GD) → 22 reject transform. Lần 2 inserted=0, skipped=98, nhưng batch.rejected=120 vì cộng thêm 98 STALE_RECORD."
        }
      ],
      steps: [],
      functions: [],
      missing: [],
      related: ["cli", "watermark", "transformStudents", "loadStudents", "cheat"]
    },

    cli: {
      title: "CLI & Settings",
      short: "CLI / config",
      phase: "setup",
      icon: "⌨️",
      tagline: "Mọi thứ bắt đầu từ `python -m etl`.",
      summary:
        "CLI parse tham số, nạp .env + config/etl.yaml thành Settings, rồi gọi pipeline. Đây là nơi chọn full/incremental/dry-run và các chaos mode.",
      metrics: [
        { label: "Entry", value: "python -m etl" },
        { label: "Config", value: ".env + YAML" },
        { label: "Exit", value: "0 / 1" }
      ],
      io: {
        input: ["argv", ".env", "config/etl.yaml"],
        output: ["Settings", "pipeline.run(...)"]
      },
      overview: [
        {
          type: "p",
          text: "<code>main()</code> trong <code>etl/__main__.py</code> chịu trách nhiệm parse và dispatch. Nó không tự đọc CSV/MySQL; mọi thứ dữ liệu nằm trong pipeline và các module con."
        },
        {
          type: "code",
          lang: "python",
          title: "etl/__main__.py (rút gọn)",
          code: `parser = build_parser()
args = parser.parse_args(argv)
configure_logging()

if args.command == "run":
    settings = load_settings(args.config)
    return run(
        settings=settings,
        dry_run=args.dry_run,
        chaos=args.chaos,
        incremental=True if args.incremental else None,
    )`
        }
      ],
      steps: [
        {
          title: "Parse tham số",
          body: "<code>build_parser()</code> tạo các subcommand <code>run</code>, <code>trace</code>, <code>dq-trend</code>, <code>doctor</code>, <code>verify</code>, <code>retention</code>. Với <code>run</code>, các cờ đáng chú ý là <code>--dry-run</code>, <code>--chaos</code>, <code>--incremental</code>, <code>--config</code>."
        },
        {
          title: "Nạp Settings",
          body: "<code>load_settings()</code> trong <code>etl/config.py</code> đọc <code>.env</code> trước, sau đó YAML. Nó validate kiểu, regex, ngưỡng DQ, lock, retry, watermark. Kết quả là một <code>Settings</code> frozen dataclass."
        },
        {
          title: "Dispatch",
          body: "<code>main()</code> gọi <code>pipeline.run()</code> và trả exit code. <code>0</code> là thành công; <code>1</code> là lỗi ETL dự kiến; <code>2</code> là lỗi CLI/chưa implement."
        }
      ],
      functions: [
        {
          name: "main",
          file: "etl/__main__.py",
          purpose: "Parse CLI, cấu hình logging, dispatch subcommand, đổi exception thành exit code.",
          inputs: ["argv: Sequence[str] | None"],
          outputs: ["int (exit code)"],
          variables: [
            { name: "args", meaning: "Namespace chứa command và các cờ." },
            { name: "settings", meaning: "Settings đã validate từ .env + YAML." },
            { name: "dry_run", meaning: "Chỉ extract + transform, không load dim/fact." },
            { name: "chaos", meaning: "Một trong target_down/source_down/bad_header/mid_load." }
          ]
        },
        {
          name: "load_settings",
          file: "etl/config.py",
          purpose: "Đọc .env + YAML, validate và trả Settings bất biến.",
          inputs: ["config_path: str | Path | None"],
          outputs: ["Settings"],
          variables: [
            { name: "db", meaning: "host/port/user/password/source_db/target_db." },
            { name: "paths", meaning: "student_csv, artifacts_dir." },
            { name: "rules", meaning: "regex mã SV/GD, học kỳ, max_amount, date formats." },
            { name: "batch_mode", meaning: "full hoặc incremental." },
            { name: "incremental_overlap_seconds", meaning: "Cửa sổ đọc lùi cho late-arrival." }
          ]
        }
      ],
      missing: [
        { item: "Không có CLI", consequence: "Vẫn gọi được pipeline.run() từ Python, nhưng mất chuẩn hóa tham số và exit code." },
        { item: "Không có Settings", consequence: "Phải hard-code cấu hình; khó đổi môi trường và dễ lộ mật khẩu." }
      ],
      related: ["lock", "batch", "watermark"]
    },

    lock: {
      title: "RunLock — chống chạy chồng",
      short: "Lock",
      phase: "setup",
      icon: "🔒",
      tagline: "Một batch tại một thời điểm, nhờ MySQL advisory lock.",
      summary:
        "Trước khi tạo batch, pipeline lấy khóa phiên bằng GET_LOCK. Nếu không lấy được, nó ghi một batch FAILED và trả 1, thay vì để hai process cùng đọc watermark rồi nạp chồng.",
      metrics: [
        { label: "Cơ chế", value: "GET_LOCK" },
        { label: "Phạm vi", value: "session MySQL" },
        { label: "Release", value: "finally" }
      ],
      io: {
        input: ["settings.run_lock_name", "settings.run_lock_timeout"],
        output: ["lock held / RunLockError", "batch FAILED nếu bị từ chối"]
      },
      overview: [
        {
          type: "callout",
          tone: "info",
          title: "Vì sao không dùng khóa bảng?",
          text: "GET_LOCK gắn với connection/session. Process chết hoặc mất kết nối thì MySQL tự nhả khóa, không để lại row khóa treo như khóa bằng bảng."
        },
        {
          type: "code",
          lang: "sql",
          title: "Bên trong acquire()",
          code: `SELECT GET_LOCK(%s, %s)
-- name = settings.run_lock_name
-- timeout = settings.run_lock_timeout`
        }
      ],
      steps: [
        {
          title: "Mở connection riêng",
          body: "<code>RunLock</code> giữ một connection riêng suốt run. Khóa không dùng chung connection với load, nên transaction load không vô tình nhả khóa."
        },
        {
          title: "GET_LOCK",
          body: "MySQL trả 1 nếu lấy được, 0 nếu timeout, NULL nếu lỗi. Nếu không phải 1, <code>RunLock.acquire()</code> raise <code>RunLockError</code>."
        },
        {
          title: "Refused run vẫn có audit",
          body: "Pipeline gọi <code>_record_refused_run()</code>: tạo <code>etl_batch</code> FAILED, ghi <code>counts.json</code> với <code>RUN_LOCK_UNAVAILABLE</code>. Người vận hành biết vì sao bị từ chối."
        },
        {
          title: "Release trong finally",
          body: "<code>RunLock.release()</code> chạy <code>RELEASE_LOCK</code> trong <code>finally</code>, kể cả khi pipeline lỗi. Nếu process bị kill, connection đóng và MySQL tự nhả."
        }
      ],
      functions: [
        {
          name: "RunLock.acquire",
          file: "etl/lock.py",
          purpose: "Lấy advisory lock trên một connection riêng; raise nếu không lấy được.",
          inputs: ["self.settings.run_lock_name", "self.settings.run_lock_timeout"],
          outputs: ["self (RunLock)", "RunLockError nếu thất bại"],
          variables: [
            { name: "name", meaning: "Tên khóa, mặc định etl_pipeline_run." },
            { name: "timeout", meaning: "Số giây GET_LOCK chờ." },
            { name: "connection", meaning: "Connection giữ khóa suốt run." }
          ]
        },
        {
          name: "RunLock.release",
          file: "etl/lock.py",
          purpose: "RELEASE_LOCK và đóng connection; an toàn khi gọi nhiều lần.",
          inputs: ["self"],
          outputs: ["None"],
          variables: [
            { name: "released", meaning: "Tránh release lặp." }
          ]
        }
      ],
      missing: [
        { item: "Không có lock", consequence: "Hai process cùng đọc watermark, cùng extract/load. Unique/SCD2 có thể làm một process fail hoặc deadlock; audit chồng chéo." },
        { item: "Không release trong finally", consequence: "Khóa bị giữ đến khi connection đóng; các run sau bị từ chối." }
      ],
      related: ["batch", "watermark", "transaction"]
    },

    batch: {
      title: "Batch audit",
      short: "etl_batch",
      phase: "setup",
      icon: "🧾",
      tagline: "Mỗi lần chạy là một dòng audit có vòng đời rõ ràng.",
      summary:
        "etl_batch được tạo trước khi đọc dữ liệu, giữ trạng thái RUNNING → SUCCESS/FAILED, đếm extracted/valid/rejected/inserted/updated/skipped và giữ error_message.",
      metrics: [
        { label: "Bảng", value: "etl_batch" },
        { label: "Trạng thái", value: "RUNNING → SUCCESS/FAILED" },
        { label: "Tạo lúc", value: "trước extract" }
      ],
      io: {
        input: ["batch_id", "run_mode", "source_file_hash"],
        output: ["etl_batch row", "counts cho audit"]
      },
      overview: [
        {
          type: "code",
          lang: "sql",
          title: "Vòng đời",
          code: `INSERT INTO etl_batch (batch_id, run_mode, source_file_hash)
VALUES (?, ?, ?);              -- status mặc định RUNNING

UPDATE etl_batch
SET status='SUCCESS', finished_at=NOW()
WHERE batch_id=?;

-- hoặc
UPDATE etl_batch
SET status='FAILED', finished_at=NOW(), error_message=?
WHERE batch_id=?;`
        },
        {
          type: "callout",
          tone: "warn",
          title: "Vì sao tạo batch trước extract?",
          text: "Nếu extract/transform/load lỗi, batch vẫn tồn tại để biết lần chạy đó đã thất bại. Reject có FK tới batch, nên batch phải có trước khi ghi reject."
        }
      ],
      steps: [
        {
          title: "create_batch",
          body: "Insert với <code>status=RUNNING</code>, <code>run_mode</code> (FULL/INCREMENTAL/DRY_RUN), <code>source_file_hash</code>. Commit ngay bằng connection autocommit."
        },
        {
          title: "update_batch_counts",
          body: "Sau các bước, cập nhật <code>extracted</code>, <code>valid</code>, <code>rejected</code>, <code>inserted</code>, <code>updated</code>, <code>skipped</code>. Chỉ cập nhật cột được truyền."
        },
        {
          title: "finish_batch",
          body: "Set SUCCESS/FAILED, finished_at, error_message. Nếu SUCCESS và có watermarks, upsert watermark trong cùng transaction."
        },
        {
          title: "get_batch",
          body: "Đọc một dòng batch để test/evidence. Không ghi dữ liệu."
        }
      ],
      functions: [
        {
          name: "create_batch",
          file: "etl/batch.py",
          purpose: "Tạo dòng audit RUNNING trước mọi thao tác dữ liệu.",
          inputs: ["batch_id", "run_mode", "source_file_hash"],
          outputs: ["None"],
          variables: [
            { name: "batch_id", meaning: "UUIDv4 của lần chạy." },
            { name: "run_mode", meaning: "FULL / INCREMENTAL / DRY_RUN." },
            { name: "source_file_hash", meaning: "SHA-256 của CSV, nếu có." }
          ]
        },
        {
          name: "update_batch_counts",
          file: "etl/batch.py",
          purpose: "Ghi các bộ đếm sau từng giai đoạn; chỉ cột được truyền.",
          inputs: ["batch_id", "extracted/valid/rejected/inserted/updated/skipped"],
          outputs: ["None"],
          variables: [
            { name: "rejected", meaning: "Transform reject + load-time stale reject." },
            { name: "inserted", meaning: "Tổng số version/key mới ở dim + fact." }
          ]
        },
        {
          name: "finish_batch",
          file: "etl/batch.py",
          purpose: "Đóng batch; nếu SUCCESS thì tiến watermark trong cùng transaction.",
          inputs: ["batch_id", "status", "error_message", "watermarks"],
          outputs: ["None"],
          variables: [
            { name: "status", meaning: "SUCCESS hoặc FAILED." },
            { name: "watermarks", meaning: "Mapping source -> datetime chỉ dùng khi SUCCESS." }
          ]
        }
      ],
      missing: [
        { item: "Không có etl_batch", consequence: "Không biết lần chạy nào, trạng thái nào, bao nhiêu dòng; reject không có FK; không trace được." },
        { item: "Tạo batch sau extract", consequence: "Extract lỗi thì không có audit; reject không ghi được vì thiếu batch." }
      ],
      related: ["finish", "artifacts", "chaos", "watermark"]
    },

    watermark: {
      title: "Watermark & Incremental",
      short: "Watermark",
      phase: "setup",
      icon: "🌊",
      tagline: "Làm sao lần chạy sau biết bắt đầu đọc từ đâu?",
      summary:
        "etl_watermark giữ một dòng cho mỗi nguồn: mốc updated_at lớn nhất thuộc về batch đã SUCCESS. Lần chạy incremental đọc từ mốc đó (trừ overlap), rồi chỉ tiến mốc khi batch mới thành công.",
      metrics: [
        { label: "Bảng", value: "etl_watermark" },
        { label: "Nguồn", value: "students / payments" },
        { label: "So sánh", value: "updated_at > since" },
        { label: "Overlap", value: "0 giây mặc định" }
      ],
      io: {
        input: ["etl_watermark.watermark_at", "incremental.overlap_seconds", "staging của batch hiện tại"],
        output: ["student_since / payment_since", "watermark mới sau SUCCESS"]
      },
      overview: [
        {
          type: "p",
          text: "Watermark không phải <code>MAX(updated_at)</code> ngoài nguồn. Nó là mốc của dữ liệu <strong>đã thực sự đi qua batch và nạp thành công</strong>. Vì vậy nó được tính từ staging của chính batch, không đọc lại nguồn."
        },
        {
          type: "code",
          lang: "sql",
          title: "Bảng etl_watermark",
          code: `CREATE TABLE etl_watermark (
  source_name VARCHAR(50) NOT NULL,
  watermark_at DATETIME(6) NULL,
  last_batch_id CHAR(36) NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (source_name),
  CHECK (source_name IN ('students', 'payments'))
)`
        },
        {
          type: "table",
          headers: ["source_name", "watermark_at", "last_batch_id"],
          rows: [
            ["students", "2025-01-10 08:00:00", "batch UUID"],
            ["payments", "2025-01-16 09:00:00", "batch UUID"]
          ]
        },
        {
          type: "callout",
          tone: "info",
          title: "None nghĩa là gì?",
          text: "<code>read_watermarks()</code> luôn trả đủ hai key. Nếu nguồn chưa có dòng, value là <code>None</code> → nguồn đó chạy full snapshot. Không phải mốc 1970."
        }
      ],
      steps: [
        {
          title: "ensure_watermark_table()",
          body: "Chạy <code>CREATE TABLE IF NOT EXISTS</code> bằng connection autocommit. Đây là bootstrap idempotent: lần đầu chưa có bảng vẫn chạy được."
        },
        {
          title: "read_watermarks()",
          body: "Query <code>SELECT source_name, watermark_at FROM etl_watermark</code>, lọc đúng hai nguồn, trả dict đủ key. Dòng thiếu → None."
        },
        {
          title: "effective_since()",
          body: "Nếu watermark None → trả None (full). Ngược lại trả <code>watermark - overlap_seconds</code>. Overlap tạo cửa sổ đọc lại cho late-arrival; so sánh vẫn strict <code>&gt;</code>."
        },
        {
          title: "Extract lọc theo since",
          body: "CSV: <code>_student_record_in_slice()</code> parse <code>updated_at</code>; timestamp hỏng vẫn giữ. MySQL: SQL <code>WHERE updated_at &gt; %s ORDER BY id</code>."
        },
        {
          title: "batch_source_maxima()",
          body: "Sau load, đọc <code>updated_at_raw</code> từ <code>stg_sinh_vien</code>/<code>stg_thanh_toan</code> của batch, parse, lấy max. Không đọc lại nguồn để tránh nhảy qua dòng batch chưa thấy."
        },
        {
          title: "finish_batch(SUCCESS, watermarks)",
          body: "Update <code>etl_batch</code> và <code>upsert_watermarks()</code> trong cùng transaction. SQL dùng <code>GREATEST</code> để mốc không lùi khi overlap đọc lại dòng cũ."
        }
      ],
      functions: [
        {
          name: "ensure_watermark_table",
          file: "etl/watermark.py",
          purpose: "Tạo etl_watermark nếu chưa có; bootstrap idempotent cho incremental.",
          inputs: ["settings"],
          outputs: ["None"],
          variables: [
            { name: "source_name", meaning: "students hoặc payments; khóa chính." },
            { name: "watermark_at", meaning: "DATETIME(6), có thể NULL." },
            { name: "last_batch_id", meaning: "Batch đã tiến mốc gần nhất." }
          ],
          code: `CREATE TABLE IF NOT EXISTS etl_watermark (
  source_name VARCHAR(50) NOT NULL,
  watermark_at DATETIME(6) NULL,
  last_batch_id CHAR(36) NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (source_name),
  CHECK (source_name IN ('students', 'payments'))
)`
        },
        {
          name: "read_watermarks",
          file: "etl/watermark.py",
          purpose: "Đọc mốc hiện tại của từng nguồn; None nếu chưa có batch thành công.",
          inputs: ["settings"],
          outputs: ["dict[str, datetime | None]"],
          variables: [
            { name: "stored", meaning: "Map source_name -> watermark_at đọc từ DB." },
            { name: "WATERMARK_SOURCES", meaning: "('students', 'payments')." },
            { name: "watermark_at", meaning: "Mốc updated_at lớn nhất của batch SUCCESS gần nhất." }
          ],
          code: `stored = {
    row["source_name"]: row["watermark_at"]
    for row in rows
    if row["source_name"] in WATERMARK_SOURCES
}
return {source: stored.get(source) for source in WATERMARK_SOURCES}`
        },
        {
          name: "effective_since",
          file: "etl/watermark.py",
          purpose: "Biến watermark + overlap thành lower bound cho extract.",
          inputs: ["watermarks", "source", "overlap_seconds"],
          outputs: ["datetime | None"],
          variables: [
            { name: "watermark", meaning: "Mốc của nguồn; None nếu chưa có." },
            { name: "overlap_seconds", meaning: "Cửa sổ đọc lùi; 0 là strict." }
          ],
          code: `watermark = watermarks.get(source)
if watermark is None:
    return None
return watermark - timedelta(seconds=overlap_seconds)`
        },
        {
          name: "batch_source_maxima",
          file: "etl/watermark.py",
          purpose: "Tính mốc mới từ staging của batch, không đọc lại nguồn.",
          inputs: ["batch_id", "settings"],
          outputs: ["dict[str, datetime]"],
          variables: [
            { name: "student_values", meaning: "updated_at_raw của stg_sinh_vien theo batch." },
            { name: "payment_values", meaning: "updated_at_raw của stg_thanh_toan theo batch." },
            { name: "maxima", meaning: "Chỉ chứa nguồn có timestamp parse được." }
          ],
          code: `SELECT updated_at_raw FROM stg_sinh_vien WHERE batch_id = %s;
SELECT updated_at_raw FROM stg_thanh_toan WHERE batch_id = %s;

student_max = max(parse_updated_at(v) for v in student_values if v)
payment_max = max(parse_updated_at(v) for v in payment_values if v)`
        },
        {
          name: "upsert_watermarks",
          file: "etl/watermark.py",
          purpose: "Ghi mốc mới trên cursor/transaction của finish_batch.",
          inputs: ["cursor", "watermarks", "batch_id"],
          outputs: ["None"],
          variables: [
            { name: "GREATEST", meaning: "Giữ mốc lớn hơn, chống lùi khi overlap." },
            { name: "last_batch_id", meaning: "Batch đã tiến mốc." }
          ],
          code: `INSERT INTO etl_watermark (source_name, watermark_at, last_batch_id)
VALUES (%s, %s, %s)
ON DUPLICATE KEY UPDATE
  watermark_at = GREATEST(
      COALESCE(watermark_at, VALUES(watermark_at)),
      VALUES(watermark_at)
  ),
  last_batch_id = VALUES(last_batch_id)`
        }
      ],
      lab: "watermark",
      missing: [
        { item: "Không có etl_watermark", consequence: "Không có mốc; incremental không hoạt động; full mỗi lần." },
        { item: "Không có read_watermarks", consequence: "Không biết since; nếu luôn None thì full snapshot, an toàn nhưng chậm." },
        { item: "Không có effective_since", consequence: "Mất overlap; late-arrival cũ hơn watermark bị bỏ sót." },
        { item: "Không có batch_source_maxima", consequence: "Không tiến được mốc, hoặc tiến sai nếu lấy max ngoài nguồn." },
        { item: "Watermark ghi ngoài transaction SUCCESS", consequence: "SUCCESS nhưng mốc cũ (chậm) hoặc mốc mới nhưng FAILED (mất dữ liệu)." }
      ],
      pitfalls: [
        "Dùng >= thay vì > sẽ đọc lại dòng đúng bằng watermark mỗi lần.",
        "Lấy MAX(updated_at) từ nguồn thay vì staging có thể nhảy qua dòng batch chưa thấy.",
        "Quên GREATEST khi overlap có thể làm watermark lùi.",
        "Timestamp hỏng bị loại khỏi watermark, nhưng vẫn phải được đưa vào staging để audit."
      ],
      related: ["extractStudents", "extractPayments", "finish", "cheat"]
    },

    sources: {
      title: "Hai nguồn dữ liệu",
      short: "Nguồn",
      phase: "extract",
      icon: "📄",
      tagline: "Cùng mô tả một sinh viên nhưng khác định dạng và chủ sở hữu.",
      summary:
        "Academic cung cấp CSV sinh viên; Finance cung cấp MySQL thanh toán. Hai nguồn không dùng chung schema, nên pipeline phải chuẩn hóa về canonical trước khi join.",
      metrics: [
        { label: "CSV", value: "60 dòng" },
        { label: "MySQL", value: "60 dòng" },
        { label: "Khóa SV", value: "ma_sv" },
        { label: "Khóa GD", value: "ma_giao_dich" }
      ],
      io: {
        input: ["data/raw/sinh_vien.csv", "payment_db.thanh_toan"],
        output: ["landing/students.csv", "landing/payments.jsonl"]
      },
      overview: [
        {
          type: "table",
          headers: ["Nguồn", "Định dạng", "Trường chính", "Dữ liệu bẩn cố ý"],
          rows: [
            ["Academic", "CSV UTF-8", "ma_sv, ho_ten, ngay_sinh, email, lop, khoa, updated_at", "SV-1, 31/02, thiếu mã, trùng"],
            ["Finance", "MySQL thanh_toan", "ma_giao_dich, ma_sinh_vien, so_tien, ngay_thanh_toan, hoc_ky, trang_thai, updated_at", "1.500.000, GD-1, orphan, tiền âm"]
          ]
        },
        {
          type: "callout",
          tone: "info",
          title: "Data ownership",
          text: "Academic là nguồn có thẩm quyền cho hồ sơ sinh viên; Finance là nguồn có thẩm quyền cho giao dịch. Pipeline không để nguồn này ghi đè dữ liệu của nguồn kia."
        }
      ],
      steps: [
        {
          title: "Đọc CSV",
          body: "Extract coi mọi ô là chuỗi thô, kể cả ngày và tiền. Việc ép kiểu thuộc transform."
        },
        {
          title: "Đọc MySQL",
          body: "Bảng nguồn cố ý để một số cột dạng VARCHAR để mô phỏng dữ liệu bẩn từ hệ thống cũ."
        },
        {
          title: "Giữ nguyên bản",
          body: "Landing và staging giữ nguyên giá trị gốc; không sửa nguồn tại chỗ."
        }
      ],
      functions: [],
      missing: [
        { item: "Thiếu một nguồn", consequence: "Không thể join sinh viên với giao dịch; pipeline vẫn có thể chạy một phần nhưng không đủ bài toán." },
        { item: "Không có updated_at", consequence: "Không có watermark, không xác định được bản mới hơn; chỉ chạy full." }
      ],
      related: ["extractStudents", "extractPayments", "staging"]
    },

    extractStudents: {
      title: "Extract CSV sinh viên",
      short: "Extract SV",
      phase: "extract",
      icon: "📥",
      tagline: "Đọc nguyên bản, kiểm header, lưu landing, đẩy staging.",
      summary:
        "extract_students() đọc CSV dạng bytes, decode UTF-8-SIG, băm SHA-256, tách record logic, kiểm header 7 cột, lọc theo since nếu incremental, rồi insert thô vào stg_sinh_vien.",
      metrics: [
        { label: "Input", value: "sinh_vien.csv" },
        { label: "Header", value: "7 cột" },
        { label: "Staging", value: "60 dòng" },
        { label: "Hash", value: "SHA-256" }
      ],
      io: {
        input: ["data/raw/sinh_vien.csv", "batch_id", "since"],
        output: ["artifacts/run_<id>/landing/students.csv", "stg_sinh_vien"]
      },
      overview: [
        {
          type: "p",
          text: "Extract cố tình <strong>không chuẩn hóa</strong>. Nó giữ <code>ma_sv_raw=' sv-1 '</code>, <code>so_tien_raw='1.500.000'</code> để transform có bằng chứng và có thể reject đúng lý do."
        }
      ],
      steps: [
        {
          title: "Đọc bytes + decode UTF-8-SIG",
          body: "<code>path.read_bytes()</code>; lỗi đọc → <code>INVALID_ENCODING</code>. Decode <code>utf-8-sig</code> để bỏ BOM. Lỗi decode → <code>INVALID_ENCODING</code>."
        },
        {
          title: "Băm SHA-256",
          body: "Hash của toàn bộ file được ghi log và lưu vào <code>etl_batch.source_file_hash</code>; dùng để đối chiếu file nguồn."
        },
        {
          title: "Tách record logic + header",
          body: "<code>split_records()</code> giữ nguyên field có dấu phẩy/newline trong ngoặc kép. <code>parse_record()</code> parse header; sai 7 cột → <code>INVALID_HEADER</code>."
        },
        {
          title: "Lọc since",
          body: "<code>_student_record_in_slice()</code>: since None → giữ tất cả; timestamp parse được → giữ nếu <code>&gt; since</code>; timestamp hỏng → vẫn giữ để audit."
        },
        {
          title: "Ghi landing",
          body: "Full: copy nguyên file. Incremental: <code>_write_student_slice()</code> chỉ ghi header + dòng được chọn."
        },
        {
          title: "Insert staging",
          body: "<code>executemany</code> vào <code>stg_sinh_vien</code> trong transaction. Cột thô + <code>row_no</code> + <code>raw_line</code>."
        }
      ],
      functions: [
        {
          name: "_parse_student_csv",
          file: "etl/extract.py",
          purpose: "Đọc, decode, băm, tách record và validate header; trả raw records.",
          inputs: ["path: Path"],
          outputs: ["(raw_bytes, digest, records)"],
          variables: [
            { name: "raw_bytes", meaning: "Nội dung file gốc." },
            { name: "digest", meaning: "SHA-256 hex của file." },
            { name: "raw_records", meaning: "Các record logic sau split." },
            { name: "header", meaning: "Danh sách 7 cột đã strip." },
            { name: "row_no", meaning: "Số thứ tự dòng dữ liệu, bắt đầu 1." }
          ],
          code: `raw_bytes = path.read_bytes()
text = raw_bytes.decode("utf-8-sig")
digest = hashlib.sha256(raw_bytes).hexdigest()
raw_records = [r for r in split_records(text) if r.strip()]
header = [c.strip() for c in parse_record(raw_records[0]).cells]
if tuple(header) != STUDENT_HEADER:
    raise ExtractError("INVALID_HEADER: ...")`
        },
        {
          name: "_student_record_in_slice",
          file: "etl/extract.py",
          purpose: "Quyết định một dòng CSV có thuộc cửa sổ incremental không.",
          inputs: ["record", "since", "settings"],
          outputs: ["bool"],
          variables: [
            { name: "since", meaning: "Lower bound; None là full." },
            { name: "updated_at", meaning: "Kết quả parse; None nếu hỏng." }
          ],
          code: `if since is None:
    return True
updated_at = parse_updated_at(record.get("updated_at"), settings)
return updated_at is None or updated_at > since`
        },
        {
          name: "extract_students",
          file: "etl/extract.py",
          purpose: "Điều phối parse, filter, landing và insert staging; trả số dòng.",
          inputs: ["batch_id", "settings", "since"],
          outputs: ["int (rows inserted)"],
          variables: [
            { name: "records", meaning: "Các dòng được chọn sau filter." },
            { name: "landing", meaning: "Đường dẫn landing của batch." },
            { name: "params", meaning: "Tuple cho executemany vào staging." }
          ]
        }
      ],
      missing: [
        { item: "Không có landing", consequence: "Mất bằng chứng nguồn lúc chạy; không replay/đối chiếu được." },
        { item: "Không có staging", consequence: "Transform phải đọc lại CSV; không có row_no/raw_line để reject." },
        { item: "Không check header", consequence: "Dữ liệu lệch cột đi vào transform với lỗi mơ hồ." }
      ],
      related: ["watermark", "staging", "transformStudents"]
    },

    extractPayments: {
      title: "Extract MySQL thanh toán",
      short: "Extract GD",
      phase: "extract",
      icon: "🗄️",
      tagline: "Kiểm schema trước, lọc theo watermark, lưu JSONL và staging.",
      summary:
        "extract_payments() kiểm tra information_schema trước khi đọc, query thanh_toan theo since, ghi JSONL, rồi insert thô vào stg_thanh_toan với raw_json.",
      metrics: [
        { label: "Input", value: "payment_db.thanh_toan" },
        { label: "Check", value: "INVALID_SCHEMA" },
        { label: "Staging", value: "60 dòng" },
        { label: "Landing", value: "payments.jsonl" }
      ],
      io: {
        input: ["payment_db.thanh_toan", "batch_id", "since"],
        output: ["landing/payments.jsonl", "stg_thanh_toan"]
      },
      overview: [
        {
          type: "p",
          text: "Điểm khác CSV: MySQL lọc được ngay trong DB, nên incremental chỉ fetch dòng mới. Nhưng trước đó phải kiểm schema để tránh đọc một bảng đã đổi cấu trúc."
        }
      ],
      steps: [
        {
          title: "verify_source_schema()",
          body: "Query <code>information_schema.columns</code> cho bảng <code>thanh_toan</code>. So sánh hai chiều: thiếu cột, thừa cột. Sai → <code>INVALID_SCHEMA</code> trước khi fetch/landing/staging."
        },
        {
          title: "_fetch_payment_records()",
          body: "SELECT các cột nguồn; nếu since khác None thêm <code>WHERE updated_at &gt; %s</code>; luôn <code>ORDER BY id</code>."
        },
        {
          title: "Ghi JSONL",
          body: "<code>_write_payments_jsonl()</code> ghi mỗi record một dòng JSON; giữ cả trường gốc để audit."
        },
        {
          title: "Insert staging",
          body: "<code>executemany</code> vào <code>stg_thanh_toan</code>, gồm <code>raw_json</code> là JSON của record nguồn."
        }
      ],
      functions: [
        {
          name: "verify_source_schema",
          file: "etl/extract.py",
          purpose: "Phát hiện schema drift trước khi đọc dữ liệu.",
          inputs: ["settings"],
          outputs: ["list[str] (actual columns)", "ExtractError INVALID_SCHEMA"],
          variables: [
            { name: "expected", meaning: "Danh sách cột từ config." },
            { name: "actual", meaning: "Cột thực tế từ information_schema." },
            { name: "missing", meaning: "Cột expected nhưng không có." },
            { name: "unexpected", meaning: "Cột actual nhưng không expected." }
          ]
        },
        {
          name: "_fetch_payment_records",
          file: "etl/extract.py",
          purpose: "Đọc bảng nguồn, áp since và serialize datetime.",
          inputs: ["settings", "since"],
          outputs: ["list[dict]"],
          variables: [
            { name: "columns", meaning: "PAYMENT_SOURCE_COLUMNS nối bằng dấu phẩy." },
            { name: "sql", meaning: "SELECT ... [WHERE updated_at > %s] ORDER BY id." },
            { name: "parameters", meaning: "Tuple chứa since nếu incremental." }
          ]
        },
        {
          name: "extract_payments",
          file: "etl/extract.py",
          purpose: "Điều phối schema check, fetch, JSONL và staging.",
          inputs: ["batch_id", "settings", "since"],
          outputs: ["int"],
          variables: [
            { name: "records", meaning: "Các dòng nguồn đã fetch." },
            { name: "landing", meaning: "payments.jsonl của batch." },
            { name: "params", meaning: "Tuple cho stg_thanh_toan." }
          ]
        }
      ],
      missing: [
        { item: "Không verify schema", consequence: "Nguồn đổi cột, extract chạy với dữ liệu thiếu; transform mới lỗi mơ hồ." },
        { item: "Không có raw_json", consequence: "Reject/audit mất ngữ cảnh nguồn." }
      ],
      related: ["watermark", "staging", "transformPayments"]
    },

    staging: {
      title: "Staging — bản sao thô",
      short: "Staging",
      phase: "extract",
      icon: "🧱",
      tagline: "Nơi transform đọc, không phải nguồn gốc.",
      summary:
        "stg_sinh_vien và stg_thanh_toan giữ dữ liệu thô + batch_id + row_no + raw_line/raw_json. Transform chỉ đọc staging, không đọc lại CSV/MySQL.",
      metrics: [
        { label: "Bảng", value: "2 staging" },
        { label: "Khóa", value: "batch_id + row_no" },
        { label: "Raw", value: "raw_line / raw_json" }
      ],
      io: {
        input: ["landing files", "extract params"],
        output: ["stg_sinh_vien", "stg_thanh_toan"]
      },
      overview: [
        {
          type: "table",
          headers: ["Bảng", "Cột tiêu biểu", "Mục đích"],
          rows: [
            ["stg_sinh_vien", "batch_id, row_no, ma_sv_raw, ho_ten_raw, ngay_sinh_raw, email_raw, lop_raw, khoa_raw, updated_at_raw, raw_line", "Giữ nguyên CSV để transform/reject"],
            ["stg_thanh_toan", "batch_id, row_no, ma_giao_dich_raw, ma_sv_raw, so_tien_raw, ngay_thanh_toan_raw, hoc_ky_raw, trang_thai_raw, updated_at_raw, raw_json", "Giữ nguyên MySQL để transform/reject"]
          ]
        },
        {
          type: "callout",
          tone: "info",
          title: "Vì sao không transform trực tiếp từ nguồn?",
          text: "Staging cho phép replay transform mà không đọc lại nguồn, giữ row_no/raw để reject, và tách lỗi extract khỏi lỗi nghiệp vụ."
        }
      ],
      steps: [
        { title: "Extract ghi staging", body: "Mỗi dòng nguồn thành một dòng staging với batch_id và row_no." },
        { title: "Transform đọc staging", body: "transform_students()/transform_payments() query theo batch_id, order by row_no." },
        { title: "Audit", body: "Khi có reject, raw_line/raw_json vẫn còn để đối chiếu." }
      ],
      functions: [],
      missing: [
        { item: "Không có staging", consequence: "Transform phải đọc lại CSV/MySQL; không replay, không row_no/raw audit." },
        { item: "Không có raw_line/raw_json", consequence: "Reject chỉ có dữ liệu đã parse, khó tìm dòng nguồn." }
      ],
      related: ["extractStudents", "extractPayments", "transformStudents"]
    },

    transformStudents: {
      title: "Transform sinh viên",
      short: "Transform SV",
      phase: "transform",
      icon: "🧹",
      tagline: "Từ chuỗi thô thành StudentCanonical + reject có lý do.",
      summary:
        "transform_students() đọc staging, kiểm CSV shape, chuẩn hóa từng trường, validate, dedup theo ma_sv, và kiểm tra bất biến input = valid + reject.",
      metrics: [
        { label: "Input", value: "60" },
        { label: "Valid", value: "51" },
        { label: "Reject", value: "9" },
        { label: "Warning email", value: "1" }
      ],
      io: {
        input: ["stg_sinh_vien theo batch_id"],
        output: ["51 StudentCanonical", "9 RejectRecord", "TransformResult"]
      },
      overview: [
        {
          type: "p",
          text: "Mỗi dòng staging đi qua một chuỗi quyết định: CSV có hợp lệ không → trường bắt buộc có đủ không → rule chuẩn hóa có qua không → có trùng không. Bản thắng được chọn theo <code>source_updated_at DESC, row_no DESC</code>."
        }
      ],
      steps: [
        {
          title: "_fetch_rows()",
          body: "Query <code>stg_sinh_vien WHERE batch_id=%s ORDER BY row_no, stg_id</code>. <code>input_count = len(rows)</code>."
        },
        {
          title: "Kiểm CSV shape",
          body: "<code>_csv_record()</code> phát hiện record malformed; <code>_csv_cell_count()</code> phát hiện thừa ô. Cả hai → reject <code>INVALID_CSV_ROW</code>, không để zip() cắt mất dữ liệu."
        },
        {
          title: "_build_student()",
          body: "Kiểm trường bắt buộc, gọi rule chuẩn hóa, tạo <code>StudentCanonical</code>. Email sai là warning, không reject."
        },
        {
          title: "Dedup",
          body: "Sort mỗi nhóm <code>ma_sv</code> theo <code>source_updated_at DESC, row_no DESC</code>; giữ bản đầu; bản còn lại là <code>DUPLICATE/SUPERSEDED</code>."
        },
        {
          title: "_finalize()",
          body: "Kiểm tra <code>input_count == valid_count + reject_count</code>. Nếu lệch, raise <code>TransformError</code> thay vì âm thầm mất dòng."
        }
      ],
      functions: [
        {
          name: "_build_student",
          file: "etl/transform.py",
          purpose: "Chuẩn hóa/validate một dòng staging thành StudentCanonical hoặc RuleError.",
          inputs: ["row: dict", "settings"],
          outputs: ["(StudentCanonical, warning | None)"],
          variables: [
            { name: "missing", meaning: "Các trường bắt buộc bị rỗng." },
            { name: "email", meaning: "Email đã normalize; None nếu sai." },
            { name: "warning", meaning: "INVALID_EMAIL nếu email sai." },
            { name: "source_updated_at", meaning: "Datetime dùng cho dedup/SCD2." }
          ]
        },
        {
          name: "deduplicate",
          file: "etl/transform.py",
          purpose: "Chọn bản thắng theo business key và tạo reject cho bản thua.",
          inputs: ["candidates", "key_attr", "source"],
          outputs: ["(kept, rejects)"],
          variables: [
            { name: "groups", meaning: "dict key -> danh sách Candidate." },
            { name: "ordered", meaning: "Sort giảm dần theo updated_at, row_no." },
            { name: "keeper", meaning: "Candidate được giữ." },
            { name: "duplicate", meaning: "Candidate bị SUPERSEDED." }
          ],
          code: `ordered = sorted(group, key=_candidate_sort_key, reverse=True)
keeper = ordered[0]
for duplicate in ordered[1:]:
    rejects.append(RejectRecord(
        rule_code="DUPLICATE",
        disposition="SUPERSEDED",
        reason="... kept row_no=...; superseded row_no=..."
    ))`
        },
        {
          name: "_finalize",
          file: "etl/transform.py",
          purpose: "Đảm bảo bất biến số dòng trước khi trả kết quả.",
          inputs: ["TransformResult"],
          outputs: ["TransformResult"],
          variables: [
            { name: "input_count", meaning: "Số dòng staging đọc vào." },
            { name: "valid_count", meaning: "Số canonical giữ lại." },
            { name: "reject_count", meaning: "Số reject tạo ra." }
          ]
        }
      ],
      missing: [
        { item: "Không dedup", consequence: "Hai dòng cùng ma_sv có thể insert hai version 1; unique (ma_sv, version) làm batch fail." },
        { item: "Không validate", consequence: "Dữ liệu sai kiểu/ngày vào canonical/SCD2; lỗi muộn và khó truy." },
        { item: "Không _finalize", consequence: "Mất dòng mà không biết; báo cáo đối soát sai." }
      ],
      related: ["rejects", "loadStudents", "dqGate"]
    },

    transformPayments: {
      title: "Transform thanh toán",
      short: "Transform GD",
      phase: "transform",
      icon: "💳",
      tagline: "Chuẩn hóa, kiểm orphan, chọn bản mới nhất theo mã giao dịch.",
      summary:
        "transform_payments() cần known_student_ids (valid students + dim hiện có), chuẩn hóa từng giao dịch, reject ORPHAN_STUDENT nếu không tìm thấy sinh viên, rồi dedup theo ma_giao_dich.",
      metrics: [
        { label: "Input", value: "60" },
        { label: "Valid", value: "47" },
        { label: "Reject", value: "13" },
        { label: "Orphan", value: "2" }
      ],
      io: {
        input: ["stg_thanh_toan", "known_student_ids"],
        output: ["47 PaymentCanonical", "13 RejectRecord", "TransformResult"]
      },
      overview: [
        {
          type: "callout",
          tone: "info",
          title: "Vì sao known_student_ids phải hợp hai tập?",
          text: "Valid students của batch hiện tại + ma_sv đã có trong dim. Nếu chỉ dùng batch hiện tại, payment của sinh viên cũ nhưng không có trong slice hôm nay sẽ bị orphan sai. Nếu chỉ dùng dim, sinh viên mới chưa kịp load sẽ bị orphan."
        }
      ],
      steps: [
        {
          title: "Tạo known_student_ids",
          body: "<code>{s.ma_sv for s in valid_students} | get_existing_student_ids()</code>. Hàm sau query <code>dim_sinh_vien</code>."
        },
        {
          title: "_build_payment()",
          body: "Chuẩn hóa mã GD, mã SV, tiền, ngày, học kỳ, trạng thái; nếu <code>ma_sv not in known_student_ids</code> → <code>ORPHAN_STUDENT</code>."
        },
        {
          title: "Dedup theo ma_giao_dich",
          body: "Cùng mã giao dịch: giữ bản mới nhất theo <code>source_updated_at</code>; bản cũ <code>DUPLICATE/SUPERSEDED</code>."
        },
        {
          title: "_finalize()",
          body: "Kiểm tra input = valid + reject. Kết quả 47 valid, 13 reject."
        }
      ],
      functions: [
        {
          name: "_build_payment",
          file: "etl/transform.py",
          purpose: "Chuẩn hóa/validate payment và kiểm orphan.",
          inputs: ["row", "settings", "known_student_ids"],
          outputs: ["PaymentCanonical", "RuleError"],
          variables: [
            { name: "ma_sv", meaning: "Mã sinh viên đã chuẩn hóa." },
            { name: "so_tien", meaning: "Số nguyên VND, >0, <=1e9." },
            { name: "hoc_ky", meaning: "YYYY-HK1/2." },
            { name: "trang_thai", meaning: "SUCCESS/PENDING/FAILED." }
          ]
        },
        {
          name: "get_existing_student_ids",
          file: "etl/load.py",
          purpose: "Lấy các ma_sv đã có trong dim để tránh orphan giả.",
          inputs: ["settings"],
          outputs: ["set[str]"],
          variables: [
            { name: "ma_sv", meaning: "Business key hiện có trong dim_sinh_vien." }
          ]
        }
      ],
      missing: [
        { item: "Không kiểm orphan", consequence: "Payment không có sinh viên sẽ đụng FK fact -> dim và làm load fail." },
        { item: "Không dedup", consequence: "Hai dòng cùng ma_giao_dich đụng unique fact, batch fail." }
      ],
      related: ["loadPayments", "rejects", "dqGate"]
    },

    rejects: {
      title: "Reject log",
      short: "etl_reject",
      phase: "transform",
      icon: "🚫",
      tagline: "Mọi dòng bị loại phải giải thích được vì sao.",
      summary:
        "RejectRecord giữ source, row_no, raw, rule_code, reason, disposition. load_rejects() ghi bằng connection/transaction riêng để reject sống sót khi transaction dim/fact rollback.",
      metrics: [
        { label: "Transform reject", value: "22" },
        { label: "Stale lần 2", value: "98" },
        { label: "Tổng batch lần 2", value: "120" },
        { label: "Bảng", value: "etl_reject" }
      ],
      io: {
        input: ["RejectRecord từ transform/load"],
        output: ["etl_reject", "rejects.csv"]
      },
      overview: [
        {
          type: "table",
          headers: ["rule_code", "disposition", "Ý nghĩa"],
          rows: [
            ["MISSING_REQUIRED_FIELD", "REJECTED", "Thiếu trường bắt buộc"],
            ["INVALID_DATE / FUTURE_DATE", "REJECTED", "Ngày sai/không tồn tại/ở tương lai"],
            ["INVALID_AMOUNT / INVALID_STATUS / INVALID_SEMESTER", "REJECTED", "Sai miền giá trị"],
            ["INVALID_STUDENT_ID / INVALID_PAYMENT_ID", "REJECTED", "Sai định dạng business key"],
            ["ORPHAN_STUDENT", "REJECTED", "Payment không có sinh viên"],
            ["DUPLICATE", "SUPERSEDED", "Bị bản mới hơn thay thế"],
            ["STALE_RECORD", "SKIPPED", "Bản ghi không mới hơn bản đã có"],
            ["INVALID_EMAIL", "WARNING", "Không reject; email = NULL"]
          ]
        }
      ],
      steps: [
        {
          title: "Transform tạo RejectRecord",
          body: "Mỗi lỗi có <code>rule_code</code> cố định, <code>reason</code> ngắn, <code>raw</code> để tra lại dòng nguồn."
        },
        {
          title: "load_rejects()",
          body: "Mở connection riêng, transaction riêng; insert <code>batch_id, source, row_no, raw_record, rule_code, reason, disposition, dedup_key</code>."
        },
        {
          title: "_reject_dedup_key()",
          body: "Chỉ STALE_RECORD có dedup_key SHA-256; <code>ON DUPLICATE KEY UPDATE dedup_key=dedup_key</code> để retry không nhân đôi stale. Transform reject có dedup_key NULL nên MySQL cho phép nhiều NULL."
        },
        {
          title: "Sống sót rollback",
          body: "Reject được commit trước transaction dim/fact; nếu load rollback, reject vẫn còn."
        }
      ],
      functions: [
        {
          name: "load_rejects",
          file: "etl/load.py",
          purpose: "Ghi reject trên connection/transaction độc lập.",
          inputs: ["rejects", "batch_id", "settings"],
          outputs: ["int (rows written)"],
          variables: [
            { name: "raw_record", meaning: "JSON của dòng nguồn." },
            { name: "disposition", meaning: "REJECTED / SUPERSEDED / SKIPPED." },
            { name: "dedup_key", meaning: "Chỉ stale mới có; chống nhân đôi khi retry." }
          ]
        },
        {
          name: "get_stale_rejects",
          file: "etl/load.py",
          purpose: "Đọc lại STALE_RECORD của batch sau khi transaction commit.",
          inputs: ["batch_id", "settings"],
          outputs: ["list[RejectRecord]"],
          variables: [
            { name: "batch_id", meaning: "Batch cần đọc stale." }
          ]
        }
      ],
      missing: [
        { item: "Reject cùng transaction dim/fact", consequence: "Load rollback → mất reject → không có audit." },
        { item: "Không dedup_key cho stale", consequence: "Retry transient có thể nhân đôi dòng stale trong etl_reject." }
      ],
      related: ["stale", "artifacts", "dqGate"]
    },

    dqGate: {
      title: "DQ gate — 5 chiều chất lượng",
      short: "DQ gate",
      phase: "transform",
      icon: "🛡️",
      tagline: "Đủ tốt để nạp hay không, do policy quyết định.",
      summary:
        "build_dq_report() tính completeness, validity, uniqueness, consistency, timeliness. evaluate_dq_gate() so với ngưỡng; policy warn chỉ log, policy fail dừng trước dim/fact.",
      metrics: [
        { label: "Completeness", value: "0.9150" },
        { label: "Validity", value: "0.8167" },
        { label: "Uniqueness", value: "0.9667" },
        { label: "Consistency", value: "0.9833" },
        { label: "Timeliness", value: "0.9833" }
      ],
      io: {
        input: ["TransformResult students", "TransformResult payments", "settings.dq_*"],
        output: ["dq_report.json", "DqGateResult", "có thể DqThresholdError"]
      },
      overview: [
        {
          type: "table",
          headers: ["Chiều", "Công thức", "Giá trị batch mẫu"],
          rows: [
            ["Completeness", "1 − ô rỗng optional / (3 × valid students)", "0.9150"],
            ["Validity", "(valid students + valid payments) / tổng input", "0.8167"],
            ["Uniqueness", "1 − DUPLICATE / tổng input", "0.9667"],
            ["Consistency", "1 − ORPHAN_STUDENT / tổng input", "0.9833"],
            ["Timeliness", "1 − FUTURE_DATE / tổng input", "0.9833"]
          ]
        },
        {
          type: "callout",
          tone: "warn",
          title: "Policy trong demo",
          text: "Config đang để <code>policy: warn</code>, nên validity 0.8167 dưới ngưỡng 0.90 vẫn chỉ log và load tiếp. Nếu đổi sang <code>fail</code>, batch này sẽ dừng trước dim/fact."
        }
      ],
      steps: [
        {
          title: "_dimension_details()",
          body: "Tính tử/mẫu thô cho từng chiều từ <code>TransformResult</code> và load stats. Mẫu bằng 0 → dimension None, không bị coi là breach."
        },
        {
          title: "_dimensions()",
          body: "Chuyển details thành điểm 0..1. Validity là tỷ lệ thuận; các chiều còn lại là 1 − lỗi/tổng."
        },
        {
          title: "evaluate_dq_gate()",
          body: "So từng dimension với <code>dq.min_thresholds</code>. Trả <code>DqGateResult(policy, minimums, breaches)</code>."
        },
        {
          title: "Policy fail",
          body: "Pipeline ghi <code>dq_report.json</code>, <code>rejects.csv</code>, <code>counts.json</code> FAILED rồi raise <code>DqThresholdError</code> trước <code>_load_dim_fact()</code>."
        }
      ],
      functions: [
        {
          name: "build_dq_report",
          file: "etl/dq.py",
          purpose: "Tạo báo cáo JSON đầy đủ: counts, reconciliation, reject_by_code, 5 dimensions, flags, gate.",
          inputs: ["students", "payments", "load_stats", "settings", "extra_rejects"],
          outputs: ["dict"],
          variables: [
            { name: "dimension_details", meaning: "Tử/mẫu thô của 5 chiều." },
            { name: "dimensions", meaning: "Điểm 0..1." },
            { name: "reject_by_code", meaning: "Gồm cả stale nếu extra_rejects." },
            { name: "gate", meaning: "policy, minimums, breached, failed." }
          ]
        },
        {
          name: "evaluate_dq_gate",
          file: "etl/dq.py",
          purpose: "So điểm với ngưỡng và quyết định fail theo policy.",
          inputs: ["dimensions", "settings"],
          outputs: ["DqGateResult"],
          variables: [
            { name: "policy", meaning: "warn hoặc fail." },
            { name: "minimums", meaning: "Ngưỡng từng chiều." },
            { name: "breaches", meaning: "Các chiều dưới ngưỡng." }
          ]
        }
      ],
      lab: "dq",
      missing: [
        { item: "Không có DQ", consequence: "Dữ liệu 80% lỗi vẫn vào kho; không có bằng chứng chất lượng." },
        { item: "Không có policy fail", consequence: "Chỉ báo cáo, không chặn được batch xấu." }
      ],
      related: ["baseline", "artifacts", "finish"]
    },

    baseline: {
      title: "Checksum baseline",
      short: "Baseline",
      phase: "transform",
      icon: "🧾",
      tagline: "Trước khi load, ghi lại dấu vân tay của dữ liệu hợp lệ.",
      summary:
        "write_checksum_baseline() ghi verify_baseline.json từ valid payments trước khi load. verify_batch() sau này tính lại checksum trên các dòng fact còn thuộc batch và so sánh.",
      metrics: [
        { label: "File", value: "verify_baseline.json" },
        { label: "Hash", value: "SHA-256" },
        { label: "Trường", value: "ma_giao_dich, ma_sv, so_tien" }
      ],
      io: {
        input: ["valid_payments", "batch_id", "artifacts_dir"],
        output: ["verify_baseline.json"]
      },
      overview: [
        {
          type: "p",
          text: "Nếu không có baseline, verify chỉ có thể so bảng với chính nó, luôn pass. Baseline chụp dữ liệu trước khi ghi để phát hiện sửa số tiền/mã giao dịch sau đó."
        }
      ],
      steps: [
        { title: "Chụp canonical payments", body: "Chỉ dùng các payment đã valid, không đọc lại fact." },
        { title: "Tính checksum", body: "Sắp theo <code>ma_giao_dich</code>, hash các trường <code>ma_giao_dich, ma_sv, so_tien</code>." },
        { title: "Ghi file", body: "Lưu row_count, checksum, canonical rows vào <code>verify_baseline.json</code>." },
        { title: "Verify so sánh", body: "verify_batch() đọc baseline, tính lại trên các fact còn thuộc batch; lệch → fail." }
      ],
      functions: [
        {
          name: "write_checksum_baseline",
          file: "etl/verify.py",
          purpose: "Ghi baseline trước load để verify có thể phát hiện thay đổi.",
          inputs: ["batch_id", "artifacts_dir", "settings", "payments"],
          outputs: ["None"],
          variables: [
            { name: "checksum", meaning: "SHA-256 trên các dòng canonical." },
            { name: "row_count", meaning: "Số payment valid." }
          ]
        }
      ],
      missing: [
        { item: "Không có baseline", consequence: "Verify không chứng minh được số tiền không bị sửa; chỉ so bảng với chính nó." }
      ],
      related: ["ops", "dqGate"]
    },

    transaction: {
      title: "Transaction dim + fact",
      short: "Transaction",
      phase: "load",
      icon: "🔁",
      tagline: "Hoặc cả hai cùng sống, hoặc cả hai cùng rollback.",
      summary:
        "_load_dim_fact() mở một transaction trên target; load_students() và load_payments() dùng chung connection. mid_load chèn lỗi sau students để chứng minh rollback.",
      metrics: [
        { label: "Đơn vị", value: "dim + fact" },
        { label: "Connection", value: "1" },
        { label: "mid_load", value: "rollback cả hai" }
      ],
      io: {
        input: ["valid_students", "valid_payments", "batch_id"],
        output: ["dim_sinh_vien", "fact_thanh_toan", "LoadStats"],
        note: "Stale reject ghi trên connection riêng nên vẫn còn sau rollback."
      },
      overview: [
        {
          type: "code",
          lang: "python",
          title: "etl/pipeline.py::_load_dim_fact",
          code: `with target_connection(settings) as connection:
    with transaction(connection):
        student_stats = load_students(..., connection=connection)
        if chaos == "mid_load":
            raise LoadError("chaos mid_load: ...")
        payment_stats = load_payments(..., connection=connection)
stale_rejects = get_stale_rejects(batch_id, settings)`
        }
      ],
      steps: [
        { title: "Một connection", body: "Cả load_students và load_payments nhận cùng connection; không tự commit." },
        { title: "Một transaction", body: "transaction() begin; nếu exception → rollback; nếu thành công → commit." },
        { title: "mid_load", body: "Raise sau students, trước payments. Transaction rollback, dim/fact không đổi; stale reject của students đã ghi trên connection riêng vẫn còn." },
        { title: "Retry cả unit", body: "Nếu lỗi transient, retry mở connection/transaction mới cho cả dim+fact, không retry một câu lệnh trong transaction đã abort." }
      ],
      functions: [
        {
          name: "_load_dim_fact",
          file: "etl/pipeline.py",
          purpose: "Điều phối load dim + fact trong một transaction, rồi đọc stale reject sau commit.",
          inputs: ["settings", "batch_id", "students", "payments", "chaos"],
          outputs: ["(student_stats, payment_stats, stale_rejects)"],
          variables: [
            { name: "connection", meaning: "Connection target dùng chung." },
            { name: "student_stats", meaning: "LoadStats của dim." },
            { name: "payment_stats", meaning: "LoadStats của fact." },
            { name: "stale_rejects", meaning: "Đọc sau commit." }
          ]
        }
      ],
      missing: [
        { item: "Không transaction", consequence: "Students commit, payments fail → dim mới, fact thiếu; lần sau students bị stale skip, kho lệch." },
        { item: "Retry từng statement trong transaction đã abort", consequence: "MySQL transaction đã rollback; retry statement vẫn fail." }
      ],
      related: ["loadStudents", "loadPayments", "chaos"]
    },

    loadStudents: {
      title: "Load dim — SCD Type 2",
      short: "Load SCD2",
      phase: "load",
      icon: "🧬",
      tagline: "Giữ lịch sử: bản cũ đóng, bản mới mở, version tăng.",
      summary:
        "_apply_students() đọc toàn bộ version hiện có, tìm bản đang mở, so source_updated_at, đóng bản cũ và chèn version mới nếu thuộc tính đổi. Stale/equal bị skip và ghi STALE_RECORD.",
      metrics: [
        { label: "Lần 1", value: "51 SV" },
        { label: "Inserted", value: "51 version 1" },
        { label: "Cập nhật", value: "close + insert" },
        { label: "Stale lần 2", value: "51" }
      ],
      io: {
        input: ["51 StudentCanonical", "dim_sinh_vien hiện có"],
        output: ["dim_sinh_vien", "LoadStats", "STALE_RECORD"]
      },
      overview: [
        {
          type: "table",
          headers: ["Trường", "Ý nghĩa"],
          rows: [
            ["student_sk", "Surrogate key cho từng version"],
            ["ma_sv", "Business key"],
            ["valid_from", "Bắt đầu hiệu lực"],
            ["valid_to", "Kết thúc hiệu lực; NULL = đang mở"],
            ["is_current", "1 nếu là bản đang mở"],
            ["version", "Số phiên bản theo ma_sv"]
          ]
        }
      ],
      steps: [
        { title: "_fetch_student_history()", body: "SELECT toàn bộ dim, gom <code>{ma_sv: [versions]}</code>." },
        { title: "Chưa có lịch sử", body: "Insert version 1, <code>valid_from=source_updated_at or now</code>, <code>valid_to=NULL</code>, <code>is_current=1</code>; inserted++." },
        { title: "_open_version()", body: "Tìm bản <code>is_current=1 AND valid_to IS NULL</code>. Nếu không có, raise LoadError." },
        { title: "_is_stale()", body: "Incoming None → stale; existing None → không stale; incoming ≤ existing → stale. Stale → skipped++, tạo STALE_RECORD." },
        { title: "_attributes_changed()", body: "So ho_ten, ngay_sinh, email, lop, khoa. Không đổi → skipped++, không reject." },
        { title: "Transition", body: "_transition_timestamp() tránh khoảng âm; _close_student_version() set valid_to + is_current=0; _insert_student_version() version+1." },
        { title: "Bulk/sequential", body: "Unique key dùng executemany theo lô 1.000; nếu input có key lặp, dùng _apply_students_sequential để giữ thứ tự version." },
        { title: "Stale reject", body: "_write_stale_rejects() ghi trên connection riêng, sống sót nếu transaction rollback." }
      ],
      functions: [
        {
          name: "_apply_students",
          file: "etl/load.py",
          purpose: "Áp toàn bộ StudentCanonical vào dim theo SCD2; trả stats + stale rejects.",
          inputs: ["connection", "students", "batch_id"],
          outputs: ["(LoadStats, list[RejectRecord])"],
          variables: [
            { name: "history", meaning: "Toàn bộ version theo ma_sv." },
            { name: "current", meaning: "Bản đang mở." },
            { name: "close_rows", meaning: "Các (valid_to, student_sk) cần đóng." },
            { name: "insert_rows", meaning: "Các version mới cần chèn." }
          ]
        },
        {
          name: "_is_stale",
          file: "etl/load.py",
          purpose: "Quyết định incoming có được phép ghi đè/version không.",
          inputs: ["incoming", "existing"],
          outputs: ["bool"],
          variables: [
            { name: "incoming", meaning: "source_updated_at của canonical." },
            { name: "existing", meaning: "source_updated_at của bản đang mở." }
          ],
          code: `if incoming is None:
    return True
if existing is None:
    return False
return incoming <= existing`
        },
        {
          name: "_attributes_changed",
          file: "etl/load.py",
          purpose: "Tránh tạo version mới khi timestamp mới nhưng dữ liệu không đổi.",
          inputs: ["student", "version"],
          outputs: ["bool"],
          variables: [
            { name: "_STUDENT_ATTRIBUTES", meaning: "ho_ten, ngay_sinh, email, lop, khoa." }
          ]
        },
        {
          name: "_transition_timestamp",
          file: "etl/load.py",
          purpose: "Đảm bảo valid_from mới > valid_from cũ, tránh khoảng âm.",
          inputs: ["incoming", "current_valid_from"],
          outputs: ["datetime"],
          variables: [
            { name: "incoming", meaning: "Mốc source_updated_at mới." },
            { name: "current_valid_from", meaning: "Mốc bắt đầu bản đang mở." }
          ]
        }
      ],
      lab: "scd2",
      missing: [
        { item: "Không _is_stale", consequence: "Bản cũ ghi đè bản mới; lịch sử SCD2 sai; fact có thể trỏ sai version." },
        { item: "Không _attributes_changed", consequence: "Timestamp mới nhưng dữ liệu không đổi vẫn tạo version mới, phình dim." },
        { item: "Không transaction", consequence: "Close bản cũ nhưng insert bản mới fail → mất bản đang mở." }
      ],
      related: ["loadPayments", "transaction", "stale"]
    },

    loadPayments: {
      title: "Load fact — chọn phiên bản theo ngày",
      short: "Load fact",
      phase: "load",
      icon: "💰",
      tagline: "Fact phải trỏ đúng hồ sơ sinh viên tại ngày giao dịch.",
      summary:
        "_apply_payments() đọc version payment hiện có, đọc lịch sử sinh viên, chọn student_sk theo valid_from ≤ ngày giao dịch < valid_to, rồi insert/update/skip.",
      metrics: [
        { label: "Lần 1", value: "47 GD" },
        { label: "Inserted", value: "47" },
        { label: "Stale lần 2", value: "47" },
        { label: "Unique", value: "ma_giao_dich" }
      ],
      io: {
        input: ["47 PaymentCanonical", "dim_sinh_vien history"],
        output: ["fact_thanh_toan", "LoadStats", "STALE_RECORD"]
      },
      overview: [
        {
          type: "code",
          lang: "sql",
          title: "Fact insert/update",
          code: `INSERT INTO fact_thanh_toan
  (ma_giao_dich, student_sk, so_tien, ngay_thanh_toan, hoc_ky,
   trang_thai, source_updated_at, etl_batch_id)
VALUES (...);

UPDATE fact_thanh_toan
SET student_sk=%s, so_tien=%s, ngay_thanh_toan=%s, hoc_ky=%s,
    trang_thai=%s, source_updated_at=%s, etl_batch_id=%s
WHERE ma_giao_dich=%s;`
        }
      ],
      steps: [
        { title: "_fetch_payment_versions()", body: "Map <code>ma_giao_dich -> source_updated_at</code> từ fact hiện có." },
        { title: "_fetch_student_history()", body: "Lấy tất cả version dim để chọn student_sk." },
        { title: "_resolve_student_sk()", body: "Chọn version có <code>valid_from ≤ ngày giao dịch < valid_to</code>; fallback earliest/latest nếu không phủ." },
        { title: "Insert/update/skip", body: "Mới → insert; đã có + mới hơn → update; stale/equal → skip + STALE_RECORD." },
        { title: "Bulk", body: "Insert/update theo lô; key lặp trong input dùng update tuần tự để giữ thứ tự." }
      ],
      functions: [
        {
          name: "_apply_payments",
          file: "etl/load.py",
          purpose: "Áp payment vào fact, chọn student_sk theo ngày, trả stats + stale.",
          inputs: ["connection", "payments", "batch_id"],
          outputs: ["(LoadStats, list[RejectRecord])"],
          variables: [
            { name: "versions", meaning: "ma_giao_dich -> source_updated_at." },
            { name: "student_history", meaning: "ma_sv -> danh sách version." },
            { name: "student_sk", meaning: "Version sinh viên đúng ngày giao dịch." }
          ]
        },
        {
          name: "_resolve_student_sk",
          file: "etl/load.py",
          purpose: "Chọn surrogate key của dim theo ngày giao dịch (as-of).",
          inputs: ["versions", "payment_date"],
          outputs: ["int student_sk"],
          variables: [
            { name: "at", meaning: "datetime.combine(payment_date, 00:00)." },
            { name: "covering", meaning: "Version có valid_from ≤ at < valid_to." },
            { name: "started", meaning: "Fallback các version đã bắt đầu." }
          ],
          code: `at = datetime.combine(payment_date, time.min)
covering = [
    v for v in versions
    if v["valid_from"] <= at
    and (v["valid_to"] is None or at < v["valid_to"])
]
if covering:
    chosen = max(covering, key=lambda v: (v["valid_from"], v["version"], v["student_sk"]))
    return int(chosen["student_sk"])`
        }
      ],
      missing: [
        { item: "Không resolve as-of", consequence: "Fact trỏ version mới nhất, sai lịch sử khi sinh viên đổi thông tin." },
        { item: "Không kiểm student history", consequence: "student_sk None/không tồn tại → FK fail hoặc fact mồ côi." }
      ],
      related: ["loadStudents", "transaction", "stale"]
    },

    stale: {
      title: "STALE_RECORD và bài toán 22 vs 120",
      short: "Stale 22/120",
      phase: "load",
      icon: "🧊",
      tagline: "Không phải cứ reject nhiều là dữ liệu xấu.",
      summary:
        "Lần 2, transform vẫn tạo 22 reject; load skip 98 bản ghi đã có và ghi 98 STALE_RECORD. Vì vậy batch.rejected=120, etl_reject=120, rejects.csv=120, nhưng counts.json chỉ 22.",
      metrics: [
        { label: "Transform reject", value: "22" },
        { label: "Stale", value: "98" },
        { label: "Batch rejected", value: "120" },
        { label: "counts.json", value: "22" }
      ],
      io: {
        input: ["LoadStats.skipped", "STALE_RECORD"],
        output: ["etl_reject", "rejects.csv", "batch.rejected"]
      },
      overview: [
        {
          type: "table",
          headers: ["Nơi đếm", "Giá trị", "Phạm vi"],
          rows: [
            ["counts.json", "22", "Chỉ reject transform"],
            ["etl_batch.rejected", "120", "Transform + load-time stale"],
            ["etl_reject", "120", "22 reject + 98 stale"],
            ["rejects.csv", "120", "Cùng nguồn etl_reject"],
            ["dq_report.reject_by_code.STALE_RECORD", "98", "Stale trong batch"]
          ]
        },
        {
          type: "callout",
          tone: "warn",
          title: "Đừng so counts.json với batch.rejected trực tiếp",
          text: "Hai bộ đếm đo hai phạm vi khác nhau. Đây là điểm rất dễ bị hỏi khi bảo vệ."
        }
      ],
      steps: [
        { title: "Load skip", body: "Khi incoming ≤ existing, _apply_students/_apply_payments tăng skipped và tạo _stale_reject()." },
        { title: "_stale_reject", body: "rule_code=STALE_RECORD, disposition=SKIPPED, reason nêu timestamp incoming/existing." },
        { title: "Ghi durable", body: "_write_stale_rejects() gọi load_rejects() trên connection riêng." },
        { title: "Đọc lại", body: "get_stale_rejects() sau commit; pipeline cộng vào all_reject_rows và batch.rejected." },
        { title: "DQ report", body: "extra_rejects=stale chỉ cộng vào reject_by_code; scorecard không tính stale là lỗi chất lượng." }
      ],
      functions: [
        {
          name: "_stale_reject",
          file: "etl/load.py",
          purpose: "Tạo RejectRecord cho bản ghi không được ghi đè.",
          inputs: ["source", "raw", "incoming", "existing"],
          outputs: ["RejectRecord"],
          variables: [
            { name: "rule_code", meaning: "STALE_RECORD." },
            { name: "disposition", meaning: "SKIPPED." },
            { name: "row_no", meaning: "None vì canonical không mang row_no." }
          ]
        },
        {
          name: "get_stale_rejects",
          file: "etl/load.py",
          purpose: "Đọc lại stale của batch sau commit để artifact/batch khớp etl_reject.",
          inputs: ["batch_id", "settings"],
          outputs: ["list[RejectRecord]"],
          variables: [
            { name: "_SELECT_STALE_REJECTS_SQL", meaning: "WHERE batch_id=%s AND rule_code='STALE_RECORD'." }
          ]
        }
      ],
      missing: [
        { item: "Không đọc stale sau commit", consequence: "etl_reject có 120 nhưng batch.rejected/rejects.csv chỉ 22; artifact lệch." },
        { item: "Không tách stale khỏi DQ", consequence: "Idempotency bị tính là lỗi chất lượng, scorecard sai." }
      ],
      related: ["rejects", "artifacts", "cheat"]
    },

    idempotency: {
      title: "Idempotency — chạy lại không nhân đôi",
      short: "Idempotency",
      phase: "audit",
      icon: "🔁",
      tagline: "Lần 2 inserted=0, nhưng không phải vì truncate.",
      summary:
        "Idempotent load dựa trên ba lớp: unique business key ở database, source_updated_at để biết bản nào mới, và upsert/SCD2 thay vì truncate. Chạy lại cùng dữ liệu cho cùng trạng thái kho.",
      metrics: [
        { label: "Lần 1", value: "inserted 98" },
        { label: "Lần 2", value: "inserted 0" },
        { label: "dim / fact", value: "51 / 47" },
        { label: "Sửa 1 GD", value: "updated 1" }
      ],
      io: {
        input: ["valid_students", "valid_payments", "dim/fact hiện có"],
        output: ["LoadStats", "STALE_RECORD", "batch counts"]
      },
      overview: [
        {
          type: "callout",
          tone: "warn",
          title: "Đừng hiểu sai inserted=0",
          text: "Lần 2 không nạp dòng mới vì tất cả business key đã tồn tại và source_updated_at không mới hơn. Đây là idempotency, không phải lỗi hay bỏ dữ liệu."
        },
        {
          type: "table",
          headers: ["Lần chạy", "inserted", "updated", "skipped", "stale", "dim/fact"],
          rows: [
            ["Lần 1, DB sạch", "98", "0", "0", "0", "51 / 47"],
            ["Lần 2, cùng dữ liệu", "0", "0", "98", "98", "51 / 47"],
            ["Sửa 1 payment mới hơn", "0", "1", "97", "97", "51 / 47"]
          ]
        }
      ],
      steps: [
        { title: "Unique business key", body: "<code>dim_sinh_vien</code> unique <code>(ma_sv, version)</code>; <code>fact_thanh_toan</code> unique <code>ma_giao_dich</code>. Đây là chốt chặn cuối cùng." },
        { title: "source_updated_at", body: "<code>_is_stale()</code> so incoming với existing; bằng hoặc cũ hơn thì skip + <code>STALE_RECORD</code>." },
        { title: "Upsert/SCD2", body: "Không truncate. Dim đóng/mở version; fact insert/update theo khóa giao dịch." },
        { title: "Watermark", body: "Incremental chỉ đọc phần mới; watermark chỉ tiến khi batch SUCCESS." }
      ],
      functions: [
        {
          name: "_is_stale",
          file: "etl/load.py",
          purpose: "Chặn bản cũ/equal ghi đè bản mới.",
          inputs: ["incoming", "existing"],
          outputs: ["bool"],
          variables: [
            { name: "incoming", meaning: "source_updated_at của canonical." },
            { name: "existing", meaning: "source_updated_at của bản đang có." }
          ]
        },
        {
          name: "load_students / load_payments",
          file: "etl/load.py",
          purpose: "Áp canonical vào dim/fact theo SCD2/upsert, trả LoadStats.",
          inputs: ["records", "batch_id", "connection"],
          outputs: ["LoadStats", "STALE_RECORD"],
          variables: [
            { name: "inserted", meaning: "Key mới / version 1." },
            { name: "updated", meaning: "Version mới hoặc fact mới hơn." },
            { name: "skipped", meaning: "Stale/equal hoặc không đổi." }
          ]
        }
      ],
      lab: "idempotency",
      missing: [
        { item: "Không unique key", consequence: "Chạy lại có thể nhân đôi dim/fact." },
        { item: "Không source_updated_at", consequence: "Không biết bản nào mới; dễ ghi đè sai." },
        { item: "Truncate trước khi nạp", consequence: "Mất dữ liệu cũ, không chứng minh được idempotency thật." }
      ],
      related: ["loadStudents", "loadPayments", "stale", "watermark"]
    },

    artifacts: {
      title: "Artifacts - bằng chứng từng bước",
      short: "Artifacts",
      phase: "audit",
      icon: "📦",
      tagline: "Mỗi batch để lại log, landing, DQ, reject và counts.",
      summary:
        "Pipeline ghi artifacts/run_<batch_id>/ gồm etl.log, landing/, dq_report.json, rejects.csv, counts.json, verify_baseline.json. Đây là bằng chứng để đối chiếu với etl_batch/etl_reject.",
      metrics: [
        { label: "Thư mục", value: "run_<id>" },
        { label: "Log", value: "etl.log" },
        { label: "Báo cáo", value: "dq_report.json" },
        { label: "Đối soát", value: "counts.json" }
      ],
      io: {
        input: ["TransformResult", "LoadStats", "stale rejects"],
        output: ["etl.log", "landing/", "dq_report.json", "rejects.csv", "counts.json", "verify_baseline.json"]
      },
      overview: [
        {
          type: "table",
          headers: ["File", "Nội dung", "Dùng để"],
          rows: [
            ["etl.log", "Log có batch_id, từng bước, lỗi", "Debug/audit"],
            ["landing/students.csv", "Slice CSV đã extract", "Đối chiếu nguồn"],
            ["landing/payments.jsonl", "Slice MySQL đã extract", "Đối chiếu nguồn"],
            ["dq_report.json", "5 chiều, reject_by_code, reconciliation, gate", "Chất lượng"],
            ["rejects.csv", "22 transform + 98 stale", "Đối chiếu etl_reject"],
            ["counts.json", "Counts stage-scoped", "Đối soát nhanh"],
            ["verify_baseline.json", "Checksum trước load", "Verify sau nạp"]
          ]
        }
      ],
      steps: [
        { title: "Landing", body: "Extract ghi ngay khi đọc nguồn." },
        { title: "DQ/reject/counts", body: "Sau load, pipeline ghi dq_report.json, rejects.csv, counts.json." },
        { title: "Baseline", body: "Trước load, ghi verify_baseline.json từ valid payments." },
        { title: "Đối soát", body: "batch.rejected = etl_reject = rejects.csv; counts.json giữ 22 vì stage-scoped." }
      ],
      functions: [],
      missing: [
        { item: "Không artifact", consequence: "Không chứng minh được batch đã làm gì; báo cáo chỉ còn lời kể." },
        { item: "Không baseline", consequence: "Verify không phát hiện được sửa số tiền." }
      ],
      related: ["finish", "stale", "ops"]
    },

    finish: {
      title: "Finish — chốt batch và tiến watermark",
      short: "Finish",
      phase: "audit",
      icon: "✅",
      tagline: "Status SUCCESS và mốc watermark phải đi cùng nhau.",
      summary:
        "Sau load, pipeline cập nhật counts, verify nếu bật, tính batch_source_maxima, rồi finish_batch(SUCCESS, watermarks). finish_batch update etl_batch và upsert watermark trong cùng transaction.",
      metrics: [
        { label: "Counts", value: "etl_batch" },
        { label: "Verify", value: "optional" },
        { label: "Watermark", value: "cùng transaction" },
        { label: "Lock", value: "release finally" }
      ],
      io: {
        input: ["LoadStats", "batch_id", "new_watermarks"],
        output: ["etl_batch SUCCESS/FAILED", "etl_watermark"]
      },
      overview: [
        {
          type: "code",
          lang: "sql",
          title: "finish_batch",
          code: `UPDATE etl_batch
SET status='SUCCESS', finished_at=NOW(), error_message=NULL
WHERE batch_id=%s;

INSERT INTO etl_watermark (source_name, watermark_at, last_batch_id)
VALUES (%s, %s, %s)
ON DUPLICATE KEY UPDATE
  watermark_at = GREATEST(COALESCE(watermark_at, VALUES(watermark_at)), VALUES(watermark_at)),
  last_batch_id = VALUES(last_batch_id);`
        }
      ],
      steps: [
        { title: "update_batch_counts", body: "Ghi extracted/valid/rejected/inserted/updated/skipped. rejected gồm stale." },
        { title: "verify_batch", body: "Nếu verify.enabled: 5 check; fail → VerificationError → batch FAILED." },
        { title: "batch_source_maxima", body: "Đọc staging, parse timestamp, lấy max từng nguồn." },
        { title: "finish_batch", body: "Update status và upsert watermark trong cùng transaction; nếu FAILED thì không truyền watermarks." },
        { title: "release lock", body: "finally: RELEASE_LOCK, kể cả khi lỗi." }
      ],
      functions: [
        {
          name: "finish_batch",
          file: "etl/batch.py",
          purpose: "Đóng batch và tiến watermark atomically khi SUCCESS.",
          inputs: ["batch_id", "status", "error_message", "watermarks"],
          outputs: ["None"],
          variables: [
            { name: "status", meaning: "SUCCESS/FAILED." },
            { name: "watermarks", meaning: "Mapping source -> datetime." },
            { name: "GREATEST", meaning: "Chống watermark lùi." }
          ]
        },
        {
          name: "verify_batch",
          file: "etl/verify.py",
          purpose: "5 check sau nạp: orphan, fact count, duplicate, checksum, dim coverage.",
          inputs: ["batch_id", "settings"],
          outputs: ["VerificationReport"],
          variables: [
            { name: "checksum", meaning: "SHA-256 của fact còn thuộc batch." },
            { name: "passed", meaning: "Tất cả check pass." }
          ]
        }
      ],
      missing: [
        { item: "Không finish_batch", consequence: "Batch mãi RUNNING; không biết thành công; watermark không tiến." },
        { item: "Watermark ngoài transaction", consequence: "SUCCESS nhưng mốc cũ (chậm) hoặc mốc mới nhưng FAILED (mất dữ liệu)." }
      ],
      related: ["watermark", "batch", "artifacts"]
    },

    chaos: {
      title: "Chaos — lỗi có chủ đích",
      short: "Chaos",
      phase: "audit",
      icon: "💥",
      tagline: "Chứng minh rollback bằng cách cố tình làm sai.",
      summary:
        "Bốn mode: target_down, source_down, bad_header, mid_load. Mỗi mode chèn lỗi ở một điểm xác định; batch phải FAILED và dim/fact không đổi.",
      metrics: [
        { label: "target_down", value: "load boundary" },
        { label: "bad_header", value: "CSV fixture" },
        { label: "mid_load", value: "sau students" },
        { label: "source_down", value: "schema nguồn" }
      ],
      io: {
        input: ["--chaos <mode>"],
        output: ["batch FAILED", "error_message", "dim/fact unchanged"]
      },
      overview: [
        {
          type: "table",
          headers: ["Mode", "Điểm chèn", "Kỳ vọng"],
          rows: [
            ["target_down", "Sau load_rejects, trước _load_dim_fact", "DB_UNAVAILABLE; dim/fact không đổi"],
            ["bad_header", "extract_students dùng data/chaos/bad_header.csv", "INVALID_HEADER; staging không đổi"],
            ["mid_load", "Trong transaction, sau load_students", "Rollback; dim/fact không đổi"],
            ["source_down", "extract_payments dùng schema nguồn không tồn tại", "DB_UNAVAILABLE; không có payment staging"]
          ]
        }
      ],
      steps: [
        { title: "Chọn mode", body: "CLI <code>--chaos</code> được truyền vào pipeline." },
        { title: "Chèn lỗi", body: "Mỗi nhánh được guard bằng <code>if chaos == ...</code>; luồng thường không đi qua code đó." },
        { title: "Bắt lỗi", body: "except gọi <code>finish_batch(FAILED, error_message)</code>, ghi counts.json tối thiểu nếu chaos." },
        { title: "Chứng minh", body: "So dim/fact trước/sau; batch FAILED; không có bản ghi dở dang." }
      ],
      functions: [
        {
          name: "_run (chaos branches)",
          file: "etl/pipeline.py",
          purpose: "Chèn lỗi xác định để kiểm thử rollback.",
          inputs: ["chaos", "settings", "batch_id"],
          outputs: ["exit code 1", "batch FAILED"],
          variables: [
            { name: "chaos", meaning: "Mode lỗi." },
            { name: "_BAD_HEADER_CSV", meaning: "data/chaos/bad_header.csv." },
            { name: "_CHAOS_SOURCE_DB", meaning: "Schema nguồn không tồn tại." }
          ]
        }
      ],
      lab: "chaos",
      missing: [
        { item: "Không chaos", consequence: "Chỉ chứng minh happy path; không chứng minh rollback/transaction." }
      ],
      related: ["transaction", "finish", "qa"]
    },

    ops: {
      title: "Vận hành: trace, verify, doctor, retention",
      short: "Ops",
      phase: "audit",
      icon: "🧭",
      tagline: "Sau khi chạy, làm sao điều tra và kiểm chứng?",
      summary:
        "trace đọc lineage; verify kiểm chứng sau nạp; dq-trend xem xu hướng; doctor kiểm tra môi trường; retention dọn batch cũ. Hầu hết là read-only, trừ retention --apply.",
      metrics: [
        { label: "trace", value: "read-only" },
        { label: "verify", value: "5 checks" },
        { label: "doctor", value: "7 checks" },
        { label: "retention", value: "dry-run default" }
      ],
      io: {
        input: ["batch_id / ma_sv / ma_giao_dich", "artifacts"],
        output: ["báo cáo text/JSON", "exit code"]
      },
      overview: [
        {
          type: "table",
          headers: ["Lệnh", "Làm gì", "Ghi dữ liệu?"],
          rows: [
            ["python -m etl trace --ma-sv SV005", "Quét staging, reject, dim; in timeline", "Không"],
            ["python -m etl trace --ma-giao-dich GD000005", "Quét staging, reject, fact", "Không"],
            ["python -m etl verify", "5 check + checksum batch", "Không"],
            ["python -m etl dq-trend --last 5", "Đọc dq_report.json các batch", "Không"],
            ["python -m etl doctor", "7 check môi trường", "Không"],
            ["python -m etl retention", "Liệt kê batch/artifact cũ", "Không"],
            ["python -m etl retention --apply", "Xóa staging/artifact cũ", "Có"]
          ]
        }
      ],
      steps: [
        { title: "trace", body: "_scan_staging(), _scan_rejects(), _lookup_target(); normalize key để tìm cả dạng bẩn." },
        { title: "verify", body: "verify_batch() chọn batch SUCCESS gần nhất hoặc batch chỉ định; 5 check." },
        { title: "dq-trend", body: "render_dq_trend() đọc artifacts/run_*/dq_report.json, in bảng." },
        { title: "doctor", body: "run_doctor() kiểm config, MySQL, schema, bảng/cột, quyền, đĩa, artifact." },
        { title: "retention", body: "prune() mặc định dry-run; giữ N batch terminal gần nhất; không xóa RUNNING." }
      ],
      functions: [
        {
          name: "trace_student / trace_payment",
          file: "etl/trace.py",
          purpose: "Truy vết read-only một key qua staging, reject, target.",
          inputs: ["ma_sv / ma_giao_dich", "settings", "last"],
          outputs: ["dict (staging, rejects, target)"],
          variables: [
            { name: "normalize", meaning: "Chuẩn hóa key trước khi so." },
            { name: "last", meaning: "Giới hạn N batch gần nhất; 0 = tất cả." }
          ]
        },
        {
          name: "verify_batch",
          file: "etl/verify.py",
          purpose: "Kiểm chứng sau nạp, không sửa dữ liệu.",
          inputs: ["batch_id", "settings"],
          outputs: ["VerificationReport"],
          variables: [
            { name: "CHECK_ORPHAN_FACTS", meaning: "Fact mồ côi." },
            { name: "CHECK_FACT_COUNT", meaning: "Số fact batch sở hữu." },
            { name: "CHECK_DUPLICATE_KEYS", meaning: "Trùng business key." },
            { name: "CHECK_CHECKSUM", meaning: "So baseline." },
            { name: "CHECK_DIM_COVERAGE", meaning: "Fact có dim." }
          ]
        }
      ],
      missing: [
        { item: "Không trace", consequence: "Khó tìm một bản ghi đã đi qua batch nào; không có lineage." },
        { item: "Không verify", consequence: "Không có kiểm chứng độc lập sau nạp." },
        { item: "Không doctor", consequence: "Lỗi môi trường phát hiện muộn, giữa demo." }
      ],
      related: ["cheat", "qa", "artifacts"]
    },

    cheat: {
      title: "Cheat sheet — số liệu & lệnh",
      short: "Cheat sheet",
      phase: "ref",
      icon: "📌",
      tagline: "Những con số phải thuộc khi bảo vệ.",
      summary:
        "Bộ số liệu chuẩn từ batch sạch, lệnh demo và các câu nói ngắn. Dùng trước khi vào demo.",
      metrics: [
        { label: "Nguồn", value: "120" },
        { label: "Hợp lệ", value: "98" },
        { label: "Reject", value: "22" },
        { label: "Insert lần 1", value: "98" },
        { label: "Insert lần 2", value: "0" },
        { label: "Test thuần", value: "319" }
      ],
      io: {
        input: ["Kết quả lần chạy thật"],
        output: ["Bảng số liệu để trả lời"]
      },
      overview: [
        {
          type: "table",
          headers: ["Chỉ số", "Giá trị", "Ghi chú"],
          rows: [
            ["Nguồn", "60 SV + 60 GD", "120 dòng"],
            ["Hợp lệ", "51 SV + 47 GD", "98 dòng"],
            ["Reject transform", "9 + 13", "22"],
            ["Lần 1", "inserted 98, updated 0, skipped 0", "DB sạch"],
            ["Lần 2", "inserted 0, updated 0, skipped 98", "idempotent"],
            ["dim / fact", "51 / 47", "không đổi sau lần 2"],
            ["Batch rejected lần 2", "120", "22 transform + 98 stale"],
            ["counts.json lần 2", "22", "stage-scoped"],
            ["DQ", "0.9150 / 0.8167 / 0.9667 / 0.9833 / 0.9833", "completeness/validity/uniqueness/consistency/timeliness"],
            ["Trace", "SV005 11 dòng; GD000005 6 dòng", "read-only"],
            ["Benchmark", "10.000 GD; 3,102s; 3.553 dòng/s; nạp 8.967 dòng/s", "một lần đo"],
            ["Test thuần", "319 passed, 1 skipped", "không cần MySQL"],
            ["Nghiệm thu", "16/16 PASS", "docs/evidence"]
          ]
        },
        {
          type: "code",
          lang: "powershell",
          title: "Lệnh demo",
          code: `docker compose up -d --wait
.\\scripts\\reset_demo.ps1 -Force
python -m etl doctor

python -m etl run          # lần 1
python -m etl run          # lần 2

python -m etl trace --ma-sv SV005
python -m etl trace --ma-giao-dich GD000005
python -m etl dq-trend --last 5
python -m etl verify

python -m etl run --chaos target_down
python -m etl run --chaos bad_header
python -m etl run --chaos mid_load`
        }
      ],
      steps: [],
      functions: [],
      missing: [],
      related: ["qa", "chaos", "watermark"]
    },

    qa: {
      title: "Q&A bảo vệ",
      short: "Q&A",
      phase: "ref",
      icon: "❓",
      tagline: "Trả lời ngắn, có số liệu, có file dẫn chứng.",
      summary:
        "Các câu hỏi thường gặp về kiến trúc, idempotency, SCD2, DQ, watermark, chaos, tool comparison và hạn chế.",
      metrics: [
        { label: "Câu hỏi", value: "15" },
        { label: "Mức", value: "từ tổng quan đến code" },
        { label: "Dẫn chứng", value: "report + artifacts" }
      ],
      io: {
        input: ["Câu hỏi của thầy"],
        output: ["Câu trả lời 2-4 câu + số liệu"]
      },
      overview: [
        {
          type: "table",
          headers: ["Câu hỏi", "Trả lời ngắn"],
          rows: [
            ["Vì sao 120 reject ở lần 2?", "22 reject transform + 98 STALE_RECORD do bản ghi đã có, bị skip và ghi log."],
            ["Vì sao counts.json ghi 22?", "counts.json đo reject của bước transform; batch/reject đo cả stale ở bước load."],
            ["Idempotency chứng minh bằng gì?", "Unique key + source_updated_at + upsert; lần 2 inserted=0; không truncate."],
            ["Transaction nằm ở đâu?", "dim + fact trong một transaction; reject/batch dùng connection riêng để còn audit khi rollback."],
            ["Vì sao chọn SCD2?", "Cần biết hồ sơ sinh viên tại ngày giao dịch; SCD1 sẽ mất lịch sử."],
            ["Fact chọn student_sk thế nào?", "_resolve_student_sk: valid_from ≤ ngày giao dịch < valid_to."],
            ["Watermark là gì?", "Mốc updated_at lớn nhất của batch SUCCESS, lưu trong etl_watermark; incremental đọc updated_at > since."],
            ["Vì sao có overlap_seconds?", "Để bắt late-arrival cũ hơn watermark; load idempotent xử lý trùng."],
            ["Vì sao watermark không lùi?", "upsert dùng GREATEST; chỉ tiến trong transaction SUCCESS."],
            ["Mid-load rollback chứng minh thế nào?", "Chaos mid_load chèn lỗi sau students; dim/fact không đổi."],
            ["Vì sao không dùng CDC?", "Giới hạn: watermark theo updated_at; CDC/binlog là hướng phát triển."],
            ["Vì sao không dùng Talend/Glue?", "Quy mô nhỏ, cần kiểm soát logic; tool phù hợp nhiều nguồn/monitoring; xem chương 6."],
            ["Lock có cần không?", "Có, để tránh hai process cùng đọc watermark và nạp chồng."],
            ["Test skip 1 case là gì?", "Windows không áp dụng quyền ghi thư mục như test giả định; không tính là pass."],
            ["Hạn chế lớn nhất?", "Chưa CDC, chưa xử lý xóa nguồn, chưa đo coverage dòng, chưa có UI/phân quyền."]
          ]
        }
      ],
      steps: [],
      functions: [],
      missing: [],
      related: ["cheat", "ops", "watermark"]
    }
  }
};
