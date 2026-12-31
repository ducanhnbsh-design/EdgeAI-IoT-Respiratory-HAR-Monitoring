"""Phan tich chu ky CSI ngoai tuyen; khong thay mo hinh/bo loc tren RX.

Khong dung RRGT de chon kenh, dat nguong, tim dinh hay loc chu ky.
"""
import numpy as np
import pandas as pd
from scipy.signal import find_peaks

DEFAULTS = {"fs_filtered_hz": 10, "minimum_bpm": 6, "maximum_bpm": 40,
            "prominence_floor": .05, "prominence_mad_multiplier": .35,
            "statistics_seconds": 5, "minimum_cycles_per_record": 3,
            "cycle_ema_alpha": .35, "channel_disagreement_scale_bpm": 3.0}


def choose_channel(features, config=DEFAULTS):
    f = np.asarray(features, float)
    scores = []
    for c in range(6):
        spectral, acf_bpm, acf, snr = f[4*c:4*c+4]
        score = max(0., acf)*np.log1p(max(0., snr))/(1+abs(spectral-acf_bpm)/config["channel_disagreement_scale_bpm"])
        scores.append(score if f[30+c] and np.isfinite(score) else -1.)
    return int(np.argmax(scores)), np.asarray(scores)


def detect_cycles(time, filtered, usable, config=DEFAULTS):
    """Chi dung cac doan lien tuc usable; khong ghep qua khoang mat tin hieu.

    Prominence la tieu chi cua find_peaks, KHAC duong baseline ve minh hoa.
    Phat hien ngoai tuyen co the dung mau nam sau dinh khi xac nhan prominence.
    """
    t = np.asarray(time, float); y = np.asarray(filtered, float)
    good = np.asarray(usable, bool) & np.isfinite(t) & np.isfinite(y)
    fs = float(config["fs_filtered_hz"]); n = len(y)
    baseline = np.full(n, np.nan); prominence = baseline.copy()
    p_all, v_all, rows = [], [], []
    edges = np.diff(np.r_[False, good, False].astype(int))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    for segment, (a, b) in enumerate(zip(starts, ends)):
        if b-a < int(2*fs): continue
        x = y[a:b]; s = pd.Series(x); window = max(5, int(config["statistics_seconds"]*fs))
        baseline[a:b] = s.rolling(window, min_periods=1).median().to_numpy()
        mad = s.rolling(window, min_periods=5).apply(lambda z: np.median(np.abs(z-np.median(z))), raw=True).fillna(0).to_numpy()
        threshold = np.maximum(config["prominence_floor"], config["prominence_mad_multiplier"]*1.4826*mad)
        prominence[a:b] = threshold
        distance = max(1, int(np.ceil(60/config["maximum_bpm"]*fs)))
        peaks, _ = find_peaks(x, distance=distance, prominence=threshold)
        valleys, _ = find_peaks(-x, distance=distance, prominence=threshold)
        peaks += a; valleys += a; p_all.extend(peaks); v_all.extend(valleys)
        for left, right in zip(valleys[:-1], valleys[1:]):
            candidates = peaks[(peaks > left) & (peaks < right)]
            peak = int(candidates[np.argmax(y[candidates])]) if len(candidates) else None
            period = float(t[right]-t[left]); reason = "OK"
            if not 60/config["maximum_bpm"] <= period <= 60/config["minimum_bpm"]: reason = "PERIOD_OUTSIDE_BAND"
            if peak is None: reason = "NO_PROMINENT_PEAK"
            amplitude = float(y[peak]-max(y[left], y[right])) if peak is not None else None
            if peak is not None and amplitude < prominence[peak]: reason = "LOW_AMPLITUDE"
            rows.append({"segment": segment, "left_index": int(left), "peak_index": peak, "right_index": int(right),
                         "start_s": float(t[left]), "peak_s": float(t[peak]) if peak is not None else None,
                         "end_s": float(t[right]), "period_s": period, "rr_cycle_bpm": 60/period,
                         "rise_s": float(t[peak]-t[left]) if peak is not None else None,
                         "fall_s": float(t[right]-t[peak]) if peak is not None else None,
                         "amplitude": amplitude, "accepted": reason == "OK", "reason": reason})
    columns = ["segment", "left_index", "peak_index", "right_index", "start_s", "peak_s", "end_s", "period_s", "rr_cycle_bpm", "rise_s", "fall_s", "amplitude", "accepted", "reason"]
    return {"cycles": pd.DataFrame(rows, columns=columns), "peaks": np.asarray(p_all, int),
            "valleys": np.asarray(v_all, int), "baseline": baseline, "prominence": prominence,
            "good": good, "config": dict(config)}


def cycle_ema(cycles, alpha):
    """Lam muot de ve, reset khi sang doan lien tuc khac."""
    out = []; state = None; previous_segment = None
    for row in cycles.itertuples():
        if row.segment != previous_segment or state is None: state = row.rr_cycle_bpm
        else: state += alpha*(row.rr_cycle_bpm-state)
        out.append(state); previous_segment = row.segment
    return np.asarray(out)
