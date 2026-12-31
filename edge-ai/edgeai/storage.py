"""Lưu nền SQLite và JSONL; callback không chờ đĩa."""
import json
import queue
import sqlite3
import threading
from pathlib import Path
from .codec import dumps

class Store:
    def __init__(self,root,capacity=1024):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
        self.q=queue.Queue(maxsize=capacity);self.stop=threading.Event();self.dropped=0;self.error=None
        self.thread=threading.Thread(target=self.run,name='data-writer',daemon=True)
    def start(self):self.thread.start()
    def put(self,kind,topic,ms,payload):
        try:self.q.put_nowait((kind,topic,ms,payload));return True
        except queue.Full:self.dropped+=1;return False
    def run(self):
        db=None;out=None;chart=None
        try:
            db=sqlite3.connect(self.root/'edgeai.sqlite3');db.execute('PRAGMA journal_mode=WAL')
            db.execute('CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY,kind TEXT,topic TEXT,received_ms INTEGER,payload TEXT)')
            out=(self.root/'edgeAI.jsonl').open('a',encoding='utf-8')
            chart=(self.root/'chart_snapshots.jsonl').open('a',encoding='utf-8')
            while not self.stop.is_set() or not self.q.empty():
                try:kind,topic,ms,payload=self.q.get(timeout=.2)
                except queue.Empty:continue
                text=dumps(payload);db.execute('INSERT INTO records(kind,topic,received_ms,payload) VALUES(?,?,?,?)',(kind,topic,ms,text))
                if kind=='output':chart.write(text+'\n');chart.flush()
                if kind in ('assessment','review'):out.write(text+'\n');out.flush()
                db.commit()
        except Exception as exc:self.error=str(exc)
        finally:
            if out:out.close()
            if chart:chart.close()
            if db:db.close()
    def close(self):
        self.stop.set();self.thread.join(timeout=10)
        if self.thread.is_alive() or not self.q.empty():
            raise RuntimeError('Chưa lưu hết dữ liệu; kiểm tra đĩa và nhật ký trước khi đóng.')
        if self.error:raise RuntimeError('Lỗi lưu dữ liệu: '+self.error)
