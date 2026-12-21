"""Create the static, self-contained summary figure from the study table."""

import csv
import io
from html import escape

LABELS = {
    "equal_scaffold": ("Equal scaffold weight", "71 scaffolds"),
    "scaffold_without_largest": ("Omit largest scaffold", "70 scaffolds, equal weight"),
    "equal_identity": ("Equal structure weight", "604 test structures"),
    "identity_without_largest": (
        "Omit largest scaffold",
        "351 structures, equal weight",
    ),
}


def figure(summary):
    rows = {
        r["weighting"]: r
        for r in csv.DictReader(io.StringIO(summary))
        if (r["model"], r["exchange"]) == ("ridge", "all")
    }
    if set(rows) != set(LABELS):
        raise ValueError("Expected all four ridge comparisons")
    elements = [
        (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 474" width="760" height="474" '
            'role="img" aria-labelledby="title desc">'
        ),
        '<title id="title">The average error reduction depends on how structures are weighted</title>',
        (
            '<desc id="desc">Ridge regression with all other same-scaffold structures included. '
            "The lines span 20 training draws and the dots show the mean change in absolute error. "
            "Negative values indicate lower error. Exact ranges appear in the table below.</desc>"
        ),
        '<rect width="760" height="474" fill="#f6f9fa"/>',
        '<g font-family="Arial, Helvetica, sans-serif" fill="#122f40">',
    ]

    def label(x, y, text, size=16, weight=400, color="#122f40", align="start"):
        elements.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{align}" fill="{color}">{escape(text)}</text>'
        )

    def px(value):
        if not -0.12 <= value <= 0:
            raise ValueError("Observed effect needs a new axis")
        return round(654 + value * 3250, 2)

    def line(x1, y1, x2, y2, color, width):
        elements.append(
            f'<line x1="{x1}" x2="{x2}" y1="{y1}" y2="{y2}" '
            f'stroke="{color}" stroke-width="{width}"/>'
        )

    label(24, 31, "SOLUBILITY    /    RIDGE REGRESSION", 14, 700, "#09685d")
    label(24, 65, "Weighting changes the average reduction in error", 25, 700)
    label(
        24,
        94,
        "Change in mean absolute error, in log₁₀(mol/L). More negative means lower error.",
        16,
    )
    for tick in (-0.12, -0.09, -0.06, -0.03, 0):
        x = px(tick)
        label(
            x,
            137,
            f"{tick:.2f}".replace("-", "−") if tick else "0",
            15,
            400,
            "#405b66",
            "middle",
        )
        line(x, 148, x, 410, "#c1d1d6" if tick else "#405b66", 1)
    label(734, 137, "Mean", 15, 700, "#405b66", "end")
    for i, (key, (title, note)) in enumerate(LABELS.items()):
        values = rows[key]
        low, mean, high = [
            float(values[v]) for v in ("draw_min", "same_minus_outside", "draw_max")
        ]
        if not low <= mean <= high:
            raise ValueError("Mean outside draw range")
        color = "#09685d" if i < 2 else "#255682"
        y = 178 + 67 * i
        label(24, y - 3, title, 17, 700)
        label(24, y + 18, note, 15, 400, "#405b66")
        line(px(low), y, px(high), y, color, 4)
        for endpoint in (low, high):
            line(px(endpoint), y - 9, px(endpoint), y + 9, color, 2)
        elements.append(
            f'<circle cx="{px(mean)}" cy="{y}" r="7" fill="{color}" '
            'stroke="#f6f9fa" stroke-width="2"/>'
        )
        label(734, y + 6, f"{mean:.3f}".replace("-", "−"), 17, 700, color, "end")
    line(24, 423, 736, 423, "#c1d1d6", 1)
    label(
        24,
        452,
        "Points show means. Lines span 20 training draws. Each fit used 600 structures.",
        16,
    )
    return "\n".join([*elements, "</g>", "</svg>", ""])
