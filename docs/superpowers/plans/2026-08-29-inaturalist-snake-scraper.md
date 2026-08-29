# iNaturalist Snake Image Scraper — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** CLI Python yang mengunduh semua gambar ular (per takson) dari iNaturalist berdasarkan daftar URL di `list_url.txt`, dengan metadata per observasi.

**Architecture:** 3 modul — `cli.py` (orchestrasi + metadata), `extractor.py` (dataclass + parse respons API + session camoufox untuk paginasi), `downloader.py` (download foto via httpx + retry). Logika murni (parse, slug, pagination-stop) dipisah dari lapisan network agar bisa di-selfcheck offline.

**Tech Stack:** Python 3.14 (fallback 3.12), venv `.venv/`, `camoufox` (session browser stealth), `httpx` (download CDN), `trio` (runtime async camoufox).

**Spec:** [docs/superpowers/specs/2026-08-29-inaturalist-snake-scraper-design.md](docs/superpowers/specs/2026-08-29-inaturalist-snake-scraper-design.md)

## Global Constraints

- Nama variabel/fungsi/kelas: bahasa Inggris. Komentar: hanya untuk logika rumit, dalam bahasa Indonesia.
- Setiap library pihak ketiga baru → wajib masuk `requirements.txt` (nama + versi persis dari `pip freeze`).
- Selfcheck tanpa framework: satu `selfcheck.py` berisi `assert` murni, dijalankan `python selfcheck.py`.
- Politeness: delay default 1.5s antar request API; retry exponential-backoff 2/4/8/16/32s (max 5×) untuk 429/5xx.
- Resume: lewati file yang sudah ada (`is_downloaded`), metadata di-append (JSONL), tidak menimpa.
- Output: `downloads/<taxon-slug>/` berisi foto `{obs_id}_{idx}_{species-slug}.{ext}`, `metadata.jsonl`, `metadata.csv`.

---

### Task 1: Setup proyek (venv, git, requirements, fixture)

**Files:**
- Create: `.venv/`, `requirements.txt`, `.gitignore`, `tests/fixtures/sample_observations.json`, `.git/`
- Modify: `CLAUDE.md` (sudah ada, tidak diubah)

**Interfaces:**
- Consumes: —
- Produces: venv dengan `camoufox`, `httpx`, `trio` terinstall; `requirements.txt` terisi versi persis; fixture JSON respons API asli untuk selfcheck.

- [ ] **Step 1: Inisialisasi git & .gitignore**

```bash
cd "/Users/ir001/Herd/Python Projects/scraping-inaturalist"
git init
git add CLAUDE.md
git commit -m "chore: add project rules"
```

`.gitignore` (buat file baru):
```
.venv/
downloads/
__pycache__/
*.pyc
```

- [ ] **Step 2: Buat venv & install dependensi**

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install camoufox httpx trio
```

⚠️ Python 3.14 mungkin belum didukung wheel `camoufox`/`trio`. Bila `pip install` gagal (build error), fallback:

```bash
uv python install 3.12
uv venv --python 3.12 .venv
.venv/bin/pip install camoufox httpx trio
```

Verifikasi: `.venv/bin/python -c "import camoufox, httpx, trio"` → tidak ada error.

- [ ] **Step 3: Tulis requirements.txt dengan versi persis**

```bash
.venv/bin/pip freeze | grep -iE '^(camoufox|httpx|trio)=' > requirements.txt
cat requirements.txt
```

Expected: 3 baris `nama==versi` (contoh: `camoufox==0.6.1`, `httpx==0.27.2`, `trio==0.26.2`).

- [ ] **Step 4: Capture fixture JSON respons API**

```bash
mkdir -p tests/fixtures
curl -s "https://api.inaturalist.org/v1/observations?taxon_id=146509&page=1&per_page=5" -o tests/fixtures/sample_observations.json
.venv/bin/python -c "import json; d=json.load(open('tests/fixtures/sample_observations.json')); print(d['total_results'], len(d['results']), d['results'][0]['id'])"
```

Expected: angka `total_results` besar (ratusan ribu untuk Serpentes), 5 hasil, id pertama bilangan bulat. Jika curl gagal (network), gunakan JSON minimal hasil buatan tangan dengan struktur `results[].photos[]` yang sama.

- [ ] **Step 5: Commit**

```bash
git add .gitignore requirements.txt tests/fixtures/sample_observations.json
git commit -m "chore: scaffold project, venv deps, api fixture"
```

---

### Task 2: extractor.py — logika murni (dataclass, slugify, parse, total_results)

**Files:**
- Create: `extractor.py`, `selfcheck.py`
- Test: `selfcheck.py` (seksi `test_slugify`, `test_parse_observation_json`, `test_total_results`)

**Interfaces:**
- Consumes: fixture `tests/fixtures/sample_observations.json`
- Produces:
  - `@dataclass(frozen=True) class Observation:` fields `taxon_id:int`, `taxon_name:str`, `observation_id:int`, `species_name:str`, `photo_url:str`, `photo_index:int`, `extension:str`
  - `slugify(name: str) -> str`
  - `parse_observation_json(data: dict, taxon_id: int, taxon_name: str, size: str = "original") -> list[Observation]`
  - `total_results(data: dict) -> int`

- [ ] **Step 1: Tulis failing test** — tambahkan ke `selfcheck.py` (file baru):

```python
# selfcheck.py — self-check tanpa framework; jalankan: python selfcheck.py
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def run(name, fn):
    fn()
    print(f"ok: {name}")


