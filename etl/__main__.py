"""CLI entry point. Lead provides the skeleton; C completes the pipeline wiring."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from .config import load_settings
from .doctor import render_json as render_doctor_json
from .doctor import render_text as render_doctor_text
from .doctor import run_doctor
from .errors import ETLError, RuleError
from .logging import configure_logging, get_logger
from .pipeline import CHAOS_MODES, run
from .retention import prune, render_report
from .trace import (
    DEFAULT_TRACE_LAST,
    render_trace_json,
    render_trace_text,
    trace_payment,
    trace_student,
)
from .verify import render_verify_json, render_verify_text, verify_batch


def _configure_stdout_utf8() -> None:
    """Make ``trace`` output UTF-8 even on a cp1252 Windows console.

    The CLI prints Vietnamese text (``không tìm thấy ...``) and JSON with
    ``ensure_ascii=False``. A Windows console whose locale is cp1252 would
    otherwise raise ``UnicodeEncodeError`` and exit 1 before a retry. The
    stream is reconfigured defensively: pytest capture objects and redirected
    stdout may not support ``reconfigure`` (or may already be UTF-8), and that
    is not an error.
    """
    stream = sys.stdout
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is None:
        return
    try:
        reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError, ValueError):
        # Capture streams that cannot be reconfigured keep their own encoding;
        # callers must still receive their output untouched.
        pass


def _non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if number < 0:
        raise argparse.ArgumentTypeError("must be non-negative")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m etl",
        description="ETL demo: CSV + MySQL -> edu_dw",
    )
    parser.add_argument("--version", action="version", version="etl 0.1.0")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run the full ETL pipeline")
    run_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Extract + transform only; do not load the warehouse",
    )
    run_parser.add_argument(
        "--config",
        default=None,
        help="Path to config/etl.yaml",
    )
    run_parser.add_argument(
        "--chaos",
        choices=CHAOS_MODES,
        default=None,
        help="Inject one deterministic failure scenario (spec 5.3)",
    )
    run_parser.add_argument(
        "--incremental",
        action="store_true",
        help=(
            "Extract only rows newer than the durable per-source watermark. "
            "Without a watermark (first run) this behaves as a full snapshot."
        ),
    )

    trace_parser = subparsers.add_parser(
        "trace", help="Trace one record across batches (read-only)"
    )
    trace_group = trace_parser.add_mutually_exclusive_group(required=True)
    trace_group.add_argument("--ma-sv", dest="ma_sv", default=None)
    trace_group.add_argument("--ma-giao-dich", dest="ma_giao_dich", default=None)
    trace_parser.add_argument("--json", action="store_true")
    trace_parser.add_argument(
        "--last",
        type=_non_negative_int,
        default=DEFAULT_TRACE_LAST,
        metavar="N",
        help=(
            "limit staging/reject history to the N most recent matching "
            f"batches (default {DEFAULT_TRACE_LAST}; 0 = all)"
        ),
    )
    trace_parser.add_argument("--config", default=None, help="Path to config/etl.yaml")

    trend_parser = subparsers.add_parser(
        "dq-trend", help="Markdown DQ table across batches"
    )
    trend_parser.add_argument("--last", type=int, default=None)
    trend_parser.add_argument("--config", default=None, help="Path to config/etl.yaml")

    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Read-only preflight: settings, MySQL, schema, grants, disk, artifacts",
    )
    doctor_parser.add_argument(
        "--json",
        action="store_true",
        help="Machine-readable report (no secret values)",
    )
    doctor_parser.add_argument("--config", default=None, help="Path to config/etl.yaml")
    doctor_parser.add_argument(
        "--min-free-mb",
        type=_non_negative_int,
        default=None,
        metavar="MB",
        help=(
            "Override the free-disk threshold for the artifacts volume "
            "(default: doctor.min_free_disk_mb in config/etl.yaml)"
        ),
    )

    verify_parser = subparsers.add_parser(
        "verify",
        help="Read-only post-load integrity checks (exit 1 when any fails)",
    )
    verify_parser.add_argument(
        "--batch",
        default=None,
        help="batch id to verify (default: most recent batch in etl_batch)",
    )
    verify_parser.add_argument("--json", action="store_true")
    verify_parser.add_argument("--config", default=None, help="Path to config/etl.yaml")

    retention_parser = subparsers.add_parser(
        "retention",
        help="Prune staging rows and run_<batch_id> artifacts (dry-run by default)",
    )
    retention_parser.add_argument(
        "--keep",
        type=_non_negative_int,
        default=None,
        metavar="N",
        help=(
            "keep the N most recent terminal batches "
            "(default: config retention.keep)"
        ),
    )
    retention_parser.add_argument(
        "--apply",
        action="store_true",
        help="execute the prune; without it retention only reports",
    )
    retention_parser.add_argument(
        "--config", default=None, help="Path to config/etl.yaml"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _configure_stdout_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_logging()
    logger = get_logger(__name__)

    try:
        if args.command == "run":
            settings = load_settings(args.config)
            return run(
                settings=settings,
                dry_run=args.dry_run,
                chaos=args.chaos,
                # None lets batch.mode from config decide; the flag forces it.
                incremental=True if args.incremental else None,
            )
        if args.command == "trace":
            settings = load_settings(args.config)
            if args.ma_sv:
                result = trace_student(args.ma_sv, settings, last=args.last)
            else:
                result = trace_payment(
                    args.ma_giao_dich, settings, last=args.last
                )
            print(
                render_trace_json(result)
                if args.json
                else render_trace_text(result)
            )
            return 0 if result["found"] else 1
        if args.command == "doctor":
            report = run_doctor(args.config, min_free_mb=args.min_free_mb)
            print(
                render_doctor_json(report)
                if args.json
                else render_doctor_text(report)
            )
            return report.exit_code
        if args.command == "verify":
            settings = load_settings(args.config)
            report = verify_batch(args.batch, settings)
            print(
                render_verify_json(report)
                if args.json
                else render_verify_text(report)
            )
            return 0 if report.passed else 1
        if args.command == "dq-trend":
            settings = load_settings(args.config)
            # Stream B owns etl.dq.render_dq_trend. Import lazily so this CLI
            # works before that branch is merged, and report the gap clearly.
            try:
                from .dq import render_dq_trend
            except ImportError:
                logger.error(
                    "dq-trend is unavailable: etl.dq.render_dq_trend (stream B) "
                    "is not merged yet"
                )
                return 2
            print(render_dq_trend(settings.paths.artifacts_dir, args.last))
            return 0
        if args.command == "retention":
            settings = load_settings(args.config)
            result = prune(
                keep=args.keep,
                apply=args.apply,
                settings=settings,
            )
            print(render_report(result))
            return 0
        parser.error(f"Unknown command: {args.command}")
        return 2
    except ETLError as exc:
        logger.error("%s", exc)
        return 1
    except RuleError as exc:
        logger.error("%s", exc)
        return 1
    except NotImplementedError as exc:
        logger.error("Not implemented yet: %s", exc)
        return 2
    except KeyboardInterrupt:
        logger.warning("Interrupted by user")
        return 130
    except Exception:
        # Unexpected failures still exit with the ETL error code, not a
        # traceback dumped at the user. The pipeline logs the stacktrace and
        # marks the batch FAILED when the failure happens inside run().
        logger.exception("Unexpected failure")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
