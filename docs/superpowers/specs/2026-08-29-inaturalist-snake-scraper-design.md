# Spec — iNaturalist Snake Image Scraper

Tanggal: 2026-08-29
Status: Draft — menunggu review user

## Tujuan

CLI Python untuk mengunduh otomatis gambar ular (atau takson lain) dari iNaturalist berdasarkan daftar URL di `list_url.txt`. Setiap URL berisi satu `taxon_id` (contoh: `https://www.inaturalist.org/observations?taxon_id=146509` untuk Serpentes/ular). Semua observasi pada takson tersebut di-paginate penuh, seluruh foto di-download, plus metadata disimpan.

## Scope

**In scope:**
- Baca daftar URL takson dari file teks `list_url.txt`
- Paginate lengkap `api.inaturalist.org/v1/observations` untuk tiap taxon
- Download foto observasi (support banyak foto per observasi)
- Simpan metadata per observasi (JSONL + CSV)
- Resume download (lewati file yang sudah ada)
- Politesse: delay antar request, retry exponential-backoff pada 429/5xx

**Out of scope (YAGNI):**
- Login/autentikasi ke iNaturalist
- Filter kompleks (lokasi, tanggal, grade) — hanya `taxon_id`
- Download multi-thread/concurrency tinggi
- Rekap/history eksekusi
- CLI dengan banyak subcommand — cukup flag argparse

## Tech Stack & Environment

- Python 3.14 (venv lokal `.venv/`), fallback Python 3.12 jika wheel tidak kompatibel
- `camoufox` — session browser stealth untuk request API (session tetap lewat browser, sesuai pilihan stack user)
- `httpx` — download file foto dari CDN (cepat, retry-able)
- Runtime async: `asyncio` (stdlib) — `AsyncCamoufox` memakai Playwright async yang butuh loop asyncio; *trio tidak dipakai* (deviasi dari draft awal)
- Modul stdlib: `argparse`, `csv`, `json`, `re`, `dataclasses`, `pathlib`

## Arsitektur

```
cli.py            Entry point + orchestration + penulisan metadata
extractor.py      ObservationExtractor — paginate API via session camoufox → list[Observation]
downloader.py     download_photo(url, dest) via httpx + retry
```

- `Observation` dataclass (di `extractor.py`): `taxon_id`, `taxon_name`, `observation_id`, `species_name`, `photo_url`, `extension`, `photo_index`.
- Antarmuka antar unit: `ObservationExtractor.paginate(taxon_id) -> Iterator[Observation]`; `download_photo(url, dest) -> Path | None`.

## Data Flow

1. Baca `list_url.txt`, ekstrak `taxon_id` dari tiap baris (`re` cari `taxon_id=(\d+)`).
2. Untuk tiap `taxon_id`:
   a. Query API takson untuk dapat `taxon_name` → slug folder output `downloads/<taxon-slug>/`.
   b. Paginate `GET https://api.inaturalist.org/v1/observations?taxon_id={id}&page={n}&per_page=200&order=asc&order_by=id` via session HTTP camoufox, sampai semua `total_results` terambil.
   c. Dari tiap observasi, ambil tiap foto di `photos[]`: URL ukuran asli (`url`, atau `medium_url` jika `--size medium`).
   d. Download via `httpx` → `{observation_id}_{photo_index}_{species_slug}.{ext}`.
   e. Append metadata ke `metadata.jsonl` dan `metadata.csv`.
3. Selesai semua URL → ringkasan (jumlah diunduh, dilewati, gagal).

## Format Input

`list_url.txt` — satu URL per baris:
```
https://www.inaturalist.org/observations?taxon_id=146509
```

## Format Output

```
downloads/
  <taxon-slug>/
    <obs_id>_<idx>_<species-slug>.jpg
    metadata.jsonl
    metadata.csv
```

Schema metadata.jsonl (satu JSON per baris):
```json
{
  "taxon_id": 146509,
  "taxon_name": "Snakes",
  "observation_id": 123456,
  "species_name": "Python bivittatus",
  "photo_url": "https://static.inaturalist.org/photos/.../large.jpg",
  "filename": "123456_0_python-bivittatus.jpg"
}
```

CSV = kolom yang sama, dipisah koma, header dari kunci JSON.

## CLI

```
python cli.py --input list_url.txt [--out downloads] [--limit N] [--delay 1.5] [--size original|medium] [--quiet]
```

- `--input` (default `list_url.txt`), `--out` (default `downloads/`)
- `--limit N` — batasi jumlah observasi per takson (untuk uji)
- `--delay` — jeda antar request API (default 1.5s, aman di bawah limit ~50 req/min unauthenticated)
- `--size` — `original` (default) atau `medium`
- `--quiet` — sembunyikan progress bar

## Resume

- Lewati file gambar yang sudah ada di folder tujuan.
- Metadata di-append (JSONL) — tidak menimpa data lama.
- Interupsi (Ctrl+C) → run ulang aman, tidak ada duplikat.

## Error Handling

- `429`/`5xx` → retry exponential-backoff: 2s, 4s, 8s, 16s, 32s (max 5×), lalu catat kegagalan & lanjut.
- Download foto gagal → catat ke log, jangan hentikan run.
- URL tidak valid / `taxon_id` tidak ditemukan → laporkan ke stderr, lanjut ke baris berikutnya.
- Kegagalan per-item tercatat; ringkasan akhir menunjukkan jumlah gagal.

## Testing

- Satu `selfcheck.py` assert-based (tanpa framework): uji parse `taxon_id` dari URL, logika pagination/stop-condition, dan parsing JSON sampel — terhadap 1 sampel respons API asli yang di-capture saat implementasi.
- Verifikasi CLI jalan dengan `--limit 5 --size medium` pada 1 URL sebelum run penuh.

## Risiko

- **Python 3.14 belum tentu didukung penuh** wheel `camoufox`/`trio` → verifikasi saat setup venv; fallback install Python 3.12 (uv/pyenv) dan buat venv dari versi itu.
- Struktur respons API iNaturalist bisa berubah → parser diisolasi di `extractor.py`, sampel JSON disimpan untuk selfcheck.
- Ukuran foto `original` bisa sangat besar (puluhan MB) → default folder mungkin besar; `--size medium` sebagai opsi ringan.
