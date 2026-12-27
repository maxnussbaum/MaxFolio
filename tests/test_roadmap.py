import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path("scripts").resolve()))
import roadmap


def _write_minimal_registry(
    root: Path,
    *,
    extra_req: str = "",
    features_toml: str | None = None,
    epics_toml: str | None = None,
) -> Path:
    rm = root / "roadmap"
    rm.mkdir(parents=True, exist_ok=True)
    reqs = "\n".join(f'Q{i} = "Req {i}"' for i in range(1, 600)) + "\n" + extra_req
    (rm / "requirements.toml").write_text(reqs)
    (rm / "features.toml").write_text(
        features_toml
        if features_toml is not None
        else (
            '[[feature]]\nid = "M00a"\nepic = "Foundation"\ntitle = "Base"\n'
            'priority = "P0"\nsize = "S"\nstatus = "planned"\ndependencies = []\n'
            'requirements = "1-598"\nacceptance = "Base works"\nevidence = []\n'
            "github_issue = 14\n\n"
            '[[feature]]\nid = "M01a"\nepic = "Domain"\ntitle = "Core"\n'
            'priority = "P0"\nsize = "S"\nstatus = "planned"\ndependencies = ["M00a"]\n'
            'requirements = "599"\nacceptance = "Core works"\nevidence = []\n'
            "github_issue = 19\n"
        )
    )
    (rm / "epics.toml").write_text(
        epics_toml
        if epics_toml is not None
        else (
            '[[epic]]\nid = "E01"\ntitle = "Domain"\npriority = "P0"\n'
            'milestone = "Phase 0"\narea = "area:portfolio"\nfeatures = ["M01a"]\n'
            'summary = "Core domain"\ngithub_issue = 100\n'
        )
    )
    return root


def test_repo_registry_validates() -> None:
    bundle = roadmap.validate_registry(Path("."))
    assert len(bundle.features) >= 72
    assert len(bundle.requirements) >= 653
    assert len(bundle.epics) == 15


def test_rejects_duplicate_github_issue_across_features_and_epics(
    tmp_path: Path,
) -> None:
    root = _write_minimal_registry(
        tmp_path,
        epics_toml=(
            '[[epic]]\nid = "E01"\ntitle = "Domain"\npriority = "P0"\n'
            'milestone = "Phase 0"\narea = "area:portfolio"\nfeatures = ["M01a"]\n'
            'summary = "Core"\ngithub_issue = 19\n'
        ),
    )
    with pytest.raises(ValueError, match="Duplicate github_issue"):
        roadmap.validate_registry(root)


def test_rejects_invalid_github_issue_value(tmp_path: Path) -> None:
    root = _write_minimal_registry(
        tmp_path,
        epics_toml=(
            '[[epic]]\nid = "E01"\ntitle = "Domain"\npriority = "P0"\n'
            'milestone = "Phase 0"\narea = "area:portfolio"\nfeatures = ["M01a"]\n'
            'summary = "Core"\ngithub_issue = 0\n'
        ),
    )
    with pytest.raises(ValueError, match="github_issue"):
        roadmap.validate_registry(root)


def test_rejects_unknown_feature_in_epic(tmp_path: Path) -> None:
    root = _write_minimal_registry(
        tmp_path,
        epics_toml=(
            '[[epic]]\nid = "E01"\ntitle = "Domain"\npriority = "P0"\n'
            'milestone = "Phase 0"\narea = "area:portfolio"\n'
            'features = ["M01a", "M99z"]\nsummary = "Core"\n'
        ),
    )
    with pytest.raises(ValueError, match="Unknown feature"):
        roadmap.validate_registry(root)


