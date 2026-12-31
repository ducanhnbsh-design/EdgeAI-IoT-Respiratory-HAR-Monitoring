"""Ham phu cho cac o ve hinh; toan bo lenh ve nam trong detailed_figures.py."""
import json
import io
import re
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from rr_report import metrics

BLUE = "#167DA7"; RED = "#E36152"; GREEN = "#258B76"; DARK = "#20384B"; ORANGE = "#D3903D"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "figure.dpi": 110,
                     "savefig.dpi": 300, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "semibold", "axes.titlesize": 13, "axes.labelsize": 11,
                     "axes.titlepad": 15, "axes.labelpad": 9, "axes.labelcolor": DARK,
                     "text.color": DARK, "xtick.color": DARK, "ytick.color": DARK,
                     "axes.edgecolor": "#BCCBD4", "axes.linewidth": .8,
                     "grid.color": "#D9E2E8", "grid.linewidth": .7, "grid.alpha": .7,
                     "legend.frameon": False, "legend.fontsize": 9.5, "lines.linewidth": 1.8,
                     "figure.facecolor": "white", "axes.facecolor": "white",
                     "svg.fonttype": "none", "savefig.facecolor": "white"})


def publish(ctx, fig, key, title, caption, table=None):
    key = re.sub(r"^H\d+_", "", key)
    def unnumber(value): return re.sub(r"(?<!\w)H\d+[a-z]?[.:]?\s*", "", value)
    title = unnumber(title)
    for ax in fig.axes:
        ax.set_title(unnumber(ax.get_title()), loc="center", color=DARK)
        ax.set_axisbelow(True)
        for text in ax.texts:
            if text.get_text().startswith("H"): text.set_text(unnumber(text.get_text()))
        for line in ax.lines:
            c=line.get_color()
            if isinstance(c,str):
                replacement={"red":RED,"blue":BLUE,"green":GREEN,"black":DARK,"gray":"#7A8C99"}.get(c)
                if replacement:line.set_color(replacement)
    if fig._suptitle: fig._suptitle.set_text(unnumber(fig._suptitle.get_text()))
    out = ctx["root"]/"reports"; folder = out/"figures_chi_tiet"; folder.mkdir(exist_ok=True)
    # Hoàn tất toàn bộ dữ liệu ảnh trước khi thay file đang có.
    from PIL import Image as PILImage
    png = io.BytesIO(); fig.savefig(png, format="png", dpi=300, bbox_inches="tight")
    payload = png.getvalue()
    with PILImage.open(io.BytesIO(payload)) as check: check.verify()
    staging = folder/f"{key}.png.tmp"; staging.write_bytes(payload); staging.replace(folder/f"{key}.png")
    svg = io.BytesIO(); fig.savefig(svg, format="svg", bbox_inches="tight")
    staging = folder/f"{key}.svg.tmp"; staging.write_bytes(svg.getvalue()); staging.replace(folder/f"{key}.svg")
    if table is not None:
        table.to_csv(out/f"tables_chi_tiet/{key}.csv", index=False, encoding="utf-8-sig")
    item = {"key": key, "title": title, "caption": caption, "png": f"figures_chi_tiet/{key}.png",
            "table": f"tables_chi_tiet/{key}.csv" if table is not None else None}
    ctx["gallery"] = [i for i in ctx["gallery"] if i["key"] != key]+[item]
    (out/"gallery_chi_tiet.json").write_text(json.dumps(ctx["gallery"], ensure_ascii=False, indent=2), encoding="utf-8")
    return folder/f"{key}.png"


def visible_signal(s):
    y = np.asarray(s["filtered"], float).copy(); y[~s["usable"]] = np.nan
    return y


def add_gaps(ax, t, good):
    edges = np.diff(np.r_[False, ~np.asarray(good, bool), False].astype(int))
    for a, b in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)):
        ax.axvspan(max(0, t[a]-.1), t[min(len(t)-1, b-1)], color="#a4aab0", alpha=.16)


