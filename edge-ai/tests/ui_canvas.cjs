// Kiểm tra logic vẽ bằng canvas giả lập; không thay ảnh render trình duyệt.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const calls={},nodes={};
function node(id){
 if(nodes[id])return nodes[id];
 const list=calls[id]=[];
 const ctx=new Proxy({}, {get:(o,k)=>o[k]||((...args)=>list.push([k,...args])),set:(o,k,v)=>(o[k]=v,true)});
 return nodes[id]={textContent:'',className:'',width:600,height:250,getBoundingClientRect:()=>({width:600,height:250}),getContext:()=>ctx};
}
const sandbox={document:{getElementById:node},window:{devicePixelRatio:1},console,
 setTimeout:()=>{},fetch:async()=>({ok:true,json:async()=>({})})};
vm.createContext(sandbox);vm.runInContext(fs.readFileSync(process.argv[2],'utf8'),sandbox);
vm.runInContext("plot('labels',[{data:[[1,6],[2,6]]}],{ymin:0,ymax:6,labels:['NAM','NGOI','DUNG','DI_BO','DANG_NGA','NGA','CHUA_RO']});histogram('hist',[1,2,3,3]);plot('empty',[{data:[[1,null]]}]);plot('gap',[{data:[[0,1],[100,2],[1000,3]]}],{maxgap:150});",sandbox);
const texts=calls.labels.filter(x=>x[0]==='fillText').map(x=>x[1]);
for(const name of ['NAM','NGOI','DUNG','DI_BO','DANG_NGA','NGA','CHUA_RO'])assert(texts.includes(name));
assert(calls.hist.filter(x=>x[0]==='fillRect').length===11);
assert(calls.empty.some(x=>x[0]==='fillText'&&x[1].includes('Chưa đủ')));
assert(calls.gap.filter(x=>x[0]==='moveTo').length>=2);
console.log('CANVAS_LABELS_HISTOGRAM_NULL_GAPS_OK');