def test_rejects_uncovered_non_foundation_feature(tmp_path: Path) -> None:
    root = _write_minimal_registry(
        tmp_path,
        features_toml=(
            '[[feature]]\nid = "M00a"\nepic = "Foundation"\ntitle = "Base"\n'
            'priority = "P0"\nsize = "S"\nstatus = "planned"\ndependencies = []\n'
            'requirements = "1-597"\nacceptance = "Base works"\nevidence = []\n\n'
            '[[feature]]\nid = "M01a"\nepic = "Domain"\ntitle = "Core"\n'
            'priority = "P0"\nsize = "S"\nstatus = "planned"\ndependencies = ["M00a"]\n'
            'requirements = "598"\nacceptance = "Core works"\nevidence = []\n\n'
            '[[feature]]\nid = "M01b"\nepic = "Domain"\ntitle = "Orphan"\n'
            'priority = "P0"\nsize = "S"\nstatus = "planned"\ndependencies = ["M01a"]\n'
            'requirements = "599"\nacceptance = "Orphan"\nevidence = []\n'
        ),
    )
    with pytest.raises(ValueError, match="not mapped to any parent epic"):
        roadmap.validate_registry(root)


def test_rejects_requirement_numbering_gap(tmp_path: Path) -> None:
    root = _write_minimal_registry(tmp_path, extra_req='Q601 = "Skipped Q600"\n')
    with pytest.raises(ValueError, match="contiguous"):
        roadmap.validate_registry(root)


@pytest.mark.parametrize("status", ["verified-local", "complete"])
def test_rejects_finished_feature_without_evidence(tmp_path: Path, status: str) -> None:
    root = _write_minimal_registry(
        tmp_path,
        features_toml=(
            '[[feature]]\nid = "M00a"\nepic = "Foundation"\ntitle = "Base"\n'
            f'priority = "P0"\nsize = "S"\nstatus = "{status}"\ndependencies = []\n'
            'requirements = "1-598"\nacceptance = "Base works"\nevidence = []\n'
            "github_issue = 14\n\n"
            '[[feature]]\nid = "M01a"\nepic = "Domain"\ntitle = "Core"\n'
            'priority = "P0"\nsize = "S"\nstatus = "planned"\ndependencies = ["M00a"]\n'
            'requirements = "599"\nacceptance = "Core works"\nevidence = []\n'
            "github_issue = 19\n"
        ),
    )
    with pytest.raises(ValueError, match="Missing evidence or dependency"):
        roadmap.validate_registry(root)


def test_rejects_finished_feature_with_missing_evidence_file(tmp_path: Path) -> None:
    root = _write_minimal_registry(
        tmp_path,
        features_toml=(
            '[[feature]]\nid = "M00a"\nepic = "Foundation"\ntitle = "Base"\n'
            'priority = "P0"\nsize = "S"\nstatus = "complete"\ndependencies = []\n'
            'requirements = "1-598"\nacceptance = "Base works"\n'
            'evidence = ["does/not/exist.py"]\ngithub_issue = 14\n\n'
            '[[feature]]\nid = "M01a"\nepic = "Domain"\ntitle = "Core"\n'
            'priority = "P0"\nsize = "S"\nstatus = "planned"\ndependencies = ["M00a"]\n'
            'requirements = "599"\nacceptance = "Core works"\nevidence = []\n'
            "github_issue = 19\n"
        ),
    )
    with pytest.raises(ValueError, match="Missing evidence or dependency"):
        roadmap.validate_registry(root)


def test_rejects_finished_feature_with_unsatisfied_dependency(tmp_path: Path) -> None:
    root = _write_minimal_registry(
        tmp_path,
        features_toml=(
            '[[feature]]\nid = "M00a"\nepic = "Foundation"\ntitle = "Base"\n'
            'priority = "P0"\nsize = "S"\nstatus = "planned"\ndependencies = []\n'
            'requirements = "1-598"\nacceptance = "Base works"\nevidence = []\n'
            "github_issue = 14\n\n"
            '[[feature]]\nid = "M01a"\nepic = "Domain"\ntitle = "Core"\n'
            'priority = "P0"\nsize = "S"\nstatus = "complete"\ndependencies = ["M00a"]\n'
            'requirements = "599"\nacceptance = "Core works"\n'
            'evidence = ["proof.txt"]\ngithub_issue = 19\n'
        ),
    )
    (root / "proof.txt").write_text("ok")
    with pytest.raises(ValueError, match="Missing evidence or dependency"):
        roadmap.validate_registry(root)
