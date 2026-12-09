"""Pembaca .env sederhana, tanpa dependensi tambahan."""

import os
from pathlib import Path

NAMA_KONFIGURASI = {
    'alamat': 'FIREBASE_DATABASE_URL',
    'kunci': 'FIREBASE_API_KEY',
    'email': 'FIREBASE_EMAIL',
    'sandi': 'FIREBASE_PASSWORD'
}


def baca_konfigurasi(jalur=None):
    jalur = Path(jalur) if jalur else Path(__file__).resolve().with_name('.env')
    isi = {}
    if jalur.is_file():
        for baris in jalur.read_text(encoding='utf-8-sig').splitlines():
            baris = baris.strip()
            if not baris or baris.startswith('#') or '=' not in baris:
                continue
            nama, nilai = baris.split('=', 1)
            nilai = nilai.strip()
            if len(nilai) >= 2 and nilai[0] == nilai[-1] and nilai[0] in ('"', "'"):
                nilai = nilai[1:-1]
            isi[nama.strip()] = nilai
    return {nama: os.environ.get(kunci, isi.get(kunci, '')) for nama, kunci in NAMA_KONFIGURASI.items()}
