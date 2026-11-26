
---
description: Memulai alur kerja otomatis pengembang AI dari ide hingga deployment
---

# Workflow: Start Development Cycle

Ketika pengguna mengetik `/startcycle <idea>`,
jalankan urutan pengembangan berikut berdasarkan
`.agents/agents.md` dan `.agents/skills/`.

## Urutan Eksekusi Pipeline

### 1. Product Manager (@pm)

- Analisis ide pengguna.
- Jalankan skill `write_specs.md`.
- Buat dokumen Technical_Specification.md.
- Tampilkan spesifikasi kepada pengguna.
- Hentikan proses dan tunggu persetujuan eksplisit pengguna.

### 2. Approval Gate

- Jangan melanjutkan sebelum pengguna menyetujui spesifikasi.
- Jika pengguna memberikan revisi, perbarui spesifikasi.
- Minta persetujuan kembali.

### 3. Full-Stack Engineer (@engineer)

Setelah mendapat persetujuan:

- Baca Technical_Specification.md.
- Jalankan skill `generate_code.md`.
- Implementasikan aplikasi ke direktori `app_build/`.

### 4. QA Engineer (@qa)

- Jalankan skill `audit_code.md`.
- Periksa hasil implementasi.
- Perbaiki kesalahan yang ditemukan.
- Laporkan hasil audit.

### 5. DevOps Master (@devops)

- Jalankan skill `deploy_app.md`.
- Instal seluruh dependensi.
- Jalankan aplikasi secara lokal.
- Pastikan server berhasil aktif.
- Berikan URL localhost kepada pengguna.

## Aturan Umum

- Ikuti batasan setiap agent pada agents.md.
- Jangan melewati approval gate.
- Jangan mengklaim proses berhasil jika belum diverifikasi.
- Laporkan hasil setiap tahapan kepada pengguna.
