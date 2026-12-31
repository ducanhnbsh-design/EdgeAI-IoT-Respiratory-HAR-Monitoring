"""Bao cao hoi quy RR60 tu du lieu that; khong tao nhan hay du doan gia."""
from __future__ import annotations

import hashlib
import html
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.tree import plot_tree

from rr_ml.dataset60 import gather
from rr_ml.export import predict_exported
from rr_ml.signal import FEATURE_NAMES, preprocess
from rr_ml.training60 import fit_candidate

ACTION_VI = {"Lying": "NAM", "Sitting": "NGOI", "Standing": "DUNG",
             "Walking": "DI_BO", "CONFLICT": "NHAN_XUNG_DOT", "UNKNOWN": "CHUA_RO"}
AUDIT_VI = {"OK": "Đủ điều kiện", "SHORTER_THAN_60S": "Ngắn hơn 60 giây",
            "NO_RRGT": "Thiếu RRGT", "EMPTY_FILE": "File rỗng",
            "THIEU_MAU_CSI": "Thiếu mẫu CSI", "OTHER_MOUNT": "Vị trí gắn khác",
            "TOO_FEW_ROWS": "Quá ít dòng", "BAD_TIMESTAMP": "Thời gian không hợp lệ"}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def metrics(y, prediction):
    y, p = np.asarray(y, float), np.asarray(prediction, float)
    if y.ndim != 1 or p.shape != y.shape or len(y) == 0:
        raise ValueError("RRGT va du doan phai la hai vector cung chieu, khong rong")
    if not np.all(np.isfinite(y)) or not np.all(np.isfinite(p)):
        raise ValueError("Khong duoc bo ngam ket qua NaN khoi phep danh gia")
    err, ae = p - y, np.abs(p - y)
    r2 = float(r2_score(y, p)) if len(y) > 1 and np.ptp(y) > 0 else None
    return {"n": len(y), "mae_bpm": float(mean_absolute_error(y, p)),
            "rmse_bpm": float(np.sqrt(mean_squared_error(y, p))), "r2": r2,
            "median_ae_bpm": float(np.median(ae)), "p90_ae_bpm": float(np.quantile(ae, .9)),
            "max_ae_bpm": float(ae.max()), "bias_bpm": float(err.mean()),
            **{f"within_{v}_bpm_pct": float(100*np.mean(ae <= v)) for v in (1, 2, 3, 5)}}


def grouped_metrics(frame, column):
    rows = []
    for name, g in frame.groupby(column, sort=True):
        rows.append({column: str(name), **metrics(g.rrgt, g.prediction_oof)})
    return pd.DataFrame(rows)


def markdown_table(df):
    # Khong can thu vien tabulate; du lieu CSV day du duoc luu rieng.
    cols = list(df.columns)
    def cell(v):
        if isinstance(v, (float, np.floating)):
            if not np.isfinite(v):
                return "NA"
            return f"{v:.3e}" if 0 < abs(v) < .001 else f"{v:.3f}"
        return str(v).replace("|", "/").replace("\n", " ")
    return "\n".join(["| " + " | ".join(map(str, cols)) + " |",
                       "| " + " | ".join(["---"]*len(cols)) + " |"] +
                      ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False, name=None)])


