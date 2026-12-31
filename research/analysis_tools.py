"""Du lieu chung cho notebook: RR OOF, DSP chu ky va replay V10."""
from __future__ import annotations
import hashlib
import io
import json
import zipfile
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from cycle_analysis import DEFAULTS, choose_channel, detect_cycles
from har_replay import parse_header, replay
from har_native import readiness
from rr_ml.dataset60 import COLS
from rr_ml.features60 import extract
from rr_ml.signal import SC, make_grid, preprocess
from rr_report import load_validated, write_json, read_json, sha256, ACTION_VI
from v10_postprocess import RRSmootherV10


def visual_cache(root, X, meta, arrays, flags, config):
    stamp = {"raw_cache": sha256(root/"outputs/cache60.npz"), "cycle_code": sha256(Path(__file__).with_name("cycle_analysis.py")),
             "analysis_code": sha256(Path(__file__)), "config": config,
             "meta_paths": hashlib.sha256("\n".join(meta.path).encode()).hexdigest()}
    dest = root/"outputs/visual_cache.npz"; mark = root/"outputs/visual_cache_sources.json"
    if dest.exists() and mark.exists():
        old = read_json(mark)
        if old.get("sources") == stamp and old.get("sha256") == sha256(dest):
            with np.load(dest) as z:
                print("Dung cache tin hieu da doi chieu nguon.", flush=True)
                return z["filtered"], z["usable"]
    filtered = np.zeros((len(meta), 600, 6), np.float32); usable = np.zeros((len(meta), 600), bool)
    for i in range(len(meta)):
        points = preprocess(arrays[i], flags[i])
        filtered[i] = np.asarray([p[1] for p in points]); usable[i] = [p[8] for p in points]
        if (i+1) % 30 == 0 or i+1 == len(meta): print(f"Loc nhan qua {i+1}/{len(meta)} file", flush=True)
    np.savez_compressed(dest, filtered=filtered, usable=usable)
    write_json(mark, {"sources": stamp, "sha256": sha256(dest)})
    return filtered, usable


def get_raw(root, path):
    cfg = read_json(root/"config.json")
    with zipfile.ZipFile(root/cfg["data_zip"]) as z:
        return pd.read_csv(io.BytesIO(z.read(path)))


def sliding_demo(root, meta, bundle):
    # Vi du dau tien sau sap theo do phu CSI, khong chon theo RRGT/sai so.
    choose = meta[(~meta.unknown_person.astype(bool)) & (meta.action != "CONFLICT") &
                  (~meta.error_tagged.astype(bool)) & (meta.duration_s >= 63) & (meta.duration_s <= 120)]
    if choose.empty:
        return pd.DataFrame(), {"available": False, "reason": "KHONG_CO_FILE_DAI_HON_63S"}
    row = choose.sort_values(["duration_s", "csi_fraction", "path"], ascending=[False, False, True]).iloc[0]
    # Tách TRỌN người của bản ghi minh họa khỏi fit; tránh dùng model đã thấy file.
    from rr_ml.training60 import fit_candidate
    cfg=read_json(root/'config.json');ev=read_json(root/'outputs/evaluation.json')
    fold=next(f for f in ev['folds'] if f['person']==row.person)
    spec=next(s for s in cfg['candidates'] if s['name']==fold['selected'])
    with np.load(root/'outputs/cache60.npz') as z: all_X=z['X']
    keep=(~meta.unknown_person.astype(bool))&(meta.person!=row.person)
    model=fit_candidate(all_X[keep],meta.loc[keep,'rrgt'].to_numpy(float),meta.loc[keep],spec,cfg)
    raw = get_raw(root, row.path)
    v = raw[COLS].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    # Khong keo dai ban ghi: chi cac moc giay tron nam TRONG khoang do thuc.
    end_s = int(np.floor((v[-1, 0]-v[0, 0])/1000))
    a, flags = make_grid(v[:, 0], v[:, 4:], v[:, 1:4], seconds=end_s)
    points = preprocess(a, flags); smooth = RRSmootherV10(); rows = []
    for end in range(60, end_s+1):
        f, reason, q = extract(points, bundle["config"], target_seconds=end)
        rr = float(model.predict(f[None])[0]) if f is not None else float("nan")
        result = smooth.update(rr, f is not None, q.get("quality") != "GOOD", end*1_000_000)
        rows.append({"end_s": end, "start_s": end-60, "rr_ml_bpm": rr, "reason": reason,
                     "quality": q.get("quality"), "rrgt_record_bpm": float(row.rrgt), **result})
    df = pd.DataFrame(rows)
    info = {"available": True, "path": row.path, "duration_s": float(row.duration_s),
            "selection": "Known person, no conflict/error tag, 63..120 s; duration descending, coverage descending, path ascending",
            "scope": "Replay voi mo hinh outer fold khong hoc nguoi dang hien thi; RRGT chi co cap ban ghi, khong phai tung cua so",
            "excluded_person":str(row.person),"model_candidate":spec['name']}
    return df, info


