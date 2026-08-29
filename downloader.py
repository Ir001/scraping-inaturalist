# downloader.py — download file foto via httpx dengan retry exponential-backoff
import time
from pathlib import Path

import httpx


def download_photo(url: str, dest: Path, client=None, retries: int = 5,
                   backoff: float = 2.0) -> Path | None:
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
