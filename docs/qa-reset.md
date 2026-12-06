# Disposable QA reset contract

Acceptance without `--reset` verifies the configured MySQL socket, both schemas
and server UUID before pytest or ETL. `ETL_TEST_ISOLATED=1` remains the operator's
exclusive-use assertion for integration fixtures; it is not Docker ownership.
The fixture restores all seven target tables, including `etl_watermark`, plus
the source table. DB tests marked `db` at any scope receive `integration` before
selection. New persistent ETL state requires an explicit fixture review.

Reset additionally requires an operator-approved local JSON inventory supplied
with `--reset-manifest`. Provision a **new disposable** Compose project first;
record its resources while it exists (a stopped container is supported). The
manifest is trusted authorization, not a mechanism to discover or adopt shared
resources. Keep exclusive control of the project, manifest, Compose file and
bootstrap binds throughout reset. Do not edit Docker resources concurrently.

Required manifest fields:

| Field | Meaning |
|---|---|
| `project` | Dedicated `thhtckqa_` project name |
| `session` | Unique operator session, 16–100 letters/digits/underscores/hyphens |
| `compose_file`, `project_directory` | Absolute file and its parent directory |
| `config_sha256` | `scripts.acceptance_reset.config_digest` of resolved Compose JSON |
| `bind_sha256` | Map of each absolute read-only bind source to `bind_digest(source)` |
| `container_id` | Existing container's full Docker ID |
| `volume_name`, `volume_created_at` | Data volume identity from Docker inspect |
| `network_id` | Full Docker network ID |

Resolved config and all live resources must carry `qa.owner=THHTCK`,
`qa.purpose=acceptance-reset`, `qa.session=<session>`; Compose project labels,
container service and originating config/directory must also match. Exactly one
`mysql` service, managed `data` volume and managed `qa` network are supported.
Only `/var/lib/mysql` is writable; other mounts must be read-only binds whose
contents match the manifest. External resources, additional project resources,
foreign volume/network consumers and shared service privileges are refused.
The host port must match settings and bind to `127.0.0.1`, excluding port3306.
Bootstrap currently requires source `payment_db`, target `edu_dw`. Interpolated
Compose credentials must match resolved settings; use environment variables,
never passwords in command arguments. Do not publish resolved Compose config
or private credentials. A manifest's config hash is not a secret-management tool.

All inventory/config checks occur before `compose down --volumes`. Docker step
failure stops execution. Bootstrap uses `up -d --wait --wait-timeout 180` with a
process timeout, followed by bounded real-connection verification. T16 receives
only the metadata verified after bootstrap; it does not require UUID change.
No running database is needed for ownership checks. No default endpoint fallback
exists. A failed bootstrap/verification never starts pytest or ETL.

The inventory is single-use: destructive recreation changes Docker identities
and requires a newly reviewed manifest for another reset. Refusing reset leaves
the instance intact. A failure after destruction can leave this disposable QA
down or partially initialized; investigate its logs, never switch to another DB.

Acceptance T13–T15 inspect only its two successful FULL runs. In this contract,
load skips emit one `STALE_RECORD`/`SKIPPED` each, source CSV for students and
MYSQL for payments. T14 compares those independent counters with audit evidence
per batch/source; duplicates and superseded transform rejects do not count as
load skips. Watermark-filtered source rows never enter FULL reconciliation.
DQ policy/thresholds remain active, including `policy: fail`.
