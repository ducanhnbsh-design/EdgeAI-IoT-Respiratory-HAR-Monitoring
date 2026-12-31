"""Xuất CSV + PNG/SVG từ đúng các mẫu đã lưu; không tạo tham chiếu giả."""
import argparse
import csv
import json
from contextlib import closing
from pathlib import Path
import sqlite3
from datetime import datetime,timezone,timedelta
import math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from edgeai.config import ROOT

def read_records(source):
    """Đọc hết bản ghi rồi đóng SQLite, kể cả khi JSON hoặc truy vấn bị lỗi."""
    source=Path(source)
    if source.suffix=='.sqlite3':
        # as_uri handles Windows drives, spaces and literal # in folder names.
        with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            return [json.loads(row[0]) for row in db.execute("SELECT payload FROM records WHERE kind='output' ORDER BY id")]
    return [json.loads(x) for x in source.read_text(encoding='utf-8-sig').splitlines() if x.strip()]

def export(source,out):
    source=Path(source);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    records=read_records(source)
    if not records:raise ValueError('Chưa có bản kết quả để xuất')
    rr=[];hr=[];wave=[];spec=[];summaries=[];events={};seen={'rr':set(),'hr':set(),'wave':set()}
    for p in records:
        for e in p['events']:events[(p['hub_session'],e['id'])]=e
        source_session=p['sources']['rx_session'];hs=p['sources']['hr_session']
        summaries.append(dict(time=p['generated_at'],origin=p['data_origin'],rr=p['respiration']['rr_display_bpm'],
            hr=p['heart_rate']['latest_bpm'],pose=p['motion']['action_rx'],rr_new=p['data_updated']['respiration'],hr_new=p['data_updated']['heart_rate'],
            wave_coverage_pct=p['quality']['wave_coverage_pct'],rx_csi_pct=p['quality']['rx_csi_pct'],
            rr_age_ms=p['sources']['rr_receive_age_ms'],hr_age_ms=p['sources']['hr_receive_age_ms']))
        c=p['charts']
        for i,t in enumerate(c['rr']['timestamps']):
            key=(source_session,t)
            if key in seen['rr']:continue
            seen['rr'].add(key);rr.append(dict(time=t,session=source_session,raw=c['rr']['raw_bpm'][i],display=c['rr']['display_bpm'][i],valid=c['rr']['valid'][i],pose=p['motion']['action_rx']))
        for i,t in enumerate(c['hr']['timestamps']):
            key=(hs,t)
            if key in seen['hr']:continue
            seen['hr'].add(key);hr.append(dict(time=t,session=hs,bpm=c['hr']['bpm'][i],valid=c['hr']['valid'][i]))
        w=c['wave']
        for i,t in enumerate(w['timestamps']):
            key=(source_session,w['source_ms'][i])
            if key in seen['wave']:continue
            seen['wave'].add(key);wave.append(dict(time=t,session=source_session,source_ms=w['source_ms'][i],dt_ms=w['dt_ms'],
                csi=w['csi_filtered'][i],ax=w['ax_g'][i],ay=w['ay_g'][i],az=w['az_g'][i],valid=w['valid'][i]))
        if c['spectrum'] is not None:spec.append(c['spectrum'])
    for name,rows in [('rr',rr),('hr',hr),('wave',wave),('summary',summaries),('events',list(events.values()))]:
        keys=list(dict.fromkeys(k for row in rows for k in row))
        with (out/(name+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
            if keys:
                writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader();writer.writerows(rows)
    (out/'spectrum.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,
        'axes.titleweight':'bold','axes.labelcolor':'#23404e','text.color':'#23404e','axes.edgecolor':'#aabcc5',
        'grid.color':'#dce5e9','grid.linestyle':':','figure.facecolor':'white','savefig.facecolor':'white'})
    origin=records[-1]['data_origin'];origin_label='DỮ LIỆU MÔ PHỎNG' if origin=='SYNTHETIC' else 'PHÁT LẠI DỮ LIỆU' if origin=='REPLAY' else 'DỮ LIỆU THU NHẬN'
    def save(fig,name):
        fig.text(.99,.01,origin_label,ha='right',fontsize=9,color='#8c6650')
        fig.savefig(out/(name+'.png'),dpi=180,bbox_inches='tight');fig.savefig(out/(name+'.svg'),bbox_inches='tight');plt.close(fig)
    def axis(ax,title,ylabel):
        ax.set(title=title,ylabel=ylabel);ax.grid(alpha=.7);ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M:%S',tz=timezone(timedelta(hours=7))))
        ax.set_xlabel('Giờ Việt Nam, UTC+07 (ước tính với RX)')
    def series(rows,key,valid=True,maxgap=None):
        ts=[];values=[];prev=None;session=None
        for r in rows:
            t=datetime.fromisoformat(r['time']);sec=t.timestamp()
            if prev is not None and (r['session']!=session or maxgap and sec-prev>maxgap):ts.append(t);values.append(np.nan)
            ts.append(t);values.append(r[key] if r[key] is not None and (not valid or r.get('valid',True)) else np.nan)
            prev=sec;session=r['session']
        return ts,values
    fig,axes=plt.subplots(2,1,figsize=(12,7),layout='constrained',sharex=True)
    for ax,rows,key,title,unit,color,gap in [(axes[0],rr,'display','Nhịp thở do RX ước lượng','Nhịp/phút','#167da2',2.5),(axes[1],hr,'bpm','Nhịp tim nhận từ Mi Band','Lần/phút','#228c75',20)]:
        t,v=series(rows,key,maxgap=gap);ax.plot(t,v,color=color,lw=1.5,marker='.',ms=3);axis(ax,title,unit)
    save(fig,'Nhip_tho_va_nhip_tim_theo_thoi_gian')
    if wave:
        # Chỉ vẽ cửa sổ cuối của cùng một phiên; không giấu mất mẫu bên trong.
        session=wave[-1]['session'];end=datetime.fromisoformat(wave[-1]['time']).timestamp()
        window=[r for r in wave if r['session']==session and datetime.fromisoformat(r['time']).timestamp()>=end-60]
        fig,ax=plt.subplots(figsize=(12,4),layout='constrained');t,v=series(window,'csi',maxgap=.15);ax.plot(t,v,color='#167da2',lw=1.5)
        cycles=records[-1]['respiration']['csi_cycles'];lookup={r['source_ms']:r for r in window if r['valid'] and r['csi'] is not None}
        turning=[]
        for field,marker,color,label in [('peak_source_ms','^','#c56f32','Đỉnh CSI ứng viên'),('trough_source_ms','v','#267e74','Đáy CSI ứng viên')]:
            chosen=[lookup[s] for s in cycles.get(field,[]) if s in lookup]
            if chosen:ax.scatter([datetime.fromisoformat(r['time']) for r in chosen],[r['csi'] for r in chosen],marker=marker,color=color,s=30,label=label,zorder=3)
            turning.extend((datetime.fromisoformat(r['time']),r['csi']) for r in chosen)
        turning.sort();used=set()
        for (ta,va),(tb,vb) in zip(turning[:-1],turning[1:]):
            between=[r for r in window if ta<=datetime.fromisoformat(r['time'])<=tb]
            contiguous=all(r['valid'] for r in between) and all((datetime.fromisoformat(b['time'])-datetime.fromisoformat(a['time'])).total_seconds()<=.15 for a,b in zip(between[:-1],between[1:]))
            if not contiguous:continue
            label='CSI tăng' if vb>va else 'CSI giảm';ax.axvspan(ta,tb,color='#239d8b' if vb>va else '#e4a149',alpha=.08,label=label if label not in used else None);used.add(label)
        if turning:ax.legend(loc='upper left',bbox_to_anchor=(1.005,1),fontsize=9)
        axis(ax,'Dao động CSI, đỉnh–đáy và các đoạn tăng/giảm','Biên độ tương đối');save(fig,'Dang_song_CSI_va_khoang_mat_mau')
        periods=cycles.get('candidate_periods_s',[])
        if periods:
            fig,ax=plt.subplots(figsize=(10,4),layout='constrained');ax.plot(range(1,len(periods)+1),periods,'o-',color='#267e74',ms=4)
            ax.set(title='Khoảng chu kỳ CSI ứng viên',xlabel='Chỉ số khoảng chu kỳ',ylabel='Giây');ax.grid(alpha=.7);save(fig,'Khoang_chu_ky_CSI_ung_vien')
        fig,ax=plt.subplots(figsize=(12,4),layout='constrained')
        for key,color in [('ax','#167da2'),('ay','#cd8842'),('az','#228c75')]:
            t,v=series(window,key,valid=False,maxgap=.15);ax.plot(t,v,label=key.upper(),lw=1.3,color=color)
        axis(ax,'Gia tốc ba trục','g');ax.legend(ncol=3);save(fig,'Gia_toc_ba_truc')
    valid_spec=[s for s in spec if s.get('valid')]
    if valid_spec:
        s=valid_spec[-1];fig,axes=plt.subplots(2,1,figsize=(11,7),layout='constrained',sharex=True)
        axes[0].plot(s['frequency_bpm'],s['power'],color='#167da2');axes[0].set(title='Phổ công suất CSI',ylabel=s['power_unit']);axes[0].grid(alpha=.7)
        phase=[np.nan if x is None else x for x in s['phase_rad']]
        if len(phase)==len(s['frequency_bpm']) and np.isfinite(phase).any():
            # Ngắt nét tại biên ±pi; không nối bước nhảy pha quấn thành xu hướng.
            px=[];py=[]
            for x,y in zip(s['frequency_bpm'],phase):
                if py and np.isfinite(y) and np.isfinite(py[-1]) and abs(y-py[-1])>np.pi:
                    px.append(x);py.append(np.nan)
                px.append(x);py.append(y)
            axes[1].plot(px,py,'.-',color='#228c75',ms=3)
        else:axes[1].text(.5,.5,'Nguồn chưa cung cấp pha hợp lệ',transform=axes[1].transAxes,ha='center',color='#748995')
        axes[1].set(title='Pha phổ CSI, tham chiếu mẫu đầu',ylabel='Radian',xlabel='Tần số quy đổi (nhịp/phút)');axes[1].grid(alpha=.7)
        save(fig,'Pho_cong_suat_va_pha_CSI')
        if len(valid_spec)>=2 and all(s['frequency_bpm']==valid_spec[0]['frequency_bpm'] for s in valid_spec):
            ss=valid_spec[-60:];f=np.asarray(ss[0]['frequency_bpm']);times=np.array([s['window_end_source_ms'] for s in ss],float)/1000
            # Dùng tọa độ thực, không coi phổ nhận không đều là đều theo chỉ số.
            if np.all(np.diff(times)>0):
                fig,ax=plt.subplots(figsize=(11,5),layout='constrained');z=np.array([[np.nan if v is None else v for v in s['power']] for s in ss]).T
                art=ax.pcolormesh(times,f,z,shading='nearest',cmap='viridis');fig.colorbar(art,ax=ax,label=ss[0]['power_unit'])
                ax.set(title='Diễn biến phổ CSI theo thời gian',xlabel='Thời gian nguồn RX (giây)',ylabel='Nhịp/phút');save(fig,'Ban_do_thoi_gian_tan_so_CSI')
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout='constrained')
    for ax,rows,key,title,color in [(axes[0],rr,'display','Phân bố RR nhận được','#167da2'),(axes[1],hr,'bpm','Phân bố HR nhận được','#228c75')]:
        values=[r[key] for r in rows if r['valid'] and r[key] is not None]
        if values:ax.hist(values,bins='auto',color=color,edgecolor='white')
        ax.set(title=title,xlabel='Nhịp/phút',ylabel='Số giá trị nhận được');ax.grid(axis='y',alpha=.7)
    save(fig,'Phan_bo_HR_va_RR')
    (out/'THONG_TIN.json').write_text(json.dumps(dict(origin=origin,output_records=len(records),rr_samples=len(rr),hr_samples=len(hr),wave_samples=len(wave),
        note='Không có tham chiếu độc lập trong nguồn này: không tính MAE/Bland–Altman/độ chính xác chẩn đoán.'),ensure_ascii=False,indent=2),encoding='utf-8')
    return dict(output=str(out.resolve()),records=len(records),wave_samples=len(wave))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',default=str(ROOT/'data/live/edgeai.sqlite3'));p.add_argument('--output',default=str(ROOT/'exports'))
    a=p.parse_args();print(json.dumps(export(a.source,a.output),ensure_ascii=False))
