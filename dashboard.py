"""Loopback-only analysis dashboard. Uploaded CSVs are analyzed in memory."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from analysis import analyze, read_csv


class Handler(BaseHTTPRequestHandler):
    def send(self, status, data, content_type='application/json'):
        self.send_response(status)
        self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.end_headers();self.wfile.write(data)

    def do_GET(self):
        if self.path=='/':
            self.send(200,Path(__file__).with_name('dashboard.html').read_bytes(),'text/html; charset=utf-8')
        elif self.path=='/example':
            path=Path(__file__).parent/'outputs'/'mock-reference-check-trials.csv'
            if path.is_file():
                self.send(200,path.read_bytes(),'text/csv; charset=utf-8')
            else:
                self.send(404,b'{"error":"Run mock_data.py to generate the paired-state example first."}')
        else:
            self.send(404,b'{"error":"Not found"}')

    def do_POST(self):
        if self.path!='/analyze':
            return self.send(404,b'{}')
        try:
            # Avoid cross-origin submissions to the local analysis service.
            if self.headers.get('Origin') not in (None,f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'):
                raise ValueError('Cross-origin request blocked')
            size=int(self.headers.get('Content-Length','0'))
            if size<=0 or size>50_000_000:
                raise ValueError('Upload must be between 1 byte and 50 MB.')
            request=json.loads(self.rfile.read(size))
            result=analyze(read_csv(request['csv']), bool(request.get('include_reference')), not bool(request.get('ignore_attention')))
            self.send(200,json.dumps(result,allow_nan=False).encode())
        except (ValueError,KeyError,TypeError) as exc:
            self.send(400,json.dumps(dict(error=str(exc))).encode())


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8767);args=p.parse_args()
    print(f'Analysis dashboard: http://127.0.0.1:{args.port}',flush=True)
    ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
