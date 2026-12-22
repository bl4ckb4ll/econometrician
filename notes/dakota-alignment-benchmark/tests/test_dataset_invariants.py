from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def read_csv(name: str):
    with (ROOT / name).open(newline="") as f:
        return list(csv.DictReader(f))


def _check_legacy_fits(original, rerun, key=""):
    # These bounds describe the difference between two independently replayed
    # CPU paths. All inputs, scenario identities and convergence flags stay exact.
    if isinstance(original, dict):
        assert original.keys() == rerun.keys()
        for name, value in original.items():
            _check_legacy_fits(value, rerun[name], name)
    elif isinstance(original, list):
        for left, right in zip(original, rerun, strict=True):
            _check_legacy_fits(left, right, key)
    else:
        assert type(original) is type(rerun)
        tolerance = {
            "derivative_max_absolute_error": 6e-12,
            "synthetic_recovery_max_absolute_error": 8e-15,
            "road_wheel_angles_deg": 8e-15,
            "caster_related_coefficient_deg": 3e-8,
            "coefficients_gamma0_B_K": 2e-7,
            "predicted_camber_deg": 3e-8,
            "residual_camber_deg": 3e-8,
            "effective_sigma_deg": 2e-9,
            "huber_factors": 3e-8,
            "total_weights": 5e-7,
            "outer_iterations": 3,
        }.get(key)
        if tolerance is None:
            assert original == rerun, key
        else:
            assert abs(original - rerun) <= tolerance, key


def test_legacy_caster_reproduction():
    private = ROOT / "sources"
    archive = ROOT.parent / "dakota-caster-recheck"
    script = "dakota_caster_recheck.py"
    if (private / script).is_file():
        archive = private
    if not (archive / script).is_file():
        pytest.skip("legacy caster archive not present in this package")
    stored = (archive / "dakota_caster_recheck_results.json").read_bytes()
    rerun = subprocess.check_output([sys.executable, str(archive / script)])
    if archive == private:
        assert rerun == stored
        return
    # The public archive deliberately compacted the pretty-printed original.
    receipt = json.loads((archive / "verification.json").read_bytes())
    assert hashlib.sha256((archive / script).read_bytes()).hexdigest() == receipt["script_sha256"]
    assert hashlib.sha256(stored).hexdigest() == receipt["stored_compact_json_sha256"]
    original = json.loads(stored)
    pretty = (json.dumps(original, indent=2, allow_nan=False) + "\n").encode()
    assert hashlib.sha256(pretty).hexdigest() == receipt["original_pretty_json_sha256"]
    _check_legacy_fits(original, json.loads(rerun))
    # A new runtime digest still requires investigation even when close.
    assert hashlib.sha256(rerun).hexdigest() in {
        receipt["original_pretty_json_sha256"],
        "57a7e66c509fc30095f85dc6ad07275b996cd5ac6a69cfd960095e809a0c770f",
    }


def test_source_manifest_hashes_and_ids_are_unique():
    rows = read_csv("data/source_manifest.csv")
    assert len(rows) == 40
    assert len({r["source_id"] for r in rows}) == len(rows)
    for row in rows:
        p = ROOT / "sources" / row["filename"]
        if p.is_file():
            assert hashlib.sha256(p.read_bytes()).hexdigest() == row["sha256"]
            assert p.stat().st_size == int(row["size_bytes"])
        else:
            assert len(row["sha256"]) == 64
            int(row["sha256"], 16)
            assert int(row["size_bytes"]) > 0


def test_evidence_ledger_references_known_sources_and_has_unique_ids():
    evidence = []
    for name in ("data/evidence_ledger_001-030.csv","data/evidence_ledger_031-060.csv","data/evidence_ledger_061-087.csv"):
        evidence.extend(read_csv(name))
    manifest = read_csv("data/source_manifest.csv")
    known = {r["source_id"] for r in manifest}
    assert len(evidence) == 87
    assert len({r["evidence_id"] for r in evidence}) == len(evidence)
    assert {r["category"] for r in evidence} <= {"observation","convention","derived_result","uncertainty_statement","interpretation_model"}
    for row in evidence:
        if row["source_id"]:
            assert row["source_id"] in known


def test_discrepancy_ledger_keeps_unresolved_conflicts():
    rows = read_csv("data/discrepancy_ledger.csv")
    ids = {r["id"] for r in rows}
    assert len(ids) == len(rows)
    for required in {"D-001","D-002","D-006","D-014","D-015","D-016"}:
        assert required in ids
    by_id = {r["id"]: r for r in rows}
    assert "UNRESOLVED" in by_id["D-001"]["current_disposition"]
    assert "UNRESOLVED" in by_id["D-014"]["current_disposition"]
    assert "UNRECOVERED" in by_id["D-015"]["current_disposition"]


def test_cam_rotation_viewpoint_is_rear_looking_forward():
    conventions = json.loads((ROOT / "data/conventions.json").read_text())
    cam = conventions["cam_rotation"]
    assert cam["viewpoint"] == "looking from the rear of the truck toward the front"
    assert "must not be silently converted" in cam["warning"]


def test_benchmark_refuses_unrecovered_physical_objects():
    benchmark = json.loads((ROOT / "data/benchmark.json").read_text())
    assert benchmark["acceptance_status"].startswith("PARTIAL")
    assert benchmark["jacobian"]["full_physical_status"] != "recovered"
    assert benchmark["curvature"]["truck_specific_curvature"] == "not recovered"
    assert benchmark["curvature"]["curvature_jacobian"] == "definition not recovered; implementation refuses to invent one"
    assert benchmark["epsilon"]["mixed_products"].startswith("unresolved in recovered design record")
