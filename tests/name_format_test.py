#!/usr/bin/env python3
"""Synthetic unit tests for culturally localized name formatting in explorer.py."""
import json
import pathlib
import subprocess
import sys
import tempfile

ENGINE = pathlib.Path(__file__).resolve().parent.parent

SYNTHETIC_PEOPLE = [
    # 1. US married woman & generational suffix
    {"id": "us_dad", "gen": 3, "name": "Arthur James Miller Sr.", "birthplace": "Ohio, United States", "sources": ["s1"]},
    {"id": "us_mom", "gen": 3, "name": "Claire (Bennett) Miller", "birthplace": "Ohio, United States", "spouses": [{"id": "us_dad", "status": "confirmed"}], "sources": ["s1"]},
    {"id": "us_son", "gen": 2, "name": "Arthur James Miller Jr.", "birthplace": "Ohio, United States", "parents": [{"id": "us_dad", "status": "confirmed"}, {"id": "us_mom", "status": "confirmed"}], "sources": ["s1"]},
    # 2. Italian woman who stayed in Italy (northern Italy - Lombardy) vs Italian woman emigrated to Australia
    {"id": "it_mom", "gen": 3, "name": "Beatrice (Conti) Rossi", "birthplace": "Milan, Lombardy, Italy", "died": "1950", "sources": ["s1"]},
    {"id": "it_au", "gen": 3, "name": "Giulia (Ferrari) Marino", "birthplace": "Venice, Veneto, Italy", "deathplace": "Melbourne, Australia", "died": "1972", "sources": ["s1"]},
    # 3. Spanish two-surname (Paternal Maternal -> primary = paternal)
    {"id": "es_dad", "gen": 3, "name": "Carlos Mendoza", "birthplace": "Madrid, Spain", "sources": ["s1"]},
    {"id": "es_mom", "gen": 3, "name": "Sofía Vargas", "birthplace": "Madrid, Spain", "spouses": [{"id": "es_dad", "status": "confirmed"}], "sources": ["s1"]},
    {"id": "es_son", "gen": 2, "name": "Diego Alejandro Mendoza Vargas", "birthplace": "Madrid, Spain", "parents": [{"id": "es_dad", "status": "confirmed"}, {"id": "es_mom", "status": "confirmed"}], "sources": ["s1"]},
    {"id": "es_wife", "gen": 2, "name": "Lucía Herrera de Mendoza", "birthplace": "Madrid, Spain", "spouses": [{"id": "es_son", "status": "confirmed"}], "sources": ["s1"]},
    # 3b. Hispanic diaspora / blank-birthplace parents (grandparents in Spanish-speaking country, child born in US or blank birthplace)
    {"id": "es_gp", "gen": 3, "name": "Mateo Navarro", "birthplace": "Caracas, Venezuela", "sources": ["s1"]},
    {"id": "es_par_dad", "gen": 2, "name": "Esteban Navarro Silva", "parents": [{"id": "es_gp", "status": "confirmed"}], "sources": ["s1"]},
    {"id": "es_par_mom", "gen": 2, "name": "Valeria Campos", "spouses": [{"id": "es_par_dad", "status": "confirmed"}], "sources": ["s1"]},
    {"id": "es_us_cousin", "gen": 1, "name": "Esteban Augusto Navarro Campos", "birthplace": "Texas, United States", "parents": [{"id": "es_par_dad", "status": "confirmed"}, {"id": "es_par_mom", "status": "confirmed"}], "sources": ["s1"]},
    {"id": "es_blank_cousin", "gen": 1, "name": "Camila Navarro Campos", "parents": [{"id": "es_par_dad", "status": "confirmed"}, {"id": "es_par_mom", "status": "confirmed"}], "sources": ["s1"]},
    {"id": "es_single_surn", "gen": 1, "name": "Esteban Enoc Navarro", "parents": [{"id": "es_par_dad", "status": "confirmed"}], "sources": ["s1"]},
    # 4. Portuguese / Brazilian two-surname (Maternal Paternal -> primary = paternal/last)
    {"id": "br_dad", "gen": 3, "name": "Pedro Santos", "birthplace": "São Paulo, Brazil", "sources": ["s1"]},
    {"id": "br_mom", "gen": 3, "name": "Ana (Oliveira) Santos", "birthplace": "São Paulo, Brazil", "spouses": [{"id": "br_dad", "status": "confirmed"}], "sources": ["s1"]},
    {"id": "br_son", "gen": 2, "name": "Lucas Gabriel Oliveira Santos", "birthplace": "São Paulo, Brazil", "parents": [{"id": "br_dad", "status": "confirmed"}, {"id": "br_mom", "status": "confirmed"}], "sources": ["s1"]},
    # 5. Dutch 2-word particle & Quebec / France / Icelandic / Arabic birth-surname conventions
    {"id": "nl_man", "gen": 3, "name": "Jan van der Berg", "birthplace": "Amsterdam, Netherlands", "sources": ["s1"]},
    {"id": "nl_woman", "gen": 3, "name": "Hendrika (Bakker) van der Berg", "birthplace": "Utrecht, Netherlands", "spouses": [{"id": "nl_man", "status": "confirmed"}], "sources": ["s1"]},
    {"id": "qc_woman", "gen": 3, "name": "Marie (Tremblay) Gagnon", "birthplace": "Montréal, Quebec", "sources": ["s1"]},
    {"id": "is_woman", "gen": 3, "name": "Katrín (Jónsdóttir) Guðmundsson", "birthplace": "Reykjavík, Iceland", "sources": ["s1"]},
    {"id": "lb_man", "gen": 3, "name": "Tariq Al Mansour", "birthplace": "Beirut, Lebanon", "sources": ["s1"]},
    # 6. East Asian family-first names (CJK spaceless, compound CJK, Hangul, Vietnamese, Romanized with override)
    {"id": "cn_man", "gen": 3, "name": "李明", "birthplace": "Guangdong, China", "sources": ["s1"]},
    {"id": "cn_comp", "gen": 3, "name": "歐陽修", "birthplace": "China", "sources": ["s1"]},
    {"id": "jp_man", "gen": 3, "name": "田中太郎", "birthplace": "Tokyo, Japan", "sources": ["s1"]},
    {"id": "kr_man", "gen": 3, "name": "김철수", "birthplace": "Seoul, Korea", "sources": ["s1"]},
    {"id": "vn_man", "gen": 3, "name": "Nguyễn Văn An", "birthplace": "Hanoi, Vietnam", "sources": ["s1"]},
    {"id": "jp_rom", "gen": 2, "name": "Tanaka Kenji", "birthplace": "Osaka, Japan", "name_order": "family-first", "sources": ["s1"]},
    # 7. Slavic feminine surname graph matching
    {"id": "ru_dad", "gen": 3, "name": "Ivan Petrov", "birthplace": "Russia", "sources": ["s1"]},
    {"id": "ru_dau", "gen": 2, "name": "Anna (Petrova) Smirnova", "birthplace": "Russia", "parents": [{"id": "ru_dad", "status": "confirmed"}], "sources": ["s1"]},
    # 8. Explicit per-person overrides
    {"id": "ov_person", "gen": 1, "name": "Elena (Kowalska) Nowak", "display_name": "Elena Kowalska-Nowak", "surname": "Kowalska-Nowak", "name_note": "Hyphenated surname", "sources": ["s1"]},
]