def test_slugify():
    from extractor import slugify

    assert slugify("Python bivittatus") == "python-bivittatus"
    assert slugify("Boa Constrictor!  🐍") == "boa-constrictor"
    assert slugify("") == "unknown"


def test_total_results():
    from extractor import total_results

    assert total_results({"total_results": 1234}) == 1234
    assert total_results({}) == 0


def test_parse_observation_json():
    from extractor import Observation, parse_observation_json

    data = {
        "results": [
            {
                "id": 1001,
                "taxon": {"name": "Python bivittatus"},
                "photos": [
                    {
                        "url": "https://static.inaturalist.org/photos/1/large.jpg",
                        "original_url": "https://static.inaturalist.org/photos/1/original.jpg",
                        "medium_url": "https://static.inaturalist.org/photos/1/medium.jpg",
                    },
                    {
                        "url": "https://static.inaturalist.org/photos/2/large.jpg",
                        "original_url": None,
                        "medium_url": "https://static.inaturalist.org/photos/2/medium.jpg",
                    },
                ],
            },
            {"id": 1002, "taxon": None, "photos": []},
        ]
    }
    obs = parse_observation_json(data, 146509, "Snakes", size="original")
    assert len(obs) == 2
    assert obs[0] == Observation(146509, "Snakes", 1001, "Python bivittatus",
                                 "https://static.inaturalist.org/photos/1/original.jpg", 0, "jpg")
    assert obs[1].photo_url == "https://static.inaturalist.org/photos/2/large.jpg"  # fallback ke url
    assert obs[1].photo_index == 1

    obs_medium = parse_observation_json(data, 146509, "Snakes", size="medium")
    assert obs_medium[0].photo_url == "https://static.inaturalist.org/photos/1/medium.jpg"
    assert parse_observation_json({"results": []}, 146509, "Snakes") == []


if __name__ == "__main__":
    for fn in [test_slugify, test_total_results, test_parse_observation_json]:
        run(fn.__name__, fn)
    print("ALL PASS")
```

- [ ] **Step 2: Jalankan, verifikasi gagal**

Run: `.venv/bin/python selfcheck.py`
Expected: FAIL — `ModuleNotFoundError: No module named 'extractor'`

- [ ] **Step 3: Implementasi minimal**

`extractor.py`:

```python
# extractor.py — parsing data observasi iNaturalist (logika murni, tanpa network)
import re
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class Observation:
    """Satu foto dalam satu observasi, siap untuk di-download."""
    taxon_id: int
    taxon_name: str
    observation_id: int
    species_name: str
    photo_url: str
    photo_index: int
    extension: str


