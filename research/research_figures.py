"""Hình phân tích: tính trực tiếp từ OOF và tín hiệu gốc."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from figure_support import BLUE, RED, GREEN, DARK, ORANGE, publish, visible_signal, paired_panels
from research_support import error_frame, tolerance_config, spectral_data, cluster_interval
from rr_report import metrics, ACTION_VI, load_validated
from rr_ml.signal import SC


def h24_sai_so_tuyet_doi(ctx):
    table = error_frame(ctx); fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), layout="constrained")
    names = ["NAM", "NGOI", "DUNG", "DI_BO", "NHAN_XUNG_DOT", "CHUA_RO"]
    groups = [(name, table[table.hanh_dong == name]) for name in names]
    groups = [(name, g) for name, g in groups if len(g)]
    axes[0].boxplot([g.absolute_error_bpm for _, g in groups], tick_labels=[f"{n}\nn={len(g)}" for n, g in groups],
                    patch_artist=True, boxprops={"facecolor": "#c2dce9"}, medianprops={"color": RED, "linewidth": 2}, showfliers=True)
    axes[0].set(ylabel="|Ước lượng − RRGT| (nhịp/phút)", title="H24a. Sai số tuyệt đối theo hoạt động")
    values = np.sort(table.absolute_error_bpm.to_numpy()); cumulative = 100*np.arange(1, len(values)+1)/len(values)
    axes[1].step(values, cumulative, where="post", color=BLUE, lw=2)
    for threshold in [1, 2, 3, 5]:
        rate = 100*np.mean(values <= threshold); axes[1].plot(threshold, rate, "o", color=RED)
        axes[1].annotate(f"≤{threshold}: {rate:.1f}%", (threshold, rate), xytext=(5, -13), textcoords="offset points", fontsize=8)
    axes[1].set(xlabel="Sai số tuyệt đối (nhịp/phút)", ylabel="Tỷ lệ tích lũy (%)", ylim=(0, 103), title="H24b. Phân phối tích lũy trên toàn bộ OOF")
    for ax in axes: ax.grid(ls=":", alpha=.35)
    return publish(ctx, fig, "H24_sai_so_tuyet_doi", "Sai số tuyệt đối và phân phối tích lũy", "Dùng toàn bộ dự đoán ngoài tập fit của nested LOPO. Giữ cả các trường hợp sai số lớn; các mốc 1–5 nhịp/phút là mức khảo sát kỹ thuật.", table)


def h25_sai_so_tuong_doi(ctx):
    table = error_frame(ctx); fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), layout="constrained")
    colors = {"TINH": BLUE, "DONG": ORANGE, "NHAN_XUNG_DOT": "#777777"}
    for group, data in table.groupby("state_group", sort=True):
        axes[0].scatter(data.rrgt, data.relative_error_pct, s=24, alpha=.7, color=colors[group], label=f"{group} (n={len(data)})", edgecolors="white", linewidths=.3)
    axes[0].axhline(0, color=DARK, lw=1); axes[0].axhspan(-10, 10, color=GREEN, alpha=.09, label="Dải khảo sát ±10%")
    axes[0].set(xlabel="RRGT (nhịp/phút)", ylabel="100 × (ước lượng − RRGT)/RRGT (%)", title="H25a. Sai số tương đối có dấu")
    axes[0].legend(fontsize=8)
    axes[1].hist(table.absolute_relative_error_pct, bins="auto", color=BLUE, edgecolor="white")
    mape = float(table.absolute_relative_error_pct.mean()); median = float(table.absolute_relative_error_pct.median())
    axes[1].axvline(mape, color=RED, label=f"MAPE = {mape:.2f}%")
    axes[1].axvline(median, color=GREEN, ls="--", label=f"Trung vị = {median:.2f}%")
    axes[1].set(xlabel="Sai số tương đối tuyệt đối (%)", ylabel="Số file", title="H25b. Phân bố sai số tương đối tuyệt đối"); axes[1].legend(fontsize=8)
    for ax in axes: ax.grid(ls=":", alpha=.3)
    return publish(ctx, fig, "H25_sai_so_tuong_doi", "Sai số tương đối và MAPE của ước lượng RR", "Mẫu số là RRGT dương của từng file. MAPE không phải phần trăm độ chính xác; toàn bộ điểm ngoài dải ±10% vẫn được hiển thị.", table)


def h26_muc_sai_so_khao_sat(ctx):
    frame = error_frame(ctx); cfg = tolerance_config(ctx["root"]); rows = []
    groups = [("TOAN_BO", frame), ("TINH", frame[frame.state_group == "TINH"]), ("DONG", frame[frame.state_group == "DONG"])]
    for name, g in groups:
        for kind, column, thresholds in [("TUYET_DOI", "absolute_error_bpm", cfg["absolute_thresholds_bpm"]), ("TUONG_DOI", "absolute_relative_error_pct", cfg["relative_thresholds_pct"])]:
            for threshold in thresholds: rows.append({"group": name, "criterion": kind, "threshold": threshold, "n": len(g), "count_within": int((g[column] <= threshold).sum()), "within_pct": 100*(g[column] <= threshold).mean()})
    table = pd.DataFrame(rows); fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), layout="constrained")
    for ax, criterion, label in [(axes[0], "TUYET_DOI", "Mức sai số tuyệt đối (nhịp/phút)"), (axes[1], "TUONG_DOI", "Mức sai số tương đối tuyệt đối (%)")]:
        for (group, g), color in zip(table[table.criterion == criterion].groupby("group", sort=False), [DARK, BLUE, ORANGE]):
            ax.plot(g.threshold, g.within_pct, "o-", color=color, label=f"{group} (n={g.n.iloc[0]})")
        ax.set(xlabel=label, ylabel="Tỷ lệ file đạt mức khảo sát (%)", ylim=(0, 105)); ax.legend(fontsize=8); ax.grid(ls=":", alpha=.35)
    axes[0].set_title("H26a. Tỷ lệ trong mức sai số tuyệt đối"); axes[1].set_title("H26b. Tỷ lệ trong mức sai số tương đối")
    return publish(ctx, fig, "H26_ty_le_trong_muc_sai_so", "Tỷ lệ kết quả trong các mức sai số khảo sát", "Mức khảo sát nằm trong evaluation_criteria.json, không phải tiêu chuẩn chấp nhận y tế. Không thay đổi mẫu đánh giá theo mức sai số đạt được.", table)


def h27_pho_cong_suat_va_pha(ctx):
    table, info = spectral_data(ctx["signal"]); band = table[(table.frequency_hz >= .1) & (table.frequency_hz <= 2/3)]
    peak = band.iloc[band.relative_power_db.to_numpy().argmax()]
    fig, axes = plt.subplots(2, 1, figsize=(12.5, 7), sharex=True, layout="constrained")
    axes[0].plot(table.frequency_hz, table.relative_power_db, color=BLUE, lw=1.5)
    axes[0].axvline(peak.frequency_hz, color=RED, ls="--", label=f"Đỉnh phổ: {peak.frequency_hz:.3f} Hz = {peak.frequency_bpm:.2f} bpm")
    axes[0].set(ylabel="Công suất tương đối (dB)", ylim=(-60, 3), title=f"H27a. Phổ CSI sau lọc | CSI_{ctx['signal']['channel']} | đoạn {info['duration_s']:.1f} s"); axes[0].legend(fontsize=9)
    axes[1].plot(table.frequency_hz, table.fourier_phase_rad, ".-", color=GREEN, lw=.8, markersize=2)
    axes[1].set(xlabel="Tần số (Hz)", ylabel="Pha Fourier (rad)", ylim=(-np.pi-.2, np.pi+.2), xlim=(.05, .8), title="H27b. Pha Fourier tại các điểm có công suất ≥ −20 dB")
    top = axes[0].secondary_xaxis("top", functions=(lambda hz: hz*60, lambda bpm: bpm/60)); top.set_xlabel("Tần suất tương đương (nhịp/phút)")
    for ax in axes: ax.grid(ls=":", alpha=.35)
    (ctx["root"]/"reports/spectrum_metadata.json").write_text(json.dumps(info, indent=2)+"\n", encoding="utf-8")
    return publish(ctx, fig, "H27_pho_cong_suat_pha_Fourier", "Phổ công suất tương đối và pha Fourier của CSI", f"DFT cửa sổ Hann trên đoạn liên tục dài nhất; độ phân giải theo thời lượng ≈{info['record_resolution_hz']:.4f} Hz. Zero padding chỉ làm dày lưới phổ. Pha này là pha Fourier của chuỗi biên độ CSI, không phải pha IQ của sóng vô tuyến hoặc nhãn hít vào/thở ra.", table)


def h28_thoi_luong_chu_ky_va_pha_CSI(ctx):
    frame = ctx["cycles"]; table = frame[frame.accepted.astype(bool)].copy()
    table["rising_fraction_pct"] = 100*table.rise_s/table.period_s
    groups = [(name, table[table.hanh_dong == name]) for name in ["NAM", "NGOI", "DUNG", "DI_BO"]]
    groups = [(name, g) for name, g in groups if len(g)]
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), layout="constrained")
    axes[0].boxplot([g.period_s for _, g in groups], tick_labels=[f"{n}\nn={len(g)}" for n, g in groups], patch_artist=True, boxprops={"facecolor": "#c2dce9"}, medianprops={"color": RED})
    axes[0].set(ylabel="Thời lượng đáy–đáy (giây)", title="H28a. Phân bố chu kỳ CSI ứng viên")
    axes[1].hist(table.rising_fraction_pct, bins=np.arange(0, 101, 5), color=GREEN, edgecolor="white")
    axes[1].set(xlabel="100 × thời gian tăng / chu kỳ (%)", ylabel="Số chu kỳ ứng viên", title="H28b. Tỷ phần pha tăng trong chu kỳ")
    for ax in axes: ax.grid(ls=":", alpha=.3)
    return publish(ctx, fig, "H28_thoi_luong_chu_ky_pha_CSI", "Thời lượng chu kỳ và tỷ phần pha tăng của CSI", "Gộp các chu kỳ đạt quy tắc phát hiện, không dùng chúng như các đối tượng kiểm tra độc lập. Nhiều chu kỳ thuộc cùng file/người; phân bố này không phải sai số pha sinh lý.", table)


def h29_tan_so_ho_hap_tuong_quan(ctx):
    frame = ctx["pred"].copy(); frame["reference_hz"] = frame.rrgt/60; frame["estimate_hz"] = frame.prediction_oof/60
    fig, table = paired_panels(frame, "reference_hz", "estimate_hz", "Hz", "tần số hô hấp quy đổi")
    return publish(ctx, fig, "H29_tan_so_ho_hap_tuong_quan", "Tương quan và đồng thuận của tần số hô hấp quy đổi", "Tần số được quy đổi f=RR/60 từ cùng dự đoán OOF. Đây là đổi đơn vị, không phải phép đo mới hoặc tập đánh giá độc lập mới.", table)


def h30_do_bat_dinh_theo_nguoi(ctx):
    table = cluster_interval(error_frame(ctx)); fig, ax = plt.subplots(figsize=(10, 4.5), layout="constrained")
    for i, row in enumerate(table.itertuples()):
        ax.plot([row.ci_lower_bpm, row.ci_upper_bpm], [i, i], color=BLUE, lw=3)
        ax.plot(row.estimate_bpm, i, "o", color=RED, ms=8)
        ax.annotate(f"{row.estimate_bpm:.3f} [{row.ci_lower_bpm:.3f}; {row.ci_upper_bpm:.3f}]", (row.ci_upper_bpm, i), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9)
    lo = min(0., table.ci_lower_bpm.min()); hi = table.ci_upper_bpm.max(); ax.set_xlim(lo-.3, hi+3.2)
    ax.set_yticks(range(len(table)), table.metric); ax.set(xlabel="Nhịp/phút", title="H30. Ước lượng điểm và khoảng bootstrap 95% theo người"); ax.grid(axis="x", ls=":", alpha=.35)
    return publish(ctx, fig, "H30_khoang_bootstrap_theo_nguoi", "Độ bất định của sai số khi lấy mẫu lại theo người", "Bootstrap 2.000 lần theo cụm người, seed=42; giữ toàn bộ file của người được lấy. Số người còn hạn chế; nên khoảng này mang tính thăm dò, không phải bảo đảm sai số tương lai hoặc khoảng dung sai y tế.", table)


def h32_CSI_theo_bon_hoat_dong(ctx):
    fig, axes = plt.subplots(4, 1, figsize=(12.5, 10), sharex=True, layout="constrained"); rows = []
    for ax, action, label in zip(axes, ["Lying", "Sitting", "Standing", "Walking"], ["NAM", "NGOI", "DUNG", "DI_BO"]):
        from analysis_tools import rank_signal_records
        candidates = rank_signal_records(ctx["meta"],ctx["dsp_stats"],ctx["cycles"],ctx["usable"],action)
        i = int(candidates.index[0])
        stat = ctx["dsp_stats"].iloc[i]; channel = list(SC).index(int(stat.channel)); y = ctx["filtered"][i, :, channel].copy(); y[~ctx["usable"][i]] = np.nan
        ax.plot(ctx["time"], y, color=BLUE, lw=1.2)
        cycles = ctx["cycles"][(ctx["cycles"].path == candidates.loc[i, "path"]) & ctx["cycles"].accepted.astype(bool)]
        for cycle in cycles.itertuples():
            ax.axvspan(cycle.start_s, cycle.peak_s, color=BLUE, alpha=.13); ax.axvspan(cycle.peak_s, cycle.end_s, color=RED, alpha=.13)
            ax.scatter(cycle.peak_s, y[int(cycle.peak_index)], marker="^", color=RED, s=28, zorder=3)
            ax.scatter(cycle.start_s, y[int(cycle.left_index)], marker="v", color=DARK, s=23, zorder=3)
        ax.set(ylabel="CSI (a.u.)", title=f"{label} | CSI_{int(stat.channel)} | chất lượng {candidates.loc[i, 'quality']}", xlim=(5, 20)); ax.grid(ls=":", alpha=.3)
        rows.append({"action": label, "path": candidates.loc[i, "path"], "channel": int(stat.channel), "selection": "input quality, coverage, cycle regularity, spectral score, deterministic path; no RRGT/error"})
    axes[-1].set_xlabel("Thời gian (giây)"); fig.suptitle("H32. Tín hiệu CSI và các pha tăng/giảm theo hoạt động", fontsize=14, fontweight="bold")
    return publish(ctx, fig, "H32_CSI_bon_hoat_dong", "CSI sau lọc, đỉnh–đáy và pha theo bốn hoạt động", "Đoạn minh họa ổn định được chọn theo độ phủ, độ đều chu kỳ và phổ; không dùng RRGT hoặc sai số dự đoán. Đây là ví dụ tín hiệu chọn lọc, không đại diện cho hiệu năng toàn tập. Trục biên độ tự điều chỉnh theo file.", pd.DataFrame(rows))


def h33_sai_so_thong_nhat(ctx):
    table = error_frame(ctx); fig, axes = plt.subplots(2, 2, figsize=(12.5, 9), layout="constrained")
    axes[0, 0].scatter(table.rrgt, table.error_bpm, color=BLUE, s=23, alpha=.65, edgecolors="white", linewidths=.3)
    axes[0, 0].axhline(0, color=DARK); axes[0, 0].axhspan(-2, 2, color=GREEN, alpha=.1)
    axes[0, 0].set(xlabel="RRGT (nhịp/phút)", ylabel="Sai số có dấu (nhịp/phút)", title="H33a. Sai số ước lượng RR")
    x = np.sort(table.absolute_error_bpm); axes[0, 1].step(x, 100*np.arange(1, len(x)+1)/len(x), where="post", color=BLUE, lw=2)
    axes[0, 1].set(xlabel="Sai số tuyệt đối (nhịp/phút)", ylabel="Tỷ lệ tích lũy (%)", ylim=(0, 103), title="H33b. Phân phối sai số tuyệt đối")
    for threshold in [1, 2, 3, 5]:
        rate = 100*np.mean(x <= threshold); axes[0, 1].plot(threshold, rate, "o", color=RED)
        axes[0, 1].annotate(f"≤{threshold}: {rate:.1f}%", (threshold, rate), xytext=(5, -13), textcoords="offset points", fontsize=8)
    axes[1, 0].scatter(table.rrgt, table.relative_error_pct, color=ORANGE, s=23, alpha=.65, edgecolors="white", linewidths=.3)
    axes[1, 0].axhline(0, color=DARK); axes[1, 0].axhspan(-10, 10, color=GREEN, alpha=.1)
    axes[1, 0].set(xlabel="RRGT (nhịp/phút)", ylabel="Sai số tương đối có dấu (%)", title="H33c. Sai số tương đối")
    axes[1, 1].hist(table.absolute_relative_error_pct, bins="auto", color=BLUE, edgecolor="white")
    axes[1, 1].axvline(table.absolute_relative_error_pct.mean(), color=RED, label=f"MAPE={table.absolute_relative_error_pct.mean():.2f}%")
    axes[1, 1].set(xlabel="Sai số tương đối tuyệt đối (%)", ylabel="Số file", title="H33d. Phân bố sai số tương đối tuyệt đối"); axes[1, 1].legend(fontsize=9)
    for ax in axes.flat: ax.grid(ls=":", alpha=.3)
    return publish(ctx, fig, "H33_sai_so_tuyet_doi_tuong_doi_thong_nhat", "Sai số tuyệt đối và tương đối trên bộ dữ liệu thống nhất", f"Toàn bộ {len(table)} dự đoán OOF từ {table.person.nunique()} người; không loại các trường hợp sai số lớn. Dải ±2 nhịp/phút và ±10% chỉ là mức khảo sát kỹ thuật.", table)


def h34_sai_so_theo_hoat_dong_thong_nhat(ctx):
    frame = error_frame(ctx); rows = []
    for name, g in frame.groupby("hanh_dong", sort=True):
        rows.append({"action": name, **metrics(g.rrgt, g.prediction_oof), "mape_pct": g.absolute_relative_error_pct.mean()})
    table = pd.DataFrame(rows); fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), layout="constrained")
    labels = [f"{r.action}\nn={r.n}" for r in table.itertuples()]
    for ax, column, color, ylabel, title in [(axes[0], "mae_bpm", BLUE, "MAE (nhịp/phút)", "H34a. MAE theo hoạt động"), (axes[1], "mape_pct", ORANGE, "MAPE (%)", "H34b. MAPE theo hoạt động")]:
        bars = ax.bar(labels, table[column], color=color, edgecolor="white")
        for bar, value in zip(bars, table[column]): ax.annotate(f"{value:.2f}", (bar.get_x()+bar.get_width()/2, value), xytext=(0, 4), textcoords="offset points", ha="center", fontsize=9)
        ax.set(ylabel=ylabel, title=title); ax.margins(y=.18); ax.grid(axis="y", ls=":", alpha=.3)
    return publish(ctx, fig, "H34_sai_so_hoat_dong_thong_nhat", "MAE và MAPE theo hoạt động trên bộ dữ liệu thống nhất", "Mỗi cột sử dụng các file OOF của hoạt động tương ứng. Số lượng không cân bằng; sai số khi đi bộ được giữ đầy đủ.", table)


def h35_do_bat_dinh_thong_nhat(ctx):
    frame = error_frame(ctx); table = cluster_interval(frame); fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), layout="constrained")
    for i, row in enumerate(table.itertuples()):
        axes[0].plot([row.ci_lower_bpm, row.ci_upper_bpm], [i, i], color=BLUE, lw=3); axes[0].plot(row.estimate_bpm, i, "o", color=RED)
    axes[0].set_yticks(range(len(table)), table.metric); axes[0].set(xlabel="Nhịp/phút", title="H35a. Khoảng bootstrap 95% theo người"); axes[0].grid(axis="x", ls=":", alpha=.3)
    cfg = tolerance_config(ctx["root"]); thresholds = cfg["absolute_thresholds_bpm"]
    rates = [100*np.mean(frame.absolute_error_bpm <= x) for x in thresholds]
    bars = axes[1].bar([f"≤{x:g}" for x in thresholds], rates, color=GREEN)
    for bar, value in zip(bars, rates): axes[1].text(bar.get_x()+bar.get_width()/2, value+1.3, f"{value:.1f}%", ha="center", fontsize=9)
    axes[1].set(xlabel="Mức sai số tuyệt đối (nhịp/phút)", ylabel="Tỷ lệ file (%)", ylim=(0, 105), title="H35b. Tỷ lệ trong các mức sai số khảo sát"); axes[1].grid(axis="y", ls=":", alpha=.3)
    return publish(ctx, fig, "H35_do_bat_dinh_nguong_thong_nhat", "Độ bất định và tỷ lệ trong mức sai số của bộ dữ liệu thống nhất", f"Bootstrap 2.000 lần theo {frame.person.nunique()} người, seed=42. Mức sai số cấu hình dùng khảo sát, chưa phải tiêu chí nghiệm thu y tế.", table)


def h31_kha_nang_khai_quat(ctx):
    folds=ctx["evaluation"]["folds"]
    table=pd.DataFrame([{"person":f["person"],"train_mae_bpm":f["train_metrics"]["mae_bpm"],
                         "test_mae_bpm":f["metrics"]["mae_bpm"],"n_test":f["n_test"],"candidate":f["selected"]} for f in folds])
    fig,axes=plt.subplots(1,2,figsize=(14,5.8),layout="constrained")
    yy=np.arange(len(table)); axes[0].barh(yy-.17,table.train_mae_bpm,height=.3,color=BLUE,label="Train của fold")
    axes[0].barh(yy+.17,table.test_mae_bpm,height=.3,color=ORANGE,label="Người giữ lại")
    axes[0].set_yticks(yy,table.person);axes[0].invert_yaxis();axes[0].set(xlabel="MAE (nhịp/phút)",title="Khả năng khái quát sang người khác");axes[0].legend()
    scores=pd.Series(ctx["evaluation"]["final_inner_macro_mae"]).sort_values()
    axes[1].barh(np.arange(len(scores)),scores.values,color=BLUE)
    axes[1].set_yticks(np.arange(len(scores)),scores.index,fontsize=8.5);axes[1].invert_yaxis()
    axes[1].set(xlabel="MAE trung bình theo người (nhịp/phút)",title="Chọn cấu hình cho mô hình final")
    for i,v in enumerate(scores.values):axes[1].text(v+.02,i,f"{v:.2f}",va="center",fontsize=9)
    axes[1].margins(x=.12)
    return publish(ctx,fig,"kha_nang_khai_quat_mo_hinh","Khả năng khái quát và lựa chọn mô hình", "Mỗi fold giữ trọn một người ngoài quá trình chọn và fit mô hình. Cột train chỉ chẩn đoán overfit. Bảng chọn cấu hình final không thay kết quả kiểm tra nested OOF.",table)


RESEARCH_FIGURE_FUNCTIONS=[h24_sai_so_tuyet_doi,h25_sai_so_tuong_doi,h26_muc_sai_so_khao_sat,
 h27_pho_cong_suat_va_pha,h28_thoi_luong_chu_ky_va_pha_CSI,h29_tan_so_ho_hap_tuong_quan,
 h30_do_bat_dinh_theo_nguoi,h31_kha_nang_khai_quat,h32_CSI_theo_bon_hoat_dong,
 h33_sai_so_thong_nhat,h34_sai_so_theo_hoat_dong_thong_nhat,h35_do_bat_dinh_thong_nhat]

