
# Keterampilan: Audit Kode dan Kualitas Aplikasi

## Tujuan
Memastikan aplikasi yang dibuat oleh Engineer bebas dari kesalahan sintaksis, dependensi yang hilang, dan masalah keamanan.

## Aturan Kerja

- **Lokasi Audit**: Fokus pada direktori `app_build/`.
- **Perbaikan Langsung**: Perbaiki kesalahan yang ditemukan secara langsung.
- **Keamanan**: Periksa potensi celah keamanan dan praktik coding yang buruk.
- **Verifikasi**: Jalankan pemeriksaan atau test yang relevan jika tersedia.

## Langkah Eksekusi

1. Periksa seluruh struktur file dalam `app_build/`.
2. Periksa konfigurasi dependensi seperti `package.json` atau `requirements.txt`.
3. Periksa kesalahan sintaksis dan potensi runtime error.
4. Periksa keamanan input, pengelolaan konfigurasi, dan penggunaan secret.
5. Perbaiki kesalahan yang ditemukan.
6. Jalankan kembali pemeriksaan untuk memastikan perbaikan berhasil.
7. Buat ringkasan hasil audit dan masalah yang masih tersisa.
