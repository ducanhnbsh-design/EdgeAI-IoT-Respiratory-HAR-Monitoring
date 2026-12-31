"""Chay lai RRSmoother V10 tren chuoi RR da tinh offline.

Khong gia lap Wi-Fi/BLE/UDP, moc thoi gian may chu hoac phan cung.
"""
import math


class RRSmootherV10:
    def __init__(self): self.reset()
    def reset(self):
        self.values = [0., 0., 0.]; self.display = math.nan; self.count = self.head = self.changes = 0
        self.direction = 0; self.anchor = math.nan; self.following = False; self.last_target = self.last_drop = 0
    def update(self, raw, valid, degraded, target_us, dropped=0):
        out = {"rr_display": math.nan, "held": False, "status": "INVALID_RESET", "alpha": 0., "count": 0}
        if not valid or not math.isfinite(raw) or raw <= 0:
            if self.count and math.isfinite(self.display) and target_us > self.last_target and target_us-self.last_target <= 2_000_000 and dropped == self.last_drop:
                out.update(rr_display=self.display, held=True, status="HOLD_LAST_VALID", count=self.count)
                return out
            self.reset(); return out
        gap = self.count and (target_us <= self.last_target or target_us-self.last_target > 3_000_000 or dropped != self.last_drop)
        if gap: self.reset()
        self.last_target = target_us; self.last_drop = dropped
        self.values[self.head] = raw; self.head = (self.head+1) % 3; self.count = min(3, self.count+1)
        median = raw if self.count == 1 else (self.values[0] if self.count == 2 else sorted(self.values)[1])
        out["count"] = self.count
        if not math.isfinite(self.display):
            self.display = raw; out.update(rr_display=raw, alpha=1., status="GAP_RESET_RAW" if gap else "WARMUP_RAW")
            return out
        delta = median-self.display
        if delta*(raw-self.display) < 0:
            out.update(rr_display=self.display, status="TRANSIENT_REJECT"); return out
        if self.following and (abs(delta) <= .35 or delta*self.direction <= 0):
            self.following = False; self.direction = self.changes = 0
        if not self.following:
            if not self.direction and abs(delta) >= 1.:
                self.direction = 1 if delta > 0 else -1; self.anchor = self.display; self.changes = 1
            elif self.direction:
                if (median-self.anchor)*self.direction >= 1.:
                    self.changes += 1
                    if self.changes >= 2: self.following = True
                else: self.direction = self.changes = 0
        alpha = .70 if self.following else .35; step = 3. if self.following else 1.5
        self.display += max(-step, min(step, alpha*delta))
        status = ("CHANGE_FOLLOW_DEGRADED" if self.following else "SMOOTH_DEGRADED") if degraded else ("CHANGE_FOLLOW" if self.following else "STABLE_SMOOTH")
        out.update(rr_display=self.display, alpha=alpha, status=status)
        return out
