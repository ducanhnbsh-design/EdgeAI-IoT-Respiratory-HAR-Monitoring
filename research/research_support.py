"""Các phép tính dùng chung cho phân tích sai số và phổ."""
import json
import numpy as np
import pandas as pd


def error_frame(ctx):
    frame = ctx["pred"].copy()
    frame["error_bpm"] = frame.prediction_oof-frame.rrgt
    frame["absolute_error_bpm"] = frame.error_bpm.abs()
    frame["relative_error_pct"] = 100*frame.error_bpm/frame.rrgt
    frame["absolute_relative_error_pct"] = frame.relative_error_pct.abs()
    return frame


def tolerance_config(root):
    path = root/"evaluation_criteria.json"
    default = {"absolute_thresholds_bpm": [1., 2., 3., 5.],
               "relative_thresholds_pct": [5., 10., 15., 20.],
               "joint_absolute_bpm": 2., "joint_relative_pct": 10.,
               "status": "Engineering exploration; not a medical acceptance standard"}
    if not path.exists(): path.write_text(json.dumps(default, indent=2)+"\n", encoding="utf-8")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    for key in ["absolute_thresholds_bpm", "relative_thresholds_pct"]:
        if not cfg[key] or any(v <= 0 for v in cfg[key]): raise ValueError("Nguong sai so phai duong")
    return cfg


def spectral_data(signal):
    """DFT trên đoạn liên tục dài nhất; không nối qua vùng thiếu."""
    good = np.asarray(signal["usable"], bool)
    edges = np.diff(np.r_[False, good, False].astype(int))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    if not len(starts): raise ValueError("Khong co doan CSI lien tuc")
    k = int(np.argmax(ends-starts)); a, b = int(starts[k]), int(ends[k])
    x = np.asarray(signal["filtered"], float)[a:b]
    if len(x) < 30: raise ValueError("Doan CSI qua ngan de phan tich pho")
    x = x-x.mean(); window = np.hanning(len(x)); nfft = max(2048, 2**int(np.ceil(np.log2(len(x)))))
    transform = np.fft.rfft(x*window, n=nfft)
    freq = np.fft.rfftfreq(nfft, .1); power = np.abs(transform)**2
    relative = 10*np.log10(np.maximum(power, np.finfo(float).tiny)/max(power.max(), np.finfo(float).tiny))
    phase = np.angle(transform); phase[relative < -20] = np.nan
    return pd.DataFrame({"frequency_hz": freq, "frequency_bpm": freq*60,
                         "relative_power_db": relative, "fourier_phase_rad": phase}), {
                             "first_sample_s": float(signal["time"][a]), "last_sample_s": float(signal["time"][b-1]),
                             "samples": len(x), "fs_hz": 10., "duration_s": len(x)/10,
                             "record_resolution_hz": 10/len(x), "zero_padded_grid_hz": 10/nfft}


def cluster_interval(frame, draws=2000, seed=42):
    """Bootstrap theo người; mỗi lần lấy lại toàn bộ file của người được chọn."""
    rng = np.random.default_rng(seed); people = frame.person.unique()
    groups = [frame[frame.person == p] for p in people]; values = []
    for _ in range(draws):
        sample = pd.concat([groups[j] for j in rng.integers(0, len(groups), len(groups))], ignore_index=True)
        values.append([sample.absolute_error_bpm.mean(), np.sqrt(np.mean(sample.error_bpm**2)), sample.error_bpm.mean()])
    v = np.asarray(values)
    point = [frame.absolute_error_bpm.mean(), np.sqrt(np.mean(frame.error_bpm**2)), frame.error_bpm.mean()]
    return pd.DataFrame({"metric": ["MAE", "RMSE", "Bias"], "estimate_bpm": point,
                         "ci_lower_bpm": np.quantile(v, .025, axis=0), "ci_upper_bpm": np.quantile(v, .975, axis=0),
                         "people": len(people), "bootstrap_draws": draws, "seed": seed})