def load_validated(root):
    root = Path(root).resolve()
    cfg = read_json(root/"config.json")
    X, meta, audit, sources = gather(root, cfg)
    ev = read_json(root/"outputs/evaluation.json")
    bundle = joblib.load(root/"outputs/rr_model.joblib")
    exported = read_json(root/"outputs/rr_model.json")
    pred = pd.read_csv(root/"outputs/predictions_oof.csv")
    if ev["sources"] != sources or bundle["config"] != cfg or bundle["metadata"]["sources"] != sources:
        raise ValueError("Nguon/config da thay doi: hay chay lai --mode train")
    if list(bundle["feature_names"]) != FEATURE_NAMES or X.shape != (len(meta), 36):
        raise ValueError("Thu tu/so luong dac trung khong khop")
    if ev["model_id"] != exported["model_id"] or ev["model_id"] != bundle["metadata"]["model_id"]:
        raise ValueError("Ma mo hinh khong dong nhat")
    known = ~meta.unknown_person.astype(bool).to_numpy()
    km = meta.loc[known].reset_index(drop=True)
    if len(pred) != len(km) or not pred.path.is_unique or not meta.path.is_unique:
        raise ValueError("So ban ghi OOF sai hoac duong dan bi trung")
    indexed = pred.set_index("path")
    if set(indexed.index) != set(km.path):
        raise ValueError("OOF khong bao phu dung cac ban ghi da xac dinh nguoi")
    pred = indexed.loc[km.path].reset_index()
    for c in ["person", "action", "signal_sha256"]:
        if not np.array_equal(pred[c].to_numpy(), km[c].to_numpy()):
            raise ValueError(f"Metadata OOF khong khop: {c}")
    if not np.array_equal(pred.rrgt.to_numpy(), km.rrgt.to_numpy()):
        raise ValueError("Nhan RRGT da thay doi")
    if pred.unknown_person.astype(bool).any() or not meta.signal_sha256.is_unique:
        raise ValueError("Nguoi chua xac dinh/du lieu trung lap lot vao danh gia")
    if set(pred.person) != {f["person"] for f in ev["folds"]}:
        raise ValueError("Danh sach nguoi/fold khong khop")
    m = metrics(pred.rrgt, pred.prediction_oof)
    if not np.isclose(m["mae_bpm"], ev["nested_loso"]["mae_bpm"], atol=1e-12, rtol=0):
        raise ValueError("Chi so luu san khong khop du doan OOF")
    prediction_final = bundle["model"].predict(X)
    max_export_error = float(np.max(np.abs(prediction_final - predict_exported(exported, X))))
    if max_export_error > 1e-10:
        raise ValueError("Mo hinh Python khong khop cac cay xuat JSON")
    return root, cfg, X, meta, audit, ev, bundle, exported, pred, max_export_error


def internal_forest_curve(X, meta, cfg, final_spec):
    """Chan doan noi bo co tap validation rieng; khong thay the OOF nested."""
    known = ~meta.unknown_person.astype(bool).to_numpy()
    people = sorted(meta.loc[known, "person"].unique())
    if len(people) < 4:
        raise ValueError("Can it nhat 4 nguoi de ve chan doan noi bo")
    outer_reserved, val_person = people[:2]
    tr = known & ~meta.person.isin([outer_reserved, val_person]).to_numpy()
    va = known & (meta.person.to_numpy() == val_person)
    model = fit_candidate(X[tr], meta.rrgt.to_numpy()[tr], meta.loc[tr], final_spec, cfg)
    from rr_ml.residual import SpectralResidualForest,spectral_base
    base_tr=spectral_base(X[tr]) if isinstance(model,SpectralResidualForest) else 0.
    base_va=spectral_base(X[va]) if isinstance(model,SpectralResidualForest) else 0.
    sums_tr = np.zeros(tr.sum()); sums_va = np.zeros(va.sum()); rows = []
    wanted = sorted(set([1, 2, 4, 8, 16, 24, len(model.estimators_)]))
    for n, tree in enumerate(model.estimators_, 1):
        sums_tr += tree.predict(X[tr]); sums_va += tree.predict(X[va])
        if n in wanted:
            a = metrics(meta.loc[tr, "rrgt"], base_tr+sums_tr/n)
            b = metrics(meta.loc[va, "rrgt"], base_va+sums_va/n)
            rows.append({"n_trees": n, "train_mae_bpm": a["mae_bpm"], "validation_mae_bpm": b["mae_bpm"],
                         "train_mse_bpm2": a["rmse_bpm"]**2, "validation_mse_bpm2": b["rmse_bpm"]**2})
    split = {"train_people": sorted(meta.loc[tr, "person"].unique()), "train_n": int(tr.sum()),
             "validation_person": val_person, "validation_n": int(va.sum()),
             "unused_person": outer_reserved, "fixed_candidate": final_spec,
             "purpose": "Chan doan noi bo voi cau hinh co dinh, khong dung de thay chi so nested OOF hoac tuyen bo toi uu"}
    return pd.DataFrame(rows), split

