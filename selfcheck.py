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


def test_photo_url_for_size():
    from extractor import photo_url_for_size

    square = {"url": "https://static.inaturalist.org/photos/724152521/square.jpg"}
    assert photo_url_for_size(square, "original") == \
        "https://static.inaturalist.org/photos/724152521/original.jpg"
    assert photo_url_for_size(square, "medium") == \
        "https://static.inaturalist.org/photos/724152521/medium.jpg"
    # URL yang bukan pattern CDN dikembalikan apa adanya
    assert photo_url_for_size({"url": "https://cdn.example/x.png"}, "original") == \
        "https://cdn.example/x.png"
    assert photo_url_for_size({}, "original") is None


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
        result = download_photo("https://static.inaturalist.org/photos/1/original.jpg",
                                dest, client=client)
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
        result = download_photo("https://example.com/a.jpg", dest, client=client,
                                retries=5, backoff=0.01)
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

    obs = Observation(146509, "Trimeresurus insularis", 1001,
                      "Trimeresurus insularis",
                      "https://x/1.jpg", 0, "jpg")
    assert photo_filename(obs) == "1001_0_trimeresurus-insularis.jpg"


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


def test_parse_observation_json():
    from extractor import Observation, parse_observation_json

    data = {
        "results": [
            {
                "id": 1001,
                "taxon": {"name": "Trimeresurus insularis"},
                "photos": [
                    {"url": "https://static.inaturalist.org/photos/1/square.jpg"},
                    {"url": "https://static.inaturalist.org/photos/2/square.jpg"},
                ],
            },
            {"id": 1002, "taxon": None, "photos": []},
        ]
    }
    obs = parse_observation_json(data, 146509, "Trimeresurus insularis", size="original")
    assert len(obs) == 2
    assert obs[0] == Observation(146509, "Trimeresurus insularis", 1001,
                                 "Trimeresurus insularis",
                                 "https://static.inaturalist.org/photos/1/original.jpg", 0, "jpg")
    assert obs[1].photo_index == 1

    obs_medium = parse_observation_json(data, 146509, "Trimeresurus insularis", size="medium")
    assert obs_medium[0].photo_url == "https://static.inaturalist.org/photos/1/medium.jpg"
    assert parse_observation_json({"results": []}, 146509, "Trimeresurus insularis") == []


if __name__ == "__main__":
    for fn in [test_slugify, test_total_results,
               test_photo_url_for_size, test_parse_observation_json,
               test_download_photo, test_download_photo_retry_then_succeed,
               test_is_downloaded,
               test_read_taxon_ids, test_photo_filename, test_metadata_writers]:
        run(fn.__name__, fn)
    print("ALL PASS")
