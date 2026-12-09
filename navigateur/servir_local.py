"""Sert dist/ comme le ferait Vercel (mêmes en-têtes que vercel.json), pour essayer la version navigateur en local.

    sh navigateur/construire.sh && python3 navigateur/servir_local.py   →  http://127.0.0.1:8790
"""
import json
import os
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADERS = [(h['key'], h['value']) for rule in json.loads((ROOT / 'vercel.json').read_text(encoding='utf-8'))['headers'] for h in rule['headers']]


class Vercel(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, '.py': 'text/plain; charset=utf-8', '.js': 'text/javascript'}

    def end_headers(self):
        for k, v in HEADERS: self.send_header(k, v)
        super().end_headers()

    def log_message(self, *a): pass


if __name__ == '__main__':
    port = int(os.getenv('PORT', sys.argv[1] if len(sys.argv) > 1 else '8790'))
    print(f'Version navigateur : http://127.0.0.1:{port}')
    ThreadingHTTPServer(('127.0.0.1', port), partial(Vercel, directory=str(ROOT / 'dist'))).serve_forever()
