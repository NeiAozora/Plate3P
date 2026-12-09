"""IoT Simulator Plate 3P. Jalankan: python iot_simulator.py"""

import json
import math
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from konfigurasi import baca_konfigurasi

URL_DATABASE = 'https://plate-3p-default-rtdb.asia-southeast1.firebasedatabase.app'
INTERVAL_HEARTBEAT = 2
BATAS_MATI = 5


def permintaan(url, metode='GET', data=None, formulir=False):
    isi = None if data is None else (
        urlencode(data).encode() if formulir else json.dumps(data).encode()
    )
    jenis = 'application/x-www-form-urlencoded' if formulir else 'application/json'
    permintaan_http = Request(url, data=isi, method=metode, headers={'Content-Type': jenis})
    try:
        with urlopen(permintaan_http, timeout=4) as jawaban:
            return json.load(jawaban)
    except HTTPError as galat:
        try:
            rincian = json.loads(galat.read())['error']
            pesan = rincian.get('message', 'Akses database ditolak') if isinstance(rincian, dict) else rincian
        except (ValueError, KeyError):
            pesan = 'Permintaan ditolak'
        raise RuntimeError(f'Firebase {galat.code}: {pesan}') from None
    except (URLError, TimeoutError, OSError):
        raise RuntimeError('Koneksi gagal atau melewati batas waktu. Periksa internet.') from None


class KoneksiFirebase:
    def __init__(self, alamat, kunci, email, sandi):
        bagian = urlparse(alamat)
        if bagian.scheme != 'https' or not bagian.hostname or not bagian.hostname.endswith(('.firebaseio.com', '.firebasedatabase.app')):
            raise ValueError('Gunakan URL HTTPS Realtime Database Firebase.')
        self.alamat = f'https://{bagian.hostname}'
        self.kunci = kunci
        self.kunci_token = threading.Lock()
        hasil = permintaan(
            f'https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?{urlencode({"key": kunci})}',
            'POST', {'email': email, 'password': sandi, 'returnSecureToken': True}
        )
        self.uid = hasil['localId']
        self.token = hasil['idToken']
        self.token_pembaruan = hasil['refreshToken']
        self.kedaluwarsa = time.monotonic() + int(hasil['expiresIn'])

    def ambil_token(self):
        with self.kunci_token:
            if time.monotonic() >= self.kedaluwarsa - 60:
                hasil = permintaan(
                    f'https://securetoken.googleapis.com/v1/token?{urlencode({"key": self.kunci})}',
                    'POST', {'grant_type': 'refresh_token', 'refresh_token': self.token_pembaruan}, True
                )
                self.token = hasil['id_token']
                self.token_pembaruan = hasil['refresh_token']
                self.kedaluwarsa = time.monotonic() + int(hasil['expires_in'])
            return self.token

    def tulis(self, jalur, data, metode='PUT'):
        alamat = f'{self.alamat}/perangkat/{self.uid}/{jalur}.json?{urlencode({"auth": self.ambil_token()})}'
        return permintaan(alamat, metode, data)


