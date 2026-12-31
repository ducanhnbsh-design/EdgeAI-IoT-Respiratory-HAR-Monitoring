"""Audit every CSV; one measured 60-second window per eligible file.

Short files are audited, never stretched or duplicated. Keep verified RRGT.
"""
from pathlib import Path
import io, re, json, zipfile, hashlib
import numpy as np
import pandas as pd
from .signal import SC, make_grid, preprocess
from .features60 import extract

COLS = ['TS_ESP','AX','AY','AZ']+[f'CSI_{c}' for c in SC]
ACTIONS = {'Lying','Sitting','Standing','Walking'}


def fingerprints(root, cfg):
    paths = {'raw_data':root/cfg['data_zip'], 'aliases':root/cfg['subject_aliases'],
             'dataset':Path(__file__), 'features':Path(__file__).with_name('features60.py'),
             'signal':Path(__file__).with_name('signal.py')}
    if cfg.get('dataset_catalog'): paths['catalog']=root/cfg['dataset_catalog']
    result = {k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in paths.items()}
    result['configuration'] = hashlib.sha256(json.dumps(cfg,sort_keys=True).encode()).hexdigest()
    return result


def gather(root, cfg, force=False):
    out = root/'outputs';out.mkdir(exist_ok=True)
    stamp = fingerprints(root, cfg);manifest = out/'cache_sources.json'
    needed = ['cache60.npz','training_files.csv','audit.csv']
    if not force and manifest.exists() and all((out/p).exists() for p in needed):
        saved = json.loads(manifest.read_text(encoding='utf-8'))
        if saved.get('sources') == stamp and all(hashlib.sha256((out/p).read_bytes()).hexdigest()
               == saved.get('cache_sha256',{}).get(p) for p in needed):
            z = np.load(out/'cache60.npz');meta = pd.read_csv(out/'training_files.csv')
            if z['X'].shape == (len(meta),36) and len(z['a']) == len(meta):
                print(f'Dung cache da doi chieu nguon: {len(meta)} file 60 giay.',flush=True)
                return z['X'],meta,pd.read_csv(out/'audit.csv'),stamp
    aliases = json.loads((root/cfg['subject_aliases']).read_text(encoding='utf-8'))
    catalog=pd.read_csv(root/cfg['dataset_catalog']).fillna({'quarantine':''}).set_index('path') if cfg.get('dataset_catalog') else None
    if catalog is not None and not catalog.index.is_unique: raise ValueError('DUPLICATE_CATALOG_PATH')
    accepted=[];audit=[];vectors=[];replay=[];seen={}
    with zipfile.ZipFile(root/cfg['data_zip']) as archive:
        entries = sorted((p for p in archive.infolist() if p.filename.lower().endswith('.csv')),
                         key=lambda p:p.filename)
        for i,entry in enumerate(entries,1):
            parts=Path(entry.filename).parts;stem=Path(entry.filename).stem
            person=parts[1] if len(parts)>1 else 'UNKNOWN';person=aliases.get(person,person)
            action=next((p for p in parts[2:] if p in ACTIONS),'UNKNOWN')
            conflict=bool((set(stem.split('_'))&ACTIONS)-{action})
            mount=next((p for p in parts if p in ('Shoulder_Waist','Chest_Waist')),'UNKNOWN')
            match=re.search(r'(?:^|_)RRGT_(\d+(?:\.\d+)?)(?:_|$)',stem)
            gt=float(match.group(1)) if match else float('nan')
            row={'path':entry.filename,'person':person,'unknown_person':person.upper().startswith('UNKNOWN')
                or person.startswith('Walking-'),'action':action if not conflict else 'CONFLICT',
                'mount':mount,'rrgt':gt,'action_conflict':conflict,
                'error_tagged':'Error_Data' in parts or 'Failed' in stem.split('_')}
            quarantine=''
            if catalog is not None:
                if entry.filename not in catalog.index: raise ValueError('UNLISTED_RAW_RECORD')
                c=catalog.loc[entry.filename]
                for key in ['person','unknown_person','action','mount','error_tagged','record_id','source_count']: row[key]=c[key]
                row['action_conflict']=row['action']=='CONFLICT'
                quarantine=str(c['quarantine'])
            reason='OK'
            if quarantine: reason=quarantine
            elif not entry.file_size: reason='EMPTY_FILE'
            elif not np.isfinite(gt): reason='NO_RRGT'
            elif row['mount'] != cfg['target_mount']: reason='OTHER_MOUNT'
            if reason == 'OK':
                try:
                    df=pd.read_csv(io.BytesIO(archive.read(entry)),usecols=lambda c:c in COLS)
                    if any(c not in df.columns for c in COLS): raise ValueError('MISSING_COLUMNS')
                    values=df[COLS].apply(pd.to_numeric,errors='coerce').to_numpy(float)
                    if len(values)<2: raise ValueError('TOO_FEW_ROWS')
                    ts=values[:,0]
                    if not np.all(np.isfinite(ts)) or np.any(np.diff(ts)<0): raise ValueError('BAD_TIMESTAMP')
                    row.update(duration_s=float((ts[-1]-ts[0])/1000),source_rows=len(values),
                               duplicate_timestamps=int(np.sum(np.diff(ts)==0)))
                    if row['duration_s'] < cfg['minimum_recording_seconds']:
                        raise ValueError('SHORTER_THAN_60S')
                    a,flags=make_grid(ts,values[:,4:],values[:,1:4],seconds=60)
                    f,reason,checks=extract(preprocess(a,flags),cfg);row.update(checks)
                    if f is not None:
                        key=hashlib.sha256(a.tobytes()+flags.tobytes()).hexdigest()
                        row['signal_sha256']=key
                        if key in seen:
                            reason='DUPLICATE_SIGNAL';row['duplicate_of']=seen[key]
                        else:
                            seen[key]=entry.filename;accepted.append(row.copy());vectors.append(f);replay.append((a,flags))
                except (ValueError,KeyError,IndexError,pd.errors.ParserError) as exc:reason=str(exc)
            row['status']=reason;audit.append(row)
            if i%25 == 0 or i == len(entries):
                print(f'Kiem tra {i}/{len(entries)} CSV; chap nhan {len(accepted)} file 60 giay.',flush=True)
    pd.DataFrame(audit).to_csv(out/'audit.csv',index=False,encoding='utf-8-sig')
    if not accepted:raise ValueError('Khong co file RR60 hop le; xem outputs/audit.csv')
    X=np.asarray(vectors,np.float32);meta=pd.DataFrame(accepted)
    meta.to_csv(out/'training_files.csv',index=False,encoding='utf-8-sig')
    np.savez_compressed(out/'cache60.npz',X=X,a=np.stack([r[0] for r in replay]),flags=np.stack([r[1] for r in replay]))
    manifest.write_text(json.dumps({'sources':stamp,'cache_sha256':{p:hashlib.sha256((out/p).read_bytes()).hexdigest()
               for p in needed}},indent=2),encoding='utf-8')
    return X,meta,pd.DataFrame(audit),stamp
