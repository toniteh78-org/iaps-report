"""Umbrel: дава таблото и пази един шифрован файл за синхрона с телефона. Ключът никога не идва тук."""
import hashlib, hmac, json, os, re, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

WWW = os.environ.get('WWW_DIR', '/app/www')
DATA = os.environ.get('DATA_DIR', '/data')
MAX = 20 * 1024 * 1024
LOCK = threading.Lock()


def path(n):
    return os.path.join(DATA, n)


def load(n, d):
    try:
        with open(path(n), encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return d


def store(n, o):
    tmp = path(n + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(o, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path(n))


def backup():
    # последните 10 версии, за всеки случай
    if not os.path.exists(path('vault.json')):
        return
    for i in range(9, 0, -1):
        if os.path.exists(path('vault.bak%d' % i)):
            os.replace(path('vault.bak%d' % i), path('vault.bak%d' % (i + 1)))
    with open(path('vault.json'), 'rb') as a, open(path('vault.bak1'), 'wb') as b:
        b.write(a.read())


VERSION = b'2.72'  # същата като в umbrel-app.yml


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype='application/json'):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if not 0 < n <= MAX or self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
            raise ValueError
        o = json.loads(self.rfile.read(n))
        if not isinstance(o, dict):
            raise ValueError
        return o

    def allowed(self):
        want = load('token.json', {}).get('hash')
        got = hashlib.sha256((self.headers.get('X-Token') or '').encode()).hexdigest()
        return bool(want) and hmac.compare_digest(want, got)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ('/', '/index.html'):
            with open(os.path.join(WWW, 'index.html'), 'rb') as f:
                page = f.read()
            # надписът „Табло …“ показва версията на Umbrel приложението
            page = re.sub(rb'(<meta name="finance-version" content=")[^"]*', rb'\g<1>' + VERSION, page, count=1)
            page = page.replace(b'<head>', b'<head><script>window.FINANCE_UMBREL = 1;</script>', 1)
            # подредбата за голям екран е само за Umbrel: добавя се накрая, самото табло не се променя
            i = page.rfind(b'</body>')
            if i > 0 and os.path.exists(os.path.join(WWW, 'um.js')):
                with open(os.path.join(WWW, 'um.js'), 'rb') as f:
                    page = page[:i] + b'<script>' + f.read() + b'</script>' + page[i:]
            return self.send(200, page, 'text/html; charset=utf-8')
        if u.path == '/api/claim':
            return self.send(200, {'claimed': os.path.exists(path('token.json'))})
        if u.path == '/api/data':
            with LOCK:
                if not self.allowed():
                    return self.send(401, {'error': 'token'})
                v = load('vault.json', {'v': 0, 'blob': ''})
            if parse_qs(u.query).get('have') == [str(v['v'])]:
                return self.send(200, {'v': v['v'], 'same': True})
            return self.send(200, v)
        self.send(404, {'error': 'notfound'})

    def do_POST(self):
        # ново свързване — този адрес минава само през входа на Umbrel
        if self.path != '/api/claim':
            return self.send(404, {'error': 'notfound'})
        try:
            t = self.body().get('token', '')
            if not re.fullmatch('[0-9a-f]{32}', t):
                raise ValueError
        except ValueError:
            return self.send(400, {'error': 'bad'})
        with LOCK:
            backup()
            if os.path.exists(path('vault.json')):
                os.remove(path('vault.json'))
            store('token.json', {'hash': hashlib.sha256(t.encode()).hexdigest()})
        self.send(200, {'ok': True})

    def do_PUT(self):
        if self.path != '/api/data':
            return self.send(404, {'error': 'notfound'})
        with LOCK:
            if not self.allowed():
                return self.send(401, {'error': 'token'})
        try:
            o = self.body()
            blob, have = o['blob'], int(o['v'])
            if not isinstance(blob, str):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return self.send(400, {'error': 'bad'})
        with LOCK:
            if not self.allowed():
                return self.send(401, {'error': 'token'})
            cur = load('vault.json', {'v': 0})['v']
            if have != cur:
                return self.send(409, {'error': 'conflict', 'v': cur})
            backup()
            store('vault.json', {'v': cur + 1, 'blob': blob})
        self.send(200, {'v': cur + 1})


if __name__ == '__main__':
    os.makedirs(DATA, exist_ok=True)
    ThreadingHTTPServer(('0.0.0.0', int(os.environ.get('PORT', '80'))), H).serve_forever()