SYNTHETIC_SOURCES = {"s1": {"title": "Synthetic test record"}}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = pathlib.Path(tmp)
        data_dir = tmp_p / "data"
        out_dir = tmp_p / "out"
        (data_dir).mkdir()
        (out_dir / "api").mkdir(parents=True)
        (data_dir / "people.json").write_text(json.dumps(SYNTHETIC_PEOPLE, ensure_ascii=False), encoding="utf-8")
        (data_dir / "sources.json").write_text(json.dumps(SYNTHETIC_SOURCES, ensure_ascii=False), encoding="utf-8")
        (data_dir / "site.json").write_text(json.dumps({"title": "Synthetic Test Tree", "root_ids": ["us_son"]}), encoding="utf-8")

        subprocess.run(
            [sys.executable, str(ENGINE / "explorer.py"), "--data", str(data_dir), "--out", str(out_dir)],
            check=True,
            stdout=subprocess.DEVNULL,
        )

        # Parse embedded DATA from explorer.html so we verify all fields including ps & ord
        html = (out_dir / "explorer.html").read_text(encoding="utf-8")
        marker = "const D="
        start = html.index(marker) + len(marker)
        end = html.index(",N=D.N,", start)
        N = json.loads(html[start:end])["N"]

        def check(pid, **expected):
            n = N[pid]
            actual = {
                "dn": n.get("dn", n["n"]),
                "ns": n.get("ns"),
                "fn": n.get("fn"),
                "ln": n.get("ln"),
                "ps": n.get("ps"),
                "ord": n.get("ord"),
            }
            for k, want in expected.items():
                got = actual[k]
                assert got == want, f"{pid}.{k}: expected {want!r}, got {got!r} (node={n})"

        # 1. US married woman & suffixes
        check("us_dad", dn="Arthur James Miller Sr.", ln="Miller Sr.")
        check("us_mom", dn="Claire Miller", ns=["born", "Bennett"])
        check("us_son", dn="Arthur James Miller Jr.", ln="Miller Jr.")

        # 2. Italian stayed in Italy vs emigrated to Australia
        check("it_mom", dn="Beatrice Conti", ns=["married", "Rossi"])
        check("it_au", dn="Giulia Marino", ns=["born", "Ferrari"])

        # 3. Spanish two-surname (paternal primary) & de-married
        check("es_son", dn="Diego Alejandro Mendoza Vargas", ln="Mendoza Vargas", ps="Mendoza")
        check("es_wife", dn="Lucía Herrera de Mendoza", ln="Herrera de Mendoza", ps="Herrera")
        check("es_us_cousin", dn="Esteban Augusto Navarro Campos", ln="Navarro Campos", ps="Navarro")
        check("es_blank_cousin", dn="Camila Navarro Campos", ln="Navarro Campos", ps="Navarro")
        check("es_single_surn", dn="Esteban Enoc Navarro", ln=None, ps=None)

        # 4. Portuguese / Brazilian two-surname (paternal/last primary) & birth surname
        check("br_mom", dn="Ana Oliveira", ns=["married", "Santos"])
        check("br_son", dn="Lucas Gabriel Oliveira Santos", ln="Oliveira Santos", ps="Santos")

        # 5. Dutch 2-word particle, Netherlands/Quebec/Iceland birth-surname, Arabic particle
        check("nl_man", dn="Jan van der Berg", ln="van der Berg")
        check("nl_woman", dn="Hendrika Bakker", ns=["married", "van der Berg"])
        check("qc_woman", dn="Marie Tremblay", ns=["married", "Gagnon"])
        check("is_woman", dn="Katrín Jónsdóttir", ns=["married", "Guðmundsson"])
        check("lb_man", dn="Tariq Al Mansour", ln="Al Mansour")

        # 6. East Asian family-first names
        check("cn_man", dn="李明", fn="明", ln="李", ord="f")
        check("cn_comp", dn="歐陽修", fn="修", ln="歐陽", ord="f")
        check("jp_man", dn="田中太郎", fn="太郎", ln="田中", ord="f")
        check("kr_man", dn="김철수", fn="철수", ln="김", ord="f")
        check("vn_man", dn="Nguyễn Văn An", fn="An", ln="Nguyễn", ord="f")
        check("jp_rom", dn="Tanaka Kenji", fn="Kenji", ln="Tanaka", ord="f")

        # 7. Slavic feminine surname graph matching
        check("ru_dau", dn="Anna Smirnova", ns=["born", "Petrova"])

        # 8. Explicit overrides
        check("ov_person", dn="Elena Kowalska-Nowak", ns=["custom", "Hyphenated surname"])

    print("name_format_test passed (all 22 cultural/override assertions OK)")


if __name__ == "__main__":
    main()
