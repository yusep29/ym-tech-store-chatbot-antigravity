
# Keterampilan: Deployment Aplikasi Lokal

## Tujuan
Menginstal dependensi dan menjalankan aplikasi di lingkungan lokal agar dapat diakses pengguna.

## Aturan Kerja

- **Lokasi Aplikasi**: Seluruh aplikasi berada di direktori `app_build/`.
- **Deteksi Framework**: Identifikasi framework berdasarkan file konfigurasi aplikasi.
- **Instalasi**: Gunakan package manager yang sesuai.
- **Keamanan**: Jangan menampilkan API key, password, atau secret di terminal maupun laporan.
- **Verifikasi**: Pastikan server berhasil berjalan sebelum memberikan URL kepada pengguna.

## Langkah Eksekusi

1. Periksa isi direktori `app_build/`.
2. Identifikasi framework dan teknologi yang digunakan.
3. Instal dependensi:
   - Node.js: `npm install`
   - Python: `pip install -r requirements.txt`
4. Jalankan aplikasi menggunakan perintah yang sesuai dengan framework.
5. Periksa apakah server berjalan tanpa error.
6. Berikan URL localhost yang dapat diakses pengguna.
7. Laporkan status deployment dan cara menghentikan server.
