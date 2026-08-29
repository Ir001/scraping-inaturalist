# iNaturalist Snake Image Scraper

CLI Python untuk mengunduh otomatis gambar ular (atau takson lain) dari
[iNaturalist](https://www.inaturalist.org) berdasarkan daftar URL takson di
`list_url.txt`. Setiap URL berisi satu `taxon_id` (contoh:
`https://www.inaturalist.org/observations?taxon_id=146509` = *Trimeresurus insularis*).

Semua observasi pada tiap takson di-paginate penuh, seluruh foto di-download,
plus metadata per foto disimpan sebagai `metadata.jsonl` dan `metadata.csv`.

## Arsitektur

| File | Peran |
|---|---|
| [cli.py](cli.py) | Entry point, argumen CLI, orchestrasi download + metadata |
| [extractor.py](extractor.py) | Parsing respons API iNaturalist + paginasi via session camoufox |
| [downloader.py](downloader.py) | Download file foto via `httpx` dengan retry & resume |
| [selfcheck.py](selfcheck.py) | Self-check tanpa framework (assert murni) |

## Persyaratan

- Python 3.14 atau 3.12
- `git`
- Koneksi internet (unduh binary browser + foto)

## Git Clone

```bash
git clone git@github.com:Ir001/scraping-inaturalist.git
cd scraping-inaturalist
```

## Cara Install Library

Buat virtual environment lalu install dependensi dari `requirements.txt`:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

> ⚠️ Run pertama akan mengunduh binary browser Camoufox (~100 MB) secara
> otomatis saat CLI dijalankan pertama kali. Bersabar — hanya sekali.

> Jika Python 3.14 bermasalah saat `pip install`, gunakan Python 3.12:
> `uv python install 3.12 && uv venv --python 3.12 .venv` lalu ulangi `pip install`.

## Cara Menjalankan

### 1. Siapkan daftar URL

Isi `list_url.txt` — satu URL per baris (baris `#` = komentar, diabaikan):

```
# URL takson — satu per baris
https://www.inaturalist.org/observations?taxon_id=146509
```

### 2. Jalankan CLI

```bash
.venv/bin/python cli.py --input list_url.txt --out downloads
```

Hasil: folder `downloads/<taxon-slug>/` berisi foto + metadata.

### Opsi CLI

| Flag | Default | Fungsi |
|---|---|---|
| `--input PATH` | `list_url.txt` | File berisi daftar URL takson |
| `--out PATH` | `downloads` | Folder output |
| `--limit N` | tanpa batas | Batasi jumlah observasi per takson (untuk uji cepat) |
| `--delay DETIK` | `1.5` | Jeda antar request API (politesse) |
| `--size {original,medium}` | `original` | Ukuran foto (medium jauh lebih ringan) |
| `--quiet` | off | Sembunyikan log progress |

### Contoh

Uji cepat — 5 foto ukuran medium:

```bash
.venv/bin/python cli.py --input list_url.txt --out downloads --limit 5 --size medium
```

Download penuh semua foto asli dari semua URL di `list_url.txt`:

```bash
.venv/bin/python cli.py --input list_url.txt --out downloads
```

### Resume

CLI aman diinterupsi (Ctrl+C) dan dijalankan ulang — file foto yang sudah
terunduh akan dilewati (tidak di-download ulang).

## Struktur Output

```
downloads/
  <taxon-slug>/
    <obs_id>_<idx>_<species-slug>.jpg   # foto
    metadata.jsonl                       # 1 baris JSON per foto
    metadata.csv                         # kolom sama dengan jsonl
```

Contoh baris `metadata.jsonl`:

```json
{"taxon_id": 146509, "taxon_name": "Trimeresurus insularis", "observation_id": 116641, "species_name": "Trimeresurus insularis", "photo_url": "https://static.inaturalist.org/photos/167065/medium.JPG", "filename": "116641_0_trimeresurus-insularis.jpg"}
```

## Menjalankan Self-Check

```bash
.venv/bin/python selfcheck.py
```

Expected: semua `ok: ...` diikuti `ALL PASS`.