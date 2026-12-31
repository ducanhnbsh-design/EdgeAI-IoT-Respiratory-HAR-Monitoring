"""Du doan file CSV 60 giay bang dung pipeline RR60 da luu."""
import argparse
import io
import json
import re
import zipfile
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from rr_ml.dataset60 import COLS
from rr_ml.features60 import extract
from rr_ml.signal import FEATURE_NAMES, make_grid, preprocess


def predict_frame(frame, bundle, source="CSV"):
    cfg = bundle["config"]
    missing = [c for c in COLS if c not in frame.columns]
    if missing:
        raise ValueError("Thieu cot: " + ", ".join(missing))
    v = frame[COLS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    if len(v) < 2 or not np.all(np.isfinite(v[:, 0])) or np.any(np.diff(v[:, 0]) < 0):
        raise ValueError("TS_ESP phai la mili giay tang dan, it nhat 2 dong")
    duration = (v[-1, 0]-v[0, 0])/1000
    if duration < cfg["minimum_recording_seconds"]:
        return {"source": source, "valid": False, "reason": "SHORTER_THAN_60S", "duration_s": float(duration)}
    a, flags = make_grid(v[:, 0], v[:, 4:], v[:, 1:4], seconds=60)
    f, reason, checks = extract(preprocess(a, flags), cfg)
    result = {"source": source, "valid": f is not None, "reason": reason,
              "window_seconds": 60, "analysis_seconds": 58, "quality_checks": checks,
              "model_id": bundle["metadata"]["model_id"]}
    if f is None:
        return result
    rr = float(bundle["model"].predict(f.reshape(1, -1))[0])
    result.update(rr_bpm=rr, cycle_estimated_s=60/rr if rr > 0 else None,
                  features={k: float(x) for k, x in zip(FEATURE_NAMES, f)})
    match = re.search(r"(?:^|_)RRGT_(\d+(?:\.\d+)?)(?:_|$)", Path(source).stem)
    if match:
        rrgt = float(match.group(1))
        result.update(rrgt_from_filename_bpm=rrgt, absolute_error_bpm=abs(rr-rrgt),
                      evaluation_note="Du doan mo hinh final; file co the da o trong tap fit. Khong dung day thay OOF.")
    return result


def main():
    parser = argparse.ArgumentParser(description="Dự đoán RR từ CSV theo định dạng gốc")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--csv", type=Path, help="File CSV mới, TS_ESP mili giây, đủ 60 giây")
    group.add_argument("--sample", action="store_true", help="Dùng file thật đầu tiên trong gói, chỉ để kiểm tra chạy")
    parser.add_argument("--member", help="Đường dẫn thành viên trong data/raw_data.zip")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    bundle = joblib.load(root/"outputs/rr_model.joblib")
    if args.csv:
        frame = pd.read_csv(args.csv); source = str(args.csv)
    else:
        meta = pd.read_csv(root/"outputs/training_files.csv")
        source = args.member or str(meta.sort_values("path").path.iloc[0])
        with zipfile.ZipFile(root/bundle["config"]["data_zip"]) as archive:
            frame = pd.read_csv(io.BytesIO(archive.read(source)))
    result = predict_frame(frame, bundle, source)
    out = root/"reports"; out.mkdir(exist_ok=True)
    (out/"prediction_single.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "features"}, ensure_ascii=False, indent=2))
    print("36 dac trung va ket qua day du: reports/prediction_single.json")


if __name__ == "__main__":
    main()
