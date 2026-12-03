import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "metric-investigation" / "scripts" / "contribution_analysis.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)


@pytest.fixture
def data(tmp_path):
    # Two periods; iOS conversion collapses (rate), and paid traffic share grows (mix)
    rows = [
        "week,platform,channel,sessions,orders,revenue",
        "w1,ios,organic,1000,50,5000",
        "w1,ios,paid,200,4,400",
        "w1,web,organic,1000,40,4000",
        "w1,web,paid,200,4,400",
        "w2,ios,organic,1000,20,2000",
        "w2,ios,paid,600,6,600",
        "w2,web,organic,1000,40,4000",
        "w2,web,paid,600,12,1200",
        "w3,web,organic,1,1,1",
    ]
    p = tmp_path / "d.csv"
    p.write_text("\n".join(rows) + "\n")
    return p


def test_additive_contributions_sum_to_total(data):
    r = run(data, "--period-col", "week", "--base", "w1", "--compare", "w2", "--metric", "revenue", "--format", "json")
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["summary"]["base"] == 9800 and out["summary"]["compare"] == 7800
    for dim in ("platform", "channel"):
        segs = out["dimensions"][dim]["segments"]
        assert sum(s["delta"] for s in segs) == pytest.approx(-2000)
        assert sum(s["share_of_delta"] for s in segs) == pytest.approx(1.0)
    top = out["dimensions"]["platform"]["segments"][0]
    assert top["segment"] == "ios" and top["delta"] == pytest.approx(-2800)
    # numeric columns are not auto-detected as dimensions
    assert set(out["dimensions"]) == {"platform", "channel"}


def test_ratio_mix_plus_rate_equals_total_change(data):
    r = run(data, "--period-col", "week", "--base", "w1", "--compare", "w2",
            "--numerator", "orders", "--denominator", "sessions", "--format", "json")
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    delta = out["summary"]["delta"]
    assert out["summary"]["base"] == pytest.approx(98 / 2400)
    assert out["summary"]["compare"] == pytest.approx(78 / 3200)
    for dim, res in out["dimensions"].items():
        assert res["mix_total"] + res["rate_total"] == pytest.approx(delta), dim
        assert sum(s["total_effect"] for s in res["segments"]) == pytest.approx(delta), dim
    # channel shift towards low-converting paid traffic → negative mix effect
    assert out["dimensions"]["channel"]["mix_total"] < 0
    # platform weights are equal in both periods → (almost) no mix effect
    assert out["dimensions"]["platform"]["mix_total"] == pytest.approx(0, abs=1e-12)


def test_segment_present_in_one_period_only(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("p,seg,n,d\na,x,10,100\na,y,5,100\nb,x,10,100\nb,z,30,100\n")
    out = json.loads(run(p, "--period-col", "p", "--base", "a", "--compare", "b",
                         "--numerator", "n", "--denominator", "d", "--format", "json").stdout)
    res = out["dimensions"]["seg"]
    assert res["mix_total"] + res["rate_total"] == pytest.approx(out["summary"]["delta"])
    by = {s["segment"]: s for s in res["segments"]}
    assert by["z"]["rate_effect"] == 0 and by["y"]["rate_effect"] == 0


def test_markdown_output_and_errors(data):
    r = run(data, "--period-col", "week", "--base", "w1", "--compare", "w2",
            "--numerator", "orders", "--denominator", "sessions", "--dims", "channel")
    assert r.returncode == 0
    assert "Mix / rate decomposition" in r.stdout and "| paid |" in r.stdout
    bad = run(data, "--period-col", "week", "--base", "w1", "--compare", "w9", "--metric", "revenue")
    assert bad.returncode != 0 and "not found" in bad.stderr
    bad2 = run(data, "--period-col", "week", "--base", "w1", "--compare", "w2", "--numerator", "orders")
    assert bad2.returncode != 0
