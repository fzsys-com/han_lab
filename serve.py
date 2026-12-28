# -*- coding: utf-8 -*-
"""二十四史天象考据 WebUI 本地静态服务。

用法:
    python serve.py            # 默认 http://127.0.0.1:8765/
    python serve.py --port 9000
    python serve.py --open     # 启动后自动打开浏览器
"""
import argparse
import functools
import http.server
import os
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        '.js': 'text/javascript; charset=utf-8',
        '.html': 'text/html; charset=utf-8',
        '.csv': 'text/csv; charset=utf-8',
        '.json': 'application/json; charset=utf-8',
    }

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_GET(self):
        if self.path in ('/', '/index.htm'):
            self.path = '/index.html'
        return super().do_GET()

    def log_message(self, fmt, *args):  # 静默常规访问日志
        pass


def main():
    ap = argparse.ArgumentParser(description='二十四史天象考据 WebUI')
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--open', action='store_true', help='启动后自动打开浏览器')
    args = ap.parse_args()

    handler = functools.partial(Handler, directory=ROOT)
    httpd = http.server.ThreadingHTTPServer((args.host, args.port), handler)
    url = 'http://%s:%d/' % (args.host, args.port)
    print('二十四史天象考据 WebUI:', url)
    print('按 Ctrl+C 停止')
    if args.open:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\n已停止')


if __name__ == '__main__':
    main()
