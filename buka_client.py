"""Membuka client lokal dan login otomatis memakai konfigurasi .env."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import time
import webbrowser
from konfigurasi import baca_konfigurasi
from iot_simulator import KoneksiFirebase


class PelayanClient(BaseHTTPRequestHandler):
    def kirim(self, kode, isi, jenis='application/json; charset=utf-8'):
        data = isi if isinstance(isi, bytes) else json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header('Content-Type', jenis)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(data)

    def host_valid(self):
        return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

    def do_GET(self):
        if not self.host_valid():
            self.kirim(403, {'error': 'Host tidak diizinkan'})
        elif self.path in ('/', '/plate-3p.html'):
            berkas = Path(__file__).resolve().with_name('plate-3p.html')
            self.kirim(200, berkas.read_bytes(), 'text/html; charset=utf-8')
        else:
            self.kirim(404, {'error': 'Tidak ditemukan'})

    def do_POST(self):
        asal = f'http://127.0.0.1:{self.server.server_port}'
        if not self.host_valid() or self.headers.get('Origin') != asal or self.headers.get('X-Plate-Client') != '1':
            self.kirim(403, {'error': 'Permintaan harus berasal dari client lokal'})
            return
        if self.path != '/api/sesi':
            self.kirim(404, {'error': 'Tidak ditemukan'})
            return
        konfigurasi = baca_konfigurasi()
        if not all(konfigurasi.get(nama) for nama in ('alamat', 'kunci', 'email', 'sandi')):
            self.kirim(409, {'error': 'Lengkapi .env lalu muat ulang halaman, atau gunakan gear untuk login manual.'})
            return
        try:
            koneksi = KoneksiFirebase(**konfigurasi)
            self.kirim(200, {
                'alamat': koneksi.alamat, 'kunci': koneksi.kunci,
                'email': konfigurasi['email'], 'uid': koneksi.uid,
                'idToken': koneksi.token, 'refreshToken': koneksi.token_pembaruan,
                'expiresIn': max(0, int(koneksi.kedaluwarsa - time.monotonic()))
            })
        except Exception as galat:
            self.kirim(502, {'error': str(galat)})

if __name__ == '__main__':
    pelayan = ThreadingHTTPServer(('127.0.0.1', 0), PelayanClient)
    alamat = f'http://127.0.0.1:{pelayan.server_port}/plate-3p.html'
    print(f'Client Plate 3P: {alamat}\nKonfigurasi otomatis dari .env.\nTekan Ctrl+C untuk menutup server.')
    webbrowser.open(alamat)
    try:
        pelayan.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        pelayan.server_close()
