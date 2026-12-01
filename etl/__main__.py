"""CLI entry point. Lead provides the skeleton; C completes the pipeline wiring."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from .config import load_settings
from .errors import ETLError, RuleError
from .logging import configure_logging, get_logger
from .pipeline import CHAOS_MODES, run
from .trace import (
    render_trace_json,
    render_trace_text,
    trace_payment,
    trace_student,
)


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

    trace_parser = subparsers.add_parser(
        "trace", help="Trace one record across batches (read-only)"
    )
    trace_group = trace_parser.add_mutually_exclusive_group(required=True)
    trace_group.add_argument("--ma-sv", dest="ma_sv", default=None)
    trace_group.add_argument("--ma-giao-dich", dest="ma_giao_dich", default=None)
    trace_parser.add_argument("--json", action="store_true")
    trace_parser.add_argument("--config", default=None, help="Path to config/etl.yaml")

    trend_parser = subparsers.add_parser(
        "dq-trend", help="Markdown DQ table across batches"
    )
    trend_parser.add_argument("--last", type=int, default=None)
    trend_parser.add_argument("--config", default=None, help="Path to config/etl.yaml")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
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
            )
        if args.command == "trace":
            settings = load_settings(args.config)
            if args.ma_sv:
                result = trace_student(args.ma_sv, settings)
            else:
                result = trace_payment(args.ma_giao_dich, settings)
            print(
                render_trace_json(result)
                if args.json
                else render_trace_text(result)
            )
            return 0 if result["found"] else 1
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
