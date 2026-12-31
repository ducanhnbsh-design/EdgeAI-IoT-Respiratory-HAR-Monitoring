"""Xuất cây sklearn thành C++ độc lập, giữ nguyên ngưỡng chia nhánh."""
import json,hashlib
import numpy as np
from .residual import SpectralResidualForest,spectral_base

def export_model(model,feature_names,header_path):
    nodes=[];roots=[]
    for estimator in model.estimators_:
        tree=estimator.tree_;offset=len(nodes);roots.append(offset)
        for i in range(tree.node_count):
            leaf=tree.children_left[i]<0
            nodes.append({'left':-1 if leaf else int(offset+tree.children_left[i]),
             'right':-1 if leaf else int(offset+tree.children_right[i]),'feature':int(tree.feature[i]),
             'threshold':float(tree.threshold[i]),'value':float(tree.value[i,0,0])})
    if len(nodes)>32767: raise ValueError('Mo hinh vuot mien int16 cua exporter ESP32')
    data={'schema':'rr60_v1','window_seconds':60,'algorithm':type(model).__name__,
          'features':feature_names,'roots':roots,'nodes':nodes}
    data['prediction_transform']='spectral_residual' if isinstance(model,SpectralResidualForest) else 'direct'
    identity=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:16];data['model_id']=identity
    text=['#pragma once','#include <stdint.h>','#include <math.h>',f'static const char RR_MODEL_ID[]="{identity}";',
     f'static const char RR_MODEL_ALGORITHM[]="{type(model).__name__}";',
     'static constexpr int RR_MODEL_WINDOW_SECONDS=60;',
     'static constexpr int RR_FEATURE_COUNT=36;','struct RRNode { int16_t left,right; int8_t feature; double threshold,value; };',
     'static const uint16_t RR_ROOTS[]={'+','.join(map(str,roots))+'};','static const RRNode RR_NODES[]={']
    for n in nodes: text.append('{%d,%d,%d,%.17g,%.17g},'%(n['left'],n['right'],n['feature'],n['threshold'],n['value']))
    text+=['};','static double rrBase(const float *x) { double v[6];int n=0;for(int c=0;c<6;++c)if(x[30+c]>.5f && isfinite(x[4*c])){double a=x[4*c];int j=n;while(j>0 && v[j-1]>a){v[j]=v[j-1];--j;}v[j]=a;++n;}return n?(n%2?v[n/2]:(v[n/2-1]+v[n/2])/2):23.;}','static float rrPredict(const float *x) {',
     '  for(int k=0;k<RR_FEATURE_COUNT;++k)if(!isfinite(x[k]))return NAN;',
     '  double sum=0;','  for(uint16_t root:RR_ROOTS){','    const RRNode *node=&RR_NODES[root];',
     '    while(node->left>=0)node=&RR_NODES[x[node->feature]<=node->threshold?node->left:node->right];',
     '    sum+=node->value;','  }','  return (float)(sum/(sizeof(RR_ROOTS)/sizeof(RR_ROOTS[0]))'+('+rrBase(x)' if isinstance(model,SpectralResidualForest) else '')+');','}']
    header_path.write_text('\n'.join(text)+'\n',encoding='utf-8');return data

def predict_exported(model,X):
    answers=[]
    for x in np.asarray(X,np.float32):
        values=[]
        for root in model['roots']:
            n=model['nodes'][root]
            while n['left']>=0: n=model['nodes'][n['left'] if float(x[n['feature']])<=n['threshold'] else n['right']]
            values.append(n['value'])
        answers.append(sum(values)/len(values))
    result=np.asarray(answers)
    return result+spectral_base(X) if model.get('prediction_transform')=='spectral_residual' else result
