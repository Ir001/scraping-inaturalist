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
               test_photo_url_for_size, test_parse_observation_json]:
        run(fn.__name__, fn)
    print("ALL PASS")
