# WearBack

**"Wear It Back, Give It Back"**

WearBack adalah platform marketplace pakaian preloved yang membantu pengguna menjual pakaian yang masih layak pakai dengan mudah, sekaligus memberi kesempatan kedua bagi fashion item untuk terus dipakai. Lewat WearBack, pakaian yang tadinya menumpuk di lemari bisa berubah jadi penghasilan tambahan bagi penjual, sekaligus jadi opsi belanja yang lebih terjangkau dan ramah lingkungan bagi pembeli.

Proyek ini dibuat untuk memenuhi tugas **Proyek Tengah Semester - Pemrograman Berbasis Platform (CSGE602022)**, Fakultas Ilmu Komputer, Universitas Indonesia, Semester Gasal 2026/2027, dengan tema **Sustainable Living** (sub-tema: **Slow Fashion & Conscious Shopping**).

### Manfaat bagi Masyarakat

- Mengurangi limbah tekstil dengan memperpanjang siklus pakai pakaian.
- Membuka peluang penghasilan tambahan bagi penjual pakaian bekas.
- Menyediakan alternatif belanja fashion yang lebih terjangkau dan berkelanjutan.
- Memudahkan pengguna menemukan titik drop-off/pengiriman terdekat untuk menjual pakaian.

## Anggota Kelompok

| Nama                                       | NPM        |
| ------------------------------------------ | ---------- |
| Niccola Geraldo Winaryo Durand             | 2506619070 |
| Fathir Azka Dillafah                       | 2506539523 |
| Hudzaifah                                  | 2506622840 |
| Albert Timmothy Ariajaya (Project Manager) | 2506656381 |
| Lynorexly Imanuel Tatipikalawan            | 2506546932 |

## Daftar Modul & Pembagian Kerja

| No  | Modul                                     | Deskripsi                                                                                                                                             | PIC                             |
| --- | ----------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------- |
| 1   | Manajemen Listing Pakaian                 | CRUD data listing pakaian preloved: unggah, edit, hapus, dan lihat detail pakaian yang dijual (nama, kategori, ukuran, kondisi, harga, foto).         | Niccola Geraldo Winaryo Durand  |
| 2   | Transaksi & Pesanan                       | CRUD proses transaksi: pembuatan pesanan, update status pesanan (diproses/dikirim/selesai), riwayat transaksi pengguna.                               | Fathir Azka Dillafah            |
| 3   | Profil & Autentikasi Pengguna             | CRUD data profil pengguna, sistem login/register, filter akses berbasis autentikasi (mis. data kontak hanya terlihat oleh pengguna yang sudah login). | Hudzaifah                       |
| 4   | Ulasan & Rating Penjual                   | CRUD ulasan dan rating terhadap penjual/produk setelah transaksi selesai.                                                                             | Albert Timmothy Ariajaya        |
| 5   | Lokasi Drop-off (Integrasi OpenStreetMap) | CRUD data titik drop-off/mitra pengiriman, ditampilkan di peta menggunakan data dari OpenStreetMap, dengan filter berdasarkan lokasi terdekat.        | Lynorexly Imanuel Tatipikalawan |

## Sumber Data

