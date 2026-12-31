"""Moi ham ve dung mot hinh; notebook hien nguyen code tung ham trong o rieng."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from sklearn.tree import plot_tree
from sklearn.metrics import classification_report
from cycle_analysis import cycle_ema
from figure_support import BLUE, RED, GREEN, DARK, ORANGE, publish, visible_signal, add_gaps, paired_panels, signal_table
from har_replay import DISPLAY_LABELS
from rr_report import ACTION_VI, grouped_metrics, metrics, internal_forest_curve
from rr_ml.signal import SC, preprocess, make_grid


def h01_csi_nhieu_kenh(ctx):
    s = ctx["signal"]; t = np.arange(3000)/50; a = s["a"][:, :6].astype(float).copy()
    a[(s["flags"] & 1) == 0] = np.nan
    mean = np.full(len(t), np.nan); valid = np.isfinite(a).all(axis=1); mean[valid] = a[valid].mean(axis=1)
    fig, ax = plt.subplots(figsize=(12, 4), layout="constrained")
    for j, channel in enumerate(SC): ax.plot(t, a[:, j], lw=.65, alpha=.45, label=f"CSI_{channel}")
    ax.plot(t, mean, color=DARK, lw=1.5, label="Trung bình 6 kênh (minh họa)")
    ax.set(xlabel="Thời gian (giây)", ylabel="Biên độ CSI (a.u.)", title=f"H01. CSI gốc nhiều kênh | {s['action']}")
    ax.legend(fontsize=8, ncols=4); ax.grid(ls=":", alpha=.4)
    table = pd.DataFrame(a, columns=[f"CSI_{c}" for c in SC]); table.insert(0, "t_s", t); table["mean_6_channels"] = mean
    return publish(ctx, fig, "H01_CSI_nhieu_kenh", "CSI gốc nhiều kênh", "Sáu kênh đúng với đầu vào RR; trung bình chỉ dùng minh họa, không thay vector đặc trưng. Khoảng thiếu được bỏ trống.", table)


def h02_truoc_sau_loc(ctx):
    s = ctx["signal"]; raw = s["a"][:, s["channel_index"]].astype(float).copy()
    raw[(s["flags"] & 1) == 0] = np.nan
    fig, ax = plt.subplots(2, 1, figsize=(12, 6), sharex=True, layout="constrained")
    ax[0].plot(np.arange(3000)/50, raw, color=DARK, lw=.85)
    ax[0].set(title=f"H02a. CSI_{s['channel']} trước lọc | {s['action']}", ylabel="Biên độ CSI (a.u.)")
    ax[1].plot(s["time"], visible_signal(s), color=RED, lw=1.6)
    ax[1].set(title="H02b. Sau median3 và bộ lọc nhân quả gốc, gộp 10 Hz", ylabel="Biên độ sau lọc (a.u.)", xlabel="Thời gian (giây)")
    for axis in ax: axis.set_xlim(5, 20); axis.grid(ls="--", alpha=.4)
    return publish(ctx, fig, "H02_truoc_sau_loc", "Tín hiệu trước và sau lọc", "Cùng bản ghi, cùng khoảng 5–20 giây; sử dụng hệ số bộ lọc nhân quả V10.", signal_table(s))


def h03_gia_toc_va_chu_ky(ctx):
    s = ctx["signal"]; acc = s["a"][:, 6:].astype(float).copy(); acc[(s["flags"] & 2) == 0] = np.nan
    cycles = s["cycles"]; fig, ax = plt.subplots(2, 1, figsize=(12, 7), sharex=True, layout="constrained")
    ax[0].plot(np.arange(3000)/50, acc, lw=.7); ax[0].legend(["AX", "AY", "AZ"], ncols=3, loc="upper right")
    ax[0].set(title=f"H03a. Gia tốc 3 trục | {s['action']}", ylabel="Gia tốc (g)")
    ax[1].plot(s["time"], visible_signal(s), color=RED, lw=1.1, label=f"CSI_{s['channel']} sau lọc")
    if len(cycles):
        p = cycles.peak_index.to_numpy(int); v = cycles.left_index.to_numpy(int)
        ax[1].scatter(s["time"][p], s["filtered"][p], marker="^", s=45, color=RED, label="Đỉnh chu kỳ ứng viên", zorder=3)
        ax[1].scatter(s["time"][v], s["filtered"][v], marker="v", s=26, color=BLUE, label="Đáy", zorder=3)
    add_gaps(ax[1], s["time"], s["usable"])
    ax[1].set(title=f"H03b. Chu kỳ ứng viên từ CSI | số chu kỳ đạt quy tắc: {len(cycles)}", ylabel="Biên độ (a.u.)", xlabel="Thời gian (giây)")
    ax[1].legend(fontsize=8); ax[1].set_xlim(0, 60)
    for axis in ax: axis.grid(ls="--", alpha=.35)
    table = pd.DataFrame(acc, columns=["AX_g", "AY_g", "AZ_g"]); table.insert(0, "t_s", np.arange(3000)/50)
    return publish(ctx, fig, "H03_ACC_va_CSI_chu_ky", "Gia tốc và các chu kỳ CSI", "Phần nền xám là khoảng thiếu hoặc chưa ổn định lọc. Đỉnh CSI là ứng viên; chưa có mốc tham chiếu để xác nhận từng nhịp hô hấp.", table)


def h04_dinh_day_nguong(ctx):
    s = ctx["signal"]; d = s["detection"]; fig, ax = plt.subplots(2, 1, figsize=(12, 6), sharex=True, layout="constrained")
    ax[0].plot(s["time"], visible_signal(s), color=DARK, lw=1.2, label="CSI sau lọc")
    for indexes, marker, color, label in [(d["peaks"], "^", RED, "Đỉnh nổi bật"), (d["valleys"], "v", BLUE, "Đáy nổi bật")]:
        ax[0].scatter(s["time"][indexes], s["filtered"][indexes], s=48, marker=marker, color=color, label=label, zorder=3)
    ax[0].set(title="H04a. Phát hiện đỉnh–đáy trên đoạn CSI liên tục", ylabel="Biên độ (a.u.)"); ax[0].legend(fontsize=8)
    ax[1].plot(s["time"], d["prominence"], color=GREEN, label="Prominence tối thiểu theo MAD trượt")
    ax[1].set(title="H04b. Điều kiện độ nổi bật của đỉnh, không phải đường cắt biên độ", ylabel="Prominence yêu cầu (a.u.)", xlabel="Thời gian (giây)")
    ax[1].legend(fontsize=8)
    for axis in ax: axis.set_xlim(5, 20); axis.grid(ls="--", alpha=.35)
    return publish(ctx, fig, "H04_dinh_day_nguong", "Đỉnh, đáy và ngưỡng độ nổi bật", "Phát hiện bằng find_peaks cho x và −x; ngưỡng từ MAD của tín hiệu, không dùng RRGT. Đây là xử lý ngoại tuyến, không phải thuật toán phát hiện chu kỳ đã nạp lên RX.", signal_table(s))


def h05_pha_tang_giam(ctx):
    s = ctx["signal"]; cycles = s["cycles"]; fig, ax = plt.subplots(figsize=(12, 4.6), layout="constrained")
    ax.plot(s["time"], visible_signal(s), color="black", lw=1.2)
    ymax = np.nanmax(visible_signal(s)); ymin = np.nanmin(visible_signal(s)); height = ymax-ymin
    for row in cycles.itertuples():
        ax.axvspan(row.start_s, row.peak_s, color="#86c9ed", alpha=.45)
        ax.axvspan(row.peak_s, row.end_s, color="#eeaaa2", alpha=.45)
        ax.scatter([row.peak_s], [s["filtered"][int(row.peak_index)]], marker="^", color=RED, zorder=3)
        ax.scatter([row.start_s], [s["filtered"][int(row.left_index)]], marker="v", color=BLUE, zorder=3)
        if 5 <= row.start_s and row.end_s <= 20:
            for left, right, duration, color in [(row.start_s, row.peak_s, row.rise_s, "#1c6389"), (row.peak_s, row.end_s, row.fall_s, "#9b392c")]:
                ax.text((left+right)/2, ymax+.04*height, f"{duration:.2f}s", ha="center", color=color, fontsize=9,
                        bbox={"facecolor": "white", "alpha": .8, "edgecolor": "none"})
    ax.set(xlim=(5, 20), ylim=(ymin-.05*height, ymax+.18*height), xlabel="Thời gian (giây)", ylabel="Biên độ CSI (a.u.)",
           title="H05. Pha tăng (xanh) và pha giảm (đỏ) của chu kỳ CSI ứng viên")
    ax.scatter([], [], marker="^", color=RED, label="Đỉnh CSI")
    ax.scatter([], [], marker="v", color=BLUE, label="Đáy CSI")
    ax.legend(loc="lower right", ncols=2, fontsize=9)
    ax.grid(ls=":", alpha=.35)
    return publish(ctx, fig, "H05_pha_tang_giam_CSI", "Các pha tăng/giảm của CSI", "Màu xanh/đỏ biểu diễn hướng biến thiên CSI. Chưa đồng bộ với cảm biến hô hấp tham chiếu nên chưa gán chắc chắn là hít vào/thở ra.", cycles)


def h06_rr_tung_chu_ky(ctx):
    s = ctx["signal"]; cycles = s["cycles"].copy(); fig, ax = plt.subplots(figsize=(12, 4.5), layout="constrained")
    if len(cycles):
        x = np.arange(1, len(cycles)+1); cycles["ema_cycle_bpm"] = cycle_ema(cycles, ctx["visual"]["cycle_ema_alpha"])
        ax.bar(x, cycles.rr_cycle_bpm, color="#a4cde4", edgecolor=DARK, linewidth=.6, label="60/T của từng chu kỳ CSI")
        ax.plot(x, cycles.ema_cycle_bpm, "o-", color="red", markersize=4, label=f"EMA chu kỳ α={ctx['visual']['cycle_ema_alpha']}")
        for i, value in zip(x, cycles.rr_cycle_bpm): ax.text(i, .5, f"{value:.1f}", rotation=90, ha="center", va="bottom", fontsize=8)
        ax.set_xticks(x)
    ax.axhline(s["rrgt"], color="green", ls="--", label=f"RRGT cả bản ghi: {s['rrgt']:.1f}")
    ax.set(xlabel="Chỉ số chu kỳ CSI ứng viên", ylabel="Nhịp/phút", title="H06. RR suy ra từ từng chu kỳ và đường làm mượt để quan sát")
    ax.legend(fontsize=8, ncols=2); ax.grid(axis="y", ls="--", alpha=.4)
    return publish(ctx, fig, "H06_RR_tung_chu_ky", "RR theo từng chu kỳ CSI", "Đường RRGT là tham chiếu của cả bản ghi, không phải RRGT đồng bộ từng chu kỳ. EMA ở hình này chỉ làm mượt RR_CYCLE, khác bộ làm mượt RR_ML của firmware V10.", cycles)


def h07_phan_doan_co_dinh_va_chu_ky(ctx):
    s = ctx["signal"]; fig, ax = plt.subplots(2, 1, figsize=(12, 6), sharex=True, layout="constrained")
    for axis in ax: axis.plot(s["time"], visible_signal(s), color="gray", lw=1); axis.grid(ls=":", alpha=.35)
    for begin in range(5, 20):
        ax[0].axvspan(begin, begin+1, color="#a8d6ee", alpha=.20 if begin % 2 else .35)
        ax[0].axvline(begin, color=BLUE, lw=.5, alpha=.6)
    for row in s["cycles"].itertuples():
        ax[1].axvspan(row.start_s, row.end_s, color="#efb3aa", alpha=.35)
        ax[1].axvline(row.start_s, color=RED, lw=.6)
        ax[1].scatter(row.peak_s, s["filtered"][int(row.peak_index)], color="red", marker="^", zorder=3)
    ax[0].set(title="H07a. Minh họa phân đoạn cố định 1 giây của nhánh HAR (50 mẫu)", ylabel="Biên độ CSI")
    ax[1].set(title="H07b. Phân đoạn biến thiên theo đáy–đáy của nhánh phân tích CSI ngoại tuyến", ylabel="Biên độ CSI", xlabel="Thời gian (giây)", xlim=(5, 20))
    return publish(ctx, fig, "H07_phan_doan", "Phân đoạn cố định và theo chu kỳ", "Nền 1 giây minh họa lịch nhánh HAR, không khẳng định mọi cửa sổ HAR đều đủ gia tốc. Nhánh RR_ML vẫn dùng 60 giây/bước 1 giây; nhánh chu kỳ này chỉ phục vụ phân tích.", s["cycles"])


def h08_rr_scatter_bland_altman(ctx):
    fig, table = paired_panels(ctx["pred"], "rrgt", "prediction_oof", "nhịp/phút", "RR_ML OOF")
    return publish(ctx, fig, "H08_RR_tuong_quan_Bland_Altman", "Tương quan và Bland–Altman RR: toàn bộ, tĩnh, động", f"{len(ctx['pred'])} dự đoán OOF của quy trình nested LOPO. Nhãn hoạt động xung đột chỉ nằm ở nhóm toàn bộ. Đường OLS màu đen mô tả các điểm, không phải mô hình RR được nạp lên board. Bias ±1,96 SD là mô tả, chưa hiệu chỉnh sự phụ thuộc giữa các file cùng người.", table)


def h09_chu_ky_quy_doi(ctx):
    frame = ctx["pred"].copy(); frame["period_reference_s"] = 60/frame.rrgt; frame["period_predicted_s"] = 60/frame.prediction_oof
    fig, table = paired_panels(frame, "period_reference_s", "period_predicted_s", "giây", "chu kỳ TB quy đổi")
    frame.to_csv(ctx["root"]/"reports/tables_chi_tiet/H09_tung_file.csv", index=False, encoding="utf-8-sig")
    return publish(ctx, fig, "H09_chu_ky_TB_quy_doi", "Chu kỳ trung bình quy đổi từ RR", "Mỗi chấm vẫn là một file: T_tham_chiếu=60/RRGT và T_ước_lượng=60/RR_ML_OOF. Không phải hàng nghìn chu kỳ có mốc tham chiếu độc lập.", table)


def h10_dsp_scatter_bland_altman(ctx):
    frame = ctx["pred"][ctx["pred"].dsp_valid].copy()
    fig, table = paired_panels(frame, "rrgt", "rr_dsp_bpm", "nhịp/phút", "RR_DSP từ CSI")
    return publish(ctx, fig, "H10_DSP_tuong_quan_Bland_Altman", "Nhánh DSP từ chu kỳ CSI đối chiếu RRGT theo file", f"RR_DSP=60/median(T_CSI) khi đủ ít nhất {ctx['visual']['minimum_cycles_per_record']} chu kỳ ứng viên. Có kết quả trên {len(frame)}/{len(ctx['pred'])} file OOF. Đây là nhánh chẩn đoán ngoại tuyến, không thay kết quả ML hay chứng minh từng chu kỳ đã đúng.", table)


def h11_so_sanh_ML_DSP(ctx):
    frame = ctx["pred"][ctx["pred"].dsp_valid].copy(); rows = []
    for name, group in [("TOAN_BO", frame)] + list(frame.groupby("hanh_dong", sort=True)):
        for method, column in [("ML_OOF", "prediction_oof"), ("DSP_CSI", "rr_dsp_bpm"), ("MEDIAN_TRAIN", "median_oof")]:
            rows.append({"group": name, "method": method, **metrics(group.rrgt, group[column])})
    table = pd.DataFrame(rows); overall = table[table.group == "TOAN_BO"]
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5), layout="constrained")
    bars = ax[0].bar(overall.method, overall.mae_bpm, color=[BLUE, ORANGE, "gray"])
    for bar, value in zip(bars, overall.mae_bpm): ax[0].text(bar.get_x()+bar.get_width()/2, value+.06, f"{value:.3f}", ha="center")
    ax[0].set(title=f"H11a. MAE trên cùng {len(frame)} file có cặp ML–DSP", ylabel="MAE (nhịp/phút)")
    labels = []; coverage = []
    for name, group in ctx["pred"].groupby("hanh_dong", sort=True):
        labels.append(f"{name}\nn={len(group)}"); coverage.append(100*group.dsp_valid.mean())
    ax[1].bar(labels, coverage, color=GREEN); ax[1].set(ylim=(0, 110), title="H11b. Tỷ lệ file có đủ chu kỳ CSI theo quy tắc", ylabel="Tỷ lệ file (%)")
    ax[1].tick_params(axis="x", rotation=20)
    return publish(ctx, fig, "H11_ML_DSP_cung_tap", "Đối chiếu ML–DSP và tỷ lệ tạo kết quả", "Hai phương pháp được so trên cùng tập có cặp, công bố số file. Tỷ lệ có chu kỳ ứng viên không phải tỷ lệ đo nhịp thở chính xác.", table)


def h12_ma_tran_HAR(ctx):
    from sklearn.metrics import confusion_matrix
    import json
    table=pd.read_csv(ctx['root']/'outputs/har4/predictions_oof.csv')
    labels=['NAM','NGOI','DUNG','DI_BO'];cm=confusion_matrix(table.true_action,table.prediction_oof,labels=range(4))
    den=cm.sum(axis=1,keepdims=True);pct=np.divide(cm,den,out=np.zeros_like(cm,dtype=float),where=den>0)*100
    fig,ax=plt.subplots(figsize=(7.8,6.6),layout='constrained')
    im=ax.imshow(pct,cmap='Blues',vmin=0,vmax=100);records=[]
    for i in range(4):
        for j in range(4):
            ax.text(j,i,f'{cm[i,j]:,}\n{pct[i,j]:.1f}%',ha='center',va='center',fontsize=12,color='white' if pct[i,j]>55 else DARK)
            records.append(dict(true_label=labels[i],predicted_label=labels[j],count=int(cm[i,j]),row_pct=float(pct[i,j])))
    ax.set_xticks(range(4),labels);ax.set_yticks(range(4),labels)
    ax.set(xlabel='Hành động dự đoán ngoài mẫu',ylabel='Hành động tham chiếu của bản ghi',title='Nhận dạng bốn hành động: kiểm tra tách theo người')
    fig.colorbar(im,ax=ax,shrink=.8,label='Tỷ lệ theo hàng (%)')
    return publish(ctx,fig,'ma_tran_HAR_4_hanh_dong','Ma trận nhầm lẫn HAR bốn hành động',f'{len(table):,} cửa sổ nguyên gốc 50 mẫu, {table.path.nunique()} file thuộc tập RR60; {table.person.nunique()} người. Dự đoán ngoài mẫu theo người, không thay nhãn hoặc bỏ dự đoán sai. Mô hình nghiên cứu ngoại tuyến, chưa nạp vào RX.',pd.DataFrame(records))


def h13_HAR_theo_thoi_gian(ctx):
    table=pd.read_csv(ctx['root']/'outputs/har4/predictions_oof.csv')
    sample=table[table.path==ctx['signal']['path']].copy()
    if sample.empty:
        chosen=table.groupby('path').size().sort_values(ascending=False,kind='stable').index[0]
        sample=table[table.path==chosen].copy()
    labels=['NAM','NGOI','DUNG','DI_BO'];truth=int(sample.true_action.iloc[0])
    fig,ax=plt.subplots(figsize=(12,4.6),layout='constrained')
    ax.axhline(truth,color=GREEN,ls='--',label='Tham chiếu cấp file: '+labels[truth])
    for row in sample.itertuples():ax.hlines(row.prediction_oof,row.start_s,row.end_s,color=BLUE,lw=3)
    ax.plot([],[],color=BLUE,lw=3,label='Dự đoán HAR4 tách theo người')
    ax.set_yticks(range(4),labels);ax.set(ylim=(-.5,3.5),xlabel='Thời gian nguồn (giây)',title='Hành động theo thời gian trên bản ghi được giữ ngoài huấn luyện')
    ax.legend(loc='upper left',bbox_to_anchor=(1.01,1));ax.grid(axis='x',ls=':',alpha=.4)
    return publish(ctx,fig,'HAR_timeline','Hành động theo thời gian',f"File {sample.path.iloc[0]}. Mỗi vạch là 50 mẫu ACC liên tục đạt kiểm tra timestamp; không nối qua mất mẫu. Nhãn tham chiếu cấp file chưa phải nhãn chuyển động từng thời điểm.",sample)


def h14_RR_RAW_DISPLAY_V10(ctx):
    table = ctx["sliding"]; fig, ax = plt.subplots(figsize=(12, 4.5), layout="constrained")
    if len(table):
        ax.plot(table.end_s, table.rr_ml_bpm, "o-", color=BLUE, label="RR_ML từ mô hình không học người này")
        ax.plot(table.end_s, table.rr_display, "s-", color=RED, label="Sau RRSmoother V10")
        held = table.held.astype(bool)
        if held.any(): ax.scatter(table.loc[held, "end_s"], table.loc[held, "rr_display"], facecolors="none", edgecolors=ORANGE, s=90, label="Giữ kết quả cũ ≤2s")
        ax.axhline(table.rrgt_record_bpm.iloc[0], color=GREEN, ls="--", label="RRGT của bản ghi")
    else: ax.text(.5, .5, "Không có bản ghi đủ dài để chạy cửa sổ trượt", transform=ax.transAxes, ha="center")
    ax.set(xlabel="Mốc cuối cửa sổ 60 giây (giây)", ylabel="Nhịp/phút", title="H14. Chạy lại RR_RAW và bộ làm mượt V10 trên file dài thực tế")
    ax.legend(fontsize=8); ax.grid(ls="--", alpha=.35)
    return publish(ctx, fig, "H14_RR_RAW_DISPLAY_V10", "RR_RAW và RR_DISPLAY của bộ làm mượt V10", "Mô hình được fit lại trên outer fold loại trọn người đang hiển thị; hình minh họa cửa sổ trượt thực tế. Chưa có RRGT từng cửa sổ để đánh giá độ nhạy/độ trễ. Không giả lập mạng, tuổi gói hay tuyên bố là phép đo trực tiếp trên board.", table)


def h15_cua_so_RR60(ctx):
    table = ctx["sliding"]; fig, ax = plt.subplots(figsize=(12, 4.8), layout="constrained")
    if len(table):
        shown = table.iloc[np.unique(np.linspace(0, len(table)-1, min(10,len(table))).round().astype(int))]
        for i, row in enumerate(shown.itertuples()):
            ax.barh(i, 60, left=row.start_s, color=BLUE if np.isfinite(row.rr_ml_bpm) else "gray", alpha=.28, edgecolor=BLUE)
            ax.text(row.end_s+.2, i, f"RR={row.rr_ml_bpm:.2f}" if np.isfinite(row.rr_ml_bpm) else row.reason, va="center", fontsize=8)
        ax.set_yticks(range(len(shown)), [f"{a:.0f}–{b:.0f} s" for a, b in zip(shown.start_s, shown.end_s)])
        ax.set_xlim(0, table.end_s.max()+10); ax.invert_yaxis()
    else: ax.text(.5, .5, "Không có bản ghi phù hợp", transform=ax.transAxes, ha="center")
    ax.set(xlabel="Thời gian đo thực (giây)", ylabel="Các cửa sổ được tính", title="H15. Cửa sổ RR 60 giây, bước 1 giây trên bản ghi thật")
    ax.grid(axis="x", ls=":", alpha=.4)
    return publish(ctx, fig, "H15_cua_so_RR60_hop1", "Các cửa sổ 60 giây/bước 1 giây", "Hiển thị tối đa 10 cửa sổ cách đều để dễ đọc; bảng CSV giữ toàn bộ cửa sổ bước 1 giây. Không kéo dài file ngắn. Các cửa sổ chồng lấn không phải mẫu kiểm tra độc lập.", table)


def h16_pho_va_tu_tuong_quan(ctx):
    s = ctx["signal"]
    good = np.asarray(s["usable"],bool)
    edges = np.diff(np.r_[False,good,False].astype(int))
    starts, ends = np.flatnonzero(edges==1), np.flatnonzero(edges==-1)
    if not len(starts): raise ValueError("Khong co doan CSI lien tuc")
    chosen = int(np.argmax(ends-starts)); a,b = int(starts[chosen]),int(ends[chosen])
    x = np.asarray(s["filtered"],float)[a:b]
    if len(x)<30: raise ValueError("Doan CSI qua ngan de phan tich pho")
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5), layout="constrained")
    n = len(x); bpm = 6+.25*np.arange(137); hann = np.hanning(n); centered = x-x.mean()
    fft = np.exp(-2j*np.pi*(bpm/60)[:, None]*np.arange(n)[None, :]/10) @ (centered*hann)
    power = np.abs(fft)**2; relative = 10*np.log10(np.maximum(power, 1e-12)/max(1e-12, power.max()))
    ax[0].plot(bpm, relative, color=BLUE); ax[0].axvline(s["rrgt"], color=GREEN, ls="--", label="RRGT cả file")
    ax[0].set(xlabel="Tần số quy đổi (nhịp/phút)", ylabel="Công suất tương đối (dB)", title=f"H16a. Phổ CSI_{s['channel']}, Hann {len(x)/10:.1f} giây"); ax[0].legend(fontsize=8)
    lag = np.arange(1, min(100,len(x)-2)+1); acf = []
    for k in lag:
        left, right = centered[k:], centered[:-k]; acf.append(np.dot(left, right)/np.sqrt(max(1e-12, np.dot(left, left)*np.dot(right, right))))
    ax[1].plot(lag/10, acf, color=ORANGE); ax[1].set(xlabel="Độ trễ (giây)", ylabel="Tự tương quan chuẩn hóa", title="H16b. Cấu trúc lặp trong tín hiệu CSI")
    for axis in ax: axis.grid(ls=":", alpha=.4)
    table = pd.DataFrame({"bpm": bpm, "power_relative_db": relative})
    pd.DataFrame({"lag_s": lag/10, "acf": acf}).to_csv(ctx["root"]/"reports/tables_chi_tiet/H16_ACF.csv", index=False, encoding="utf-8-sig")
    return publish(ctx, fig, "H16_pho_va_ACF", "Phổ và tự tương quan của CSI", f"Tính lại DFT để quan sát; mô hình gốc dùng Goertzel. Lưới 0,25 bpm không phải độ chính xác đo. Chỉ dùng đoạn liên tục {a/10:.1f}–{(b-1)/10:.1f} giây, không nối qua khoảng thiếu; hình không chứng minh đỉnh phổ là nhịp thở thật.", table)


def h17_thong_ke_du_lieu(ctx):
    meta = ctx["meta"]; pred = ctx["pred"]; fig, ax = plt.subplots(1, 2, figsize=(12, 4.5), layout="constrained")
    counts = meta.action.map(ACTION_VI).value_counts()
    ax[0].bar(counts.index, counts, color=BLUE); ax[0].set(title=f"H17a. {len(meta)} file đủ điều kiện theo hoạt động", ylabel="Số file")
    ax[0].tick_params(axis="x", rotation=25)
    ax[1].hist(pred.rrgt, bins=np.arange(9.5, 40.5, 1), color=BLUE, alpha=.85)
    ax[1].set(title=f"H17b. RRGT của {len(pred)} file đánh giá", xlabel="RRGT (nhịp/phút)", ylabel="Số file")
    return publish(ctx, fig, "H17_thong_ke_du_lieu", "Phân bố dữ liệu", f"Một bộ dữ liệu: {len(ctx['audit'])} CSV sau loại bản sao; {len(meta)} file fit, {len(pred)} file/{pred.person.nunique()} người đánh giá. Người chưa xác định chỉ tham gia fit cuối. RRGT giữ nguyên.", meta)


def h18_sai_so_theo_nhom(ctx):
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.7), layout="constrained"); rows = []
    for axis, column, title in [(ax[0], "hanh_dong", "H18a. Theo hoạt động"), (ax[1], "person", "H18b. Theo người")]:
        frame = grouped_metrics(ctx["pred"], column); bars = axis.bar(frame[column], frame.mae_bpm, color=BLUE)
        axis.set(title=title, ylabel="MAE OOF (nhịp/phút)", ylim=(0, frame.mae_bpm.max()*1.3)); axis.tick_params(axis="x", rotation=25)
        for bar, row in zip(bars, frame.itertuples()): axis.text(bar.get_x()+bar.get_width()/2, bar.get_height()+.08, f"{row.mae_bpm:.2f}\nn={row.n}", ha="center", fontsize=8)
        frame["grouping"] = column; rows.append(frame)
    return publish(ctx, fig, "H18_MAE_theo_nhom", "Sai số RR theo hoạt động và người", "MAE của dự đoán OOF, không phải độ chính xác HAR. Các nhóm có số file không cân bằng.", pd.concat(rows, ignore_index=True))


def h19_dac_trung_RandomForest(ctx):
    model = ctx["bundle"]["model"]; table = pd.DataFrame({"feature": ctx["bundle"]["feature_names"], "importance_mdi": model.feature_importances_}).sort_values("importance_mdi", ascending=False)
    top = table.head(15).iloc[::-1]; fig, ax = plt.subplots(figsize=(10, 6), layout="constrained")
    ax.barh(top.feature, top.importance_mdi, color=BLUE); ax.set(xlabel="Mức quan trọng MDI", title="Đặc trưng của mô hình hồi quy cuối")
    return publish(ctx, fig, "H19_feature_importance", "Mức quan trọng đặc trưng", f"MDI từ mô hình final fit trên {len(ctx['meta'])} file; dùng mô tả, không phải bằng chứng nhân quả hoặc đánh giá ngoài mẫu.", table)


def h20_cay_hoi_quy(ctx):
    model = ctx["bundle"]["model"]; fig, ax = plt.subplots(figsize=(17, 7))
    plot_tree(model.estimators_[0], max_depth=2, feature_names=ctx["bundle"]["feature_names"], filled=True, rounded=True, impurity=False, precision=2, fontsize=8, ax=ax)
    ax.set_title("Cấu trúc một cây hồi quy • độ sâu hiển thị 2\n"+("value: phần dư RR so với ứng viên phổ" if ctx["evaluation"]["final_candidate"].get("residual") else "value: nhịp/phút"))
    table = pd.DataFrame([{"tree": i+1, "nodes": t.tree_.node_count, "leaves": t.get_n_leaves(), "depth": t.get_depth()} for i, t in enumerate(model.estimators_)])
    return publish(ctx, fig, "H20_cay_hoi_quy", "Một cây trong mô hình RR", f"Mô hình gồm {len(model.estimators_)} cây. Với ứng viên phần dư, dự đoán bằng ứng viên phổ cộng trung bình phần dư; với mô hình trực tiếp là trung bình lá. Hình cắt tại độ sâu 2.", table)


def h21_duong_cong_so_cay(ctx):
    curve, split = internal_forest_curve(ctx["X"], ctx["meta"], ctx["config"], ctx["evaluation"]["final_candidate"])
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5), layout="constrained")
    for axis, metric, label in [(ax[0], "mae_bpm", "MAE (nhịp/phút)"), (ax[1], "mse_bpm2", "MSE ((nhịp/phút)²)")]:
        axis.plot(curve.n_trees, curve[f"train_{metric}"], "o-", label="Train nội bộ", color=BLUE)
        axis.plot(curve.n_trees, curve[f"validation_{metric}"], "s-", label="Validation nội bộ", color=ORANGE)
        axis.set(xlabel="Số cây lấy trung bình", ylabel=label); axis.legend(fontsize=9); axis.grid(alpha=.3)
    fig.suptitle("H21. Chẩn đoán rừng hồi quy theo số cây")
    return publish(ctx, fig, "H21_duong_cong_so_cay", "Sai số theo số cây của rừng", f"Train: {', '.join(split['train_people'])}; validation: {split['validation_person']}; không dùng {split['unused_person']}. Cấu hình cố định. Đường cong nội bộ không thay chỉ số nested OOF.", curve)


def h22_du_doan_tung_file(ctx):
    table = ctx["pred"].sort_values(["person", "path"]).reset_index(drop=True); x = np.arange(1, len(table)+1)
    fig, ax = plt.subplots(figsize=(12, 4.8), layout="constrained")
    ax.scatter(x,table.rrgt,color=DARK,s=9,alpha=.65,label="RRGT"); ax.scatter(x,table.prediction_oof,color=BLUE,s=9,alpha=.7,label="Dự đoán OOF")
    for name, group in table.groupby("person", sort=False):
        begin, end = group.index.min()+1, group.index.max()+1
        ax.axvline(begin-.5, color="gray", alpha=.25); ax.text((begin+end)/2, 1.01, name, transform=ax.get_xaxis_transform(), ha="center", fontsize=8)
    ax.set(xlabel="Chỉ số file độc lập, sắp theo người và đường dẫn", ylabel="Nhịp/phút", title="H22. RRGT và dự đoán trên các bản ghi OOF")
    ax.legend(); ax.grid(alpha=.25)
    return publish(ctx, fig, "H22_RR_tung_file", "RRGT và dự đoán theo từng file", "Trục ngang là thứ tự file; không phải thời gian đo liên tục hoặc mức đáp ứng khi một người đổi nhịp thở.", table)


def h23_so_do_3ESP(ctx):
    fig, ax = plt.subplots(figsize=(12, 5.7)); ax.set(xlim=(0, 12), ylim=(0, 6)); ax.axis("off")
    boxes = [(0.3, 3.2, 3.0, 1.8, "TX trên vai\nWi-Fi AP, UDP 50 Hz", "#dcecf4"),
             (4.4, 3.2, 3.2, 1.8, "RX chính / RX phụ\nADXL345 / MPU\nRR60 + HAR tại biên", "#deefdf"),
             (8.7, 3.2, 3.0, 1.8, "ESP3\nBLE nhận kết quả\nWi-Fi → MQTT edgeRR", "#fbe6d9"),
             (4.8, .6, 2.4, 1.1, "Thẻ nhớ SD\nBản ghi trên RX", "#eef1f4"),
             (9.1, .6, 2.3, 1.1, "Còi chân S → GPIO4\nRR / sự kiện ngã", "#f6e3e4")]
    for x, y, w, h, text, color in boxes:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=.08", fc=color, ec=DARK, lw=1.2))
        ax.text(x+w/2, y+h/2, text, ha="center", va="center", fontsize=11)
    for begin, end, label, offset in [((3.4, 4.1), (4.3, 4.1), "Wi-Fi / CSI", .25), ((7.7, 4.1), (8.6, 4.1), "BLE", .25), ((6., 3.1), (6., 1.8), "", 0), ((10.2, 3.1), (10.2, 1.8), "", 0)]:
        ax.add_patch(FancyArrowPatch(begin, end, arrowstyle="-|>", mutation_scale=16, color=DARK))
        ax.text((begin[0]+end[0])/2, (begin[1]+end[1])/2+offset, label, ha="center", fontsize=9)
    ax.text(6, 5.55, "Kiến trúc TX S3 / RX phụ MPU / ESP3 còi S", ha="center", fontsize=14, weight="bold")
    return publish(ctx, fig, "H23_kien_truc_3ESP_V10", "Kiến trúc 3 ESP theo mã V10", "Sơ đồ mô tả thiết kế đọc từ mã nguồn. Đây không phải kết quả đo độ trễ, thông lượng, độ chính xác cảnh báo hoặc kiểm thử phần cứng mới.")


FIGURE_FUNCTIONS = [h01_csi_nhieu_kenh, h02_truoc_sau_loc, h03_gia_toc_va_chu_ky, h04_dinh_day_nguong,
                    h05_pha_tang_giam, h06_rr_tung_chu_ky, h07_phan_doan_co_dinh_va_chu_ky,
                    h08_rr_scatter_bland_altman, h09_chu_ky_quy_doi, h10_dsp_scatter_bland_altman,
                    h11_so_sanh_ML_DSP, h12_ma_tran_HAR, h13_HAR_theo_thoi_gian, h14_RR_RAW_DISPLAY_V10,
                    h15_cua_so_RR60, h16_pho_va_tu_tuong_quan, h17_thong_ke_du_lieu, h18_sai_so_theo_nhom,
                    h19_dac_trung_RandomForest, h20_cay_hoi_quy, h21_duong_cong_so_cay, h22_du_doan_tung_file,
                    h23_so_do_3ESP]

from research_figures import *
FIGURE_FUNCTIONS += RESEARCH_FIGURE_FUNCTIONS
