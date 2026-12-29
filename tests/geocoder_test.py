#!/usr/bin/env python3
"""Unit tests for the scalable offline-first geocoder and integrity guard."""
import json
import pathlib
import sys
import tempfile

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENGINE_ROOT))

from geocoder import Geocoder, audit_birthplaces


def test_gazetteer_admin1_and_disambiguation():
    gc = Geocoder()
    # Venezuelan states resolve offline via built-in Admin-1 gazetteer
    ll, pl, level, src = gc.resolve("Nueva Esparta, Venezuela")
    assert ll is not None and 10.5 < ll[0] < 11.5 and -65.0 < ll[1] < -63.0, (ll, pl)
    assert pl == "Nueva Esparta" and level == "region" and src == "gazetteer"

    # Accent-insensitive match
    ll, pl, level, src = gc.resolve("Bolivar, Venezuela")
    assert pl == "Bolívar" and level == "region" and src == "gazetteer"

    # Country-scoped disambiguation: Sucre in Venezuela vs Sucre in Colombia
    ll_ve, pl_ve, _, _ = gc.resolve("Sucre, Venezuela")
    ll_co, pl_co, _, _ = gc.resolve("Sucre, Colombia")
    assert pl_ve == "Sucre" and pl_co == "Sucre"
    assert abs(ll_ve[1] - ll_co[1]) > 5.0, (ll_ve, ll_co)

    # Isla de Margarita sub-region beats country fallback even offline
    ll, pl, level, src = gc.resolve("Altagracia, Isla de Margarita, Nueva Esparta, Venezuela")
    assert pl == "Isla de Margarita" and level == "region" and src == "gazetteer"

    # Bare country resolves at country level
    ll, pl, level, src = gc.resolve("Venezuela")
    assert pl == "Venezuela" and level == "country"


def test_new_york_city_is_not_the_state_centroid():
    g = Geocoder()
    for place, label in [("Brooklyn, New York", "Brooklyn"), ("Manhattan, New York, United States", "Manhattan"),
                         ("New York, New York", "New York City"), ("New York City, NY", "New York City")]:
        ll, pl, level, _ = g.resolve(place)
        assert pl == label and level == "locality" and ll[0] < 41, (place, ll, pl)
    ll, pl, level, _ = g.resolve("New York, United States")
    assert pl == "New York" and level == "region", (ll, pl)


def test_cache_and_nominatim_peeling():
    with tempfile.TemporaryDirectory() as tmp:
        td = pathlib.Path(tmp)
        gc = Geocoder(td, {})
        calls = []

        def fake_fetch(q):
            calls.append(q)
            if q == "Altagracia, Isla de Margarita, Nueva Esparta, Venezuela":
                return {"lat": "11.1058", "lon": "-63.9381", "addresstype": "town"}
            if q == "San Sebastián de Tacarigua, Isla de Margarita, Nueva Esparta, Venezuela":
                return {"lat": "11.0531", "lon": "-63.9169", "addresstype": "village"}
            return None

        added = gc.geocode_missing(
            [
                "Los Hatos (Altagracia), Isla de Margarita, Nueva Esparta, Venezuela",
                "San Sebastián de Tacarigua, Isla de Margarita, Nueva Esparta, Venezuela",
                "Nueva Esparta, Venezuela",  # already region-level 2-part -> skipped
                "Venezuela",                 # bare country -> skipped
            ],
            fetcher=fake_fetch,
            verbose=False,
        )
        assert "Nueva Esparta, Venezuela" not in added
        assert "Venezuela" not in added
        assert added["Los Hatos (Altagracia), Isla de Margarita, Nueva Esparta, Venezuela"]["label"] == "Altagracia"
        assert added["San Sebastián de Tacarigua, Isla de Margarita, Nueva Esparta, Venezuela"]["label"] == "San Sebastián de Tacarigua"
        assert (td / "geocode_cache.json").exists()

        # Fresh Geocoder instance loads from geocode_cache.json offline
        gc2 = Geocoder(td, {})
        ll, pl, level, src = gc2.resolve("San Sebastián de Tacarigua, Isla de Margarita, Nueva Esparta, Venezuela")
        assert pl == "San Sebastián de Tacarigua" and level == "locality" and src == "cache"
        assert abs(ll[0] - 11.0531) < 1e-4

        # Second geocode_missing call should do zero network calls
        calls.clear()
        added2 = gc2.geocode_missing(
            ["San Sebastián de Tacarigua, Isla de Margarita, Nueva Esparta, Venezuela"],
            fetcher=fake_fetch,
            verbose=False,
        )
        assert added2 == {} and calls == []


def test_audit_birthplaces_catches_gaps():
    with tempfile.TemporaryDirectory() as tmp:
        td = pathlib.Path(tmp)
        people = [
            {"id": "ok_state", "name": "A", "birthplace": "Nueva Esparta, Venezuela", "died": "1990"},
            {"id": "ok_country", "name": "B", "birthplace": "Venezuela", "died": "1950"},
            {"id": "ok_unknown", "name": "C", "birthplace": "Unknown", "died": "1950"},
            {"id": "bad_unmapped", "name": "D", "birthplace": "Nowhereville, Fantasia", "died": "1950"},
            {"id": "bad_fallback", "name": "E", "birthplace": "TinyHamlet, Venezuela", "died": "1950"},
        ]
        (td / "people.json").write_text(json.dumps(people), encoding="utf-8")
        issues = audit_birthplaces(td, {})
        assert len(issues) == 2, issues
        assert any("Nowhereville, Fantasia" in m for m in issues), issues
        assert any("TinyHamlet, Venezuela" in m for m in issues), issues


if __name__ == "__main__":
    test_gazetteer_admin1_and_disambiguation()
    test_new_york_city_is_not_the_state_centroid()
    test_cache_and_nominatim_peeling()
    test_audit_birthplaces_catches_gaps()
    print("geocoder_test.py: ALL PASSED")