def prepare_context(root=None, sample_action="Sitting", sample_path=None):
    root = Path(root or Path(__file__).resolve().parent).resolve()
    root, cfg, X, meta, audit, ev, bundle, exported, pred, export_error = load_validated(root)
    out = root/"reports"; (out/"figures_chi_tiet").mkdir(exist_ok=True); (out/"tables_chi_tiet").mkdir(exist_ok=True)
    config_file = root/"visual_config.json"
    if not config_file.exists(): write_json(config_file, DEFAULTS)
    visual = read_json(config_file)
    if set(visual) != set(DEFAULTS): raise ValueError("visual_config.json thieu/thua khoa cau hinh")
    if not (0 < visual["minimum_bpm"] < visual["maximum_bpm"] and 0 < visual["cycle_ema_alpha"] <= 1
            and visual["fs_filtered_hz"] == 10 and visual["statistics_seconds"] >= .5
            and visual["minimum_cycles_per_record"] >= 1 and visual["channel_disagreement_scale_bpm"] > 0
            and visual["prominence_floor"] >= 0 and visual["prominence_mad_multiplier"] >= 0):
        raise ValueError("Cau hinh chu ky khong hop le; xem visual_config.json mac dinh")
    with np.load(root/"outputs/cache60.npz") as z:
        arrays, flags = z["a"], z["flags"]
    filtered, usable = visual_cache(root, X, meta, arrays, flags, visual)
    time = np.arange(1, 601)/10
    all_cycles = []; stats = []; channels = []; detections = []
    for i, row in meta.iterrows():
        c, scores = choose_channel(X[i], visual); channels.append(c)
        result = detect_cycles(time, filtered[i, :, c], usable[i], visual); detections.append(result)
        frame = result["cycles"].copy()
        for name, value in {"path": row.path, "person": row.person, "hanh_dong": ACTION_VI.get(row.action, "CHUA_RO"),
                            "channel": SC[c], "rrgt_record_bpm": float(row.rrgt)}.items(): frame[name] = value
        all_cycles.append(frame)
        accepted = frame[frame.accepted] if len(frame) else frame
        enough = len(accepted) >= visual["minimum_cycles_per_record"]
        stats.append({"path": row.path, "channel": SC[c], "accepted_cycles": len(accepted),
                      "rejected_cycles": int(len(frame)-len(accepted)), "usable_seconds": float(usable[i].sum()/10),
                      "rr_dsp_bpm": float(60/accepted.period_s.median()) if enough else np.nan,
                      "cycle_median_s": float(accepted.period_s.median()) if enough else np.nan,
                      "dsp_valid": enough, "dsp_reason": "OK_CSI_CANDIDATE" if enough else "TOO_FEW_CANDIDATE_CYCLES",
                      "channel_score": float(scores[c])})
    all_cycles = pd.concat(all_cycles, ignore_index=True); stats = pd.DataFrame(stats)
    pred["hanh_dong"] = pred.action.map(ACTION_VI).fillna("CHUA_RO")
    pred["state_group"] = np.where(pred.action == "Walking", "DONG", np.where(pred.action.isin(["Lying", "Sitting", "Standing"]), "TINH", "NHAN_XUNG_DOT"))
    combined = pred.merge(stats, on="path", how="left", validate="one_to_one")
    all_cycles.to_csv(out/"tables_chi_tiet/chu_ky_CSI_tat_ca.csv", index=False, encoding="utf-8-sig")
    combined.to_csv(out/"tables_chi_tiet/RR_ML_OOF_va_DSP_theo_file.csv", index=False, encoding="utf-8-sig")
    if sample_path:
        found = meta.index[meta.path == sample_path]
        if not len(found): raise ValueError("SAMPLE_PATH khong thuoc training_files.csv")
        index = int(found[0]); rule = "Nguoi dung chi dinh SAMPLE_PATH"
    else:
        choices = rank_signal_records(meta, stats, all_cycles, usable, sample_action)
        index = int(choices.index[0])
        rule = "Chất lượng lọc/độ phủ, không gắn lỗi, độ đều chu kỳ, độ nổi phổ; không dùng RRGT hay sai số dự đoán."
        choices.to_csv(out/"tables_chi_tiet/thu_tu_chon_tin_hieu.csv",index=True,encoding="utf-8-sig")
    record = meta.iloc[index]; c = channels[index]
    signal = {"index": index, "path": record.path, "action": ACTION_VI.get(record.action, "CHUA_RO"),
              "rrgt": float(record.rrgt), "channel": SC[c], "channel_index": c,
              "time": time, "filtered": filtered[index, :, c], "usable": usable[index],
              "a": arrays[index], "flags": flags[index], "detection": detections[index],
              "record": record, "selection_rule": rule, "raw": get_raw(root, record.path)}
    signal_cycles = all_cycles[all_cycles.path == record.path].copy()
    signal["cycles"] = signal_cycles[signal_cycles.accepted].reset_index(drop=True)
    xgb = parse_header(root/"firmware_V10/arduino/RX_Waist/micromlgen_XGB.h")
    write_json(out/"har_xgb_export.json", xgb)
    print("Chay lai HAR XGBoost V10 tren cac cua so 50 mau hop le...", flush=True)
    har, har_X = replay(root, meta, arrays, flags, xgb)
    har_audit = pd.read_csv(root/"reports/tables_chi_tiet/HAR_file_audit.csv")
    har_readiness = readiness(root, har, xgb)
    sliding, sliding_info = sliding_demo(root, meta, bundle)
    sliding.to_csv(out/"tables_chi_tiet/RR60_truot_replay_V10.csv", index=False, encoding="utf-8-sig")
    write_json(out/"sliding_replay_info.json", sliding_info)
    source_check = {"rr_model_header_matches": (root/"arduino/RX_Waist/rr_model.h").read_bytes() == (root/"firmware_V10/arduino/RX_Waist/rr_model.h").read_bytes(),
                    "rr_config_matches": (root/"arduino/RX_Waist/rr_config.h").read_bytes() == (root/"firmware_V10/arduino/RX_Waist/rr_config.h").read_bytes(),
                    "analysis_rr_model_id": ev["model_id"], "deployed_rr_model_id": "fdddf8bddc39fc09", "har_header_sha256": xgb["source_sha256"],
                    "har_n_trees": xgb["n_trees"], "calibration_reference": "OFF",
                    "har_scope": "Chan doan mau ACC goc doc lap voi cong RR; chua xac nhan dau vao train HAR va tinh doc lap train/test",
                    "har_readiness": har_readiness["status"],
                    "sample_path": record.path, "selection_rule": rule,
                    "dsp_scope": "Chu ky CSI ung vien, khong co moc tham chieu tung nhip; khong thay ket qua OOF RR"}
    write_json(out/"v10_source_check.json", source_check)
    print(f"Mau ve: {record.path}\nKenh CSI_{SC[c]}, {len(signal['cycles'])} chu ky ung vien\nHAR: {len(har)} cua so, {har.path.nunique()} file", flush=True)
    return {"root": root, "config": cfg, "visual": visual, "X": X, "meta": meta, "audit": audit,
            "evaluation": ev, "bundle": bundle, "pred": combined, "arrays": arrays, "flags": flags,
            "filtered": filtered, "usable": usable, "time": time, "signal": signal,
            "cycles": all_cycles, "dsp_stats": stats, "har": har, "har_X": har_X, "xgb": xgb,
            "har_audit": har_audit, "har_readiness": har_readiness,
            "sliding": sliding, "sliding_info": sliding_info, "source_check": source_check, "gallery": []}


def rank_signal_records(meta, stats, cycles, usable, action):
    choices=meta[(meta.action==action)&(~meta.unknown_person.astype(bool))].copy()
    choices["usable_s"]=[usable[i].sum()/10 for i in choices.index]
    choices["preferred"]=(choices.quality=="GOOD")&(~choices.error_tagged.astype(bool))
    regular=[]
    for i,row in choices.iterrows():
        q=cycles[(cycles.path==row.path)&cycles.accepted.astype(bool)].period_s.to_numpy(float)
        regular.append(float(np.std(q)/np.mean(q)) if len(q)>=5 else 100.)
    choices["cycle_cv"]=regular
    choices=choices.join(stats[["channel_score"]])
    if choices.empty:raise ValueError("NO_SIGNAL_EXAMPLE_FOR_ACTION")
    return choices.sort_values(["preferred","usable_s","csi_fraction","cycle_cv","channel_score","path"],ascending=[False,False,False,True,False,True])
