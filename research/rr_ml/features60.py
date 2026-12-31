"""Canonical RR60 features: causal preprocessing is in signal.py, also used on RX.

GOOD/DEGRADED describes input quality, never a probability of RR being correct.
No action label is a predictor. Walking is retained if basic input gates pass.
"""
import numpy as np
from .signal import channel_features


def extract(points, cfg, target_seconds=60):
    if cfg['window_seconds'] != 60 or cfg['report_hop_seconds'] != 1:
        raise ValueError('Ban nay yeu cau cua so 60 giay, buoc 1 giay')
    if target_seconds < 60:
        return None, 'CHUA_DU_60_GIAY', {}
    start = (target_seconds-60)*50
    rows = [r for r in points if start < r[0] <= target_seconds*50]
    if len(rows) != 600:
        return None, 'CHUA_DU_60_GIAY', {}
    csi = sum(r[5] for r in rows); acc = sum(r[6] for r in rows)
    nonempty = sum(r[5] > 0 for r in rows)
    usable = [r for r in rows if r[0] > 100]
    bad = sum(not r[8] for r in usable)
    ns = sum(r[2] for r in rows); nq = sum(r[3] for r in rows)
    ds = sum(r[4] for r in rows); nd = sum(r[7] for r in rows)
    sd = float(np.sqrt(max(0, nq/max(1,acc)-(ns/max(1,acc))**2)))
    diff = float(ds/max(1,nd))
    checks = {'csi_fraction':csi/3000, 'acc_fraction':acc/3000,
              'nonempty_fraction':nonempty/600, 'filter_bad_bins':bad,
              'effective_seconds':len(usable)/10, 'motion_sd_g':sd, 'motion_diff_g':diff}
    checks['quality'] = 'GOOD' if (not bad and csi/3000 >= cfg['good_csi_fraction']
        and acc/3000 >= cfg['good_acc_fraction'] and sd <= cfg['good_motion_sd_g']
        and diff <= cfg['good_motion_diff_g']) else 'DEGRADED'
    if csi/3000 < cfg['minimum_csi_fraction'] or nonempty/600 < cfg['minimum_nonempty_fraction']:
        return None, 'THIEU_MAU_CSI', checks
    if acc/3000 < cfg['minimum_acc_fraction']:
        return None, 'THIEU_GIA_TOC', checks
    if len(usable) < 100:
        return None, 'THIEU_TIN_HIEU_SAU_KHOI_DONG', checks
    f = np.zeros(36, np.float32); rates = []
    for c in range(6):
        v, ok = channel_features([r[1][c] for r in usable])
        f[4*c:4*c+4] = v; f[30+c] = ok
        if ok: rates.append(float(v[0]))
    if len(rates) < 3:
        return None, 'IT_KENH_CO_BIEN_THIEN', checks
    run = longest = 0
    for r in rows:
        run = run+1 if r[5] == 0 else 0
        longest = max(longest, run)
    f[24:30] = [csi/3000, longest*.1, len(rates), np.std(rates), sd, diff]
    checks['longest_empty_seconds'] = longest*.1
    if not np.all(np.isfinite(f)):
        return None, 'DAC_TRUNG_KHONG_HOP_LE', checks
    return f, 'OK', checks
