# KatsuCode Passive Audit (Termux)

Alat pemeriksaan pasif berintensitas rendah untuk domain TESLATOTO yang telah ditetapkan dalam allowlist.

## Cakupan
- DNS lookup.
- Validasi sertifikat TLS dan tanggal kedaluwarsa.
- Respons HTTP untuk tiga lokasi tetap: /, /robots.txt, /sitemap.xml.
- Pemeriksaan header keamanan.
- Pemeriksaan atribut cookie tanpa menyimpan nilai cookie.
- Ekspor laporan JSON ke folder reports.

## Batas keamanan
Alat ini tidak melakukan crawling, directory brute force, port scanning, login attempts, SQL injection payloads, bypass autentikasi, pengambilan data akun lain, perubahan saldo, transaksi, atau akses langsung ke database. Redirect hanya diikuti jika tetap berada pada HTTPS dan domain allowlist.

Domain yang diizinkan:
- teslatoto-id.com
- teslatotogcr.com

Untuk memperluas cakupan atau menambahkan pengujian aktif, diperlukan aturan pengujian tertulis yang menyebutkan host, endpoint, akun uji, waktu, batas request, dan jenis pengujian. Pengujian autentikasi/API/database yang mengubah data harus dilakukan di staging dengan data dummy.

## Instalasi di Termux
    pkg update
    pkg install python git
    git clone https://github.com/katsucodeid/vncttyd.git
    cd vncttyd
    python audit.py

Target kedua yang juga diizinkan:
    python audit.py --url https://teslatotogcr.com

Program meminta konfirmasi dengan mengetik IZIN. Laporan tersimpan di folder reports.

## Interpretasi
- INFO: header tidak terlihat; bukan otomatis kerentanan.
- REVIEW: konfigurasi yang perlu diperiksa manual.
- Hasil alat ini tidak membuktikan SQL injection atau kelemahan database internal.
