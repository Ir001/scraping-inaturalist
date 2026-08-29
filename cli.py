# cli.py — entry point CLI, orchestrasi download + penulisan metadata
import argparse
import csv
import json
import re
import sys
from pathlib import Path

import asyncio
from camoufox.async_api import AsyncCamoufox

from downloader import download_photo, is_downloaded
from extractor import (Observation, collect_observations, fetch_taxon_name,
                       slugify)

METADATA_FIELDS = ["taxon_id", "taxon_name", "observation_id", "species_name",
                   "photo_url", "filename"]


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
    p.add_argument("--limit", type=int, default=None,
                   help="batas jumlah observasi per takson (untuk uji)")
    p.add_argument("--delay", type=float, default=1.5, help="jeda antar request API (detik)")
    p.add_argument("--size", choices=["original", "medium"], default="original",
                   help="ukuran foto")
    p.add_argument("--quiet", action="store_true", help="sembunyikan log progress")
    return p.parse_args(argv)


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
                           "observation_id": obs.observation_id,
                           "species_name": obs.species_name,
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
    return asyncio.run(amain(args))


if __name__ == "__main__":
    raise SystemExit(main())
