"""Validate the canonical registries and render the public development plan."""

from __future__ import annotations

import argparse
import graphlib
import re
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import cast

VALID_PRIORITIES = frozenset({"P0", "P1", "P2", "P3", "P4"})
VALID_SIZES = frozenset({"S", "M", "L"})
VALID_STATUSES = frozenset(
    {"verified-local", "planned", "active", "blocked", "complete"}
)
REQ_KEY_RE = re.compile(r"^Q([1-9][0-9]*)$")


@dataclass(frozen=True)
class FeatureRow:
    id: str
    epic: str
    title: str
    priority: str
    size: str
    status: str
    dependencies: tuple[str, ...]
    requirements: str
    acceptance: str
    evidence: tuple[str, ...]
    github_issue: int | None


@dataclass(frozen=True)
class EpicRow:
    id: str
    title: str
    priority: str
    milestone: str
    area: str
    features: tuple[str, ...]
    summary: str
    github_issue: int | None


@dataclass(frozen=True)
class RegistryBundle:
    requirements: dict[str, str]
    features: tuple[FeatureRow, ...]
    epics: tuple[EpicRow, ...]
    feature_index: dict[str, FeatureRow]
    req_links: dict[str, list[str]]
    feature_epics: dict[str, list[str]]
    eligible: list[tuple[str, str, str]]


def expand(spec: str) -> list[str]:
    result: list[str] = []
    for item in spec.split():
        left, _, right = item.partition("-")
        result.extend(f"Q{i}" for i in range(int(left), int(right or left) + 1))
    return result


def _parse_github_issue(raw: object, owner_id: str) -> int | None:
    if raw is None:
        return None
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
        raise ValueError(f"Invalid github_issue for {owner_id}: {raw!r}")
    return raw


def _expect_str(mapping: dict[str, object], key: str, owner: str) -> str:
    val = mapping.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"Missing or invalid {key!r} on {owner}")
    return val


def _expect_str_tuple(
    mapping: dict[str, object], key: str, owner: str
) -> tuple[str, ...]:
    val = mapping.get(key)
    if not isinstance(val, list):
        raise ValueError(f"Missing or invalid list {key!r} on {owner}")
    out: list[str] = []
    for item in cast(list[object], val):
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"Invalid item in {key!r} on {owner}")
        out.append(item)
    return tuple(out)


