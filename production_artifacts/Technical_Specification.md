# Spesifikasi Teknis: Aplikasi Chatbot Customer Support Toko Online

**Dokumen oleh**: Product Manager (`@pm`)  
**Status**: Menunggu Persetujuan Pengguna (*Approval Gate*)  
**Target Direktori Implementasi**: `app_build/`

---

## 1. Ringkasan Eksekutif

Aplikasi ini adalah sistem **Chatbot Customer Support Toko Online** berbasis web yang dirancang untuk menjawab pertanyaan pelanggan secara cepat, akurat, dan konsisten berdasarkan **Knowledge Base Produk & Kebijakan Toko**.

### Masalah yang Diselesaikan
- Pelanggan sering menanyakan informasi berulang (harga, ketersediaan stok, spesifikasi, garansi, ongkos kirim, dan prosedur retur).
- Jawaban manual oleh agen customer service membutuhkan waktu tunggu yang lama di luar jam operasional.

### Solusi yang Diusulkan
- **Antarmuka Chat Modern**: UI web yang bersih, responsif (desktop & mobile), mendukung *suggested prompts*, indikator mengetik, tema terang/gelap, dan kartu referensi produk (*product citation cards*).
- **Mesin Jawaban Berbasis Knowledge Base**: Menggunakan sistem temu-balik informasi (*retrieval engine*) berbasis relevansi teks (BM25/TF-IDF + normalisasi sinonim + *fuzzy matching* + konteks percakapan) sehingga jawaban selalu berlandaskan data produk resmi dan terhindar dari halusinasi.
- **Manajemen Knowledge Base Terintegrasi**: Panel pengelola agar pemilik toko dapat melihat, menambah, mengubah, dan menghapus data produk maupun FAQ tanpa menyentuh kode program.
- **Desain Modular & Bebas Ketergantungan Eksternal Wajib**: Berjalan penuh secara lokal tanpa memerlukan API key berbayar, namun memiliki abstraksi layanan (*responder adapter*) apabila di masa depan ingin dihubungkan ke layanan LLM eksternal.

---

## 2. Kebutuhan Fungsional

### 2.1 Antarmuka Chatbot Pelanggan (Customer Chat UI)
1. **Area Percakapan Real-Time**:
   - Menampilkan pesan pelanggan dan balasan chatbot dengan timestamp, avatar, dan dukungan pemformatan teks terstruktur (daftar poin, tebal, baris baru).
   - Menampilkan animasi *typing indicator* saat sistem memproses pertanyaan.
   - Tombol salin pesan (*copy response*) pada balasan bot.
2. **Saran Pertanyaan Cepat (*Quick Prompts*)**:
   - Menampilkan tombol pertanyaan populer saat sesi baru dimulai atau di atas kotak input (misalnya: *"Produk laptop apa saja yang tersedia?"*, *"Bagaimana kebijakan garansi dan retur?"*, *"Apakah ada headphone wireless di bawah 1 juta?"*).
3. **Kartu Referensi Produk (*Source Citations*)**:
   - Setiap jawaban yang merujuk pada produk tertentu menampilkan kartu ringkas produk terkait (nama, kategori, harga, status stok, dan tautan/tombol lihat detail).
4. **Kontrol Sesi & Tampilan**:
   - Tombol **Percakapan Baru** (*Reset Chat*) untuk memulai sesi baru.
   - Pengaturan tema **Light / Dark Mode** yang tersimpan otomatis.
   - Filter cepat atau pencarian produk melalui panel samping (*Product Catalog & KB Drawer*).

### 2.2 Mesin Pemrosesan Pertanyaan & Knowledge Base (Q&A Engine)
1. **Pencarian Relevansi Multi-Faktor**:
   - Tokenisasi dan pembersihan teks Bahasa Indonesia & istilah teknis produk (termasuk *stopword filtering* dan pemetaan sinonim umum seperti `"ongkir" -> "pengiriman"`, `"hp" -> "smartphone"`, `"spek" -> "spesifikasi"`).
   - Penilaian kecocokan terhadap nama produk, kategori, tag, deskripsi, spesifikasi, dan daftar FAQ kebijakan toko.
   - Dukungan *fuzzy matching* ringan untuk menangani salah ketik (*typo*) umum dari pelanggan.
2. **Pemahaman Konteks Multi-Turn**:
   - Chatbot mengingat produk atau topik terakhir yang dibahas pada sesi aktif sehingga pertanyaan lanjutan seperti *"Stoknya masih ada?"*, *"Garansinya berapa lama?"*, atau *"Warnanya apa saja?"* otomatis merujuk pada produk tersebut.
