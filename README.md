# iNaturalist Snake Image Scraper

A Python CLI that automatically downloads snake images (or any other taxon) from
[iNaturalist](https://www.inaturalist.org) based on a list of taxon URLs in
`list_url.txt`. Each URL contains one `taxon_id` (e.g.
`https://www.inaturalist.org/observations?taxon_id=146509` = *Trimeresurus insularis*).

All observations for each taxon are fully paginated, every photo is downloaded,
and per-photo metadata is saved as `metadata.jsonl` and `metadata.csv`.

## Architecture

| File | Role |
|---|---|
| [cli.py](cli.py) | Entry point, CLI arguments, download orchestration + metadata |
| [extractor.py](extractor.py) | iNaturalist API response parsing + pagination via a camoufox session |
| [downloader.py](downloader.py) | Photo file download via `httpx` with retry & resume |
| [selfcheck.py](selfcheck.py) | Framework-free self-check (plain asserts) |

## Requirements

- Python 3.14 or 3.12
- `git`
- Internet connection (to download the browser binary + photos)

## Git Clone

```bash
git clone git@github.com:Ir001/scraping-inaturalist.git
cd scraping-inaturalist
```

## Installing Libraries

Create a virtual environment and install dependencies from `requirements.txt`:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

> ⚠️ The first run downloads the Camoufox browser binary (~100 MB)
> automatically the first time the CLI is executed. Be patient — it only happens once.

> If Python 3.14 causes problems during `pip install`, use Python 3.12:
> `uv python install 3.12 && uv venv --python 3.12 .venv`, then re-run `pip install`.

## Usage

### 1. Prepare the URL list

Fill `list_url.txt` — one URL per line (`#` lines are comments and are ignored):

```
# Taxon URLs — one per line
https://www.inaturalist.org/observations?taxon_id=146509
```

### 2. Run the CLI

```bash
.venv/bin/python cli.py --input list_url.txt --out downloads
```

Result: a `downloads/<taxon-slug>/` folder containing photos + metadata.

### CLI Options

| Flag | Default | Purpose |
|---|---|---|
| `--input PATH` | `list_url.txt` | File containing the taxon URL list |
| `--out PATH` | `downloads` | Output folder |
| `--limit N` | unlimited | Limit observations per taxon (for quick testing) |
| `--delay SECONDS` | `1.5` | Delay between API requests (politeness) |
| `--size {original,medium}` | `original` | Photo size (medium is much lighter) |
| `--quiet` | off | Hide progress log |

### Examples

Quick test — 5 photos at medium size:

```bash
.venv/bin/python cli.py --input list_url.txt --out downloads --limit 5 --size medium
```

Full download of all original photos from every URL in `list_url.txt`:

```bash
.venv/bin/python cli.py --input list_url.txt --out downloads
```

### Resume

The CLI can be safely interrupted (Ctrl+C) and re-run — photos already
downloaded are skipped (not re-downloaded).

## Output Structure

```
downloads/
  <taxon-slug>/
    <obs_id>_<idx>_<species-slug>.jpg   # photo
    metadata.jsonl                       # one JSON line per photo
    metadata.csv                         # same columns as jsonl
```

Example `metadata.jsonl` line:

```json
{"taxon_id": 146509, "taxon_name": "Trimeresurus insularis", "observation_id": 116641, "species_name": "Trimeresurus insularis", "photo_url": "https://static.inaturalist.org/photos/167065/medium.JPG", "filename": "116641_0_trimeresurus-insularis.jpg"}
```

## Running the Self-Check

```bash
.venv/bin/python selfcheck.py
```

Expected: all `ok: ...` lines followed by `ALL PASS`.
