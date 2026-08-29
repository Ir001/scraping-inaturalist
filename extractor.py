# extractor.py — parsing data observasi iNaturalist (logika murni, tanpa network)
import re
from dataclasses import dataclass
from urllib.parse import urlparse

_SIZES = ("square", "small", "medium", "large", "original")
_SIZE_RE = re.compile(r"^(.*/)(?:square|small|medium|large|original)\.([a-z0-9]+)$", re.IGNORECASE)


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


def photo_url_for_size(photo: dict, size: str) -> str | None:
    """Ambil URL foto pada ukuran tertentu.

    Respons API hanya memberi `url` ukuran square; ukuran lain didapat
    dengan mengganti segmen ukuran pada path CDN static.inaturalist.org.
    URL di luar pattern itu dikembalikan apa adanya.
    """
    url = photo.get("url")
    if not url:
        return None
    m = _SIZE_RE.match(url)
    if m:
        return f"{m.group(1)}{size}.{m.group(2)}"
    return url


def parse_observation_json(data: dict, taxon_id: int, taxon_name: str,
                           size: str = "original") -> list[Observation]:
    """Parse respons JSON /v1/observations menjadi daftar Observation per foto."""
    observations = []
    for obs in data.get("results", []):
        obs_id = obs.get("id")
        taxon = obs.get("taxon") or {}
        species_name = taxon.get("name") or "unknown"
        for i, photo in enumerate(obs.get("photos") or []):
            url = photo_url_for_size(photo, size)
            if not url:
                continue
            ext = urlparse(url).path.rsplit(".", 1)[-1].lower() or "jpg"
            observations.append(Observation(taxon_id, taxon_name, obs_id,
                                            species_name, url, i, ext))
    return observations
