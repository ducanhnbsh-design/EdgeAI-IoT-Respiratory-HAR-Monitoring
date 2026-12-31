"""Một lệnh chạy BLE + MQTT + phân tích + AI + lưu trữ + biểu đồ."""
import argparse
import asyncio
import json
import logging
import os
import queue
from pathlib import Path
import socket
import time
import uuid
from edgeai.config import load
from edgeai.codec import decode,dumps
from edgeai.engine import Engine
from edgeai.ble import Band
from edgeai.assessment import Assessor
from edgeai.review import ReviewCollector
from edgeai.review_ai import ReviewWorker
from edgeai.storage import Store
from edgeai.webserver import start as web_start

log=logging.getLogger('edgeAI')

async def run(args):
    start_wall=time.time()*1000
    cfg=load(args.config);origin='LIVE' if args.mode=='live' else 'SYNTHETIC' if args.mode=='demo' else 'REPLAY'
    if getattr(args,'mqtt_only',False):cfg['ble']['enabled']=False
    engine=Engine(cfg,origin);root=Path(cfg['_root'])/cfg['storage']['root']/args.mode
    root.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',handlers=[logging.StreamHandler(),logging.FileHandler(root/'run.log',encoding='utf-8')])
    # Khóa cục bộ giúp tránh hai bản cùng gửi edgeAI/BLE.
    guard=socket.socket();guard.bind(('127.0.0.1',18765));guard.listen(1)
    store=Store(root,cfg['storage']['queue_capacity']);store.start()
    assessor=Assessor(cfg);collector=ReviewCollector(cfg)
    ai=ReviewWorker(cfg['ai']);ai.start()
    loop=asyncio.get_running_loop();inbox=asyncio.Queue(maxsize=1024)
    counters=dict(input_queue_drop=0,publish_success=0,publish_drop=0,mqtt_connected=False,ble_state='CHUA_KHOI_DONG')
    mqttc=None;server=None;tasks=[];band=Band(cfg['ble'],'BLE_'+uuid.uuid4().hex)

    def enqueue(topic,p,ms,mono,retained=False):
        try:inbox.put_nowait((topic,p,ms,mono,retained))
        except asyncio.QueueFull:counters['input_queue_drop']+=1

    def send(topic,p):
        if mqttc is None or not mqttc.is_connected():counters['publish_drop']+=1;return False
        payload=dumps(p)
        if len(payload.encode())>cfg['mqtt']['max_payload_bytes']:counters['publish_drop']+=1;return False
        result=mqttc.publish(topic,payload,qos=0,retain=False)
        ok=int(result.rc)==0;counters['publish_success' if ok else 'publish_drop']+=1
        return ok

    def status():return dict(counters,storage_queue_drop=store.dropped,storage_error=store.error,
        ai_queue_replaced=ai.replaced,ai_result_dropped=ai.result_dropped,
        skipped_review_windows=collector.skipped_windows,data_origin=origin,output_hz=1/cfg['analysis']['publish_interval_s'])

    if cfg['web']['enabled']:
        server=web_start(engine,cfg['web'],status)
        log.info('Bieu do: http://%s:%d | %s',cfg['web']['host'],cfg['web']['port'],origin)

    async def consume():
        while True:
            topic,p,ms,mono,retained=await inbox.get()
            store.put('input',topic,ms,dict(retained=retained,payload=p))
            engine.ingest(topic,p,ms,mono,retained)

    async def ble_loop():
        try:from bleak import BleakScanner
        except ImportError:
            counters['ble_state']='THIEU_THU_VIEN_BLEAK';log.error('Chay setup_windows.bat truoc.');return
        def callback(device,adv):
            ms=int(time.time()*1000);mono=time.monotonic();packet=band.packet(device,adv,ms,mono)
            if packet:
                # Dùng tại chỗ kể cả mất MQTT; phản hồi MQTT của chính mình bị bỏ qua.
                loop.call_soon_threadsafe(accept_local_band,packet,ms,mono)
        def accept_local_band(packet,ms,mono):
            enqueue(cfg['mqtt']['hr_topic'],packet,ms,mono)
            send(cfg['mqtt']['hr_topic'],packet)
            counters['ble_state']='DA_NHAN_GOI'
        while True:
            try:
                async with BleakScanner(detection_callback=callback):
                    counters['ble_state']='DANG_QUET'
                    while True:await asyncio.sleep(1)
            except asyncio.CancelledError:raise
            except Exception as exc:
                counters['ble_state']='LOI_BLE';log.warning('BLE: %s; thu lai sau 5s',exc)
                await asyncio.sleep(5)

    try:
        if args.mode=='live':
            import paho.mqtt.client as mqtt
            mqttc=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,client_id='edgeAI-'+engine.session_id[:12],protocol=mqtt.MQTTv311)
            mqttc.max_queued_messages_set(8);mqttc.max_inflight_messages_set(4);mqttc.reconnect_delay_set(1,30)
            if cfg['mqtt']['username']:mqttc.username_pw_set(cfg['mqtt']['username'],os.environ.get(cfg['mqtt']['password_env'],''))
            def connected(client,userdata,flags,reason,properties):
                counters['mqtt_connected']=not reason.is_failure
                if not reason.is_failure:
                    client.subscribe([(cfg['mqtt']['rr_topic'],1),(cfg['mqtt']['hr_topic'],1)])
                    log.info('MQTT da ket noi; edgeRR + heart_rate/data -> edgeAI')
                else:log.error('MQTT bi tu choi: %s',reason)
            def disconnected(client,userdata,flags,reason,properties):counters['mqtt_connected']=False
            def message(client,userdata,msg):
                ms=int(time.time()*1000);mono=time.monotonic()
                if len(msg.payload)>cfg['mqtt']['max_payload_bytes']:
                    counters['input_queue_drop']+=1;return
                try:p=decode(msg.payload)
                except Exception as exc:
                    store.put('rejected',msg.topic,ms,dict(reason=str(exc),raw=msg.payload[:8192].decode('utf-8',errors='replace')));return
                if cfg['ble']['enabled'] and msg.topic==cfg['mqtt']['hr_topic'] and p.get('session_id')==band.session:return
                loop.call_soon_threadsafe(enqueue,msg.topic,p,ms,mono,msg.retain)
            mqttc.on_connect=connected;mqttc.on_disconnect=disconnected;mqttc.on_message=message
            mqttc.connect_async(cfg['mqtt']['host'],cfg['mqtt']['port'],60);mqttc.loop_start()
            tasks.append(asyncio.create_task(consume()))
            if cfg['ble']['enabled']:tasks.append(asyncio.create_task(ble_loop()))
        elif args.mode=='replay':
            if not args.input:raise ValueError('--input la JSONL dau vao, xem docs/HUONG_DAN.md')
            replay=[]
            for line in Path(args.input).read_text(encoding='utf-8-sig').splitlines():
                if line.strip():replay.append(decode(line))
            # Replay dùng mốc nguồn của tệp, không phát lại lên broker.
            first=int(replay[0]['received_ms']) if replay else int(time.time()*1000)
        start=time.monotonic();deadline=start;iteration=0
        while args.seconds<=0 or iteration<args.seconds:
            if args.mode=='demo':
                from edgeai.demo import packets
                base=int(start_wall);now=base+(iteration+1)*1000;mono=start+iteration
                for topic,p in packets(iteration,base,cfg['mqtt']['rr_topic'],cfg['mqtt']['hr_topic']):
                    if topic==cfg['mqtt']['rr_topic']:p['session']='DEMO_'+engine.session_id
                    else:p['session_id']='DEMO_'+engine.session_id
                    store.put('input',topic,now,dict(retained=False,payload=p));engine.ingest(topic,p,now,mono)
            elif args.mode=='replay':
                if iteration>=len(replay):break
                item=replay[iteration];now=int(item['received_ms']);mono=start+(now-first)/1000
                engine.ingest(item['topic'],item['payload'],now,mono,item.get('retained',False))
            else:now=int(time.time()*1000);mono=time.monotonic()
            snapshot=engine.snapshot(now,mono);snapshot['diagnostics'].update(status())
            assessment=assessor.build(snapshot,mono)
            due=collector.consume(assessment,mono)
            if due:
                store.put('review_base',cfg['mqtt']['output_topic'],now,due)
                ai.submit(due)
            while True:
                try:review=ai.ready.get_nowait()
                except queue.Empty:break
                store.put('review',cfg['mqtt']['output_topic'],now,review)
                engine.set_ai(dict(status=review['ai_review']['status'],method='LLM_5MIN',model=cfg['ai']['model'],
                    analyzed_at=review['timestamp'],summary=review['summary'],report_id=review['report_id']))
                if args.mode=='live':send(cfg['mqtt']['output_topic'],review)
                log.info('REVIEW %s | %s',review['report_id'],review['ai_review']['status'])
            engine.set_assessment(assessment)
            store.put('output',cfg['mqtt']['output_topic'],now,snapshot)
            store.put('assessment',cfg['mqtt']['output_topic'],now,assessment)
            if args.mode=='live':send(cfg['mqtt']['output_topic'],assessment)
            if iteration%5==0:
                log.info('%s seq=%d action=%s RR=%s/%s HR=%s/%s MQTT=%s review=300s',origin,snapshot['seq'],assessment['action'],
                    assessment['respiration']['rate_bpm'],assessment['respiration']['rate_status'],
                    assessment['heart_rate']['rate_bpm'],assessment['heart_rate']['rate_status'],counters['mqtt_connected'])
            if store.error:raise RuntimeError('Loi luu du lieu: '+store.error)
            iteration+=1;deadline+=cfg['analysis']['publish_interval_s']
            if not args.fast:
                await asyncio.sleep(max(0,deadline-time.monotonic()))
                if deadline<time.monotonic()-1:deadline=time.monotonic()
            else:
                # Replay/demo nhanh phải đợi đĩa, tránh mất bản ghi khi chạy dồn.
                while store.q.qsize()>store.q.maxsize//2:
                    if store.error:raise RuntimeError('Loi luu du lieu: '+store.error)
                    await asyncio.sleep(.005)
                await asyncio.sleep(0)
    finally:
        for task in tasks:task.cancel()
        if tasks:await asyncio.gather(*tasks,return_exceptions=True)
        ai.close()
        while True:
            try:review=ai.ready.get_nowait()
            except queue.Empty:break
            store.put('review',cfg['mqtt']['output_topic'],int(time.time()*1000),review)
            if args.mode=='live':send(cfg['mqtt']['output_topic'],review)
        if mqttc:mqttc.disconnect();mqttc.loop_stop()
        if server:server.shutdown();server.server_close()
        store.close();guard.close()
        if store.dropped:log.warning('Luu tru da mat %d ban ghi do hang doi day',store.dropped)
        if store.error:log.error('LOI LUU TRU: %s',store.error)
        if store.thread.is_alive() or not store.q.empty():log.error('Luu tru chua hoan tat: con %d ban ghi',store.q.qsize())
        log.info('Da dung; du lieu: %s',root)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description='edgeRR + Mi Band -> edgeAI 1Hz')
    parser.add_argument('--config');parser.add_argument('--mode',choices=['live','demo','replay'],default='live')
    parser.add_argument('--seconds',type=int,default=0);parser.add_argument('--fast',action='store_true');parser.add_argument('--input')
    parser.add_argument('--mqtt-only',action='store_true',help='Chỉ nhận hai topic MQTT; không thu BLE tại máy này')
    args=parser.parse_args()
    if args.fast and args.mode=='live':parser.error('--fast chi danh cho demo/replay')
    start_wall=time.time()*1000
    try:asyncio.run(run(args))
    except KeyboardInterrupt:print('\nDa dung.')
    except Exception as exc:raise SystemExit('KHONG KHOI DONG/CHAY DUOC: '+str(exc))
