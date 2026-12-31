"""Hồi quy phần dư quanh ứng viên phổ cố định; không dùng RRGT để tạo đầu vào."""
import numpy as np

def spectral_base(X):
    X=np.asarray(X,np.float32); rows=[]
    for x in X:
        values=[float(x[4*c]) for c in range(6) if x[30+c]>.5 and np.isfinite(x[4*c])]
        rows.append(float(np.median(values)) if values else 23.)
    return np.asarray(rows)

class SpectralResidualForest:
    def __init__(self, forest): self.forest=forest
    def fit(self,X,y,**kwargs):
        self.forest.fit(X,np.asarray(y)-spectral_base(X),**kwargs);return self
    def predict(self,X):return spectral_base(X)+self.forest.predict(X)
    @property
    def estimators_(self):return self.forest.estimators_
    @property
    def feature_importances_(self):return self.forest.feature_importances_
