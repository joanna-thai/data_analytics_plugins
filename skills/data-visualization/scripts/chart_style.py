#!/usr/bin/env python3
"""House style for matplotlib charts (importable module + CLI demo).

Import:
    import sys; sys.path.insert(0, "<skill-dir>/scripts")
    from chart_style import apply_house_style, PALETTE, format_axis, highlight_colors, save_chart

CLI:
    python3 chart_style.py --palette            # print the palette
    python3 chart_style.py --demo OUT_DIR       # render demo bar + line charts (PNG+SVG)

matplotlib is imported lazily, so importing this module never fails on
machines without it; functions that need it raise a clear install hint.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable, Sequence

# Okabe–Ito colorblind-safe palette (Okabe & Ito, 2008). Order chosen for contrast.
PALETTE: list[str] = [
    "#0072B2",  # blue
    "#E69F00",  # orange
    "#009E73",  # bluish green
    "#D55E00",  # vermillion
    "#CC79A7",  # reddish purple
    "#56B4E9",  # sky blue
    "#F0E442",  # yellow (use on dark backgrounds / sparingly)
    "#000000",  # black
]
HIGHLIGHT = PALETTE[0]
CONTEXT_GREY = "#B0B0B0"
TEXT_COLOR = "#333333"
GRID_COLOR = "#E5E5E5"
# Sequential (light -> dark blue) and diverging (vermillion <-> blue) ramps.
SEQUENTIAL = ["#DEEBF7", "#9ECAE1", "#4292C6", "#2171B5", "#08306B"]
DIVERGING = ["#D55E00", "#F4A582", "#F7F7F7", "#92C5DE", "#0072B2"]


def _mpl():
    try:
        import matplotlib  # noqa: F401
        import matplotlib.pyplot as plt
        from matplotlib import ticker
    except ImportError as exc:  # pragma: no cover - exercised only without mpl
        raise ImportError(
            "matplotlib is required for this function: pip install matplotlib"
        ) from exc
    return matplotlib, plt, ticker


def apply_house_style(font_size: int = 11, palette: Sequence[str] | None = None) -> None:
    """Set global matplotlib rcParams: clean axes, y-grid only, colorblind palette."""
    matplotlib, _, _ = _mpl()
    from cycler import cycler

    matplotlib.rcParams.update(
        {
            "figure.figsize": (8, 4.5),
            "figure.dpi": 100,
            "savefig.dpi": 200,
            "savefig.bbox": "tight",
            "font.size": font_size,
            "axes.titlesize": font_size + 3,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.titlepad": 12,
            "axes.labelsize": font_size,
            "axes.labelcolor": TEXT_COLOR,
            "axes.edgecolor": "#888888",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "grid.color": GRID_COLOR,
            "grid.linewidth": 0.8,
            "axes.axisbelow": True,
            "axes.prop_cycle": cycler(color=list(palette or PALETTE)),
            "xtick.color": TEXT_COLOR,
            "ytick.color": TEXT_COLOR,
            "legend.frameon": False,
            "lines.linewidth": 2.0,
            "text.color": TEXT_COLOR,
        }
    )


def human_number(value: float, decimals: int = 1) -> str:
    """Format 1234 -> '1.2k', 2_500_000 -> '2.5M'. Pure Python, no matplotlib."""
    sign = "-" if value < 0 else ""
    v = abs(value)
    for threshold, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "k")):
        if v >= threshold:
            text = f"{v / threshold:.{decimals}f}".rstrip("0").rstrip(".")
            return f"{sign}{text}{suffix}"
    text = f"{v:.{decimals}f}".rstrip("0").rstrip(".") if v != int(v) else f"{int(v)}"
    return f"{sign}{text}"


def format_axis(ax, axis: str = "y", kind: str = "thousands", decimals: int = 0,
                currency: str = "") -> None:
    """Format tick labels. kind: 'thousands' (1.2k/3M), 'comma' (1,234), 'percent'
    (values as fractions 0.12 -> 12%), 'percent_points' (12 -> 12%)."""
    _, _, ticker = _mpl()
    if kind == "thousands":
        fmt = ticker.FuncFormatter(lambda x, _: f"{currency}{human_number(x, max(decimals, 1))}")
    elif kind == "comma":
        fmt = ticker.FuncFormatter(lambda x, _: f"{currency}{x:,.{decimals}f}")
    elif kind == "percent":
        fmt = ticker.PercentFormatter(xmax=1.0, decimals=decimals)
    elif kind == "percent_points":
        fmt = ticker.PercentFormatter(xmax=100.0, decimals=decimals)
    else:
        raise ValueError(f"unknown kind: {kind}")
    target = ax.yaxis if axis == "y" else ax.xaxis
    target.set_major_formatter(fmt)


def highlight_colors(labels: Iterable[str], highlight: Iterable[str] | str,
                     color: str = HIGHLIGHT, other: str = CONTEXT_GREY) -> list[str]:
    """Return one color per label: highlight color for selected labels, grey otherwise."""
    hl = {highlight} if isinstance(highlight, str) else set(highlight)
    return [color if lab in hl else other for lab in labels]


def add_titles(ax, title: str, subtitle: str = "") -> None:
    """Insight title (bold, left) + metric/unit/period subtitle beneath it."""
    ax.set_title(title, loc="left", pad=22 if subtitle else 12)
    if subtitle:
        ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize="medium",
                color="#666666", va="bottom")


def add_source(fig, text: str) -> None:
    """Small source/caveat note at the bottom-left of the figure."""
    fig.text(0.01, -0.02, text, fontsize="small", color="#666666", ha="left", va="top")


def save_chart(fig, path: str | Path, formats: Sequence[str] = ("png", "svg"),
               dpi: int = 200) -> list[Path]:
    """Save the figure as PNG + SVG (by default) next to each other. Returns paths."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stem = path.with_suffix("") if path.suffix.lstrip(".") in {"png", "svg", "pdf"} else path
    written = []
    for ext in formats:
        out = stem.with_suffix(f".{ext}")
        fig.savefig(out, dpi=dpi, bbox_inches="tight", facecolor="white")
        written.append(out)
    return written


