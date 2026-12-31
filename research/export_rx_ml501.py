"""Xuất mô hình đã học bằng Python sang hai sketch RX mới; không sửa sketch cũ.

Chỉ xuất trọng số; không huấn luyện lại hoặc đổi nhãn. Chạy train_model.py và
train_har4.py trước nếu cần học lại. Các cây và xác suất lá giữ số double để
đối chiếu trực tiếp với scikit-learn; suy luận không cấp phát heap.
"""
from pathlib import Path
import hashlib,json,shutil
import numpy as np
import joblib

ROOT=Path(__file__).resolve().parent
DESTINATIONS=['RX_Waist_ML501','RX_Phu_S3_MPU_ML501']

def export_har(model, destination):
    if model.n_features_in_!=24 or list(model.classes_)!=[0,1,2,3]:
        raise ValueError('Can HAR4 dung 24 dac trung va thu tu NAM/NGOI/DUNG/DI_BO')
    roots=[];nodes=[];leaves=[]
    digest=hashlib.sha256()
    for est in model.estimators_:
        t=est.tree_;offset=len(nodes);roots.append(offset)
        for arr in [t.children_left,t.children_right,t.feature,t.threshold,t.value]:
            digest.update(np.ascontiguousarray(arr).tobytes())
        for i in range(t.node_count):
            left,right=int(t.children_left[i]),int(t.children_right[i])
            if left<0:
                leaf=len(leaves);leaves.append(t.value[i,0,:4].tolist())
                nodes.append((0.,-1,-1,leaf,-1))
            else:nodes.append((float(t.threshold[i]),offset+left,offset+right,65535,int(t.feature[i])))
    if len(nodes)>=32767 or len(leaves)>=65535:raise ValueError('Vuot gioi han chi so; can doi kieu mang')
    model_id=digest.hexdigest()[:16]
    lines=['#pragma once','#include <stdint.h>','#include <math.h>',
      '// HAR4: RF64, 50 mau ACC goc / 24 dac trung; anh xa lop giu nguyen.',
      '// Du lieu const duoc lien ket vao flash cua ESP32; khong nap cay vao heap.',
      'static const char HAR4_MODEL_ID[]="'+model_id+'";',
      'static constexpr int HAR4_FEATURE_COUNT=24,HAR4_CLASS_COUNT=4;',
      'static const char *const HAR4_LABELS[]={"NAM","NGOI","DUNG","DI_BO"};',
      'struct Har4Node { double threshold; int16_t left,right; uint16_t leaf; int8_t feature; };',
      'static_assert(sizeof(Har4Node)<=16,"Kiem tra lai bo nho nut HAR4");',
      'static const uint16_t HAR4_ROOTS[]={'+','.join(map(str,roots))+'};',
      'static const Har4Node HAR4_NODES[]={']
    lines += ['{'+format(th,'.17g')+','+','.join(map(str,[l,r,v,f]))+'},' for th,l,r,v,f in nodes]
    lines+=['};','static const double HAR4_LEAVES[][4]={']
    lines+=['{'+','.join(format(p,'.17g') for p in v)+'},' for v in leaves]
    lines+=['};',r'''
// Tra ve nhan 0..3, hoac 9 khi dac trung khong hop le.
// score la xac suat bo phieu RF, KHONG la do chinh xac hay do tin cay y te.
static int har4Predict(const float *features,double *probability=nullptr) {
  double sums[4]={};
  for(int i=0;i<24;++i)if(!isfinite(features[i])){
    if(probability)for(int c=0;c<4;++c)probability[c]=NAN;
    return 9;
  }
  for(uint16_t root:HAR4_ROOTS){
    const Har4Node *n=&HAR4_NODES[root];
    while(n->left>=0)n=&HAR4_NODES[features[n->feature]<=n->threshold?n->left:n->right];
    for(int c=0;c<4;++c)sums[c]+=HAR4_LEAVES[n->leaf][c];
  }
  int best=0;
  for(int c=0;c<4;++c){
    sums[c]/=sizeof(HAR4_ROOTS)/sizeof(HAR4_ROOTS[0]);
    if(probability)probability[c]=sums[c];
    if(c && sums[c]>sums[best])best=c;
  }
  return best;
}
''']
    destination.write_text('\n'.join(lines),encoding='utf-8')
    return dict(model_id=model_id,trees=len(roots),nodes=len(nodes),leaves=len(leaves),
        node_table_bytes=16*len(nodes),leaf_table_bytes=32*len(leaves),roots_bytes=2*len(roots),
        feature_count=24,class_order=['NAM','NGOI','DUNG','DI_BO'],
        threshold_type='double',probability_type='double',heap_allocations_in_predict=0)

def run(root=ROOT):
    root=Path(root);folder=root/'models/HAR4_Export';folder.mkdir(parents=True,exist_ok=True)
    model=joblib.load(root/'outputs/har4/har4_model.joblib')['model']
    info=export_har(model,folder/'har4_model.h')
    for name in DESTINATIONS:
        d=root/'arduino'/name
        if not (d/(name+'.ino')).exists():raise FileNotFoundError('Thieu sketch moi: '+str(d))
        for file in ['rr_model.h','rr_config.h']:shutil.copyfile(root/'models/RR60_Export'/file,d/file)
        shutil.copyfile(folder/'har4_model.h',d/'har4_model.h')
        shutil.copyfile(folder/'model_wire.h',d/'model_wire.h')
    shutil.copyfile(folder/'model_wire.h',root/'arduino/ESP3_Buzzer_S_ML501/model_wire.h')
    info['rr_model_id']=json.loads((root/'outputs/evaluation.json').read_text())['model_id']
    info['har4_source_joblib_sha256']=hashlib.sha256((root/'outputs/har4/har4_model.joblib').read_bytes()).hexdigest()
    info['destinations']=DESTINATIONS
    (folder/'export.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(info,ensure_ascii=False,indent=2));return info

if __name__=='__main__':run()
