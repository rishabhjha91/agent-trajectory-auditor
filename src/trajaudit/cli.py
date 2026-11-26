from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .context import TaskContext
from .detectors import run_all
from .report import markdown
from .rubric import score
from .trajectory import load, load_openai_style


def audit_file(path: Path, ctx: TaskContext, fmt: str):
    if path.suffix == ".json":
        traj = load_openai_style(json.loads(path.read_text(encoding="utf-8")))
    else:
        traj = load(path)
    return score(run_all(traj, ctx))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="trajaudit", description="Audit coding-agent trajectories.")
    ap.add_argument("--version", action="version", version=f"trajaudit {__version__}")
    ap.add_argument("trajectories", nargs="+", type=Path, help=".jsonl event logs or .json chat logs")
    ap.add_argument("--context", type=Path, help="task context JSON (allowed/protected paths, expected literals)")
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    ap.add_argument("--fail-on", choices=["reject", "review", "never"], default="reject",
                    help="exit 1 when any trajectory is rejected (default) or needs review")
    args = ap.parse_args(argv)
    ctx = TaskContext.load(args.context)
    results = {p.name: audit_file(p, ctx, args.format) for p in args.trajectories}
    if args.format == "json":
        print(json.dumps({k: v.as_dict() for k, v in results.items()}, indent=2))
    else:
        print("\n".join(markdown(k, v) for k, v in results.items()))
    verdicts = [s.verdict for s in results.values()]
    if args.fail_on == "reject" and any(v.startswith("REJECT") for v in verdicts):
        return 1
    if args.fail_on == "review" and any(v != "ACCEPT" for v in verdicts):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
