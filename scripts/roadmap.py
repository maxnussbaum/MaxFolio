"""Validate the canonical registry and render the public development plan."""

import argparse
import graphlib
import tomllib
from pathlib import Path


def expand(spec: str) -> list[str]:
    result: list[str] = []
    for item in spec.split():
        left, _, right = item.partition("-")
        result.extend(f"Q{i}" for i in range(int(left), int(right or left) + 1))
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command", choices=["generate", "check", "next", "progress", "feature"]
    )
    parser.add_argument("feature", nargs="?")
    args = parser.parse_args()
    req = tomllib.loads(Path("roadmap/requirements.toml").read_text())
    rows = tomllib.loads(Path("roadmap/features.toml").read_text())["feature"]
    index = {x["id"]: x for x in rows}
    if len(index) != len(rows) or not set(expand("1-599")).issubset(req):
        raise ValueError("Duplicate features or incomplete original decision register")
    graph = {i: x["dependencies"] for i, x in index.items()}
    tuple(graphlib.TopologicalSorter(graph).static_order())
    links = {q: [] for q in req}
    eligible = []
    report = [
        "# Maxfolio · Delivery plan",
        "",
        "0.1.0 · Local development only. Each row is a testable slice. Verified-local covers the listed evidence only. Planned rows include acceptance work for partially scaffolded components.",
        "",
        "P0 protects correctness and foundations. P1 delivers the paper loop. P2 expands capability. P3 adds planning. P4 is exploratory. S, M and L are relative effort.",
        "",
        "## Delivery order",
        "",
        "Start with M01a and M02a in parallel with shell and deployment work. The paper milestone requires M12a and M13b. M22a has a security prerequisite. Live remains disabled until M24a and separate owner approval. A complete GUI spans all feature milestones.",
        "",
    ]
    for i, row in index.items():
        if (
            row["priority"] not in ["P0", "P1", "P2", "P3", "P4"]
            or row["size"] not in "SML"
            or not row["acceptance"].strip()
            or not row["requirements"]
        ):
            raise ValueError(i)
        if row["status"] not in {
            "verified-local",
            "planned",
            "active",
            "blocked",
            "complete",
        }:
            raise ValueError(i)
        ready = all(
            index[d]["status"] in {"verified-local", "complete"} for d in graph[i]
        )
        if row["status"] in {"verified-local", "complete"} and (
            not ready
            or not row["evidence"]
            or not all(Path(p).is_file() for p in row["evidence"])
        ):
            raise ValueError(f"Missing evidence or dependency for {i}")
        if ready and row["status"] in {"planned", "active"}:
            eligible.append((row["priority"], i, row["title"]))
        for q in expand(row["requirements"]):
            links[q].append(i)
        text = [
            f"### {i} · {row['title']}",
            "",
            f"{row['epic']} · {row['priority']} · {row['size']} · **{row['status']}**",
            "",
            row["acceptance"],
            "",
            "Requires "
            + (", ".join(graph[i]) or "no predecessor")
            + ". Decisions "
            + row["requirements"]
            + ".",
            "",
        ]
        if row["evidence"]:
            text.extend(["Evidence " + " · ".join(row["evidence"]), ""])
        if args.command == "feature" and args.feature == i:
            print("\n".join(text + [req[q] for q in expand(row["requirements"])]))
        report.extend(text)
    if args.command == "feature" and args.feature not in index:
        raise ValueError("Unknown feature")
    if not all(links.values()):
        raise ValueError("Orphan requirement")
    decisions = [
        "# Maxfolio · Decision register",
        "",
        "These are normalized design requirements, not an implementation claim. Later decisions refine earlier ones. The solo-owner scope overrides multi-user ambitions. Q380 and Q439 are provisional. One line can map to multiple features.",
        "",
        "| ID | Effective requirement | Delivery |",
        "|---|---|---|",
    ]
    decisions.extend(f"| {q} | {req[q]} | {', '.join(links[q])} |" for q in req)
    if args.command == "next":
        for item in sorted(eligible):
            print(*item)
    if args.command == "progress":
        from collections import Counter

        print(
            len(rows),
            "features",
            dict(Counter(r["status"] for r in rows)),
            len(req),
            "decisions",
        )
    inventory = [
        "# Maxfolio · Feature index",
        "",
        "See ROADMAP.md for acceptance tests. Dependencies govern eligibility.",
        "",
        "| ID | Work | Priority | State | Depends on |",
        "|---|---|---|---|---|",
    ]
    inventory.extend(
        f"| {i} | {row['title']} | {row['priority']} | {row['status']} | {', '.join(graph[i]) or '—'} |"
        for i, row in sorted(index.items())
    )
    for filename, lines in [
        ("ROADMAP.md", report),
        ("REQUIREMENTS.md", decisions),
        ("FEATURES.md", inventory),
    ]:
        body = "\n".join(lines) + "\n"
        if args.command == "generate":
            Path(filename).write_text(body)
        elif args.command == "check" and Path(filename).read_text() != body:
            raise ValueError(f"Stale {filename}, run make roadmap")


if __name__ == "__main__":
    main()
