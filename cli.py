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
    p.add_argument("--limit", type=int, default=None,
                   help="batas jumlah observasi per takson (untuk uji)")
    p.add_argument("--delay", type=float, default=1.5, help="jeda antar request API (detik)")
    p.add_argument("--size", choices=["original", "medium"], default="original",
                   help="ukuran foto")
    p.add_argument("--quiet", action="store_true", help="sembunyikan log progress")
    return p.parse_args(argv)


def main(argv=None) -> int:
    """Entry point: parse args lalu jalankan pipeline async."""
    args = parse_args(argv)
    # amain diimplementasikan di Task 5 (camoufox).
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
