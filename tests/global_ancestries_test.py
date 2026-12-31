#!/usr/bin/env python3
"""Regression tests covering global ancestry backgrounds (UK, DACH, Italy, South Asia,
China/Diaspora, Poland/EE, France/Quebec, Brazil/Portugal, Philippines, Africa/Caribbean).
"""
from __future__ import annotations

import pathlib
import sys
import unittest

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import geocoder
import privacy_rules as pr
import research
import research_index as ri
from tools.init_tree import slugify_id


class GlobalAncestriesTest(unittest.TestCase):
    def test_unicode_folding_polish_german_scandinavian(self) -> None:
        self.assertEqual(pr.fold("Władysław Żółkowski"), "wladyslaw zolkowski")
        self.assertEqual(pr.fold("Johann Weiß"), "johann weiss")
        self.assertEqual(ri.fold("Łódź, Poland"), "lodz, poland")
        self.assertEqual(ri.fold("Breslau, Preußen"), "breslau, preussen")
        self.assertEqual(geocoder.norm_key("Łódź"), "lodz")
        self.assertEqual(slugify_id("Władysław Żółkowski", set()), "wladyslaw_zolkowski")
        self.assertEqual(slugify_id("Johann Weiß", set()), "johann_weiss")

    def test_bare_countries_and_living_place_global(self) -> None:
        for country in (
            "Nigeria", "Ghana", "Jamaica", "Barbados", "Philippines",
            "Taiwan", "Hong Kong", "Singapore", "Malaysia",
            "Pakistan", "Bangladesh", "Sri Lanka", "Nepal",
            "Ukraine", "Poland", "Austria", "Deutschland", "Österreich", "Schweiz",
        ):
            self.assertEqual(pr.living_place(country), country, f"living_place({country!r})")
            self.assertTrue(pr.validate_living_career_place(country), f"career_place({country!r})")

        # UK constituent nations align between living_place and validate_living_career_place
        self.assertEqual(pr.living_place("Manchester, Lancashire, England"), "England")
        self.assertEqual(pr.living_place("Cardiff, Glamorgan, Wales"), "Wales")
        self.assertTrue(pr.validate_living_career_place("England"))
        self.assertTrue(pr.validate_living_career_place("Wales"))
        # International admin1 regions validate globally via gazetteer.json
        self.assertTrue(pr.validate_living_career_place("São Paulo, Brazil"))
        self.assertTrue(pr.validate_living_career_place("Azores, Portugal"))

    def test_infer_country_global_and_edge_cases(self) -> None:
        cases = [
            ("Barletta, Puglia", "Italy"),
            ("Messina, Two Sicilies", "Italy"),
            ("Jaro, Iloilo", "Philippines"),
            ("Bacoor, Cavite", "Philippines"),
            ("Manila, Philippine Islands", "Philippines"),
            ("Port of Spain, Trinidad and Tobago", "Trinidad and Tobago"),
            ("Charleston, South Carolina", "USA"),
            ("Lwów, Galicia, Austria-Hungary", "Austria"),
            ("Kraków, Galicia", "Poland"),
            ("Vienna, Austria", "Austria"),
            ("Wien, Österreich", "Austria"),
            ("Trois-Rivières, Nouvelle-France", "Canada"),
            ("Porto Alegre, RS", "Brazil"),
            ("Ponta Delgada, Açores", "Portugal"),
            ("Lahore, Pakistan", "Pakistan"),
            ("Dhaka, East Pakistan", "Bangladesh"),
            ("Colombo, Ceylon", "Sri Lanka"),
            ("Taipei, Taiwan", "Taiwan"),
            ("Singapore", "Singapore"),
            ("Penang, Malaysia", "Malaysia"),
        ]
        for place, expected in cases:
            self.assertEqual(ri.infer_country(place), expected, f"infer_country({place!r})")

    def test_offline_geocoding_global_places(self) -> None:
        gc = geocoder.Geocoder()
        must_resolve = [
            ("Cardiff, Wales", "Cardiff"),
            ("Wales", None),
            ("Bridgetown, Barbados", None),
            ("Singapore", None),
            ("Hong Kong", None),
            ("Barletta, Puglia, Italy", "Puglia"),
            ("Ponta Delgada, Açores, Portugal", "Açores"),
            ("Manila, Philippine Islands", None),
            ("Québec, Nouvelle-France", "Québec"),
            ("Montréal, Québec, Canada", "Montreal"),
            ("Amritsar, Punjab, British India", "Punjab"),
            ("Dacca, East Bengal, British India", "Dhaka"),
            ("Accra, Gold Coast", None),
            ("Lwów, Galicia, Austria-Hungary", None),
            ("Łódź, Poland", None),
        ]
        for place, expected_label in must_resolve:
            ll, label, level, src = gc.resolve(place)
            self.assertIsNotNone(ll, f"Failed to geocode {place!r}")
            if expected_label is not None:
                self.assertEqual(label, expected_label, f"Unexpected label for {place!r}: got {label!r}")

    def test_split_name_and_short_surname_variants(self) -> None:
        self.assertEqual(research.split_name("Giuseppe Di Marco"), ("Giuseppe", "Di Marco"))
        self.assertEqual(research.split_name("Juan de la Cruz"), ("Juan", "de la Cruz"))
        self.assertEqual(research.split_name("José Ferreira da Silva Filho"), ("José", "da Silva"))
        self.assertEqual(research.split_name("Filemón Sotto y Yap"), ("Filemón", "Sotto"))
        self.assertEqual(research.split_name("Marcelino Antonio de Sotto y Legazpi"), ("Marcelino", "de Sotto"))
        self.assertEqual(research.split_name("Jean-Baptiste Gagnon dit Belzile"), ("Jean-Baptiste", "Gagnon"))
        self.assertEqual(research.split_name("黃金山"), ("金山", "黃"))
        self.assertEqual(research.split_name("歐陽修"), ("修", "歐陽"))
        self.assertEqual(research.split_name("Wong Kim Ark", name_order="family-first"), ("Kim Ark", "Wong"))

        # Short surname variant expansion (e.g. Wu/Ng/Goh, Li/Lee)
        expanded = research.expand_terms("Ng", folded_groups=[["wu", "ng", "goh"]])
        self.assertIn("wu", expanded)
        self.assertIn("goh", expanded)

        # 2-word Lusophone surname "Neto" is not stripped; spaced CJK defaults to family-first
        self.assertEqual(research.split_name("Agostinho Neto"), ("Agostinho", "Neto"))
        self.assertEqual(research.split_name("黃 金山"), ("金山", "黃"))
        self.assertEqual(research.split_name("司徒 雷登"), ("雷登", "司徒"))

    def test_russia_cyrillic_and_round2_regressions(self) -> None:
        # Cyrillic transliteration in init_tree slugify_id
        self.assertEqual(slugify_id("Иван Петрович Смирнов", set()), "ivan_petrovich_smirnov")

        # research.validate_living_career_place delegates to privacy_rules (global admin1 + oblast + aliases)
        for place in (
            "Maharashtra, India", "Guangdong, China", "Bayern, Germany", "Bayern, Deutschland",
            "Puglia, Italy", "São Paulo, Brasil", "Lagos, Nigeria", "Bretagne, France",
            "Sverdlovsk Oblast, Russia", "District of Columbia, United States",
        ):
            self.assertTrue(research.validate_living_career_place(place), f"research.validate({place!r})")

        # Living place & PII regexes (UK DD/MM/YYYY, French & Portuguese streets, D.C., Canadian postal)
        self.assertEqual(pr.living_place("Washington, D.C."), "District of Columbia, United States")
        self.assertEqual(pr.living_place("Munich, Bayern, Germany"), "Bayern, Germany")
        self.assertTrue(pr.check_living_pii_text("Born 25/04/1982", "notes"))
        self.assertTrue(pr.check_living_pii_text("Lives at 12 rue de la Paix", "notes"))
        self.assertTrue(pr.check_living_pii_text("Lives at Rua Augusta, 1200", "notes"))
        self.assertTrue(pr.check_living_pii_text("Postal H2X 1Y4", "notes"))

        # Geocoder Round 2 fixes (New France, Atlanta GA vs Caucasus, Northern Ireland, Zaire, Trinidad, Russia)
        gc = geocoder.Geocoder()
        ll, label, level, _ = gc.resolve("Montréal, Nouvelle-France")
        self.assertEqual(label, "Montreal")
        ll, label, level, _ = gc.resolve("Atlanta, Georgia")
        self.assertEqual(label, "Georgia")
        self.assertLess(ll[1], 0)  # Western hemisphere (US Georgia, not Caucasus)
        ll, label, level, _ = gc.resolve("Northern Ireland")
        self.assertEqual(label, "Northern Ireland")
        self.assertTrue(gc.needs_geocoding("Bath, England"))
        self.assertIsNotNone(gc.resolve("Kinshasa, Zaire")[0])
        self.assertEqual(ri.infer_country("Port of Spain, Trinidad"), "Trinidad and Tobago")
        self.assertEqual(gc.resolve("Yekaterinburg, Sverdlovsk Oblast, Russia")[1], "Yekaterinburg")
        self.assertEqual(gc.resolve("Stalingrad, USSR")[1], "Stalingrad")
        self.assertEqual(gc.resolve("Hong Kong, China")[2], "locality")
        self.assertEqual(ri.infer_country("Stalingrad"), "Russia")

    def test_wave2_mena_korea_vietnam_nordic_balkans_hispanoamerica(self) -> None:
        # Turkish dotless i, Nordic æ/ð/þ, Greek/Serbian/Arabic slug transliteration
        self.assertEqual(pr.fold("İsmail Işık"), "ismail isik")
        self.assertEqual(pr.fold("Jón Sigurðsson"), "jon sigurdsson")
        self.assertEqual(pr.fold("Kåre Bærum"), "kare baerum")
        self.assertEqual(slugify_id("İsmail Işık", set()), "ismail_isik")
        self.assertEqual(slugify_id("Jón Sigurðsson", set()), "jon_sigurdsson")
        self.assertEqual(slugify_id("Γεώργιος Παπαδόπουλος", set()), "georgios_papadopoylos")
        self.assertEqual(slugify_id("جبران خليل جبران", set()), "jbran_khlyl_jbran")

        # Hangul & Vietnamese split_name + Arabic particles
        self.assertEqual(research.split_name("김구"), ("구", "김"))
        self.assertEqual(research.split_name("남궁민"), ("민", "남궁"))
        self.assertEqual(research.split_name("Nguyễn Văn Trỗi"), ("Văn Trỗi", "Nguyễn"))
        self.assertEqual(research.split_name("Fatima al-Beltagi"), ("Fatima", "al-Beltagi"))

        # Spanish living DOB & LatAm streets (Carrera/Jirón) caught by privacy_rules
        self.assertTrue(pr.check_living_pii_text("Nacido el 24 de agosto de 1985", "notes"))
        self.assertTrue(pr.check_living_pii_text("Carrera 7 #32-16, Bogotá", "notes"))
        self.assertTrue(pr.check_living_pii_text("Jirón de la Unión 450, Lima", "notes"))

        # Wave 2 global country inference & offline geocoding
        self.assertEqual(ri.infer_country("Carolina, Puerto Rico"), "Puerto Rico")
        self.assertEqual(ri.infer_country("Santo Domingo, República Dominicana"), "Dominican Republic")
        self.assertEqual(ri.infer_country("Tehran, Persia"), "Iran")
        self.assertEqual(ri.infer_country("تهران، ایران"), "Iran")
        self.assertEqual(ri.infer_country("Beirut, Ottoman Empire"), "Lebanon")
        self.assertEqual(ri.infer_country("Damascus, Ottoman Empire"), "Syria")
        self.assertEqual(ri.infer_country("Jerusalem, Ottoman Empire"), "Palestine")
        self.assertEqual(ri.infer_country("Helsinki, Grand Duchy of Finland"), "Finland")
        self.assertEqual(ri.infer_country("Reykjavík, Ísland"), "Iceland")
        self.assertNotEqual(ri.infer_country("Charlottetown, Prince Edward Island"), "Iceland")
        self.assertNotEqual(ri.infer_country("Staten Island"), "Iceland")
        self.assertEqual(ri.infer_country("Θεσσαλονίκη, Ελλάδα"), "Greece")
        self.assertEqual(ri.infer_country("Αθήνα Ελλάς"), "Greece")
        self.assertEqual(ri.infer_country("Λεμεσός, Κύπρος (Ottoman)"), "Cyprus")
        self.assertEqual(ri.infer_country("Nghệ An, French Indochina"), "Vietnam")
        self.assertEqual(ri.infer_country("서울, 대한민국"), "South Korea")
        self.assertEqual(ri.infer_country("서울"), "South Korea")
        self.assertEqual(ri.infer_country("평양"), "North Korea")
        self.assertEqual(ri.infer_country("Hwanghae, Korea"), "North Korea")
        self.assertEqual(ri.infer_country("Pyongyang, Joseon"), "North Korea")

        gc = geocoder.Geocoder()
        for place in (
            "Beirut, Ottoman Empire", "Tehran, Persia", "Smyrna, Ottoman Empire",
            "Helsinki, Grand Duchy of Finland", "Trondheim, Trøndelag, Norge",
            "Århus, Jylland, Danmark", "Reykjavík, Ísland",
            "Central Macedonia, Greece", "Belgrade, Yugoslavia",
            "Santo Domingo, República Dominicana", "La Habana, Cuba", "Quito, Ecuador",
            "Seoul, Korea", "Saigon, South Vietnam", "Nghệ An, French Indochina",
            "Gyeonggi-do, South Korea",
        ):
            self.assertIsNotNone(gc.resolve(place)[0], f"Failed to geocode {place!r}")
        self.assertEqual(gc.resolve("Hwanghae, Korea")[1], "Hwanghae")
        self.assertEqual(gc.resolve("Hwanghae, Joseon")[1], "Hwanghae")
        self.assertEqual(gc.resolve("Pyongyang, Joseon")[1], "Pyongyang")
        self.assertIsNotNone(gc.resolve("Amman، Jordan")[0])
        self.assertTrue(pr.validate_living_career_place("Central Macedonia, Greece"))
        self.assertTrue(pr.validate_living_career_place("Trøndelag, Norway"))
        self.assertTrue(pr.validate_living_career_place("Gyeonggi-do, South Korea"))

    def test_native_script_cyrillic_chinese_indic_japanese(self) -> None:
        # Python fold() preserves Indic viramas & Japanese dakuten while folding Latin/Arabic diacritics
        self.assertEqual(ri.fold("दिल्ली, भारत"), "दिल्ली, भारत")
        self.assertEqual(ri.fold("முருகன் சுப்பிரமணியன்"), "முருகன் சுப்பிரமணியன்")
        self.assertEqual(ri.fold("やまだたろう"), "やまだたろう")
        self.assertEqual(pr.fold("ヤマダタロウ"), "ヤマダタロウ")
        self.assertEqual(geocoder.norm_key("やまだ"), "やまだ")

        # Transliteration for Indic & Cyrillic (й/ї)
        self.assertEqual(slugify_id("रामेश्वर प्रसाद शर्मा", set()), "rameshvr_prsad_shrma")
        self.assertEqual(slugify_id("রবীন্দ্রনাথ ঠাকুর", set()), "rbindrnath_thakur")
        self.assertEqual(slugify_id("Юрій Їжакевич", set()), "yuriy_yizhakevich")

        # Name splitting: Japanese fullwidth space/2-char/3-char, East Slavic ФИО, South Indian initials
        self.assertEqual(research.split_name("山田　太郎"), ("太郎", "山田"))
        self.assertEqual(research.split_name("山田太郎"), ("太郎", "山田"))
        self.assertEqual(research.split_name("長谷川健太"), ("健太", "長谷川"))
        self.assertEqual(research.split_name("Ёжиков Фёдор Семёнович"), ("Фёдор Семёнович", "Ёжиков"))
        self.assertEqual(research.split_name("S. Ramanujan"), ("Ramanujan", ""))
        self.assertEqual(research.split_name("A. P. J. Abdul Kalam"), ("Abdul", "Kalam"))

        # Living privacy: Cyrillic/CJK/Wareki exact DOBs, street addresses, 2-digit JP phones, Urdu/CJK commas
        self.assertTrue(pr.check_living_pii_text("15 мая 1988", "notes"))
        self.assertTrue(pr.check_living_pii_text("ул. Ленина 15, Москва", "notes"))
        self.assertTrue(pr.check_living_pii_text("1985年8月24日生まれ", "notes"))
        self.assertTrue(pr.check_living_pii_text("昭和60年8月24日生まれ", "notes"))
        self.assertTrue(pr.check_living_pii_text("北京市朝阳区建国路88号", "notes"))
        self.assertTrue(pr.check_living_pii_text("東京都渋谷区神宮前1丁目2番3号", "notes"))
        self.assertTrue(pr.check_living_pii_text("電話: 03-1234-5678", "notes"))
        self.assertTrue(pr.is_child_person({"born": "令和3年4月1日", "gen": 0}))
        self.assertTrue(pr.is_living_privacy({"born": "昭和30年5月12日", "gen": 4}))
        self.assertEqual(pr.living_place("لاہور، پاکستان"), "پاکستان")
        self.assertEqual(pr.living_place("台北市，台灣"), "台灣")
        self.assertTrue(pr.validate_living_career_place("महाराष्ट्र, भारत"))
        self.assertTrue(pr.validate_living_career_place("Свердловская область, Россия"))
        self.assertTrue(pr.validate_living_career_place("Hiroshima-ken, Japan"))

        # Native-script country inference & offline geocoding
        for place, exp in (
            ("Київ, Україна", "Ukraine"),
            ("Мінськ, Білорусь", "Belarus"),
            ("Санкт-Петербург, Российская империя", "Russia"),
            ("广东省台山市", "China"),
            ("台北市，台灣", "Taiwan"),
            ("東京都渋谷区、日本", "Japan"),
            ("Okinawa, Ryukyu Kingdom", "Japan"),
            ("मुंबई, महाराष्ट्र, भारत", "India"),
            ("لاہور، پاکستان", "Pakistan"),
            ("ঢাকা, বাংলাদেশ", "Bangladesh"),
            ("Lahore, British India", "Pakistan"),
            ("Dacca, British India", "Bangladesh"),
        ):
            self.assertEqual(ri.infer_country(place), exp, f"infer_country({place!r})")

        gc = geocoder.Geocoder()
        for place in (
            "Москва, Россия", "Київ, Україна", "Мінськ, Білорусь",
            "广东省台山市", "台北市，台灣", "東京都渋谷区、日本",
            "Hiroshima-ken, Japan", "Edo, Japan", "Okinawa, Ryukyu Kingdom",
            "मुंबई, महाराष्ट्र, भारत", "لاہور، پاکستان", "ঢাকা, বাংলাদেশ",
            "Lahore, British India",
        ):
            self.assertIsNotNone(gc.resolve(place)[0], f"Failed to geocode {place!r}")
        self.assertEqual(gc.resolve("Hiroshima-ken, Japan")[1], "Hiroshima")
        self.assertEqual(gc.resolve("Lahore, British India")[1], "Lahore")
        self.assertEqual(ri.infer_country("சென்னை, தமிழ்நாடு, இந்தியா"), "India")
        self.assertIsNotNone(gc.resolve("சென்னை, தமிழ்நாடு, இந்தியா")[0])
        self.assertTrue(pr.validate_living_career_place("இந்தியா"))
        self.assertTrue(ri.is_child_person({"born": "令和3年4月1日", "living": True, "gen": 1}))

    def test_wave3_exhaustive_calendars_scripts_and_heritages(self) -> None:
        # Hebrew niqqud & Hawaiian ʻokina folding
        self.assertEqual(pr.fold("שָׁלוֹם"), pr.fold("שלום"))
        self.assertEqual(pr.fold("ייִדיש"), pr.fold("יידיש"))
        self.assertEqual(pr.fold("Kaʻiulani Kalākaua"), "kaiulani kalakaua")
        self.assertEqual(ri.fold("Hilo, Hawaiʻi"), "hilo, hawaii")

        # Thai Buddhist Era (-543) & Hebrew 5xxx (-3760) calendar years
        self.assertEqual(pr.extract_year("พ.ศ. 2530"), 1987)
        self.assertEqual(pr.extract_year("พ.ศ. ๒๕๓๐"), 1987)
        self.assertEqual(pr.extract_year("พฤษภาคม 2530"), 1987)
        self.assertEqual(pr.extract_year("15 พ.ค. 2530"), 1987)
        self.assertFalse(pr.is_child_person({"born": "พ.ศ. 2530", "living": True}))
        self.assertTrue(pr.is_child_person({"born": "15 พฤษภาคม 2564", "living": True}))
        self.assertEqual(pr.extract_year("5680"), 1920)
        self.assertFalse(pr.is_child_person({"born": "5680"}))
        self.assertFalse(pr.is_living_privacy({"born": "5600"}))

        # Multilingual living DOBs & street addresses
        for pii in (
            "15 mars 1988", "15. März 1988", "15 marzo 1988", "15 marca 1988",
            "15 maart 1988", "1985. augusztus 24.", "15. března 1988", "15. listopadu 1988",
            "15 de março de 1988", "15 de maio de 1988", "15 de setembro de 1988",
            "24 Agustus 1985", "15 במאי 1988", "15 พฤษภาคม 2564", "15 พ.ค. 2530", "14 Mei 1985",
            "Via Roma 15, Milano", "ul. Marszałkowska 10, Warszawa",
            "Kerkstraat 12, Amsterdam", "Váci utca 15, Budapest",
            "Jalan Sudirman 15, Jakarta", "רחוב הרצל 15, תל אביב", "רח׳ דיזנגוף 50",
            "03-5551234", "050-1234567", "+972-3-5551234",
            "Born in Hilo, Hawaiʻi.",
        ):
            self.assertTrue(pr.check_living_pii_text(pii, "notes"), f"Missed PII: {pii!r}")

        # Country of Georgia vs Georgia, USA + Hawaiʻi living_place + Latin Uzbek
        self.assertEqual(pr.living_place("Tbilisi, Georgia"), "Georgia")
        self.assertEqual(pr.living_place("Batumi, Georgia"), "Georgia")
        self.assertEqual(pr.living_place("Atlanta, Georgia"), "Georgia, United States")
        self.assertEqual(pr.living_place("Hilo, Hawaiʻi"), "Hawaii, United States")
        self.assertEqual(ri.infer_country("Tbilisi, Georgia"), "Georgia")
        self.assertEqual(ri.infer_country("Batumi, Georgia"), "Georgia")
        self.assertEqual(ri.infer_country("Georgia"), "Georgia")
        self.assertEqual(ri.infer_country("Toshkent, Oʻzbekiston"), "Uzbekistan")

        # Patronymics, Dutch tussenvoegsel, transliteration
        self.assertEqual(research.split_name("Siti binti Hassan"), ("Siti", "binti Hassan"))
        self.assertEqual(research.split_name("Rivka bat Moshe"), ("Rivka", "bat Moshe"))
        self.assertEqual(research.split_name("Jan van 't Hof"), ("Jan", "van 't Hof"))
        self.assertEqual(research.split_name("Назарбаев Нұрсұлтан Әбішұлы"), ("Нұрсұлтан Әбішұлы", "Назарбаев"))
        self.assertEqual(slugify_id("Արամ Խաչատրյան", set()), "aram_khachatryan")
        self.assertEqual(slugify_id("გიორგი ბერიძე", set()), "giorgi_beridze")
        self.assertEqual(slugify_id("דוד בן-גוריון", set()), "dvd_bn_gvryvn")
        self.assertEqual(slugify_id("አበበ ቢቂላ", set()), "abebe_biqila")

        # Wave 3 country inference & offline geocoding
        for place, exp in (
            ("Batavia, Dutch East Indies", "Indonesia"),
            ("Bangkok, Siam", "Thailand"),
            ("กรุงเทพมหานคร, ประเทศไทย", "Thailand"),
            ("Kuala Lumpur, Malaya", "Malaysia"),
            ("תל אביב, ישראל", "Israel"),
            ("Salonika, Ottoman Empire", "Greece"),
            ("Vilna, Russian Empire", "Lithuania"),
            ("Kishinev, Bessarabia", "Moldova"),
            ("Czernowitz, Bukovina", "Ukraine"),
            ("Երևան, Հայաստան", "Armenia"),
            ("თბილისი, საქართველო", "Georgia"),
            ("Tiflis, Russian Empire", "Georgia"),
            ("Алматы, Қазақстан", "Kazakhstan"),
            ("Ташкент, Ўзбекистон", "Uzbekistan"),
            ("Bakı, Azərbaycan", "Azerbaijan"),
            ("አዲስ አበባ, ኢትዮጵያ", "Ethiopia"),
            ("Kaapstad, Suid-Afrika", "South Africa"),
            ("Pretoria, Transvaal", "South Africa"),
            ("Rotorua, Aotearoa", "New Zealand"),
            ("Honolulu, Kingdom of Hawaii", "USA"),
            ("Tahlequah, Cherokee Nation, Indian Territory", "USA"),
            ("Brno, Česká republika", "Czech Republic"),
        ):
            self.assertEqual(ri.infer_country(place), exp, f"infer_country({place!r})")

        gc = geocoder.Geocoder()
        for place in (
            "Batavia, Dutch East Indies", "Bangkok, Siam", "กรุงเทพมหานคร, ประเทศไทย",
            "תל אביב, ישראל", "Salonika, Ottoman Empire", "Kishinev, Bessarabia",
            "Czernowitz, Bukovina", "Tiflis, Russian Empire", "Batumi, Georgia",
            "Երևան, Հայաստան", "თბილისი, საქართველო", "Алматы, Қазақстан",
            "Ташкент, Ўзбекистон", "Bakı, Azərbaycan", "አዲስ አበባ, ኢትዮጵያ",
            "Kaapstad, Suid-Afrika", "Pretoria, Transvaal", "Hilo, Hawaiʻi",
            "Honolulu, Kingdom of Hawaii", "Rotorua, Aotearoa",
            "Tahlequah, Cherokee Nation, Indian Territory", "Brno, Česká republika",
        ):
            self.assertIsNotNone(gc.resolve(place)[0], f"Failed to geocode {place!r}")


if __name__ == "__main__":
    unittest.main()
