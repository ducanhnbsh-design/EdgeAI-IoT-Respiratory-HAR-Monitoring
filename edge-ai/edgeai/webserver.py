"""Giao diện cục bộ, API chỉ đọc; không dùng CDN."""
import json
import threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from .codec import dumps

def start(engine,cfg,status):
    root=Path(__file__).resolve().parents[1]/'web'
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            route=self.path.split('?')[0]
            if route=='/api/latest':
                with engine.lock:obj=engine.latest.copy()
                body=dumps(obj).encode();mime='application/json; charset=utf-8'
            elif route=='/api/history':body=dumps(engine.history()).encode();mime='application/json; charset=utf-8'
            elif route=='/api/status':body=dumps(status()).encode();mime='application/json; charset=utf-8'
            elif route in ('/','/app.js','/style.css'):
                file=root/({'/':'index.html'}.get(route,route[1:]))
                body=file.read_bytes();mime='text/html; charset=utf-8' if route=='/' else 'text/javascript; charset=utf-8' if route.endswith('.js') else 'text/css; charset=utf-8'
            else:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    server=ThreadingHTTPServer((cfg['host'],cfg['port']),Handler)
    server.daemon_threads=True
    threading.Thread(target=server.serve_forever,daemon=True,name='web-local').start()
    return server
