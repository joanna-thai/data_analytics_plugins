"""Tests for skills/data-visualization/scripts/chart_style.py."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "data-visualization" / "scripts" / "chart_style.py"


def load_module():
    spec = importlib.util.spec_from_file_location("chart_style", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_import_without_side_effects():
    mod = load_module()
    assert len(mod.PALETTE) == 8
    assert all(c.startswith("#") and len(c) == 7 for c in mod.PALETTE)


@pytest.mark.parametrize("value,expected", [
    (0, "0"), (999, "999"), (1234, "1.2k"), (2_500_000, "2.5M"), (-3_000, "-3k"),
    (1_000_000_000, "1B"), (12.5, "12.5"),
])
def test_human_number(value, expected):
    assert load_module().human_number(value) == expected


def test_highlight_colors():
    mod = load_module()
    cols = mod.highlight_colors(["a", "b", "c"], "b")
    assert cols == [mod.CONTEXT_GREY, mod.HIGHLIGHT, mod.CONTEXT_GREY]


def test_palette_cli():
    out = subprocess.run([sys.executable, str(SCRIPT), "--palette"], capture_output=True, text=True, check=True)
    assert "#0072B2" in out.stdout


def test_style_format_and_save(tmp_path):
    pytest.importorskip("matplotlib")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    mod = load_module()
    mod.apply_house_style()
    assert matplotlib.rcParams["axes.spines.top"] is False
    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [0.1, 0.25, 0.4])
    mod.format_axis(ax, kind="percent")
    mod.add_titles(ax, "Insight title", "metric, unit, period")
    paths = mod.save_chart(fig, tmp_path / "chart.png")
    plt.close(fig)
    assert {p.suffix for p in paths} == {".png", ".svg"}
    assert all(p.stat().st_size > 0 for p in paths)
    with pytest.raises(ValueError):
        mod.format_axis(ax, kind="bogus")


def test_demo_cli(tmp_path):
    pytest.importorskip("matplotlib")
    out = subprocess.run([sys.executable, str(SCRIPT), "--demo", str(tmp_path)],
                         capture_output=True, text=True, check=True)
    assert (tmp_path / "demo_bar.png").exists()
    assert (tmp_path / "demo_line.svg").exists()
    assert "demo_bar.png" in out.stdout