def slugify(name: str) -> str:
    """Konversi string ke slug huruf kecil untuk nama file/folder."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "unknown"


def total_results(data: dict) -> int:
    """Ambil jumlah total hasil dari respons API (kondisi berhenti paginasi)."""
    return int(data.get("total_results", 0) or 0)


def parse_observation_json(data: dict, taxon_id: int, taxon_name: str, size: str = "original") -> list[Observation]:
    """Parse respons JSON /v1/observations menjadi daftar Observation per foto."""
    observations = []
    for obs in data.get("results", []):
        obs_id = obs.get("id")
        taxon = obs.get("taxon") or {}
        species_name = taxon.get("name") or "unknown"
        for i, photo in enumerate(obs.get("photos") or []):
            if size == "medium":
                url = photo.get("medium_url") or photo.get("url")
            else:
                url = photo.get("original_url") or photo.get("url")
            if not url:
                continue
            ext = urlparse(url).path.rsplit(".", 1)[-1].lower() or "jpg"
            observations.append(Observation(taxon_id, taxon_name, obs_id,
                                            species_name, url, i, ext))
    return observations
```

- [ ] **Step 4: Jalankan, verifikasi pass**

Run: `.venv/bin/python selfcheck.py`
Expected: `ok: test_slugify`, `ok: test_total_results`, `ok: test_parse_observation_json`, `ALL PASS`

- [ ] **Step 5: Commit**

```bash
git add extractor.py selfcheck.py
git commit -m "feat: add observation parsing logic with selfcheck"
```

---

### Task 3: downloader.py — download foto + retry + resume check

**Files:**
- Create: `downloader.py`
- Test: `selfcheck.py` (seksi `test_download_photo`, `test_is_downloaded`)

**Interfaces:**
- Consumes: —
- Produces:
  - `download_photo(url: str, dest: Path, client=None, retries: int = 5, backoff: float = 2.0) -> Path | None`
  - `is_downloaded(dest: Path) -> bool`

- [ ] **Step 1: Tulis failing test** — tambahkan ke `selfcheck.py`:

```python
def test_download_photo():
    import httpx
    from downloader import download_photo

    # Mock transport: putuskan respons tanpa network asli
    def handler(request):
        return httpx.Response(200, content=b"\xff\xd8fake-jpeg")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "photo.jpg"
        result = download_photo("https://static.inaturalist.org/photos/1/original.jpg", dest, client=client)
        assert result == dest
        assert dest.read_bytes() == b"\xff\xd8fake-jpeg"


def test_download_photo_retry_then_succeed():
    import httpx
    from downloader import download_photo

    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(500)
        return httpx.Response(200, content=b"ok")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "photo.jpg"
        result = download_photo("https://example.com/a.jpg", dest, client=client, retries=5, backoff=0.01)
        assert result == dest
        assert calls["n"] == 3


def test_is_downloaded():
    from downloader import is_downloaded

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        empty = Path(tmp) / "empty.jpg"
        empty.touch()
        full = Path(tmp) / "full.jpg"
        full.write_bytes(b"data")
        assert not is_downloaded(empty)
        assert is_downloaded(full)
        assert not is_downloaded(Path(tmp) / "missing.jpg")
```

Daftar test di blok `__main__` tambah: `test_download_photo`, `test_download_photo_retry_then_succeed`, `test_is_downloaded`.

- [ ] **Step 2: Jalankan, verifikasi gagal**

Run: `.venv/bin/python selfcheck.py`
Expected: FAIL — `ModuleNotFoundError: No module named 'downloader'`

- [ ] **Step 3: Implementasi minimal**

`downloader.py`:

```python
# downloader.py — download file foto via httpx dengan retry exponential-backoff
import time
from pathlib import Path

import httpx


def download_photo(url: str, dest: Path, client=None, retries: int = 5, backoff: float = 2.0) -> Path | None:
    """Download foto; kembalikan Path bila sukses, None bila gagal setelah retry."""
    own_client = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=60)
    try:
        for attempt in range(retries):
            try:
                resp = client.get(url)
                if resp.status_code in (429,) or resp.status_code >= 500:
                    time.sleep(backoff * (2**attempt))
                    continue
                if resp.status_code == 200:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(resp.content)
                    return dest
                return None  # 4xx tidak di-retry
            except httpx.HTTPError:
                time.sleep(backoff * (2**attempt))
        return None
    finally:
        if own_client:
            client.close()


def is_downloaded(dest: Path) -> bool:
    """True bila file sudah ada dan tidak kosong (untuk resume)."""
    return dest.exists() and dest.stat().st_size > 0
```

- [ ] **Step 4: Jalankan, verifikasi pass**

Run: `.venv/bin/python selfcheck.py`
Expected: semua `ok:` + `ALL PASS`

- [ ] **Step 5: Commit**

```bash
git add downloader.py selfcheck.py
git commit -m "feat: add photo downloader with retry and resume check"
```

---

### Task 4: cli.py — argparse, baca URL, metadata, resume

**Files:**
- Create: `cli.py`
- Test: `selfcheck.py` (seksi `test_read_taxon_ids`, `test_photo_filename`, `test_metadata_writers`)

**Interfaces:**
- Consumes: `Observation` (Task 2), `slugify` (Task 2), `is_downloaded` (Task 3)
- Produces:
  - `read_taxon_ids(path: Path) -> list[int]`
  - `photo_filename(obs: Observation) -> str`
  - `write_metadata_jsonl(path: Path, row: dict) -> None`
  - `write_metadata_csv(path: Path, row: dict, fieldnames: list[str]) -> None`
  - `parse_args(argv=None) -> argparse.Namespace`
  - `main(argv=None) -> int` (akan memanggil `amain` yang diisi di Task 5; sementara stub yang hanya mengembalikan 0)

- [ ] **Step 1: Tulis failing test** — tambahkan ke `selfcheck.py`:

```python
def test_read_taxon_ids():
    from cli import read_taxon_ids

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "urls.txt"
        p.write_text(
            "# komentar\n"
            "https://www.inaturalist.org/observations?taxon_id=146509\n"
            "\n"
            "https://www.inaturalist.org/observations?taxon_id=260 (colubrids)\n"
            "bukan-url\n"
        )
        assert read_taxon_ids(p) == [146509, 260]


def test_photo_filename():
    from cli import photo_filename
    from extractor import Observation

    obs = Observation(146509, "Snakes", 1001, "Python bivittatus",
                      "https://x/1.jpg", 0, "jpg")
    assert photo_filename(obs) == "1001_0_python-bivittatus.jpg"


def test_metadata_writers():
    from cli import write_metadata_csv, write_metadata_jsonl

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        fields = ["observation_id", "filename"]
        write_metadata_csv(base / "m.csv", {"observation_id": 1, "filename": "a.jpg"}, fields)
        write_metadata_csv(base / "m.csv", {"observation_id": 2, "filename": "b.jpg"}, fields)
        csv_text = (base / "m.csv").read_text()
        assert csv_text.splitlines()[0] == "observation_id,filename"
        assert len(csv_text.splitlines()) == 3

        write_metadata_jsonl(base / "m.jsonl", {"observation_id": 1, "filename": "a.jpg"})
        write_metadata_jsonl(base / "m.jsonl", {"observation_id": 2, "filename": "b.jpg"})
        lines = (base / "m.jsonl").read_text().splitlines()
        assert len(lines) == 2
        assert json.loads(lines[1])["observation_id"] == 2
```

Daftar test di `__main__` tambah: `test_read_taxon_ids`, `test_photo_filename`, `test_metadata_writers`.

- [ ] **Step 2: Jalankan, verifikasi gagal**

Run: `.venv/bin/python selfcheck.py`
Expected: FAIL — `ModuleNotFoundError: No module named 'cli'`

- [ ] **Step 3: Implementasi minimal**

`cli.py`:

```python
# cli.py — entry point CLI, orchestrasi download + penulisan metadata
import argparse
import csv
import json
import re
from pathlib import Path

from extractor import Observation, slugify


def read_taxon_ids(path: Path) -> list[int]:
    """Baca list_url.txt, ekstrak taxon_id dari tiap baris URL."""
    ids = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.search(r"taxon_id=(\d+)", line)
        if m:
            ids.append(int(m.group(1)))
    return ids


def photo_filename(obs: Observation) -> str:
    """Buat nama file foto dari satu Observation."""
    return f"{obs.observation_id}_{obs.photo_index}_{slugify(obs.species_name)}.{obs.extension}"


def write_metadata_jsonl(path: Path, row: dict) -> None:
    """Append satu baris JSON ke file .jsonl."""
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_metadata_csv(path: Path, row: dict, fieldnames: list[str]) -> None:
    """Append satu baris ke CSV; tulis header hanya bila file belum ada."""
    is_new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def parse_args(argv=None) -> argparse.Namespace:
    """Parse argumen CLI."""
    p = argparse.ArgumentParser(description="Download snake images from iNaturalist")
    p.add_argument("--input", default="list_url.txt", help="file berisi daftar URL takson")
    p.add_argument("--out", default="downloads", help="folder output")
    p.add_argument("--limit", type=int, default=None, help="batas jumlah observasi per takson (untuk uji)")
    p.add_argument("--delay", type=float, default=1.5, help="jeda antar request API (detik)")
    p.add_argument("--size", choices=["original", "medium"], default="original", help="ukuran foto")
    p.add_argument("--quiet", action="store_true", help="sembunyikan log progress")
    return p.parse_args(argv)


def main(argv=None) -> int:
    """Entry point: parse args lalu jalankan pipeline async."""
    args = parse_args(argv)
    # amain diimplementasikan di Task 5 (camoufox).
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Jalankan, verifikasi pass**

Run: `.venv/bin/python selfcheck.py`
Expected: semua `ok:` + `ALL PASS`. Juga cek `--help`:
`.venv/bin/python cli.py --help` → daftar flag tampil, exit 0.

- [ ] **Step 5: Commit**

```bash
git add cli.py selfcheck.py
git commit -m "feat: add cli args, url parsing, metadata writers"
```

---

### Task 5: extractor.py — lapisan network camoufox + wiring amain

**Files:**
- Modify: `extractor.py` (tambah fungsi async), `cli.py` (isi `amain`, `main` pakai `trio.run`)
- Test: `selfcheck.py` (tidak ada test baru — lapisan network diverifikasi end-to-end di Task 6)

**Interfaces:**
- Consumes: `parse_observation_json`, `total_results` (Task 2)
- Produces:
  - `async fetch_taxon_name(request, taxon_id: int) -> str`
  - `async collect_observations(request, taxon_id: int, taxon_name: str, limit: int | None, delay: float, size: str) -> list[Observation]`
  - `async amain(args) -> int` (di `cli.py`)

- [ ] **Step 1: Tambah lapisan network ke extractor.py**

Append ke `extractor.py`:

```python
# --- Lapisan network: session camoufox (hanya di sini yang menyentuh network) ---
import trio


async def fetch_taxon_name(request, taxon_id: int) -> str:
    """Ambil nama takson dari /v1/taxa/{id}; fallback 'taxon-{id}' bila gagal."""
    resp = await request.get(f"https://api.inaturalist.org/v1/taxa/{taxon_id}")
    data = await resp.json()
    taxon = (data.get("results") or [{}])[0]
    return taxon.get("name") or f"taxon-{taxon_id}"


async def collect_observations(request, taxon_id: int, taxon_name: str,
                               limit: int | None, delay: float, size: str) -> list[Observation]:
    """Paginate semua observasi satu takson; berhenti saat semua total_results terambil."""
    observations = []
    page_num = 1
    while True:
        url = (f"https://api.inaturalist.org/v1/observations"
               f"?taxon_id={taxon_id}&page={page_num}&per_page=200&order=asc&order_by=id")
        resp = await request.get(url)
        if resp.status != 200:
            raise RuntimeError(f"API status {resp.status} untuk {url}")
        data = await resp.json()
        observations.extend(parse_observation_json(data, taxon_id, taxon_name, size))
        if limit is not None and len(observations) >= limit:
            return observations[:limit]
        if not data.get("results") or len(observations) >= total_results(data):
            return observations
        page_num += 1
        await trio.sleep(delay)
```

- [ ] **Step 2: Wiring amain di cli.py**

Ganti blok `main` di `cli.py` dengan:

```python
import httpx
import trio
from camoufox.async_api import AsyncCamoufox

from downloader import download_photo, is_downloaded
from extractor import collect_observations, fetch_taxon_name, slugify

METADATA_FIELDS = ["taxon_id", "taxon_name", "observation_id", "species_name",
                   "photo_url", "filename"]


def _log(args, message: str) -> None:
    """Tulis progress ke stderr kecuali --quiet."""
    if not args.quiet:
        print(message, file=sys.stderr)


async def amain(args) -> int:
    """Pipeline utama: tiap takson → paginate → download → metadata."""
    total_ok = total_skipped = total_failed = 0
    async with AsyncCamoufox(headless=True) as browser:
        context = await browser.new_context()
        request = context.request
        for taxon_id in read_taxon_ids(Path(args.input)):
            _log(args, f"Takson {taxon_id}: mengambil nama & observasi...")
            taxon_name = await fetch_taxon_name(request, taxon_id)
            folder = Path(args.out) / slugify(taxon_name)
            folder.mkdir(parents=True, exist_ok=True)
            observations = await collect_observations(
                request, taxon_id, taxon_name, args.limit, args.delay, args.size)
            for obs in observations:
                dest = folder / photo_filename(obs)
                if is_downloaded(dest):
                    total_skipped += 1
                    continue
                if download_photo(obs.photo_url, dest):
                    row = {"taxon_id": obs.taxon_id, "taxon_name": obs.taxon_name,
                           "observation_id": obs.observation_id, "species_name": obs.species_name,
                           "photo_url": obs.photo_url, "filename": dest.name}
                    write_metadata_jsonl(folder / "metadata.jsonl", row)
                    write_metadata_csv(folder / "metadata.csv", row, METADATA_FIELDS)
                    total_ok += 1
                    _log(args, f"  ok: {dest.name}")
                else:
                    total_failed += 1
                    _log(args, f"  gagal: {dest.name}")
        _log(args, f"selesai: {total_ok} diunduh, {total_skipped} dilewati, {total_failed} gagal")
    return 0 if total_failed == 0 else 1


def main(argv=None) -> int:
    """Entry point: parse args lalu jalankan pipeline async."""
    args = parse_args(argv)
    return trio.run(amain, args)
```

Hapus import lama yang tidak dipakai (`import re` tetap dipakai `read_taxon_ids`; `json`/`csv` tetap dipakai). Pastikan `import sys` ada di `cli.py`.

- [ ] **Step 3: Jalankan selfcheck (regresi)**

Run: `.venv/bin/python selfcheck.py`
Expected: semua `ok:` + `ALL PASS` (tidak rusak oleh perubahan ini).

- [ ] **Step 4: Commit**

```bash
git add extractor.py cli.py
git commit -m "feat: wire camoufox session, pagination, and download pipeline"
```

---

### Task 6: E2E — verifikasi download nyata

**Files:**
- Create: `list_url.txt` (contoh dari spec)
- Test: jalankan CLI dengan `--limit 5`

- [ ] **Step 1: Buat list_url.txt**

```
# URL takson — satu per baris (contoh: Serpentes/ular)
https://www.inaturalist.org/observations?taxon_id=146509
```

- [ ] **Step 2: Jalankan run kecil**

```bash
.venv/bin/python cli.py --input list_url.txt --out downloads --limit 5 --size medium
```

⚠️ Run pertama camoufox akan mengunduh binary browser (~100MB). Bila gagal karena binary, ulangi perintah.
Expected: stderr menampilkan `Takson 146509...`, beberapa baris `ok: ...`, lalu `selesai: 5 diunduh, ...`.

- [ ] **Step 3: Verifikasi output**

```bash
find downloads -type f | head -20
.venv/bin/python -c "import json; lines=open('downloads/serpentes/metadata.jsonl').read().splitlines(); print(len(lines), json.loads(lines[0]))"
```

Expected: folder `downloads/serpentes/` berisi ≥5 file `.jpg` + `metadata.jsonl` + `metadata.csv`; metadata baris pertama punya key `taxon_id`, `observation_id`, `photo_url`, `filename`.

- [ ] **Step 4: Uji resume — jalankan ulang**

```bash
.venv/bin/python cli.py --input list_url.txt --out downloads --limit 5 --size medium
```

Expected: baris `selesai: 0 diunduh, 5 dilewati, 0 gagal` — file lama tidak didownload ulang.

- [ ] **Step 5: Commit**

```bash
git add list_url.txt
git commit -m "chore: add example url list"
```

---

## Self-Review (dilakukan sebelum handoff)

**1. Spec coverage:**
- Baca list_url.txt → Task 4 (`read_taxon_ids`) ✓
- Paginasi penuh via session camoufox → Task 5 (`collect_observations`, stop di `total_results`) ✓
- Folder per takson + metadata JSONL/CSV → Task 5 (`amain`) + Task 4 (writers) ✓
- Resume → Task 3 (`is_downloaded`) + Task 5 (skip) ✓
- Politesse delay + retry backoff → Task 3 (`download_photo`) + Task 5 (`trio.sleep`) ✓
- CLI flags (`--input --out --limit --delay --size --quiet`) → Task 4 ✓
- Testing selfcheck → Task 2/3/4; E2E → Task 6 ✓
- Risiko Python 3.14 fallback → Task 1 Step 2 ✓

**2. Placeholder scan:** semua step berisi kode nyata; tidak ada TBD/TODO. Stub `main` di Task 4 adalah antar-task yang secara eksplisit diganti di Task 5, bukan placeholder.

**3. Type consistency:** `Observation(taxon_id, taxon_name, observation_id, species_name, photo_url, photo_index, extension)` — urutan sama di Task 2 (dataclass), Task 3 (`photo_filename`), Task 5 (metadata row). `download_photo(url, dest, client, retries, backoff)` — pemanggil Task 5 pakai positional `obs.photo_url, dest` ✓. `read_taxon_ids(Path)`, `slugify(str)`, `total_results(dict)` konsisten di semua pemakaian.