def _demo(out_dir: Path) -> list[Path]:
    matplotlib, plt, _ = _mpl()
    matplotlib.use("Agg")
    apply_house_style()
    written: list[Path] = []

    # Sorted horizontal bar with highlight + direct labels
    cats = {"Mobile": 420_000, "Desktop": 1_350_000, "Tablet": 95_000, "Partner API": 610_000}
    items = sorted(cats.items(), key=lambda kv: kv[1])
    labels, values = zip(*items)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(labels, values, color=highlight_colors(labels, "Mobile"))
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    format_axis(ax, axis="x", kind="thousands", currency="$")
    for y, v in enumerate(values):
        ax.text(v, y, f"  ${human_number(v)}", va="center")
    add_titles(ax, "Mobile brings in less than a third of desktop revenue",
               "Revenue by channel, USD, Q3 2025 (demo data)")
    add_source(fig, "Source: demo data generated by chart_style.py")
    written += save_chart(fig, out_dir / "demo_bar")
    plt.close(fig)

    # Line chart with direct labels and percent axis
    months = list(range(1, 13))
    a = [0.021 + 0.0005 * m for m in months]
    b = [0.025 - 0.0003 * m for m in months]
    fig, ax = plt.subplots()
    ax.plot(months, a, color=PALETTE[0])
    ax.plot(months, b, color=CONTEXT_GREY)
    ax.text(12.2, a[-1], "Plan A", color=PALETTE[0], va="center")
    ax.text(12.2, b[-1], "Plan B", color="#666666", va="center")
    ax.set_xlim(1, 13.5)
    format_axis(ax, kind="percent", decimals=1)
    add_titles(ax, "Plan A churn overtook Plan B in July", "Monthly churn rate, 2025 (demo data)")
    written += save_chart(fig, out_dir / "demo_line")
    plt.close(fig)
    return written


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--palette", action="store_true", help="print the colorblind-safe palette")
    ap.add_argument("--demo", metavar="OUT_DIR", help="render demo charts into OUT_DIR")
    args = ap.parse_args(argv)
    if args.palette or not args.demo:
        print("categorical:", " ".join(PALETTE))
        print("sequential: ", " ".join(SEQUENTIAL))
        print("diverging:  ", " ".join(DIVERGING))
        print("context grey:", CONTEXT_GREY)
    if args.demo:
        try:
            paths = _demo(Path(args.demo))
        except ImportError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        for p in paths:
            print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
