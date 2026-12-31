"""Chay tat ca hinh, hoac --only H01 / --sample-action NGOI."""
import argparse
from pathlib import Path
import matplotlib.pyplot as plt
from analysis_tools import prepare_context
from detailed_figures import FIGURE_FUNCTIONS
from report_complete import write_complete_report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Xuất hình chi tiết RR60 và chạy lại mô hình V10")
    parser.add_argument("--only", help="Chỉ xuất các hình, ví dụ H01,H05,H08; mặc định toàn bộ 35 hình")
    parser.add_argument("--sample-action", choices=["NAM", "NGOI", "DUNG", "DI_BO"], default="NGOI")
    parser.add_argument("--sample-path", help="Chỉ định chính xác path trong outputs/training_files.csv")
    args = parser.parse_args(argv)
    mapping = {"NAM": "Lying", "NGOI": "Sitting", "DUNG": "Standing", "DI_BO": "Walking"}
    root = Path(__file__).resolve().parent
    ctx = prepare_context(root, mapping[args.sample_action], args.sample_path)
    wanted = {k.strip().upper() for k in args.only.split(",")} if args.only else None
    valid = {f"H{i:02d}" for i in range(1, len(FIGURE_FUNCTIONS)+1)}
    if wanted and not wanted <= valid: parser.error("Ma hinh phai nam trong H01..H35")
    for i, fn in enumerate(FIGURE_FUNCTIONS, 1):
        if wanted and f"H{i:02d}" not in wanted: continue
        p = fn(ctx); plt.close("all"); print(f"DA XUAT H{i:02d}: {p.name}", flush=True)
    summary = write_complete_report(ctx)
    print("Bao cao:", root/"reports/BAO_CAO_CHI_TIET.html")
    print("OOF MAE:", summary["rr_oof"]["mae_bpm"], "| HAR4: OOF tach nguoi, chua nap RX")
    return ctx


if __name__ == "__main__":
    main()
