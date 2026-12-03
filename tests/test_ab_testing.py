"""Tests for skills/ab-testing/scripts/ab_test.py (stdlib only)."""
import importlib.util
import json
import math
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "ab-testing" / "scripts" / "ab_test.py"
spec = importlib.util.spec_from_file_location("ab_test", SCRIPT)
ab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ab)


def test_sample_size_proportion_textbook():
    # p=0.10 -> 0.12, alpha .05 two-sided, power .8: classic answer 3,841 per arm
    r = ab.sample_size_proportion(0.10, 0.02)
    assert r["n_control"] == 3841
    assert r["n_treatment"] == 3841
    assert r["n_total"] == 7682


def test_sample_size_relative_equals_absolute():
    assert ab.sample_size_proportion(0.10, 0.20, relative=True)["n_control"] == 3841


def test_sample_size_mean_cohens_d_02():
    # d = 0.2 -> 2*(1.95996+0.84162)^2/0.04 = 392.4 -> 393 (normal approximation)
    assert ab.sample_size_mean(sd=1.0, mde=0.2)["n_control"] == 393


def test_bonferroni_variants_increase_n():
    one = ab.sample_size_proportion(0.10, 0.02)["n_control"]
    three = ab.sample_size_proportion(0.10, 0.02, variants=3)["n_control"]
    assert three > one


def test_sample_size_invalid():
    with pytest.raises(ValueError):
        ab.sample_size_proportion(0.95, 0.10)


def test_analyze_proportions_known_values():
    r = ab.analyze_proportions(1000, 10000, 1100, 10000)
    assert r["abs_diff"] == pytest.approx(0.01)
    assert r["z"] == pytest.approx(2.3068, abs=1e-3)
    assert r["p_value"] == pytest.approx(0.02107, abs=2e-4)
    assert r["significant"]
    lo, hi = r["abs_ci"]
    assert lo < 0.01 < hi and lo > 0
    assert r["rel_lift"] == pytest.approx(0.10)


def test_analyze_means_matches_scipy_reference():
    # reference: scipy.stats.ttest_ind_from_stats(26.3,41.0,50,25.1,40.2,50,equal_var=False)
    r = ab.analyze_means(25.1, 40.2, 50, 26.3, 41.0, 50)
    assert r["t"] == pytest.approx(0.147776, abs=1e-5)
    assert r["p_value"] == pytest.approx(0.882823, abs=1e-5)
    assert not r["significant"]


def test_t_quantile():
    assert ab.t_ppf(0.975, 10) == pytest.approx(2.228139, abs=1e-5)
    assert ab.t_ppf(0.975, 1e9) == pytest.approx(1.959964, abs=1e-5)


def test_srm_known_values():
    r = ab.srm([50123, 49210])
    assert r["chi2"] == pytest.approx(8.39166, abs=1e-4)
    assert r["p_value"] == pytest.approx(0.0037695, abs=1e-6)
    assert not r["srm_detected"]  # threshold 0.001
    r3 = ab.srm([100, 120, 130])
    assert r3["p_value"] == pytest.approx(math.exp(-2), abs=1e-9)  # chi2=4, df=2 -> e^-2


def test_srm_detects_broken_split():
    assert ab.srm([52000, 48000])["srm_detected"]


def test_cli_json(capsys):
    assert ab.main(["sample-size", "--baseline", "0.1", "--mde", "0.02", "--daily-traffic", "1000", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["n_control"] == 3841 and out["weeks"] == 2


def test_cli_error_exit_code(capsys):
    assert ab.main(["sample-size", "--mde", "0.02"]) == 2


def test_cross_check_with_scipy_if_available():
    stats = pytest.importorskip("scipy.stats")
    for t, df in [(0.5, 3), (2.1, 17.3), (4.0, 120)]:
        assert ab.t_sf_two_sided(t, df) == pytest.approx(2 * stats.t.sf(t, df), rel=1e-7)
    for x, df in [(0.5, 1), (8.0, 3), (30.0, 12)]:
        assert ab.chi2_sf(x, df) == pytest.approx(stats.chi2.sf(x, df), rel=1e-7)
