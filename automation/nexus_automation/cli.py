"""Command-line interface for NEXUS operations tooling."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from nexus_automation.audit import collect_system_info
from nexus_automation.backup import create_backup, prune_backups
from nexus_automation.cleanup import cleanup_paths
from nexus_automation.healthcheck import check_endpoint
from nexus_automation.log_analyzer import analyze_logs


def _audit(_: argparse.Namespace) -> tuple[dict, int]:
    return collect_system_info(), 0


def _analyze_log(args: argparse.Namespace) -> tuple[dict, int]:
    path = Path(args.path)
    if not path.is_file():
        raise FileNotFoundError(f"log file not found: {path}")
    text = path.read_text(encoding="utf-8", errors="replace")
    result = analyze_logs(text, top_n=args.top)
    result["file"] = str(path)
    return result, 0


def _backup(args: argparse.Namespace) -> tuple[dict, int]:
    result = create_backup(args.source, args.dest, label=args.label)
    if args.keep:
        result["pruned"] = prune_backups(args.dest, keep=args.keep, label=args.label)
    return result, 0


def _healthcheck(args: argparse.Namespace) -> tuple[dict, int]:
    result = check_endpoint(args.url, timeout=args.timeout, retries=args.retries)
    return result, 0 if result["ok"] else 1


def _cleanup(args: argparse.Namespace) -> tuple[dict, int]:
    result = cleanup_paths(
        args.root,
        patterns=tuple(args.pattern),
        older_than_days=args.older_than_days,
        dry_run=not args.apply,
    )
    return result, 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nexus-ops",
        description="NEXUS AI operations toolkit (audit, backup, health, cleanup)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    audit = sub.add_parser("audit", help="collect host facts as JSON")
    audit.set_defaults(func=_audit)

    analyze = sub.add_parser("analyze-log", help="summarize a log file")
    analyze.add_argument("path")
    analyze.add_argument("--top", type=int, default=5)
    analyze.set_defaults(func=_analyze_log)

    backup = sub.add_parser("backup", help="create a checksummed zip backup")
    backup.add_argument("--source", action="append", required=True, dest="source")
    backup.add_argument("--dest", required=True)
    backup.add_argument("--label", default="nexus")
    backup.add_argument("--keep", type=int, default=0, help="retain N newest archives")
    backup.set_defaults(func=_backup)

    health = sub.add_parser("healthcheck", help="probe an HTTP endpoint")
    health.add_argument("--url", required=True)
    health.add_argument("--timeout", type=float, default=3.0)
    health.add_argument("--retries", type=int, default=2)
    health.set_defaults(func=_healthcheck)

    cleanup = sub.add_parser("cleanup", help="safely remove temporary files")
    cleanup.add_argument("--root", required=True)
    cleanup.add_argument("--pattern", action="append", default=None)
    cleanup.add_argument("--older-than-days", type=float, default=None)
    cleanup.add_argument("--apply", action="store_true", help="actually delete (default: dry run)")
    cleanup.set_defaults(func=_cleanup)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "pattern", None):
        args.pattern = ["*.tmp", "*.log"]
    try:
        payload, code = args.func(args)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}), file=sys.stderr)
        return 2
    print(json.dumps(payload, indent=2, default=str))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