def validate_registry(root: Path = Path(".")) -> RegistryBundle:
    roadmap_dir = root / "roadmap"
    raw_req = tomllib.loads((roadmap_dir / "requirements.toml").read_text())
    req: dict[str, str] = {}
    req_nums: list[int] = []
    for k, v in raw_req.items():
        m = REQ_KEY_RE.match(k)
        if not m or not isinstance(v, str) or not v.strip():
            raise ValueError(f"Invalid requirement entry: {k!r}")
        req_nums.append(int(m.group(1)))
        req[k] = v

    if not req_nums or max(req_nums) < 599:
        raise ValueError("Incomplete original decision register (requires Q1-Q599)")
    expected = set(range(1, max(req_nums) + 1))
    if set(req_nums) != expected:
        missing = sorted(expected - set(req_nums))
        raise ValueError(f"Requirement numbering must be contiguous; missing {missing}")

    raw_features_doc = tomllib.loads((roadmap_dir / "features.toml").read_text())
    raw_features = raw_features_doc.get("feature")
    if not isinstance(raw_features, list):
        raise ValueError("features.toml must define [[feature]] entries")

    features: list[FeatureRow] = []
    index: dict[str, FeatureRow] = {}
    used_issues: dict[int, str] = {}
    for entry_obj in cast(list[object], raw_features):
        if not isinstance(entry_obj, dict):
            raise ValueError("Invalid feature entry")
        entry = cast(dict[str, object], entry_obj)
        fid = _expect_str(entry, "id", "feature")
        if fid in index:
            raise ValueError(f"Duplicate feature id: {fid}")
        priority = _expect_str(entry, "priority", fid)
        size = _expect_str(entry, "size", fid)
        status = _expect_str(entry, "status", fid)
        if (
            priority not in VALID_PRIORITIES
            or size not in VALID_SIZES
            or status not in VALID_STATUSES
        ):
            raise ValueError(f"Invalid metadata on {fid}")
        gh_issue = _parse_github_issue(entry.get("github_issue"), fid)
        if gh_issue is not None:
            if gh_issue in used_issues:
                raise ValueError(
                    f"Duplicate github_issue {gh_issue} on {fid} and {used_issues[gh_issue]}"
                )
            used_issues[gh_issue] = fid
        row = FeatureRow(
            id=fid,
            epic=_expect_str(entry, "epic", fid),
            title=_expect_str(entry, "title", fid),
            priority=priority,
            size=size,
            status=status,
            dependencies=_expect_str_tuple(entry, "dependencies", fid),
            requirements=_expect_str(entry, "requirements", fid),
            acceptance=_expect_str(entry, "acceptance", fid),
            evidence=_expect_str_tuple(entry, "evidence", fid),
            github_issue=gh_issue,
        )
        features.append(row)
        index[fid] = row

    graph: dict[str, tuple[str, ...]] = {}
    for fid, row in index.items():
        for dep in row.dependencies:
            if dep not in index:
                raise ValueError(f"Unknown dependency {dep!r} on {fid}")
        graph[fid] = row.dependencies
    tuple(graphlib.TopologicalSorter(graph).static_order())

    req_links: dict[str, list[str]] = {q: [] for q in req}
    eligible: list[tuple[str, str, str]] = []
    for fid, row in index.items():
        ready = all(
            index[d].status in {"verified-local", "complete"} for d in row.dependencies
        )
        if row.status in {"verified-local", "complete"} and (
            not ready
            or not row.evidence
            or not all((root / p).is_file() for p in row.evidence)
        ):
            raise ValueError(f"Missing evidence or dependency for {fid}")
        if ready and row.status in {"planned", "active"}:
            eligible.append((row.priority, fid, row.title))
        for q in expand(row.requirements):
            if q not in req_links:
                raise ValueError(f"Unknown requirement {q!r} referenced by {fid}")
            req_links[q].append(fid)

    orphans = [q for q, linked in req_links.items() if not linked]
    if orphans:
        raise ValueError(f"Orphan requirement(s): {', '.join(orphans[:10])}")

    epics_path = roadmap_dir / "epics.toml"
    epics: list[EpicRow] = []
    feature_epics: dict[str, list[str]] = {fid: [] for fid in index}
    if epics_path.is_file():
        raw_epics_doc = tomllib.loads(epics_path.read_text())
        raw_epics = raw_epics_doc.get("epic")
        if not isinstance(raw_epics, list):
            raise ValueError("epics.toml must define [[epic]] entries")
        seen_epics: set[str] = set()
        for epic_obj in cast(list[object], raw_epics):
            if not isinstance(epic_obj, dict):
                raise ValueError("Invalid epic entry")
            entry = cast(dict[str, object], epic_obj)
            eid = _expect_str(entry, "id", "epic")
            if eid in seen_epics:
                raise ValueError(f"Duplicate epic id: {eid}")
            seen_epics.add(eid)
            priority = _expect_str(entry, "priority", eid)
            if priority not in VALID_PRIORITIES:
                raise ValueError(f"Invalid priority on {eid}")
            epic_feats = _expect_str_tuple(entry, "features", eid)
            if not epic_feats or len(set(epic_feats)) != len(epic_feats):
                raise ValueError(f"Empty or duplicate features list on {eid}")
            for fid in epic_feats:
                if fid not in index:
                    raise ValueError(f"Unknown feature {fid!r} in epic {eid}")
                feature_epics[fid].append(eid)
            gh_issue = _parse_github_issue(entry.get("github_issue"), eid)
            if gh_issue is not None:
                if gh_issue in used_issues:
                    raise ValueError(
                        f"Duplicate github_issue {gh_issue} on {eid} and {used_issues[gh_issue]}"
                    )
                used_issues[gh_issue] = eid
            epics.append(
                EpicRow(
                    id=eid,
                    title=_expect_str(entry, "title", eid),
                    priority=priority,
                    milestone=_expect_str(entry, "milestone", eid),
                    area=_expect_str(entry, "area", eid),
                    features=epic_feats,
                    summary=_expect_str(entry, "summary", eid),
                    github_issue=gh_issue,
                )
            )
        uncovered = [
            fid
            for fid, row in index.items()
            if row.epic != "Foundation" and not feature_epics[fid]
        ]
        if uncovered:
            raise ValueError(
                f"Feature(s) not mapped to any parent epic: {', '.join(uncovered)}"
            )

    return RegistryBundle(
        requirements=req,
        features=tuple(features),
        epics=tuple(epics),
        feature_index=index,
        req_links=req_links,
        feature_epics=feature_epics,
        eligible=eligible,
    )


