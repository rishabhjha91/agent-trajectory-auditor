from __future__ import annotations

from .rubric import DIMENSIONS, Score

SEV = {1: "minor", 2: "major", 3: "critical"}


def markdown(name: str, s: Score) -> str:
    out = [f"## Trajectory audit: `{name}`", "", f"**Verdict:** {s.verdict}", "",
           "| Dimension | Score | Question |", "|---|:---:|---|"]
    for dim, q in DIMENSIONS.items():
        out.append(f"| {dim} | {'●' * s.dimensions[dim]}{'○' * (5 - s.dimensions[dim])} {s.dimensions[dim]}/5 | {q} |")
    out += ["", "### Findings", ""]
    if not s.findings:
        out.append("No issues found.")
    for f in s.findings:
        where = f" (event {f.event})" if f.event is not None else ""
        out.append(f"- **{SEV[f.severity]}** `{f.detector}`{where}: {f.message}")
        if f.evidence:
            ev = f.evidence.strip().replace("\n", " ⏎ ")
            out.append(f"  - evidence: `{ev[:160]}`")
    return "\n".join(out) + "\n"