class Simulator:
    def __init__(self, jendela):
        self.jendela = jendela
        self.antrian = queue.Queue()
        self.berhenti = threading.Event()
        self.koneksi = None
        self.generasi = 0
        self.sedang_mengirim = False
        jendela.title('IoT Simulator · Plate 3P')
        jendela.geometry('540x750')
        jendela.minsize(480, 710)
        bingkai = ttk.Frame(jendela, padding=24)
        bingkai.pack(fill='both', expand=True)
        ttk.Label(bingkai, text='IoT Simulator', font=('Segoe UI', 20, 'bold')).pack(anchor='w')
        ttk.Label(bingkai, text='Plate 3P · Heartbeat 2 detik · Offline setelah >5 detik').pack(anchor='w', pady=(4, 18))
        self.kolom = {}
        konfigurasi = baca_konfigurasi()
        for nama, label, awal in [
            ('alamat', 'URL Realtime Database', URL_DATABASE),
            ('kunci', 'Web API Key', ''),
            ('email', 'Email akun perangkat', ''),
            ('sandi', 'Password akun perangkat', '')
        ]:
            ttk.Label(bingkai, text=label).pack(anchor='w', pady=(5, 3))
            nilai = tk.StringVar(value=konfigurasi.get(nama) or awal)
            ttk.Entry(bingkai, textvariable=nilai, show='*' if nama == 'sandi' else '').pack(fill='x')
            self.kolom[nama] = nilai
        kendali = ttk.Frame(bingkai)
        kendali.pack(fill='x', pady=18)
        self.tombol_mulai = ttk.Button(kendali, text='Mulai heartbeat', command=self.mulai)
        self.tombol_mulai.pack(side='left')
        self.tombol_henti = ttk.Button(kendali, text='Hentikan heartbeat', command=self.hentikan, state='disabled')
        self.tombol_henti.pack(side='left', padx=8)
        nutrisi = ttk.Frame(bingkai)
        nutrisi.pack(fill='x')
        self.nutrisi = {}
        self.nutrisi_kkal = {}
        for indeks, label in enumerate(['Nutrisi', 'Gram', 'kkal']):
            nutrisi.columnconfigure(indeks, weight=1)
            ttk.Label(nutrisi, text=label).grid(row=0, column=indeks, sticky='w', pady=(0, 5))
        for indeks, (nama, awal) in enumerate([('Protein', 18), ('Serat', 6), ('Karbohidrat', 44)], start=1):
            ttk.Label(nutrisi, text=nama).grid(row=indeks, column=0, sticky='w', pady=3)
            nilai = tk.StringVar(value=str(awal))
            energi = tk.StringVar(value=str(awal))
            ttk.Spinbox(nutrisi, from_=0, to=1000, increment=0.5, textvariable=nilai, width=11).grid(row=indeks, column=1, sticky='ew', padx=(0, 8))
            ttk.Spinbox(nutrisi, from_=0, to=10000, increment=1, textvariable=energi, width=11).grid(row=indeks, column=2, sticky='ew')
            self.nutrisi[nama.lower()] = nilai
            self.nutrisi_kkal[f'{nama.lower()}_kkal'] = energi
        total = ttk.Frame(bingkai)
        total.pack(fill='x', pady=(12, 0))
        self.kkal = tk.StringVar(value='320')
        self.gram_total = tk.StringVar(value='123')
        for indeks, (label, nilai) in enumerate([('Total energi (kkal)', self.kkal), ('Berat total (gram)', self.gram_total)]):
            total.columnconfigure(indeks, weight=1)
            ttk.Label(total, text=label).grid(row=0, column=indeks, sticky='w')
            ttk.Spinbox(total, from_=0, to=10000, increment=1, textvariable=nilai).grid(row=1, column=indeks, sticky='ew', padx=(0, 8))
        self.tombol_kirim = ttk.Button(bingkai, text='Kirim satu hasil pengukuran', command=self.kirim, state='disabled')
        self.tombol_kirim.pack(fill='x', pady=16)
        self.status = tk.StringVar(value='Konfigurasi dimuat dari .env. Klik Mulai heartbeat.')
        ttk.Label(bingkai, textvariable=self.status, wraplength=440).pack(anchor='w')
        ttk.Label(bingkai, text='Konfigurasi dibaca dari .env; perubahan di kolom tidak ditulis ke file.', wraplength=440).pack(anchor='w', pady=(12, 0))
        jendela.protocol('WM_DELETE_WINDOW', self.tutup)
        jendela.after(100, self.baca_antrian)

    def mulai(self):
        nilai = {nama: kolom.get().strip() if nama != 'sandi' else kolom.get() for nama, kolom in self.kolom.items()}
        if not all(nilai.values()):
            self.status.set('Lengkapi URL, Web API Key, email, dan password.')
            return
        self.generasi += 1
        generasi = self.generasi
        self.berhenti = threading.Event()
        self.tombol_mulai.configure(state='disabled')
        self.tombol_henti.configure(state='normal')
        self.status.set('Menghubungkan ke Firebase…')
        threading.Thread(target=self.heartbeat, args=(nilai, self.berhenti, generasi), daemon=True).start()

    def heartbeat(self, nilai, berhenti, generasi):
        try:
            koneksi = KoneksiFirebase(**nilai)
        except Exception as galat:
            self.antrian.put((generasi, 'gagal', str(galat)))
            return
        if berhenti.is_set():
            return
        self.antrian.put((generasi, 'terhubung', koneksi))
        tenggat = time.monotonic()
        while not berhenti.is_set():
            try:
                koneksi.tulis('status', {'heartbeat': {'.sv': 'timestamp'}}, 'PATCH')
                self.antrian.put((generasi, 'pesan', f'Heartbeat terkirim · {time.strftime("%H:%M:%S")}'))
            except Exception as galat:
                self.antrian.put((generasi, 'pesan', f'{galat} Client akan offline jika heartbeat >5 detik.'))
            tenggat = max(tenggat + INTERVAL_HEARTBEAT, time.monotonic())
            berhenti.wait(max(0, tenggat - time.monotonic()))

    def hentikan(self):
        self.berhenti.set()
        self.generasi += 1
        self.koneksi = None
        self.sedang_mengirim = False
        self.tombol_mulai.configure(state='normal')
        self.tombol_henti.configure(state='disabled')
        self.tombol_kirim.configure(state='disabled')
        self.status.set('Heartbeat dihentikan. Client menjadi offline setelah heartbeat terakhir >5 detik.')

    def kirim(self):
        if not self.koneksi or self.sedang_mengirim:
            return
        try:
            data = {nama: float(kolom.get()) for nama, kolom in self.nutrisi.items()}
            if any(not math.isfinite(nilai) or nilai < 0 or nilai > 1000 for nilai in data.values()):
                raise ValueError()
            data['kkal'] = float(self.kkal.get())
            data['gram_total'] = float(self.gram_total.get())
            data.update({nama: float(kolom.get()) for nama, kolom in self.nutrisi_kkal.items()})
            tambahan = ['kkal', 'gram_total', *self.nutrisi_kkal]
            if any(not math.isfinite(data[nama]) or not 0 <= data[nama] <= 10000 for nama in tambahan):
                raise ValueError()
        except ValueError:
            self.status.set('Nutrisi harus 0–1000 g; kkal dan gram total harus 0–10000.')
            return
        data['waktu'] = {'.sv': 'timestamp'}
        self.sedang_mengirim = True
        self.tombol_kirim.configure(state='disabled')
        threading.Thread(target=self.kirim_data, args=(self.koneksi, data, self.generasi), daemon=True).start()

    def kirim_data(self, koneksi, data, generasi):
        try:
            koneksi.tulis('riwayat', data, 'POST')
            pesan = 'Satu pengukuran tersimpan di Firebase.'
        except Exception as galat:
            pesan = f'Gagal menyimpan pengukuran: {galat}'
        self.antrian.put((generasi, 'terkirim', pesan))

    def baca_antrian(self):
        while not self.antrian.empty():
            generasi, jenis, isi = self.antrian.get_nowait()
            if generasi != self.generasi:
                continue
            if jenis == 'terhubung':
                self.koneksi = isi
                self.tombol_kirim.configure(state='normal')
            elif jenis == 'gagal':
                self.hentikan()
                self.status.set(isi)
            else:
                self.status.set(isi)
                if jenis == 'terkirim':
                    self.sedang_mengirim = False
                    self.tombol_kirim.configure(state='normal')
        self.jendela.after(100, self.baca_antrian)

    def tutup(self):
        self.berhenti.set()
        self.jendela.destroy()


if __name__ == '__main__':
    jendela = tk.Tk()
    Simulator(jendela)
    jendela.mainloop()
