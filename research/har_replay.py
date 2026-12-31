"""Doc dung cac cay XGBoost trong V10; replay HAR, khong huan luyen lai.

Bo phan tich cu phap chi chap nhan grammar if(x[k]<=c){...}else{...}
va votes[k]+=c trong header micromlgen, khong thuc thi ma C++ bang eval.
"""
import hashlib
import json
import re
from pathlib import Path
import numpy as np
import pandas as pd

LABELS = {0: "NAM", 1: "NGOI", 2: "DUNG", 3: "DI_BO", 4: "CHAY_BO",
          5: "CHUA_RO", 6: "CHUA_RO", 7: "DANG_NGA", 8: "NGA", 9: "CHUA_RO"}
TRUE_ID = {"Lying": 0, "Sitting": 1, "Standing": 2, "Walking": 3}
DISPLAY_LABELS = ["NAM", "NGOI", "DUNG", "DI_BO", "CHAY_BO", "DANG_NGA", "NGA", "CHUA_RO"]
NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"


def parse_header(path):
    text = Path(path).read_text(encoding="utf-8")
    blocks = re.split(r"// tree #\d+", text)[1:]
    roots = []
    for i, body in enumerate(blocks):
        body = body.split("// return argmax of votes")[0].strip()
        def node(pos):
            while pos < len(body) and body[pos].isspace(): pos += 1
            leaf = re.match(r"votes\[(\d+)\]\s*\+=\s*("+NUMBER+r");", body[pos:])
            if leaf:
                return {"class": int(leaf[1]), "value": float(leaf[2])}, pos+leaf.end()
            condition = re.match(r"if\s*\(x\[(\d+)\]\s*<=\s*("+NUMBER+r")\)\s*\{", body[pos:])
            if not condition:
                raise ValueError(f"HAR: cu phap khong duoc ho tro tai cay {i+1}: {body[pos:pos+60]!r}")
            feature, threshold = int(condition[1]), float(condition[2]); pos += condition.end()
            left, pos = node(pos)
            tail = re.match(r"\s*}\s*else\s*{", body[pos:])
            if not tail: raise ValueError("HAR: nhanh else khong hop le")
            right, pos = node(pos+tail.end())
            close = re.match(r"\s*}", body[pos:])
            if not close: raise ValueError("HAR: thieu dau dong nhanh")
            return {"feature": feature, "threshold": threshold, "left": left, "right": right}, pos+close.end()
        tree, end = node(0)
        if body[end:].strip(): raise ValueError(f"HAR: cu phap du thua o cay {i+1}")
        roots.append(tree)
    if len(roots) != 240:
        raise ValueError(f"V10 mong doi 240 cay XGB; nhan {len(roots)}")
    return {"source_sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            "n_trees": len(roots), "n_classes": 8, "n_features": 24, "trees": roots}


def predict_xgb(exported, features):
    X = np.asarray(features, np.float32)
    if X.ndim != 2 or X.shape[1] != 24 or not np.isfinite(X).all():
        raise ValueError("XGB yeu cau N x 24 dac trung huu han")
    # C++: x float duoc nang len double khi so voi literal threshold khong co f.
    xd = X.astype(np.float64); votes = np.zeros((len(X), 8), np.float32)
    for tree in exported["trees"]:
        def apply(n, rows):
            if not len(rows): return
            if "class" in n:
                k = n["class"]
                # C++ float += double: round float32 sau MOI lan cong, khong chi cuoi cung.
                votes[rows, k] = (votes[rows, k].astype(np.float64)+n["value"]).astype(np.float32)
            else:
                go = xd[rows, n["feature"]] <= n["threshold"]
                apply(n["left"], rows[go]); apply(n["right"], rows[~go])
        apply(tree, np.arange(len(X)))
    return np.argmax(votes, axis=1).astype(np.uint8)


def har_features(samples):
    """Thu tu va phep cong float32 theo har_features.h; 50 mau x 3 truc."""
    s = np.asarray(samples, np.float32)
    if s.shape != (50, 3): raise ValueError("HAR_N=50, 3 truc")
    f = np.zeros(24, np.float32)
    for a in range(3):
        x = s[:, a]; total = np.float32(0); square = np.float32(0)
        for v in x:
            total = np.float32(total+v); square = np.float32(square+np.float32(v*v))
        mean = np.float32(total/np.float32(50)); variance = np.float32(0)
        for v in x:
            d = np.float32(v-mean); variance = np.float32(variance+np.float32(d*d))
        ordered = np.sort(x)
        f[a] = mean; f[3+a] = np.sqrt(np.float32(variance/np.float32(50)))
        f[6+a] = np.sqrt(np.float32(square/np.float32(50)))
        f[9+a] = x.max(); f[12+a] = x.min(); f[15+a] = np.float32(x.max()-x.min())
        f[18+a] = np.float32(np.float32(ordered[24]+ordered[25])/np.float32(2))
        q = []
        for position in [np.float32(12.25), np.float32(36.75)]:
            j = int(position); frac = np.float32(position-j)
            q.append(np.float32(ordered[j]+np.float32(frac*np.float32(ordered[j+1]-ordered[j]))))
        f[21+a] = np.float32(q[1]-q[0])
    return f


class HarFSM:
    """Ban Python cua HARStabilizer V10; CAL tham chieu ngoi/dung tat."""
    def __init__(self): self.reset()
    def reset(self): self.state = self.candidate = self.previous = 9; self.count = self.fall_remaining = 0
    def update(self, raw):
        raw = int(raw)
        if raw >= 8:
            self.reset(); return 9
        if raw == 7:
            self.state = self.candidate = self.previous = 7; self.count = self.fall_remaining = 0
            return 7
        if self.previous == 7 and raw == 0:
            self.state = 8; self.fall_remaining = 2; self.candidate = 9; self.count = 0
        self.previous = raw
        if self.fall_remaining:
            self.fall_remaining -= 1; self.state = 8; return 8
        if self.state in [8, 9]:
            self.state = self.candidate = raw; self.count = 0; return raw
        if raw == self.state:
            self.candidate = raw; self.count = 0; return self.state
        if self.candidate == raw: self.count += 1
        else: self.candidate = raw; self.count = 1
        if self.count >= 2:
            self.state = raw; self.count = 0
        return self.state


def replay(root, meta, arrays, flags, exported):
    """HAR V2: read original ACC rows separately; RR arrays are not HAR inputs."""
    from har_native import replay_native
    return replay_native(root, exported)