- **Public API eksternal:** [OpenStreetMap](https://www.openstreetmap.org/) digunakan untuk menampilkan dan mencari titik drop-off/mitra pengiriman pakaian terdekat berdasarkan lokasi pengguna.
- **Data utama (listing pakaian, minimal 50 data):** Dataset sintetis yang dihasilkan menggunakan LLM, di-_seed_ secara manual ke database (nama produk, kategori, ukuran, kondisi, harga, deskripsi).

## Peran Pengguna

1. **Pembeli** menjelajahi listing pakaian, melakukan transaksi, memberi ulasan/rating, mencari titik drop-off terdekat.
2. **Penjual** mengunggah dan mengelola listing pakaian, memproses pesanan yang masuk, melihat ulasan dari pembeli.
3. **Pengguna Umum (belum login)** hanya dapat melihat listing pakaian secara terbatas, tanpa akses ke fitur transaksi dan data kontak.

## Cara Menjalankan Proyek

### Prasyarat

- [Python](https://www.python.org/downloads/) 3.10 atau lebih baru
- `pip` (biasanya sudah termasuk dalam instalasi Python)
- [Git](https://git-scm.com/)

### Langkah Instalasi

1. **Klon repositori** dan masuk ke direktori proyek.

   ```bash
   git clone https://github.com/F09-PBP-26/WearBack.git
   cd WearBack
   ```

2. **Buat dan aktifkan virtual environment.**

   macOS/Linux:

   ```bash
   python -m venv venv
   source venv/bin/activate
   ```

   Windows (PowerShell):

   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```

3. **Pasang dependensi.**

   ```bash
   pip install -r requirements.txt
   ```

4. **Terapkan migrasi database.**

   ```bash
   python manage.py migrate
   ```

5. **Jalankan server pengembangan.**

   ```bash
   python manage.py runserver
   ```

Setelah server berjalan, buka [http://127.0.0.1:8000](http://127.0.0.1:8000) pada browser.

> **Catatan:** Secara default proyek menggunakan SQLite sehingga tidak memerlukan konfigurasi database tambahan. Untuk mode produksi (PostgreSQL), atur `PRODUCTION=true` beserta `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, dan `DB_PORT` pada berkas `.env`.

### Pemeriksaan dan Pengujian

```bash
python manage.py check   # memeriksa konfigurasi proyek
python manage.py test    # menjalankan test suite
```

### API WearBack

Tambahkan alamat dari tabel di bawah ke `http://127.0.0.1:8000`. Ganti bagian seperti `<id>` dengan ID yang sesuai.

- Kirim header `Accept: application/json` untuk menerima JSON. Jika kamu mengirim data JSON, sertakan juga `Content-Type: application/json`.
- Untuk API yang perlu login, masuk lewat `POST /api/auth/login/`. Simpan dan kirim cookie `sessionid` pada permintaan berikutnya.
- Setelah login, buka `GET /` untuk mengambil cookie `csrftoken`. Pada `POST`, `PUT`, `PATCH`, dan `DELETE` yang memakai sesi, kirim kedua cookie dan isi header `X-CSRFToken` dengan nilai `csrftoken`.

#### Akun dan profil

| Metode | Alamat | Akses | Kegunaan |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register/` | Tanpa login | Buat akun |
| `POST` | `/api/auth/login/` | Tanpa login | Masuk |
| `POST` | `/api/auth/logout/` | Perlu login | Keluar |
| `GET` | `/api/auth/profile/` | Perlu login | Lihat profil sendiri |
| `PATCH` | `/api/auth/profile/` | Perlu login | Ubah profil sendiri |
| `GET` | `/api/` | Perlu login | Lihat tautan ke daftar lelang |

Untuk daftar, kirim `email` dan `password`. Kamu juga bisa mengisi `first_name`, `last_name`, dan `location`. Setelah daftar, login untuk membuka sesi. Untuk login, kirim `email` atau `username` beserta `password`. Untuk ubah profil, kirim hanya data yang ingin kamu ubah, misalnya `{"location":"Depok"}`.

#### Listing pakaian

| Metode | Alamat | Akses | Kegunaan |
| --- | --- | --- | --- |
| `GET` | `/api/v1/listings/` | Publik | Lihat daftar dari yang terbaru |
| `GET` | `/api/v1/listings/<id>/` | Publik | Lihat detail listing |
| `POST` | `/api/v1/listings/` | Perlu login | Buat listing |
| `PUT`, `PATCH` | `/api/v1/listings/<id>/` | Pemilik listing | Ubah listing |
| `DELETE` | `/api/v1/listings/<id>/` | Pemilik listing | Hapus listing |

Saat membuat listing, isi kelima kolom ini.

```json
{
  "name": "Jaket denim",
  "price": "150000.00",
  "category": "outerwear",
  "size": "M",
  "condition": "good"
}
```

Kirim harga dalam rupiah. Pakai titik untuk desimal dan hilangkan pemisah ribuan. `stock` bernilai `1` jika tidak diisi. Pakai alamat HTTPS jika mengisi `image_url`. API mengisi `seller` dari akun yang sedang login. `contact_email` dari listing hanya tampil kepada pengguna yang sudah login.

Jika berhasil, membuat listing mendapat kode `201` dan menghapusnya mendapat `204`. Akun lain yang mencoba mengubah atau menghapus listing mendapat `404`. Jika ada penawaran yang masih menunggu atau sudah disetujui, permintaan ubah atau hapus mendapat `409`. Jika ada ulasan pembeli atau pesanan berbayar yang masih menunggu penjual, permintaan hapus juga mendapat `409`.

#### Lelang

| Metode | Alamat | Akses | Kegunaan |
| --- | --- | --- | --- |
| `GET` | `/api/auctions/` | Publik | Lihat daftar barang dan data lelang |
| `GET` | `/api/auctions/<id>/` | Publik | Lihat detail lelang dan penawaran |
| `POST` | `/api/auctions/<id>/bid/` | Perlu login | Ajukan penawaran |
| `GET` | `/api/auctions/my-bids/` | Perlu login | Lihat penawaran sendiri |

Gunakan ID listing pada alamat lelang. Untuk menawar, kirim jumlah dalam rupiah, misalnya `{"amount":"160000.00"}`. Penawaran baru berstatus `pending` dan menunggu keputusan penjual.

#### Keranjang dan transaksi

Semua alamat di bagian ini perlu login. Data yang tampil adalah milik akun yang sedang login.

| Metode | Alamat | Kegunaan |
| --- | --- | --- |
| `GET`, `HEAD` | `/api/v1/cart/` | Lihat isi keranjang |
| `POST` | `/api/v1/cart/add/<listing_id>/` | Tambah barang dengan ID listing |
| `DELETE` | `/api/v1/cart/<item_id>/` | Hapus barang dengan ID dari keranjang |
| `POST` | `/api/v1/cart/checkout/` | Buat pesanan dari barang yang dipilih |
| `GET`, `HEAD` | `/api/v1/transactions/history/` | Lihat riwayat transaksi |

Untuk menambah barang, kirim `{"quantity":2}`. Jumlah awal adalah `1` jika `quantity` tidak diisi. Jika barang sudah ada di keranjang, jumlahnya bertambah selama stok cukup.

Untuk checkout, kirim `{"cart_item_ids":[12,15]}`. Ambil ID dari kolom `id` pada hasil `GET /api/v1/cart/`. Checkout membuat pesanan dengan batas bayar 10 menit dan menghapus barang yang dipesan dari keranjang. Total pesanan disimpan dalam rupiah bulat.

#### Ulasan

| Metode | Alamat | Akses | Kegunaan |
| --- | --- | --- | --- |
| `GET` | `/api/reviews/` | Perlu login | Lihat ulasan yang kamu tulis |
| `GET` | `/api/reviews/<id>/` | Perlu login | Lihat satu ulasan yang kamu tulis |

#### Daftar per halaman

Daftar listing dan lelang memuat hingga 20 data per halaman. Daftar ulasan memuat hingga 10 data per halaman. Tambahkan `?page=2` pada alamat daftar untuk membuka halaman kedua. `results` berisi data di halaman itu, `count` berisi jumlah semua data, dan `next` serta `previous` berisi tautan ke halaman lain.

### Autentikasi dan SSO UI

Login, registrasi, logout, dan penautan akun SSO UI tersedia melalui popup. Konfigurasi SSO menggunakan `https://sso.ui.ac.id/cas2/`. Lihat [panduan autentikasi](docs/authentication.md) untuk konfigurasi callback deployment dan langkah migrasi database lama sebelum menjalankan `migrate` pada instalasi yang sudah memiliki akun pengguna.

## Mengelola Konten melalui Admin Page

Aktifkan virtual environment terlebih dahulu, lalu jalankan perintah berikut untuk membuat akun admin:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Buka [http://127.0.0.1:8000/admin](http://127.0.0.1:8000/admin) dan masuk menggunakan akun superuser yang baru dibuat untuk mengelola data melalui halaman admin Django.

Untuk menambahkan banyak listing sekaligus, buka **Listings → Import CSV**. Unduh template, unggah CSV, periksa preview, lalu pilih **Confirm import**. Fitur ini mendukung hingga 500 item per unggahan, seller default atau username seller per baris, serta validasi seluruh file sebelum menyimpan. Lihat [panduan impor listing](docs/admin-listing-import.md), termasuk langkah deployment PWS.

## Tautan Terkait

- Repositori Git: https://github.com/F09-PBP-26/WearBack
- Desain Figma: https://ristek.link/PBP2026-F09-Figma
- Tautan Deployment (PWS): https://hudzaifah51-wearback.pws.cs.ui.ac.id

---

_Proyek Tengah Semester PBP Gasal 2026/2027 - Fakultas Ilmu Komputer Universitas Indonesia_

## AI Disclosure

Niccola Geraldo W D - 2506619070

"Saya menggunakan Codex dengan GPT-6.1 Sol untuk membantu pengerjaan proyek ini."

Hudzaifah - 2506622840

"Saya menggunakan AI untuk membantu saya dalam mengerjakan Proyek Tengah Semester ini. AI yang saya pakai adalah Gemini 3.6 Flash dan Copilot. Saya juga menggunakan AI untuk membantu menemukan bug yang susah saya cari. Berikut link percakapan saya dengan Gemini
https://share.gemini.google/PdlA97Xb0Z0h "

### Albert Timmothy Ariajaya - 2506656381

Saya menggunakan ChatGPT dan Claude untuk membantu pengerjaan modul Ulasan & Rating Penjual dalam Proyek Tengah Semester ini. AI membantu saya memahami kebutuhan modul, mempertimbangkan alur ulasan dan rating, serta mencari kemungkinan penyebab bug selama pengembangan. Saya meninjau dan menyesuaikan saran yang diberikan agar sesuai dengan kebutuhan proyek. Berikut tautan percakapan saya dengan Claude: [Claude](https://claude.ai/share/8144f8fe-a630-4219-add9-9f374e3b2f29).

### Fathir Azka Dillafah - 2506539523

Saya menggunakan ChatGPT dan Claude untuk membantu pengerjaan Proyek Tengah Semester ini. ChatGPT membantu saya membentuk struktur HTML, CSS, dan JavaScript serta melakukan debugging pada bagian transaksi dan keranjang belanja. Claude membantu saya membentuk struktur CSV dan mengubah tautan thumbnail Google Drive untuk data dummy.
