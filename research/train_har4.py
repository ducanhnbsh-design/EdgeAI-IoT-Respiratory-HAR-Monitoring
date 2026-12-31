"""HAR bốn hành động: dữ liệu gốc, cùng tập file RR60, kiểm tra tách theo người.

Huấn luyện trên máy tính. Dùng export_rx_ml501.py để nhúng vào hai RX mới; không ghi đè sketch cũ.
"""
from pathlib import Path
import io,json,zipfile,hashlib
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import classification_report,confusion_matrix,accuracy_score,balanced_accuracy_score
from har_replay import har_features

ROOT=Path(__file__).resolve().parent
LABELS=['NAM','NGOI','DUNG','DI_BO']

def run(root=ROOT):
    root=Path(root);out=root/'outputs/har4';out.mkdir(exist_ok=True)
    table=pd.read_csv(root/'reports/tables/har_replay_windows.csv')
    with np.load(root/'reports/har_feature_vectors.npz') as z:X=z['X'].copy()
    with np.load(root/'reports/har_native_samples.npz') as z:samples=z['samples'].copy()
    meta=pd.read_csv(root/'outputs/training_files.csv')
    catalog=pd.read_csv(root/'data/records.csv').fillna({'quarantine':''}).set_index('path')
    mask=table.path.isin(meta.path)&~table.unknown_person.astype(bool)&table.true_label.isin(LABELS)
    indices=np.flatnonzero(mask);table=table.loc[mask].reset_index(drop=True);X=X[indices];samples=samples[indices]
    assert len(table)==len(X)==len(samples) and table.person.nunique()>=4
    cfg=json.loads((root/'config.json').read_text())
    # Đối chiếu TỪNG cửa sổ với CSV, không tin cache hoặc tên nhãn một cách mù quáng.
    actions={'Lying':0,'Sitting':1,'Standing':2,'Walking':3}
    with zipfile.ZipFile(root/cfg['data_zip']) as z:
        for path,group in table.groupby('path',sort=True):
            raw=pd.read_csv(io.BytesIO(z.read(path)),usecols=['TS_ESP','AX','AY','AZ'])
            acc=raw[['AX','AY','AZ']].to_numpy(np.float32);t=raw.TS_ESP.to_numpy(float)
            c=catalog.loc[path];assert not c.quarantine and actions[c.action]==int(group.true_action.iloc[0])
            assert str(c.person)==str(group.person.iloc[0])
            for row in group.itertuples():
                a,b=int(row.start_row),int(row.end_row_inclusive)+1
                np.testing.assert_array_equal(acc[a:b],samples[row.Index])
                np.testing.assert_array_equal(har_features(acc[a:b]),X[row.Index])
                assert b-a==50 and np.all((np.diff(t[a:b])>=10)&(np.diff(t[a:b])<=30))
    y=table.true_action.to_numpy(int);pred=np.full(len(y),-1,int);folds=[]
    spec=dict(n_estimators=64,max_depth=10,min_samples_leaf=4,class_weight='balanced',random_state=42,n_jobs=1)
    for tr,te in LeaveOneGroupOut().split(X,y,table.person):
        assert not set(table.iloc[tr].person)&set(table.iloc[te].person)
        assert not set(table.iloc[tr].path)&set(table.iloc[te].path)
        counts=table.iloc[tr].path.value_counts();weights=table.iloc[tr].path.map(lambda p:1/counts[p]).to_numpy()
        model=RandomForestClassifier(**spec);model.fit(X[tr],y[tr],sample_weight=weights)
        pred[te]=model.predict(X[te]);person=str(table.iloc[te[0]].person)
        folds.append(dict(person=person,windows=len(te),files=int(table.iloc[te].path.nunique()),accuracy=float(accuracy_score(y[te],pred[te]))))
        print('HAR4 OOF',person,len(te),folds[-1]['accuracy'],flush=True)
    assert np.all(pred>=0)
    counts=table.path.value_counts();weights=table.path.map(lambda p:1/counts[p]).to_numpy()
    final=RandomForestClassifier(**spec).fit(X,y,sample_weight=weights)
    table['prediction_oof']=pred;table['prediction_label']=[LABELS[i] for i in pred]
    table.to_csv(out/'predictions_oof.csv',index=False,encoding='utf-8-sig')
    report=dict(task='HAR4_OFFLINE_NOT_DEPLOYED',input='50 original ACC samples in g; 24 features, no resampling',
        training_files=int(table.path.nunique()),windows=len(y),people=int(table.person.nunique()),
        rr_training_corpus_files=len(meta),labels=LABELS,parameters=spec,weighting='inverse windows per training file, balanced classes',
        validation='leave-one-person-out, fixed parameters, no file overlap',accuracy=float(accuracy_score(y,pred)),
        balanced_accuracy=float(balanced_accuracy_score(y,pred)),folds=folds,
        confusion_matrix=confusion_matrix(y,pred,labels=range(4)).tolist(),
        classification=classification_report(y,pred,labels=range(4),target_names=LABELS,output_dict=True,zero_division=0),
        raw_verified_windows=len(y),raw_zip_sha256=hashlib.sha256((root/cfg['data_zip']).read_bytes()).hexdigest(),
        rr_training_paths_sha256=hashlib.sha256('\n'.join(sorted(meta.path)).encode()).hexdigest(),
        physiological_validation=False,firmware_changed=False)
    (out/'evaluation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    joblib.dump(dict(model=final,labels=LABELS,parameters=spec),out/'har4_model.joblib')
    print('HAR4 DONE',report['training_files'],report['windows'],report['accuracy'],flush=True)
    return report

if __name__=='__main__':run()
