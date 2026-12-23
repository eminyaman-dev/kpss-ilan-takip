#!/usr/bin/env python3
"""Çevrimdışı birim testleri: scripts/scrape.py mantığını doğrular."""

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scrape  # noqa: E402


def test_cities():
    assert scrape.detect_cities("Karabük Belediyesi Şoför Alımı") == ["Karabük"]
    assert scrape.detect_cities("Devlet Arşivleri İstanbul Personel Alımı") == ["İstanbul"]
    assert scrape.detect_cities("ÖSYM KPSS-2026/2 Ortaöğretim Tercih Kılavuzu") == ["Türkiye Geneli"]
    assert scrape.detect_cities("Mardin Artuklu Üniversitesi Destek Personeli Alımı") == []
    assert scrape.detect_cities("Bursa Teknik Üniversitesi Personel Alımı") == []
    assert scrape.detect_cities("Atatürk Üniversitesi Erzurum İşçi Alımı") == []


def test_deadline_extraction():
    today = dt.date(2026, 12, 23)
    assert scrape.extract_deadline("Son başvuru tarihi 31 Aralık 2026 saat 23.59", today) == "2026-12-31"
    assert scrape.extract_deadline("Başvurular 17 - 24 Aralık 2026 tarihleri arasında", today) == "2026-12-24"
    assert scrape.extract_deadline("Son gün: 28.12.2026", today) == "2026-12-28"


def test_profile_matching():
    # Ben + Abim (genel lise / temizlik)
    p, n, fk = scrape.match_profiles(
        "Devlet Arşivleri İstanbul Temizlik Personeli Alımı",
        "2026 KPSS P94 en az 60 puan, herhangi bir lise mezunu",
    )
    assert "ben" in p and "abim" in p and "kardesim" not in p
    assert not fk

    # Öğrencilik uyarısı
    p, n, _ = scrape.match_profiles(
        "İstanbul Destek Personeli (Şoför) Alımı",
        "Lise mezunu, KPSS P94, aktif örgün lisans öğrencisi olmamak",
    )
    assert "abim" in p
    assert any("öğrencilik" in x.lower() for x in n)

    # Kardeşim: 17 yaş staj
    p, n, fk = scrape.match_profiles(
        "Karabük Elektrik-Elektronik Stajyer Öğrenci İlanı",
        "Meslek lisesi elektrik bölümü öğrencileri ve çırak",
    )
    assert "kardesim" in p

    # Kardeşim: mezuniyet sonrası elektrik teknisyeni
    p, n, fk = scrape.match_profiles(
        "Elektrik Teknisyeni Sözleşmeli Personel Alımı",
        "Ortaöğretim elektrik bölümü mezunu, 2026 KPSS P94",
    )
    assert "kardesim" not in p and fk is True


def test_rss_parsing():
    sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>İstanbul Silahlı Özel Güvenlik Görevlisi Alımı - Örnek Haber</title>
        <link>https://example.com/ilan-1</link>
        <description>Lise mezunu, son başvuru 29 Aralık 2026. 60 KPSS P94.</description>
        <pubDate>Wed, 23 Dec 2026 07:00:00 +0300</pubDate>
      </item>
      <item>
        <title>Konya Belediyesi Çöpçü Alımı - Yerel Haber</title>
        <link>https://example.com/ilan-2</link>
        <description>Konya merkez için işçi alımı.</description>
        <pubDate>Wed, 23 Dec 2026 07:00:00 +0300</pubDate>
      </item>
    </channel></rss>"""
    jobs = scrape.parse_rss_xml(sample_xml, "Google News • Test", True, dt.date(2026, 12, 23))
    assert len(jobs) == 1
    assert jobs[0]["cities"] == ["İstanbul"]
    assert jobs[0]["deadline"] == "2026-12-29"
    assert "abim" in jobs[0]["profiles"]


def test_topic_dedupe():
    today = dt.date(2026, 12, 23)
    existing = [
        {"id": "1", "title": "Sağlık Bakanlığı — Sürekli İşçi Alımı (İstanbul: 1.458 Kontenjan)", "cities": ["İstanbul"], "deadline": "2026-12-28", "pinned": True},
        {"id": "2", "title": "KPSS-2026/2 Merkezi Yerleştirme Tercihleri", "cities": ["Türkiye Geneli"], "deadline": "2026-12-24", "pinned": True},
    ]
    incoming = [
        {"id": "3", "title": "Sağlık Bakanlığı 8.939 sürekli işçi alımı başladı", "cities": ["Türkiye Geneli"], "deadline": None, "pinned": False},
        {"id": "4", "title": "KPSS 2026/2 tercih kılavuzu yayımlandı", "cities": ["Türkiye Geneli"], "deadline": None, "pinned": False},
    ]
    merged = scrape.merge_and_dedupe(existing, incoming, today)
    assert len(merged) == 2
    assert all(j["pinned"] for j in merged)


if __name__ == "__main__":
    test_cities()
    test_deadline_extraction()
    test_profile_matching()
    test_rss_parsing()
    test_topic_dedupe()
    print("[PASS] Tüm çevrimdışı testler başarıyla geçti!")