3. **Penanganan Intent Khusus & Batasan Jawaban (*Anti-Hallucination*)**:
   - **Salam & Penutup**: Merespons sapaan pelanggan secara ramah dan menawarkan bantuan.
   - **Filter Harga / Kategori**: Dapat mengenali pertanyaan seperti *"di bawah 2 juta"* atau kategori tertentu untuk menyaring produk yang relevan.
   - **Fallback Aman**: Jika skor relevansi di bawah ambang batas (*confidence threshold*), chatbot tidak mengarang jawaban, melainkan menyatakan bahwa informasi belum tersedia di knowledge base, menyarankan topik terdekat, dan menyediakan opsi eskalasi ke Customer Service manusia.

### 2.3 Manajemen Knowledge Base Produk & FAQ
1. **Data Awal (*Seed Knowledge Base*)**:
   - Mencakup katalog produk toko online yang realistis (minimal 8–10 produk lintas kategori seperti Elektronik, Audio, Aksesoris, Perangkat Kerja) lengkap dengan `id`, `name`, `category`, `price`, `stock`, `variants`, `specs`, `warranty`, dan `description`.
   - Mencakup entri FAQ & Kebijakan Toko (pengiriman, metode pembayaran, garansi, pengembalian barang, jam operasional CS).
2. **Operasi CRUD Knowledge Base (Admin/Store Manager Panel)**:
   - Melihat daftar seluruh produk dan FAQ dalam modal/drawer khusus.
   - Menambah produk atau FAQ baru, mengedit data yang ada (misalnya update harga atau stok), serta menghapus entri.
   - Perubahan langsung tersimpan ke penyimpanan persisten dan memicu pembaruan indeks pencarian secara real-time (*live re-indexing*).

---

## 3. Arsitektur dan Pilihan Stack

Arsitektur dirancang **ringan, modular, dan terpadu** (*single-origin server*) agar mudah dijalankan secara lokal tanpa konfigurasi infrastruktur yang rumit, serta memisahkan antarmuka UI, logika layanan API, dan mesin knowledge base.

### 3.1 Pilihan Stack Teknologi yang Direkomendasikan

| Lapisan | Teknologi Usulan | Alasan Pemilihan |
| :--- | :--- | :--- |
| **Backend & API Server** | **Python 3 + FastAPI + Uvicorn** | Performa tinggi, validasi skema otomatis (Pydantic), dokumentasi API bawaan, dan mampu menyajikan REST API sekaligus file statis frontend dalam satu port. |
| **Mesin Knowledge Base & Retrieval** | **Python Modular Engine (BM25/TF-IDF + Synonym & Fuzzy Matcher)** | Deterministik, cepat, bebas ketergantungan API eksternal/biaya token, dan mudah diuji. Dirancang di balik antarmuka abstrak agar dapat diperluas ke LLM/Vector DB. |
| **Penyimpanan Data** | **JSON File Store (`data/knowledge_base.json`)** | Sederhana, portabel, mudah dibaca/disunting, dan tidak memerlukan instalasi database server eksternal. |
| **Frontend UI** | **HTML5 + Modern CSS3 + Vanilla JavaScript (ES Modules)** | Antarmuka modern dan responsif tanpa overhead *build step* yang berat; memanfaatkan CSS Variables untuk theming dan Fetch API untuk komunikasi asinkron. |
| **Pengujian Otomatis** | **Pytest / FastAPI TestClient** | Memastikan endpoint API, logika pencarian knowledge base, dan kasus batas berjalan andal. |

> **Catatan Fleksibilitas Teknologi**: Abstraksi backend memungkinkan mesin penjawab diganti ke penyedia LLM atau basis data SQLite/PostgreSQL di masa depan tanpa mengubah kontrak API frontend.

### 3.2 Diagram Alur Arsitektur

```
+-----------------------------------------------------------------------+
|                        Browser (Frontend SPA)                         |
|  - Chat Interface (Pesan, Quick Prompts, Product Citations, Theme)    |
|  - Knowledge Base Panel (Lihat / Tambah / Edit / Hapus Produk & FAQ)  |
+-----------------------------------+-----------------------------------+
                                    | HTTP / JSON (Fetch API)
                                    v
+-----------------------------------------------------------------------+
|                       FastAPI Application Server                      |
|  - Static File Serving (index.html, styles.css, app.js)               |
|  - REST Endpoints:                                                    |
|      * POST /api/chat          (Proses pertanyaan & konteks sesi)     |
|      * GET  /api/kb            (Ambil seluruh produk & FAQ)           |
|      * POST /api/kb/products   (Tambah produk baru)                   |
|      * PUT  /api/kb/products/{id} (Perbarui produk)                   |
|      * DELETE /api/kb/products/{id} (Hapus produk)                    |
|      * POST /api/kb/faqs       (Tambah FAQ baru)                      |
|      * DELETE /api/kb/faqs/{id} (Hapus FAQ)                           |
|      * GET  /api/health        (Status server & statistik KB)         |
+-------------------+-------------------------------+-------------------+
                    |                               |
                    v                               v
+-----------------------------------+   +-------------------------------+
|     Knowledge Base Engine         |   |    Session Context Manager    |
|  - Normalizer & Synonym Mapper    |   |  - In-memory context per      |
|  - BM25 / Keyword / Fuzzy Scorer  |   |    session_id (produk aktif,  |
|  - Price/Stock/Spec Extractor     |   |    riwayat topik terakhir)    |
|  - Response Formatter & Fallback  |   +-------------------------------+
+-------------------+---------------+
                    |
                    v
+-----------------------------------+
|   JSON Knowledge Base Store       |
|   (data/knowledge_base.json)      |
+-----------------------------------+
```

