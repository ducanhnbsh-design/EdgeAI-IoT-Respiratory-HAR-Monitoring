"""HAR diagnostic from original ACC rows; independent of the RR dataset gates.

No resampling from the RR 20-ms floor grid, no RRGT/CSI/60-s requirement.
Timestamp tolerances are explicit engineering choices for this offline audit;
they do not reconstruct the exact scheduling of an unknown original logger.
"""
from pathlib import Path
import hashlib
import io
import json
import zipfile
import numpy as np
import pandas as pd
from har_replay import har_features, predict_xgb, HarFSM, TRUE_ID, LABELS

CONFIG = {"nominal_fs_hz": 50, "window_samples": 50, "hop_samples": 50,
          "minimum_interval_ms": 10., "maximum_interval_ms": 30.,
          "span_relative_tolerance": .15, "maximum_absolute_acc_g": 4.}
FEATURE_NAMES = [f"{stat}_{axis}" for stat in ["mean", "sd", "rms", "max", "min", "range", "median", "iqr"] for axis in ["X", "Y", "Z"]]


def native_windows(timestamps_ms, acc, config=CONFIG):
    """Yield complete 50-row windows and reasons; never fill/interpolate gaps."""
    t = np.asarray(timestamps_ms, float); a = np.asarray(acc, np.float32)
    if a.shape != (len(t), 3) or not np.isfinite(t).all() or np.any(np.diff(t) < 0):
        raise ValueError("BAD_TIMESTAMP_OR_ACC_SHAPE")
    n = int(config["window_samples"]); expected_span = (n-1)*1000/config["nominal_fs_hz"]
    selected = []; accepted = []; segment = 0; rejected = {"bad_acc_rows": 0, "cadence_breaks": 0, "bad_span_windows": 0, "unused_tail_rows": 0}
    for j in range(len(t)):
        if j > 0:
            dt = t[j]-t[j-1]
            if not config["minimum_interval_ms"] <= dt <= config["maximum_interval_ms"]:
                rejected["cadence_breaks"] += 1; rejected["unused_tail_rows"] += len(selected); selected = []; segment += 1
        if not np.isfinite(a[j]).all() or np.any(np.abs(a[j]) >= config["maximum_absolute_acc_g"]):
            rejected["bad_acc_rows"] += 1; rejected["unused_tail_rows"] += len(selected); selected = []; segment += 1; continue
        selected.append(j)
        if len(selected) == n:
            first, last = selected[0], selected[-1]; span = t[last]-t[first]
            if abs(span-expected_span) <= config["span_relative_tolerance"]*expected_span:
                accepted.append({"start_row": first, "end_row_inclusive": last, "start_s": float((t[first]-t[0])/1000),
                                 "end_s": float((t[last]-t[0])/1000), "observed_span_s": float(span/1000),
                                 "observed_fs_hz": float((n-1)*1000/span), "segment": segment})
            else: rejected["bad_span_windows"] += 1
            selected = []
    rejected["unused_tail_rows"] += len(selected)
    return accepted, rejected