def render_documents(bundle: RegistryBundle) -> dict[str, str]:
    report: list[str] = [
        "# Maxfolio · Delivery plan",
        "",
        "0.1.0 · Local development only. Each row is a testable slice. Verified-local covers the listed evidence only. Planned rows include acceptance work for partially scaffolded components.",
        "",
        "P0 protects correctness, domain foundations and security readiness. P1 delivers the single-sleeve passive paper loop. P2 expands into multi-strategy accounting, lifecycle, attribution, tax, risk, replay, simulation and live gating. P3 adds planning, dynamic inter-strategy allocation and systematic strategy families. P4 covers research-only volatility derivatives and exploratory extensions. S, M and L are relative effort.",
        "",
        "## Delivery order",
        "",
        "Start with M01a and M02a in parallel with shell and deployment work, followed by M01d and M04d so the single-sleeve passive baseline builds directly on the multi-strategy sleeve, capability and execution-mode contracts without a rewrite. The paper milestone requires M12a and M13b. M22a has a security prerequisite (M23a). Live remains disabled until M24a and separate owner approval. A complete GUI spans all feature milestones.",
        "",
    ]

    if bundle.epics:
        report.extend(
            [
                "## Parent epics",
                "",
                "| Epic | Initiative | Priority | Issue | Features |",
                "|---|---|---|---|---|",
            ]
        )
        for epic in bundle.epics:
            issue_str = f"#{epic.github_issue}" if epic.github_issue else "—"
            report.append(
                f"| {epic.id} | {epic.title} | {epic.priority} | {issue_str} | {', '.join(epic.features)} |"
            )
        report.append("")

    for row in bundle.features:
        issue_suffix = f" · Issue #{row.github_issue}" if row.github_issue else ""
        epics_list = bundle.feature_epics.get(row.id, [])
        epic_suffix = f" · Epics {', '.join(epics_list)}" if epics_list else ""
        text = [
            f"### {row.id} · {row.title}",
            "",
            f"{row.epic} · {row.priority} · {row.size} · **{row.status}**{issue_suffix}{epic_suffix}",
            "",
            row.acceptance,
            "",
            "Requires "
            + (", ".join(row.dependencies) or "no predecessor")
            + ". Decisions "
            + row.requirements
            + ".",
            "",
        ]
        if row.evidence:
            text.extend(["Evidence " + " · ".join(row.evidence), ""])
        report.extend(text)

    decisions: list[str] = [
        "# Maxfolio · Decision register",
        "",
        "These are normalized design requirements, not an implementation claim. Later decisions refine earlier ones. The solo-owner scope overrides multi-user ambitions. Q380 and Q439 are provisional. One line can map to multiple features.",
        "",
        "| ID | Effective requirement | Delivery |",
        "|---|---|---|",
    ]
    decisions.extend(
        f"| {q} | {bundle.requirements[q]} | {', '.join(bundle.req_links[q])} |"
        for q in bundle.requirements
    )

    inventory: list[str] = [
        "# Maxfolio · Feature index",
        "",
        "See ROADMAP.md for acceptance tests. Dependencies govern eligibility.",
        "",
        "| ID | Work | Priority | State | Issue | Epics | Depends on |",
        "|---|---|---|---|---|---|---|",
    ]
    for fid, row in sorted(bundle.feature_index.items()):
        issue_str = f"#{row.github_issue}" if row.github_issue else "—"
        epics_str = ", ".join(bundle.feature_epics.get(fid, [])) or "—"
        deps_str = ", ".join(row.dependencies) or "—"
        inventory.append(
            f"| {fid} | {row.title} | {row.priority} | {row.status} | {issue_str} | {epics_str} | {deps_str} |"
        )

    return {
        "ROADMAP.md": "\n".join(report) + "\n",
        "REQUIREMENTS.md": "\n".join(decisions) + "\n",
        "FEATURES.md": "\n".join(inventory) + "\n",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command", choices=["generate", "check", "next", "progress", "feature"]
    )
    parser.add_argument("feature", nargs="?")
    args = parser.parse_args()

    bundle = validate_registry(Path("."))

    if args.command == "feature":
        fid = cast(str | None, args.feature)
        if fid is None or fid not in bundle.feature_index:
            raise ValueError("Unknown feature")
        row = bundle.feature_index[fid]
        issue_suffix = f" · Issue #{row.github_issue}" if row.github_issue else ""
        lines = [
            f"### {row.id} · {row.title}",
            "",
            f"{row.epic} · {row.priority} · {row.size} · **{row.status}**{issue_suffix}",
            "",
            row.acceptance,
            "",
            "Requires "
            + (", ".join(row.dependencies) or "no predecessor")
            + ". Decisions "
            + row.requirements
            + ".",
            "",
            *[f"{q}: {bundle.requirements[q]}" for q in expand(row.requirements)],
        ]
        print("\n".join(lines))
        return

    if args.command == "next":
        for item in sorted(bundle.eligible):
            print(*item)
        return

    if args.command == "progress":
        print(
            len(bundle.features),
            "features",
            dict(Counter(r.status for r in bundle.features)),
            len(bundle.requirements),
            "decisions",
            len(bundle.epics),
            "epics",
        )
        return

    docs = render_documents(bundle)
    for filename, body in docs.items():
        if args.command == "generate":
            Path(filename).write_text(body)
        elif args.command == "check" and Path(filename).read_text() != body:
            raise ValueError(f"Stale {filename}, run make roadmap")


if __name__ == "__main__":
    main()