### 3.3 Rencana Struktur Direktori (`app_build/`)

```text
app_build/
├── main.py                     # Entrypoint FastAPI & static serving
├── requirements.txt            # Daftar dependensi Python
├── data/
│   └── knowledge_base.json     # Seed knowledge base (produk & FAQ)
├── app/
│   ├── __init__.py
│   ├── models.py               # Skema Pydantic (request/response & entitas KB)
│   ├── store.py                # Pembacaan/penulisan JSON store secara aman
│   ├── kb_engine.py            # Mesin retrieval, scoring, konteks & generator jawaban
│   └── session_manager.py      # Manajemen konteks percakapan per sesi
├── static/
│   ├── index.html              # Halaman utama aplikasi chatbot & KB panel
│   ├── css/
│   │   └── styles.css          # Desain modern, responsif, light/dark mode
│   └── js/
│       └── app.js              # Logika UI chat, state klien, dan CRUD KB
└── tests/
    └── test_api.py             # Unit & integration test untuk API dan KB engine
```

---

## 4. Manajemen State

### 4.1 State di Sisi Klien (*Frontend State*)
Dikelola di memori JavaScript serta disinkronkan sebagian ke `localStorage` agar pengalaman pengguna tetap mulus saat halaman dimuat ulang:
- `sessionId`: Pengenal unik sesi percakapan (UUID) yang dikirim pada setiap request `/api/chat`.
- `messages`: Daftar riwayat pesan sesi aktif (peran `user` / `bot`, konten teks, timestamp, daftar `citations` produk, dan status `isFallback`).
- `isLoading`: Penanda boolean untuk mengaktifkan *typing indicator* dan mencegah pengiriman ganda saat request berjalan.
- `theme`: Preferensi tampilan (`light` atau `dark`), disimpan di `localStorage`.
- `knowledgeBase`: Cache lokal daftar produk dan FAQ untuk menampilkan panel katalog/admin secara instan dan melakukan filter cepat di UI.
- `activePanel`: Status UI untuk drawer/modal Knowledge Base atau modal detail produk (terbuka/tertutup, tab aktif `products` / `faqs`, mode `create` / `edit`).

### 4.2 State di Sisi Server (*Backend State*)
1. **Knowledge Base State (`KBStore` + `KBEngine`)**:
   - Dimuat dari `data/knowledge_base.json` saat aplikasi start.
   - Setiap operasi mutasi (`POST`, `PUT`, `DELETE`) memperbarui berkas JSON secara atomik (menjaga konsistensi data) dan langsung membangun ulang indeks pencarian di memori (*in-memory search index*) sehingga chatbot langsung mengetahui produk/harga/stok terbaru.
2. **Session Context State (`SessionManager`)**:
   - Menyimpan konteks ringan per `session_id` (misalnya `last_product_id`, `last_category`, dan `updated_at`) dengan batas ukuran/kedaluwarsa (TTL) agar penggunaan memori tetap terjaga.
   - Saat pengguna mengirim pertanyaan lanjutan yang ambigu (seperti *"berapa harganya?"* atau *"garansinya?"*), backend memadukan `last_product_id` dari state sesi untuk memberikan jawaban yang akurat.
   - Saat pengguna menekan **Percakapan Baru**, klien membuat `sessionId` baru sehingga konteks dimulai bersih.

---

## 5. Kriteria Penerimaan (*Acceptance Criteria*)

1. Aplikasi dapat dijalankan secara lokal dan dapat diakses melalui browser di `localhost`.
2. Pelanggan dapat mengirim pertanyaan tentang produk (harga, stok, spesifikasi, rekomendasi, perbandingan) dan kebijakan toko, serta menerima jawaban yang akurat berdasarkan isi knowledge base beserta referensi produk terkait.
3. Pertanyaan di luar cakupan knowledge base ditangani dengan pesan *fallback* yang sopan tanpa mengarang informasi.
4. Pengelola dapat melihat, menambah, mengubah, dan menghapus item knowledge base melalui UI, dan perubahan tersebut langsung memengaruhi jawaban chatbot berikutnya.
5. Seluruh pengujian otomatis pada backend lulus tanpa error.