def _sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def replay_native(root, exported):
    root = Path(root); cfg = json.loads((root/"config.json").read_text(encoding="utf-8"))
    config_path = root/"har_audit_config.json"
    if not config_path.exists(): config_path.write_text(json.dumps(CONFIG, indent=2)+"\n", encoding="utf-8")
    conf = json.loads(config_path.read_text(encoding="utf-8"))
    if conf["window_samples"] != 50 or conf["hop_samples"] != 50 or conf["nominal_fs_hz"] != 50:
        raise ValueError("HAR V10 requires 50 samples/hop50 at nominal 50 Hz")
    if not (0 < conf["minimum_interval_ms"] <= 20 <= conf["maximum_interval_ms"] and 0 <= conf["span_relative_tolerance"] < 1 and conf["maximum_absolute_acc_g"] > 0):
        raise ValueError("Invalid HAR audit cadence configuration")
    tables = root/"reports/tables"; tables.mkdir(parents=True, exist_ok=True)
    paths = {"windows": tables/"har_replay_windows.csv", "audit": root/"reports/tables_chi_tiet/HAR_file_audit.csv",
             "features": root/"reports/har_feature_vectors.npz", "raw": root/"reports/har_native_samples.npz"}
    stamp = {"raw": _sha(root/cfg["data_zip"]), "aliases": _sha(root/cfg["subject_aliases"]),
             "code": _sha(__file__), "features_code": _sha(Path(__file__).with_name("har_replay.py")),
             "model": exported["source_sha256"], "config": conf}
    mark = root/"outputs/har_native_sources.json"
    if mark.exists() and all(p.exists() for p in paths.values()):
        saved = json.loads(mark.read_text(encoding="utf-8"))
        if saved.get("sources") == stamp and all(saved.get("hashes", {}).get(k) == _sha(p) for k, p in paths.items()):
            print("HAR: dung cache mau goc da doi chieu nguon.", flush=True)
            with np.load(paths["features"]) as z: X = z["X"]
            return pd.read_csv(paths["windows"]), X
    aliases = json.loads((root/cfg["subject_aliases"]).read_text(encoding="utf-8"))
    catalog=pd.read_csv(root/cfg['dataset_catalog']).fillna({'quarantine':''}).set_index('path') if cfg.get('dataset_catalog') else None
    records = []; samples = []; features = []; audit = []; seen = {}
    with zipfile.ZipFile(root/cfg["data_zip"]) as archive:
        entries = sorted((e for e in archive.infolist() if e.filename.lower().endswith(".csv")), key=lambda e: e.filename)
        for count, entry in enumerate(entries, 1):
            parts = Path(entry.filename).parts; stem = Path(entry.filename).stem
            person = aliases.get(parts[1], parts[1]) if len(parts) > 1 else "UNKNOWN"
            action = next((s for s in parts[2:] if s in TRUE_ID), "UNKNOWN")
            conflict = bool((set(stem.split("_")) & set(TRUE_ID))-{action})
            row = {"path": entry.filename, "person": person, "action": action,
                   "unknown_person": person.upper().startswith("UNKNOWN") or person.startswith("Walking-"),
                   "error_tagged": "Error_Data" in parts or "Failed" in stem.split("_"),
                   "label_conflict": conflict, "valid_windows": 0, "status": "OK"}
            try:
                if catalog is not None:
                    c=catalog.loc[entry.filename]
                    if c.quarantine: raise ValueError(str(c.quarantine))
                    action=c.action; conflict=action=='CONFLICT';row['action']=action;row['label_conflict']=conflict
                if action == "UNKNOWN": raise ValueError("NO_HAR_ACTIVITY_LABEL")
                if conflict: raise ValueError("LABEL_CONFLICT")
                if not entry.file_size: raise ValueError("EMPTY_FILE")
                df = pd.read_csv(io.BytesIO(archive.read(entry)), usecols=lambda x: x in ["TS_ESP", "AX", "AY", "AZ"])
                if any(c not in df for c in ["TS_ESP", "AX", "AY", "AZ"]): raise ValueError("MISSING_ACC_COLUMNS")
                v = df[["TS_ESP", "AX", "AY", "AZ"]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
                if len(v) < 50: raise ValueError("FEWER_THAN_50_ROWS")
                t = v[:, 0]; a = v[:, 1:].astype(np.float32)
                windows, diagnostics = native_windows(t, a, conf)
                digest = hashlib.sha256((t-t[0]).tobytes()+a.tobytes()).hexdigest()
                if digest in seen:
                    row["duplicate_of"] = seen[digest]; raise ValueError("DUPLICATE_ACC_RECORD")
                seen[digest] = entry.filename
                row.update(diagnostics, source_rows=len(t), duration_s=float((t[-1]-t[0])/1000), valid_windows=len(windows),
                           median_dt_ms=float(np.median(np.diff(t))))
                if not windows: row["status"] = "NO_VALID_50_SAMPLE_WINDOWS"
                for window in windows:
                    first, last = window["start_row"], window["end_row_inclusive"]
                    raw = a[first:last+1].copy(); features.append(har_features(raw)); samples.append(raw)
                    records.append({"path": entry.filename, "person": person, "unknown_person": row["unknown_person"],
                                    "true_action": TRUE_ID[action], "true_label": LABELS[TRUE_ID[action]],
                                    "input_method": "RAW_TIMESTAMP_WINDOWS", **window})
            except (ValueError, KeyError, pd.errors.ParserError) as exc: row["status"] = str(exc)
            audit.append(row)
            if count % 75 == 0 or count == len(entries): print(f"HAR raw audit {count}/{len(entries)} file; {len(features)} cua so", flush=True)
    pd.DataFrame(audit).to_csv(paths["audit"], index=False, encoding="utf-8-sig")
    if not features: raise ValueError("No valid native HAR windows; see HAR_file_audit.csv")
    X = np.asarray(features, np.float32); table = pd.DataFrame(records)
    raw = predict_xgb(exported, X); table["xgb_id"] = raw
    table["mapped_id"] = np.where(np.isin(raw, [5, 6]), 9, raw)
    stable = []; fsm = HarFSM(); previous = None
    for record in table.itertuples():
        key = (record.path, record.segment)
        if key != previous: fsm.reset()
        stable.append(fsm.update(record.mapped_id)); previous = key
    table["fsm_id"] = stable; table["mapped_label"] = table.mapped_id.map(LABELS); table["fsm_label"] = table.fsm_id.map(LABELS)
    table.to_csv(paths["windows"], index=False, encoding="utf-8-sig")
    np.savez_compressed(paths["features"], X=X, expected_raw=raw)
    np.savez_compressed(paths["raw"], samples=np.stack(samples))
    mark.write_text(json.dumps({"sources": stamp, "hashes": {k: _sha(p) for k, p in paths.items()}}, indent=2)+"\n", encoding="utf-8")
    return table, X


def readiness(root, table, exported):
    """A diagnostic verdict; numeric parity never implies a verified training contract."""
    counts = table.mapped_label.value_counts()
    status = {"status": "UNVERIFIED_TRAINING_INPUT_CONTRACT", "report_as_har_test_accuracy": False,
              "input_method": "RAW_TIMESTAMP_WINDOWS", "uses_RRGT_or_CSI_gate": False,
              "training_feature_order_verified": False, "training_units_verified": False,
              "training_scaler_verified": False, "training_window_contract_verified": False,
              "training_test_independence_verified": False,
              "source_header_sha256": exported["source_sha256"], "native_windows": len(table),
              "files_with_windows": int(table.path.nunique()), "prediction_counts": {str(k): int(v) for k, v in counts.items()},
              "dominant_label": str(counts.index[0]), "dominant_fraction": float(counts.iloc[0]/len(table)),
              "collapse_warning_threshold_engineering": .95,
              "collapse_detected": bool(counts.iloc[0]/len(table) >= .95),
              "needed_source": "The training notebook/pipeline and input test vectors that created this exact 8-class header",
              "note": "Correct C++ arithmetic does not establish that these inputs match training. Do not reinterpret a diagnostic matrix as final HAR validation."}
    dest = Path(root)/"reports/diagnostics/HAR_READINESS.json"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(status, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return status