def paired_panels(frame, actual_col, predicted_col, unit, title_prefix, count_label="file"):
    """Tương quan và Bland–Altman theo nhóm; giữ toàn bộ điểm hợp lệ."""
    fig, axes = plt.subplots(3, 2, figsize=(15, 14), layout="constrained")
    results = []
    for row, (label, group) in enumerate([("Toàn bộ", frame), ("TINH: NAM / NGOI / DUNG", frame[frame.state_group == "TINH"]), ("DONG: DI_BO", frame[frame.state_group == "DONG"]) ]):
        left, right = axes[row]
        y = group[actual_col].to_numpy(float); p = group[predicted_col].to_numpy(float)
        if len(group) < 2:
            left.text(.5, .5, "Không đủ dữ liệu", transform=left.transAxes, ha="center")
            right.text(.5, .5, "Không đủ dữ liệu", transform=right.transAxes, ha="center"); continue
        error = p-y; bias = float(error.mean()); sd = float(error.std(ddof=1)); lo, hi = bias-1.96*sd, bias+1.96*sd
        span = max(1., float(max(y.max(), p.max())-min(y.min(), p.min())))
        low = float(min(y.min(), p.min())-.06*span); high = float(max(y.max(), p.max())+.06*span)
        left.scatter(y, p, s=20, color=BLUE, edgecolor=DARK, linewidth=.35, alpha=.65, label=f"Dữ liệu (n={len(y)} {count_label})")
        left.plot([low, high], [low, high], "--", color="red", label="Đường lý tưởng Y=X")
        if np.ptp(y) > 0:
            slope, intercept = np.polyfit(y, p, 1); xx = np.array([low, high])
            left.plot(xx, slope*xx+intercept, color="black", lw=1.2, label="Hồi quy tuyến tính mô tả")
        left.set(xlim=(low, high), ylim=(low, high), xlabel=f"Tham chiếu ({unit})", ylabel=f"Ước lượng ({unit})",
                 title=f"{label}: tương quan {title_prefix}")
        left.set_aspect("equal", adjustable="box")
        result = metrics(y, p)
        r = float(np.corrcoef(y, p)[0, 1]) if np.ptp(y) > 0 and np.ptp(p) > 0 else float("nan")
        left.text(.03, .97, f"r = {r:.3f}\nMAE = {result['mae_bpm']:.3f}\nRMSE = {result['rmse_bpm']:.3f}",
                  transform=left.transAxes, va="top", fontsize=8,
                  bbox={"facecolor": "white", "edgecolor": "#d9e2e8", "alpha": .9})
        left.legend(fontsize=8); left.grid(ls=":", alpha=.45)
        right.scatter((p+y)/2, error, s=20, color="#68b38b", edgecolor=DARK, linewidth=.3, alpha=.65)
        right.axhline(bias, color="red", lw=1.2, label=f"Bias: {bias:.3f}")
        right.axhline(hi, color="gray", ls="--", label=f"Bias +1,96 SD: {hi:.3f}")
        right.axhline(lo, color="gray", ls="--", label=f"Bias −1,96 SD: {lo:.3f}")
        right.axhspan(lo, hi, color=BLUE, alpha=.06)
        right.set(xlabel=f"Trung bình tham chiếu và ước lượng ({unit})", ylabel=f"Ước lượng − tham chiếu ({unit})",
                  title=f"{label}: Bland–Altman")
        right.legend(fontsize=8); right.grid(ls=":", alpha=.45)
        results.append({"group": label, **result, "pearson_r": r, "unit": unit, "bias_minus_1_96_sd": lo, "bias_plus_1_96_sd": hi})
    return fig, pd.DataFrame(results)


def signal_table(s):
    return pd.DataFrame({"t_s": s["time"], "filtered_CSI": s["filtered"], "usable": s["usable"],
                         "baseline_rolling_median": s["detection"]["baseline"],
                         "minimum_prominence": s["detection"]["prominence"]})
