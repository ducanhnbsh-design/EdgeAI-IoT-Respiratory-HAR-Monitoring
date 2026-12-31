'use strict';
const $=id=>document.getElementById(id), colors=['#187d9f','#d48636','#228b70'];
const fmt=(v,n=1)=>Number.isFinite(v)?v.toFixed(n):'—';
const clock=v=>new Date(v).toLocaleTimeString('vi-VN',{hour12:false});
function plot(id,series,opt={}){
 const c=$(id),r=c.getBoundingClientRect(),ratio=window.devicePixelRatio||1;
 c.width=r.width*ratio;c.height=r.height*ratio;const g=c.getContext('2d');g.scale(ratio,ratio);
 const W=r.width,H=r.height,L=55,R=16,T=15,B=38,w=W-L-R,h=H-T-B;
 const pts=series.flatMap(s=>s.data).filter(p=>Number.isFinite(p[0])&&Number.isFinite(p[1]));
 g.font='11px Segoe UI';g.fillStyle='#748995';
 if(!pts.length){g.fillText('Chưa đủ dữ liệu để vẽ',L,H/2);return;}
 let xmin=opt.xmin??Math.min(...pts.map(p=>p[0])),xmax=opt.xmax??Math.max(...pts.map(p=>p[0]));
 let ymin=opt.ymin??Math.min(...pts.map(p=>p[1])),ymax=opt.ymax??Math.max(...pts.map(p=>p[1]));
 if(Number.isFinite(opt.limit)){ymin=Math.min(ymin,opt.limit);ymax=Math.max(ymax,opt.limit);}
 if(xmax===xmin)xmax=xmin+1;if(ymax===ymin){ymin-=1;ymax+=1;}
 if(opt.ymin===undefined){let pad=(ymax-ymin)*.12;ymin-=pad;ymax+=pad;}
 const X=x=>L+(x-xmin)/(xmax-xmin)*w,Y=y=>T+h-(y-ymin)/(ymax-ymin)*h;
 const ticks=opt.labels?opt.labels.length-1:4;
 for(let i=0;i<=ticks;i++){
  let y=T+i*h/ticks;g.strokeStyle='#e7edf0';g.beginPath();g.moveTo(L,y);g.lineTo(L+w,y);g.stroke();
  g.fillText(opt.labels?opt.labels[Math.round(ymax-i*(ymax-ymin)/ticks)]||'':(ymax-i*(ymax-ymin)/ticks).toFixed(1),3,y+4);
 }
 for(let i=0;i<=4;i++){
  let x=xmin+i*(xmax-xmin)/4;g.fillText(opt.time?clock(x):x.toFixed(1),X(x)-18,T+h+19);
 }
 if(Number.isFinite(opt.limit)){
  g.strokeStyle='#b55447';g.setLineDash([5,4]);g.beginPath();g.moveTo(L,Y(opt.limit));g.lineTo(L+w,Y(opt.limit));g.stroke();g.setLineDash([]);
 }
 series.forEach((s,i)=>{
  g.strokeStyle=s.color||colors[i%3];g.fillStyle=g.strokeStyle;g.lineWidth=1.6;g.beginPath();let prev=null;
  for(const p of s.data){
   if(!Number.isFinite(p[0])||!Number.isFinite(p[1])){prev=null;continue;}
   let x=X(p[0]),y=Y(p[1]);
   if(opt.bars){const bw=Math.max(2,w/(opt.barCount||12)*.8);g.fillRect(x-bw/2,y,bw,Y(0)-y);}
   else if(opt.scatter){g.moveTo(x+2.5,y);g.arc(x,y,2.5,0,Math.PI*2);}
   else if(opt.step&&prev&&(!opt.maxgap||p[0]-prev[0]<=opt.maxgap)){g.lineTo(x,Y(prev[1]));g.lineTo(x,y);}
   else if(!prev||opt.maxgap&&p[0]-prev[0]>opt.maxgap)g.moveTo(x,y);else g.lineTo(x,y);
   prev=p;
  }
  if(!opt.bars){opt.scatter?g.fill():g.stroke();}
 });
 if(opt.marks){g.fillStyle='#c06839';for(const p of opt.marks){if(Number.isFinite(p[1])){g.beginPath();g.arc(X(p[0]),Y(p[1]),3,0,Math.PI*2);g.fill();}}}
}
function histogram(id,vals){
 vals=vals.filter(Number.isFinite);if(!vals.length){plot(id,[]);return;}
 let lo=Math.floor(Math.min(...vals)),hi=Math.ceil(Math.max(...vals)),step=Math.max(1,(hi-lo)/10),counts=Array(11).fill(0);
 for(const v of vals)counts[Math.min(10,Math.floor((v-lo)/step))]++;
 plot(id,[{data:counts.map((v,i)=>[lo+i*step,v])}],{ymin:0,bars:true,barCount:11,xmin:lo-step,xmax:lo+11*step});
}
async function tick(){
 try{
  const [p,h,d]=await Promise.all(['/api/latest','/api/history','/api/status'].map(x=>fetch(x).then(r=>{if(!r.ok)throw Error(r.status);return r.json();})));
  if(!p.schema)return;
  const a=p.assessment;
  $('link').textContent=`${a?.datetime_local||p.generated_at} · MQTT ${d.mqtt_connected?'đã kết nối':'chưa kết nối'} · seq ${p.seq}`;
  $('banner').textContent=p.data_origin==='LIVE'?'Dữ liệu trực tiếp · Hệ thống nghiên cứu, chưa xác nhận lâm sàng.':'DỮ LIỆU MÔ PHỎNG / PHÁT LẠI · Không phải kết quả đo người bệnh.';
  $('banner').className='notice '+(p.data_origin==='LIVE'?'':'demo');
  $('rr').textContent=fmt(a?a.respiration.rate_bpm:p.respiration.rr_display_bpm)+' nhịp/phút';
  $('rrState').textContent=a?a.respiration.rate_status+' · '+a.respiration.assessment_state:p.respiration.rate_state;
  $('hr').textContent=fmt(a?a.heart_rate.rate_bpm:p.heart_rate.latest_bpm,0)+' bpm';
  $('hrState').textContent=a?a.heart_rate.rate_status+' · '+a.heart_rate.assessment_state:p.heart_rate.decode_status+' · '+p.heart_rate.rate_state;
  $('pose').textContent=a?.action||p.motion.action_rx;$('limit').textContent='Ngưỡng trên RR: '+fmt(a?a.respiration.high_limit_bpm:p.alert.active_rr_upper_limit_bpm);
  $('coverage').textContent=fmt(p.quality.wave_coverage_pct)+'%';
  $('ages').textContent=`Tuổi nhận RR ${fmt(p.sources.rr_receive_age_ms,0)} ms · HR ${fmt(p.sources.hr_receive_age_ms,0)} ms`;
  $('ai').textContent=p.ai_review.summary||'AI chưa sẵn sàng: '+p.ai_review.status;
  $('aiMeta').textContent=`${p.ai_review.model} · cửa sổ 5 phút ${p.ai_review.report_id??'đang thu thập'} · ${p.ai_review.analyzed_at??'chưa có nhận xét'} · ${p.ai_review.status}`;
  $('quality').textContent=p.quality.reasons.join(' · ');
  const rr=h.rr.map(x=>[x.t,x.valid?x.v:null]),hr=h.hr.map(x=>[x.t,x.valid?x.v:null]),wave=h.wave;
  const timeRange={xmin:Date.parse(p.window.start),xmax:Date.parse(p.window.end)};
  plot('rrChart',[{data:rr}],{...timeRange,time:true,maxgap:2500,limit:a?a.respiration.high_limit_bpm:p.alert.active_rr_upper_limit_bpm});
  plot('hrChart',[{data:hr}],{...timeRange,time:true,maxgap:20000});
  const peaks=new Set(p.respiration.csi_cycles.peak_source_ms||[]),source=p.charts.wave;
  // Đỉnh của dữ liệu delta hiện tại được đánh dấu; không chế thêm đỉnh cho mẫu thiếu.
  let marks=[];if(source?.source_ms)source.source_ms.forEach((s,i)=>{if(peaks.has(s))marks.push([Date.parse(source.timestamps[i]),source.csi_filtered[i]]);});
  plot('csiChart',[{data:wave.map(x=>[x.t,x.csi])}],{time:true,maxgap:150,marks});
  plot('accChart',['ax','ay','az'].map(k=>({data:wave.map(x=>[x.t,x[k]])})),{time:true,maxgap:150});
  const s=h.spectrum||{},f=s.frequency_bpm||[];
  plot('spectrumChart',[{data:f.map((x,i)=>[x,s.power[i]])}]);
  plot('phaseChart',[{data:f.map((x,i)=>[x,s.phase_rad?.[i]])}],{ymin:-Math.PI,ymax:Math.PI});
  $('specMeta').textContent=s.valid?`${s.power_unit} · đỉnh ${fmt(s.peak_bpm)} nhịp/phút · cửa sổ nguồn ${s.window_start_source_ms}…${s.window_end_source_ms} ms`:'Chưa có phổ hợp lệ';
  let periods=p.respiration.csi_cycles.candidate_periods_s||[];plot('cycleChart',[{data:periods.map((x,i)=>[i+1,x])}]);
  histogram('rrHist',rr.map(x=>x[1]));histogram('hrHist',hr.map(x=>x[1]));
  const poses=['NAM','NGOI','DUNG','DI_BO','DANG_NGA','NGA','CHUA_RO'];
  plot('poseChart',[{data:h.rr.map(x=>[x.t,poses.includes(x.pose)?poses.indexOf(x.pose):6])}],{...timeRange,time:true,ymin:0,ymax:6,labels:poses,maxgap:2500,step:true});
  let pairs=h.paired_windows||[];
  plot('scatterChart',[{data:pairs}],{scatter:true});
  $('events').textContent=p.events.slice(-8).map(x=>x.time+' · '+x.kind+' '+(x.reason||'')).join('\n')||'Chưa có sự kiện';
  $('diagnostics').textContent=`Bộ đệm đầu vào mất ${d.input_queue_drop} · Lưu trữ mất ${d.storage_queue_drop} · ${d.storage_error||'Lưu trữ đang hoạt động'}`;
 }catch(e){$('link').textContent='Chưa đọc được máy chủ cục bộ: '+e.message;$('banner').textContent='Mất kết nối bộ tổng hợp. Các đường lịch sử còn hiển thị không phải số đo đang cập nhật.';$('rr').textContent='—';$('hr').textContent='—';}
 finally{setTimeout(tick,1000);}
}
tick();
