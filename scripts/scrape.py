#!/usr/bin/env python3
"""
KPSS & İş İlanları Otomatik Tarayıcı (Sıfır Yapay Zeka / Sıfır API Limiti)
Sadece Python standart kütüphanesini kullanır.

Kaynaklar:
- Google News RSS (TR) — ÖSYM, Kariyer Kapısı, İŞKUR, Resmî Gazete, Karabük, İstanbul
- İşin Olsa RSS (/feed/)
- Kamu İşçi Alımı RSS (/feed/)
- ÖSYM Duyurular HTML
- Memurlar.net İlanlar HTML
- Opsiyonel manuel ekleme dosyası: data/manual_jobs.json
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

# Türkiye saati sabit UTC+3
TR_TZ = dt.timezone(dt.timedelta(hours=3))

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
OUTPUT_PATH = DATA_DIR / "jobs.json"
MANUAL_PATH = DATA_DIR / "manual_jobs.json"

USER_AGENT = (
    "Mozilla/5.0 (compatible; KPSSIlanTakipBot/1.0; "
    "+https://github.com/features/actions)"
)
TIMEOUT_SEC = 18
MAX_AGE_DAYS = 21
MAX_TOTAL_JOBS = 120

TR_MONTHS = {
    "ocak": 1,
    "şubat": 2,
    "subat": 2,
    "mart": 3,
    "nisan": 4,
    "mayıs": 5,
    "mayis": 5,
    "haziran": 6,
    "temmuz": 7,
    "ağustos": 8,
    "agustos": 8,
    "eylül": 9,
    "eylul": 9,
    "ekim": 10,
    "kasım": 11,
    "kasim": 11,
    "aralık": 12,
    "aralik": 12,
}

# Diğer şehirlerin yerel ilanlarını elemek için 79 diğer il
OTHER_CITIES = [
    "adana", "adıyaman", "adiyaman", "afyon", "afyonkarahisar", "ağrı", "agri",
    "aksaray", "amasya", "antalya", "ardahan", "artvin", "aydın", "aydin",
    "balıkesir", "balikesir", "bartın", "bartin", "batman", "bayburt",
    "bilecik", "bingöl", "bingol", "bitlis", "bolu", "burdur", "bursa",
    "çanakkale", "canakkale", "çankırı", "cankiri", "çorum", "corum",
    "denizli", "diyarbakır", "diyarbakir", "düzce", "duzce", "edirne",
    "elazığ", "elazig", "erzincan", "erzurum", "eskişehir", "eskisehir",
    "gaziantep", "giresun", "gümüşhane", "gumushane", "hakkari", "hatay",
    "ığdır", "igdir", "isparta", "izmir", "kahramanmaraş", "kahramanmaras",
    "karaman", "kars", "kastamonu", "kayseri", "kırıkkale", "kirikkale",
    "kırklareli", "kirklareli", "kırşehir", "kirsehir", "kilis", "kocaeli",
    "konya", "kütahya", "kutahya", "malatya", "manisa", "mardin", "mersin",
    "muğla", "mugla", "muş", "mus", "nevşehir", "nevsehir", "niğde", "nigde",
    "ordu", "osmaniye", "rize", "sakarya", "samsun", "siirt", "sinop",
    "sivas", "şanlıurfa", "sanliurfa", "şırnak", "sirnak", "tekirdağ",
    "tekirdag", "tokat", "trabzon", "tunceli", "uşak", "usak", "van",
    "yalova", "yozgat", "zonguldak",
]

# Ankara merkezli ama Türkiye geneli sayılabilecek büyük kurumlar
NATIONAL_KEYWORDS = [
    "ösym", "osym", "kpss-20", "kpss 20", "merkezi yerleştirme", "tercih kılavuzu",
    "bakanlığı", "bakanligi", "cumhurbaşkanlığı", "cumhurbaskanligi",
    "devlet arşivleri", "devlet arsivleri", "siber güvenlik başkanlığı",
    "orman genel müdürlüğü", "ogm", "tcdd", "ptt", "dhmî", "dhmi",
    "türkiye geneli", "turkiye geneli", "81 il", "56 il", "illerde",
    "il dağılımı", "taşra teşkilatı", "emniyet", "jandarma", "diyanet",
    "dsî", "dsi", "karayolları", "kyk", "gsb", "meb ", "milli eğitim",
    "sağlık bakanlığı", "adalet bakanlığı", "içişleri bakanlığı",
    "tarım ve orman", "gençlik ve spor",
]

RSS_SOURCES = [
    {
        "name": "Google News • KPSS Tercih",
        "type": "google_news",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('KPSS ortaöğretim OR "KPSS-2026" OR "KPSS P94" tercih alım')
        + "&hl=tr&gl=TR&ceid=TR:tr",
    },
    {
        "name": "Google News • İstanbul Kamu",
        "type": "google_news",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('İstanbul ("personel alımı" OR "işçi alımı" OR "güvenlik" OR "şoför" OR "temizlik") KPSS OR İŞKUR')
        + "&hl=tr&gl=TR&ceid=TR:tr",
    },
    {
        "name": "Google News • Karabük İlan",
        "type": "google_news",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('Karabük ("personel alımı" OR "işçi alımı" OR İŞKUR OR "iş ilanı")')
        + "&hl=tr&gl=TR&ceid=TR:tr",
    },
    {
        "name": "Google News • Türkiye Geneli",
        "type": "google_news",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('("Kariyer Kapısı" OR "İŞKUR") ("sözleşmeli personel" OR "sürekli işçi") (lise OR ortaöğretim OR temizlik OR şoför OR güvenlik)')
        + "&hl=tr&gl=TR&ceid=TR:tr",
    },
    {
        "name": "İşin Olsa",
        "type": "rss",
        "url": "https://www.isinolsa.com/feed/",
    },
    {
        "name": "Kamu İşçi Alımı",
        "type": "rss",
        "url": "https://kamuiscialimi.com/feed/",
    },
]

# Alakasız / sonuç / sınav haberi gibi başvuru dışı içerikleri filtrele
IRRELEVANT_TITLE_KEYWORDS = [
    "sonuçları açıklandı", "sonuclari aciklandi", "taban puanları",
    "soruları ve cevapları", "maaşları ne kadar", "maaslari ne kadar",
    "mülakat soruları", "sınav giriş belgesi", "sınav yerleri",
    "iptal edildi", "uzatılmadı", "kura sonucu", "isim listesi",
    "atama sonuçları", "yerleştirme sonuçları", "kazananlar listesi",
    "ne zaman yapılacak", "tahminleri", "yorumları", "hangi gün",
    "maaş zammı", "memur zammı", "emekli", "ekonomi", "borsa",
    "sona erdi", "tamamlandı", "başvurular bitti",
    "ne kadar,", "ne kadar?", "kaç tercih yapılabiliyor",
    "ne zaman başlayacak", "ne zaman bitecek", "açıklandı mı",
    "belli oldu mu", "kura çekimi tarihi", "kura tarihi",
    "il il kontenjan", "kaç temizlik görevlisi", "hangi illerde yapılacak",
    "nasıl yapılır?", "son durum:", "işte alım yapılacak",
    "başvurusu nasıl yapılır", "basvurusu nasil yapilir",
    "nereden, nasıl yapılır", "şartları neler", "sartlari neler",
    "yaş ve ikametgâh şartı var mı", "şartı var mı?",
]

# Geçerli ilan olduğunu gösteren en az bir kelime
JOB_SIGNAL_KEYWORDS = [
    "alımı", "alimi", "alımlar", "alım", "ilan", "tercih", "kılavuz",
    "kilavuz", "başvuru", "basvuru", "kadro", "kontenjan", "personel",
    "işçi", "isci", "şoför", "sofor", "güvenlik", "guvenlik", "temizlik",
    "destek personeli", "hizmetli", "teknisyen", "memur", "staj",
    "çırak", "cirak", "mesem", "kalfa", "part-time", "part time",
    "yarı zamanlı", "uzaktan", "elektrik", "elektronik", "yazılım",
    "bilişim", "bilgisayar", "diyanet", "imam", "müezzin",
]

# Yüksek lisans/lisans/önlisans özel unvanları (lise/2001/ortaöğretim yoksa ele)
HIGHER_ED_ONLY_KEYWORDS = [
    "doktor ", "tabip", "uzman tabip", "öğretim üyesi", "ogretim uyesi",
    "profesör", "doçent", "docent", "araştırma görevlisi", "arastirma gorevlisi",
    "öğretim görevlisi", "ogretim gorevlisi", "eczacı", "eczaci", "diş tabibi",
    "avukat", "hakim", "savcı", "savci", "müfettiş", "mufettis",
    "veteriner hekim", "psikolog", "fizyoterapist", "diyetisyen",
]


def normalize_tr(text: str) -> str:
    """Türkçe büyük/küçük harf duyarsız sadeleştirme."""
    if not text:
        return ""
    s = html.unescape(text)
    s = s.replace("İ", "i").replace("I", "ı")
    s = s.lower()
    s = re.sub(r"\s+", " ", s).strip()
    return s


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def make_id(title: str, url: str) -> str:
    key = f"{normalize_tr(title)[:80]}|{url.strip().lower()[:140]}"
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def fetch_url(url: str) -> str:
    ctx = ssl.create_default_context()
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/xml, text/html;q=0.9, */*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC, context=ctx) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        raw = resp.read()
        try:
            return raw.decode(charset, errors="replace")
        except LookupError:
            return raw.decode("utf-8", errors="replace")


def parse_pub_date(raw: str) -> dt.date | None:
    if not raw:
        return None
    raw = raw.strip()
    try:
        parsed = parsedate_to_datetime(raw)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(TR_TZ).date()
    except Exception:
        pass
    try:
        return dt.date.fromisoformat(raw[:10])
    except Exception:
        return None


def extract_deadline(text: str, today: dt.date) -> str | None:
    """Metin içinden son başvuru tarihini ISO (YYYY-MM-DD) olarak yakalar."""
    norm = normalize_tr(text)
    # 1) "son başvuru / son gün / tarihine kadar / – " bağlamında DD Ay YYYY
    month_pat = "|".join(TR_MONTHS.keys())
    patterns = [
        rf"(?:son\s*başvuru|son\s*basvuru|son\s*gün|son\s*gun|bitiş|bitis|kadar|tarihleri?)[^\d]{{0,35}}(\d{{1,2}})\s+({month_pat})\s*(20\d{{2}})?",
        rf"[–\-]\s*(\d{{1,2}})\s+({month_pat})\s*(20\d{{2}})?",
        rf"(?:son\s*başvuru|son\s*basvuru|son\s*gün|son\s*gun|kadar)[^\d]{{0,35}}(\d{{1,2}})[./](\d{{1,2}})[./](20\d{{2}})",
    ]
    candidates: list[dt.date] = []
    for idx, pat in enumerate(patterns):
        for m in re.finditer(pat, norm):
            try:
                day = int(m.group(1))
                if idx in (0, 1):
                    month = TR_MONTHS[m.group(2)]
                    year = int(m.group(3)) if m.group(3) else today.year
                else:
                    month = int(m.group(2))
                    year = int(m.group(3))
                d = dt.date(year, month, day)
                # Yıl yazılmadıysa ve tarih çok gerideyse bir sonraki yılı dene
                if idx in (0, 1) and not m.group(3) and (today - d).days > 180:
                    d = dt.date(year + 1, month, day)
                if -60 <= (d - today).days <= 240:
                    candidates.append(d)
            except ValueError:
                continue
    if candidates:
        # En ileri/mantıklı son tarihi al (genelde başvuru aralığının bitişidir)
        return max(candidates).isoformat()
    return None


def detect_cities(text: str) -> list[str]:
    """Sadece Karabük, İstanbul ve Türkiye Geneli döndürür. Alakasız tek-il ilanları boş liste döner."""
    norm = normalize_tr(text)
    cities: list[str] = []

    if re.search(r"\bkarab[uü]k\b", norm):
        cities.append("Karabük")
    if re.search(r"\bi̇?stanbul\b|\bistanbul\b|\bi̇bb\b|\bibb\b|\bmarmara [uü]niv", norm):
        cities.append("İstanbul")

    is_national = any(kw in norm for kw in NATIONAL_KEYWORDS)
    if cities:
        return cities

    # Başka bir şehir adı doğrudan başlıkta/özette geçiyorsa yerel ilandır; Türkiye geneli değilse ele
    other_found = any(re.search(rf"\b{re.escape(c)}\b", norm) for c in OTHER_CITIES)
    if other_found and not is_national:
        return []

    if is_national:
        return ["Türkiye Geneli"]

    # Ankara tek başına yalnızca merkezi/büyük kurumsa dahil
    if re.search(r"\bankara\b", norm):
        return []

    return []


def match_profiles(title: str, summary: str) -> tuple[list[str], list[str], bool]:
    """
    Üç kardeş için uygunluk eşleştirmesi yapar.
    Döner: (profiles, notes, future_for_kardesim)
    """
    norm = normalize_tr(f"{title} {summary}")
    profiles: list[str] = []
    notes: list[str] = []
    future_for_kardesim = False

    has_general_lise = any(k in norm for k in [
        "2001", "ortaöğretim", "ortaogretim", "lise", "p94", "kpss-20", "kpss 20",
        "herhangi bir", "düz lise", "duz lise", "temizlik", "hizmetli",
        "destek personeli", "sürekli işçi", "surekli isci", "kura", "kpss şartsız",
        "kpss sartsiz",
    ])
    has_higher_only = any(k in norm for k in HIGHER_ED_ONLY_KEYWORDS) and not has_general_lise
    if has_higher_only:
        return [], [], False

    # Sadece önlisans/lisans yazıyorsa uyar
    only_higher_text = (
        ("önlisans" in norm or "ön lisans" in norm or "lisans" in norm)
        and not any(k in norm for k in ["lise", "ortaöğretim", "ortaogretim", "p94", "2001", "sürekli işçi", "temizlik", "şoför", "güvenlik"])
    )
    if only_higher_text:
        return [], [], False

    # --- BEN (21 yaş • 84+ P94 • Düz Lise 2001 • B Ehliyet • Bilgisayar Müh. Öğr.) ---
    ben_match = False
    if any(k in norm for k in [
        "2001", "kpss-20", "kpss 20", "merkezi yerleştirme", "tercih",
        "destek personeli", "temizlik", "hizmetli", "bahçıvan", "bahcivan",
        "sürekli işçi", "surekli isci", "büro personeli", "veri hazırlama",
        "sekreter", "klinik destek", "ortaöğretim", "ortaogretim", "p94",
    ]):
        ben_match = True
    if any(k in norm for k in [
        "bilgisayar mühendis", "yazılım", "yazilim", "bilişim", "bilisim",
        "part-time", "part time", "yarı zamanlı", "uzaktan staj", "remote",
        "uzun dönem staj", "teknik destek",
    ]):
        ben_match = True
        notes.append("BT / öğrenci fırsatı olabilir")
    if "b sınıfı" in norm or "b sinifi" in norm:
        ben_match = True

    if ben_match:
        # Sadece meslek lisesi teknik / İHL / silahlı güvenlik ilanıysa "ben" çıkar
        specialist_only = (
            any(k in norm for k in ["silahlı özel güvenlik", "silahli ozel guvenlik", "imam-hatip", "imam hatip", "müezzin", "dhbt", "elektrik teknisyeni", "tesisat teknisyeni"])
            and not any(k in norm for k in ["2001", "temizlik", "hizmetli", "destek personeli", "sürekli işçi", "kpss-20", "tercih"])
        )
        if not specialist_only:
            profiles.append("ben")
            if any(k in norm for k in ["öğrenci olmamak", "ogrenci olmamak", "aktif örgün", "aktif orgun", "lisans öğrencisi", "lisans kaydı"]):
                notes.append("Ben için dikkat: öğrencilik şartını kontrol et")

    # --- ABİM (26 yaş • 60+ P94 • İHL • Silahlı ÖGG • SRC • Psikoteknik • Taksicilik) ---
    abim_match = False
    if any(k in norm for k in [
        "güvenlik", "guvenlik", "ögg", "ogg", "koruma ve güvenlik",
        "şoför", "sofor", "sürücü", "surucu", "makam şoför", "src",
        "psikoteknik", "dağıtım", "dagitim", "kurye", "servis şoför",
        "temizlik", "hizmetli", "destek personeli", "bahçıvan", "bahcivan",
        "sürekli işçi", "surekli isci", "2001", "kpss-20", "tercih",
        "imam", "müezzin", "muezzin", "kur'an kursu", "kuran kursu", "diyanet", "dhbt",
    ]):
        abim_match = True

    if abim_match:
        profiles.append("abim")
        if "dhbt" in norm or "diyanet" in norm or "imam" in norm or "müezzin" in norm:
            notes.append("DHBT (KPSSP122) şartı olabilir")
        if re.search(r"(?:en az|min\.?)\s*(?:70|75|80|85)\s*puan", norm):
            notes.append("Puan barajını kontrol et (70+ olabilir)")
        if "önlisans" in norm or "ön lisans" in norm:
            notes.append("Bazı kadrolar önlisans isteyebilir")

    # --- KARDEŞİM (17 yaş • Meslek Lisesi Elektrik-Elektronik Son Sınıf • Henüz Mezun Değil) ---
    has_elec = any(k in norm for k in [
        "elektrik", "elektronik", "pano", "tesisat", "otomasyon",
        "zayıf akım", "zayif akim", "teknisyen", "bakım onarım", "asansör",
    ])
    has_student_friendly = any(k in norm for k in [
        "staj", "stajyer", "çırak", "cirak", "mesem", "kalfa",
        "beceri eğitimi", "17 yaş", "lise öğrenci", "meslek lisesi öğrenci",
    ])
    if has_student_friendly and (has_elec or "meslek lisesi" in norm or "teknik" in norm):
        profiles.append("kardesim")
        notes.append("17 yaş / stajyer uygunluğunu ilandan doğrula")
    elif has_elec and has_general_lise:
        future_for_kardesim = True

    # Çok genel ama spesifik olarak eşleşen yoksa boş dön
    if not profiles and not future_for_kardesim:
        return [], [], False

    # Tekrar eden notları temizle
    dedup_notes = list(dict.fromkeys(notes))
    return profiles, dedup_notes, future_for_kardesim


def detect_category(text: str) -> str:
    norm = normalize_tr(text)
    if "ösym" in norm or "kpss-20" in norm or "tercih kılavuz" in norm:
        return "ÖSYM Tercih"
    if "güvenlik" in norm or "guvenlik" in norm or "ögg" in norm:
        return "Güvenlik"
    if "şoför" in norm or "sofor" in norm or "sürücü" in norm or "src" in norm:
        return "Şoför"
    if "staj" in norm or "çırak" in norm or "mesem" in norm:
        return "Staj / Çıraklık"
    if "elektrik" in norm or "elektronik" in norm or "teknisyen" in norm:
        return "Teknik / Elektrik"
    if "yazılım" in norm or "bilişim" in norm or "bilgisayar" in norm:
        return "Bilişim / BT"
    if "temizlik" in norm or "hizmetli" in norm or "bahçıvan" in norm:
        return "Temizlik / Destek"
    if "diyanet" in norm or "imam" in norm or "müezzin" in norm:
        return "Diyanet / İHL"
    return "Kamu / Genel"


def is_relevant_item(title: str, summary: str) -> bool:
    norm = normalize_tr(f"{title} {summary}")
    if any(bad in norm for bad in IRRELEVANT_TITLE_KEYWORDS):
        return False
    return any(sig in norm for sig in JOB_SIGNAL_KEYWORDS)


def extract_institution(title: str, source_name: str) -> str:
    # "Başlık - Kaynak" (Google News format)
    cleaned = re.sub(r"\s*[-–|]\s*[^-–|]{2,40}$", "", title).strip()
    if "—" in cleaned:
        return cleaned.split("—")[0].strip()[:80]
    if ":" in cleaned:
        left = cleaned.split(":")[0].strip()
        if 3 <= len(left) <= 60:
            return left
    return source_name.replace("Google News • ", "")


def parse_rss_xml(xml_text: str, source_name: str, is_google: bool, today: dt.date) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        print(f"[WARN] XML parse hatası ({source_name}): {exc}", file=sys.stderr)
        return jobs

    items = root.findall(".//item")
    for item in items[:30]:
        raw_title = (item.findtext("title") or "").strip()
        raw_link = (item.findtext("link") or "").strip()
        raw_desc = strip_html(item.findtext("description") or "")
        pub_date = parse_pub_date(item.findtext("pubDate") or "")

        if not raw_title or not raw_link:
            continue

        # Google News başlığının sonundaki " - Kaynak Adı" kısmını ayır
        source_label = source_name
        clean_title = html.unescape(raw_title)
        if is_google:
            src_el = item.find("source")
            if src_el is not None and src_el.text:
                source_label = src_el.text.strip()
            clean_title = re.sub(r"\s+-\s+[^-]{2,45}$", "", clean_title).strip()

        if pub_date and (today - pub_date).days > MAX_AGE_DAYS:
            continue

        if not is_relevant_item(clean_title, raw_desc):
            continue

        cities = detect_cities(f"{clean_title} {raw_desc}")
        if not cities:
            continue

        deadline = extract_deadline(f"{clean_title} {raw_desc}", today)
        if deadline:
            try:
                dl_date = dt.date.fromisoformat(deadline)
                if dl_date < today:
                    continue
            except ValueError:
                deadline = None

        profiles, notes, future_kardesim = match_profiles(clean_title, raw_desc)
        if not profiles and not future_kardesim:
            continue

        short_summary = raw_desc[:190].rstrip()
        if len(raw_desc) > 190:
            short_summary += "…"

        jobs.append({
            "id": make_id(clean_title, raw_link),
            "title": clean_title,
            "institution": extract_institution(clean_title, source_label),
            "cities": cities,
            "category": detect_category(f"{clean_title} {raw_desc}"),
            "profiles": profiles,
            "futureForKardesim": future_kardesim,
            "requirement": short_summary or "Detaylar ve başvuru şartları için ilanı kontrol edin.",
            "notes": notes,
            "deadline": deadline,
            "published": pub_date.isoformat() if pub_date else today.isoformat(),
            "source": source_label,
            "url": raw_link,
            "applyHint": "Başvuru sayfası",
            "pinned": False,
        })
    return jobs


def parse_osym_announcements(html_text: str, today: dt.date) -> list[dict[str, Any]]:
    """ÖSYM ana sayfasındaki KPSS tercih / kılavuz duyurularını yakalar."""
    jobs: list[dict[str, Any]] = []
    # <a href="...">...KPSS...</a>
    for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html_text, re.I | re.S):
        href, inner = m.group(1), strip_html(m.group(2))
        norm = normalize_tr(inner)
        if len(inner) < 15 or len(inner) > 220:
            continue
        if not ("kpss" in norm and ("tercih" in norm or "kılavuz" in norm or "kilavuz" in norm or "yerleştirme" in norm)):
            continue
        if any(bad in norm for bad in IRRELEVANT_TITLE_KEYWORDS):
            continue
        full_url = urllib.parse.urljoin("https://www.osym.gov.tr/", href)
        deadline = extract_deadline(inner, today)
        if deadline and dt.date.fromisoformat(deadline) < today:
            continue
        jobs.append({
            "id": make_id(inner, full_url),
            "title": inner,
            "institution": "ÖSYM",
            "cities": ["Türkiye Geneli"],
            "category": "ÖSYM Tercih",
            "profiles": ["ben", "abim"],
            "futureForKardesim": True,
            "requirement": "Merkezi KPSS duyurusu — nitelik kodlarını (2001/İHL/alan) kılavuzdan kontrol edin.",
            "notes": ["Kardeşim 18 yaş & mezuniyet sonrası kullanabilir"],
            "deadline": deadline,
            "published": today.isoformat(),
            "source": "ÖSYM",
            "url": full_url,
            "applyHint": "ÖSYM AİS (ais.osym.gov.tr)",
            "pinned": True,
        })
    return jobs[:8]


def parse_memurlar_ilan(html_text: str, today: dt.date) -> list[dict[str, Any]]:
    """ilan.memurlar.net liste sayfasından Karabük, İstanbul ve Türkiye geneli ilanları çeker."""
    jobs: list[dict[str, Any]] = []
    for m in re.finditer(r'<a[^>]+href=["\'](/ilan/\d+/[^"\']+)["\'][^>]*>(.*?)</a>', html_text, re.I | re.S):
        href, inner = m.group(1), strip_html(m.group(2))
        if len(inner) < 12 or len(inner) > 200:
            continue
        if not is_relevant_item(inner, ""):
            continue
        cities = detect_cities(inner)
        if not cities:
            continue
        profiles, notes, future_kardesim = match_profiles(inner, "")
        if not profiles and not future_kardesim:
            continue
        full_url = urllib.parse.urljoin("https://ilan.memurlar.net", href)
        deadline = extract_deadline(inner, today)
        if deadline and dt.date.fromisoformat(deadline) < today:
            continue
        jobs.append({
            "id": make_id(inner, full_url),
            "title": inner,
            "institution": extract_institution(inner, "Memurlar.net İlan"),
            "cities": cities,
            "category": detect_category(inner),
            "profiles": profiles,
            "futureForKardesim": future_kardesim,
            "requirement": "Şartlar, KPSS tabanı ve son başvuru tarihi için ilanı inceleyin.",
            "notes": notes,
            "deadline": deadline,
            "published": today.isoformat(),
            "source": "Memurlar.net",
            "url": full_url,
            "applyHint": "İlan Detayı",
            "pinned": False,
        })
    return jobs[:25]


def load_json_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return list(data.get("jobs", []))
        if isinstance(data, list):
            return data
    except Exception as exc:
        print(f"[WARN] JSON okuma hatası ({path.name}): {exc}", file=sys.stderr)
    return []


def compute_urgent(job: dict[str, Any], today: dt.date) -> bool:
    dl = job.get("deadline")
    if not dl:
        return False
    try:
        diff = (dt.date.fromisoformat(dl) - today).days
        return 0 <= diff <= 3
    except ValueError:
        return False


def is_expired(job: dict[str, Any], today: dt.date) -> bool:
    dl = job.get("deadline")
    if not dl:
        pub = job.get("published")
        if pub and not job.get("pinned"):
            try:
                return (today - dt.date.fromisoformat(pub)).days > MAX_AGE_DAYS
            except ValueError:
                return False
        return False
    try:
        return dt.date.fromisoformat(dl) < today
    except ValueError:
        return False


def topic_signature(item: dict[str, Any]) -> str | None:
    """Aynı büyük alımın 10 farklı haberini tek kartta birleştirmek için konu imzası."""
    norm = normalize_tr(item.get("title", ""))
    # KPSS-2026/2, KPSS-2027/1 vb.
    m = re.search(r"kpss[\s\-]*(20\d{2})[\s/]*(\d)", norm)
    if m and any(k in norm for k in ("tercih", "yerleştirme", "yerlestirme", "kılavuz", "kilavuz", "kadro")):
        return f"topic:kpss-{m.group(1)}-{m.group(2)}"
    if "ortaöğretim kpss tercih kılavuzu 2026" in norm or ("kpss" in norm and "568" in norm):
        return "topic:kpss-2026-2"
    if ("sağlık bakanlığı" in norm or "saglik bakanligi" in norm) and any(
        k in norm for k in ("8.939", "8939", "8 bin 939", "sürekli işçi", "surekli isci", "işçi alımı", "isci alimi", "klinik destek")
    ):
        return "topic:saglik-isci-2026"
    if ("devlet arşivleri" in norm or "devlet arsivleri" in norm) and "personel" in norm:
        return "topic:devlet-arsivleri-2026"
    if ("siber güvenlik" in norm or "siber guvenlik" in norm) and "255" in norm:
        return "topic:siber-guvenlik-255"
    if "marmara üniversitesi" in norm and ("şoför" in norm or "sofor" in norm):
        return "topic:marmara-sofor-2026"
    return None


def title_tokens(title: str) -> set[str]:
    norm = normalize_tr(title)
    stop = {"ve", "ile", "için", "icin", "olan", "bir", "bu", "da", "de", "mi", "mu", "ne", "alımı", "alimi", "personel", "işçi", "isci", "ilanı", "ilani", "son", "başvuru", "basvuru"}
    toks = {t for t in re.findall(r"[a-z0-9çğıöşü]{3,}", norm) if t not in stop}
    return toks


def pick_better(prev: dict[str, Any], item: dict[str, Any]) -> dict[str, Any]:
    if item.get("pinned") and not prev.get("pinned"):
        return item
    if prev.get("pinned") and not item.get("pinned"):
        return prev
    if item.get("deadline") and not prev.get("deadline"):
        return item
    if prev.get("deadline") and not item.get("deadline"):
        return prev
    return prev


def merge_and_dedupe(existing: list[dict[str, Any]], incoming: list[dict[str, Any]], today: dt.date) -> list[dict[str, Any]]:
    # Önce sabitlenmiş (pinned) olanları işleyerek temiz kanonik başlıkları koru
    ordered = sorted(existing + incoming, key=lambda x: (0 if x.get("pinned") else 1, 0 if x.get("deadline") else 1))
    by_key: dict[str, dict[str, Any]] = {}
    accepted: list[tuple[dict[str, Any], set[str]]] = []

    for item in ordered:
        if is_expired(item, today):
            continue
        sig = topic_signature(item)
        if sig:
            key = sig
        else:
            key = re.sub(r"[^a-z0-9çğıöşü]", "", normalize_tr(item.get("title", "")))[:55]
        if not key:
            continue

        prev = by_key.get(key)
        if prev is not None:
            by_key[key] = pick_better(prev, item)
            continue

        # Token bazlı yakın kopya kontrolü (aynı haberin iki farklı başlığını birleştir)
        toks = title_tokens(item.get("title", ""))
        dup_found = False
        if len(toks) >= 3 and not item.get("pinned"):
            for i, (acc_item, acc_toks) in enumerate(accepted):
                if len(acc_toks) < 3:
                    continue
                inter = len(toks & acc_toks)
                union = len(toks | acc_toks)
                if union and (inter / union) >= 0.58:
                    accepted[i] = (pick_better(acc_item, item), acc_toks)
                    dup_found = True
                    break
        if dup_found:
            continue

        by_key[key] = item
        accepted.append((item, toks))

    jobs = [item for item, _ in accepted]
    for j in jobs:
        j["urgent"] = compute_urgent(j, today)

    # Sıralama: Önce acil (son günü yakın), sonra sabitli, sonra Karabük/İstanbul öncelik, sonra yayın tarihi
    def sort_key(j: dict[str, Any]) -> tuple:
        has_local = 0 if any(c in ("Karabük", "İstanbul") for c in j.get("cities", [])) else 1
        dl = j.get("deadline") or "9999-12-31"
        pub = j.get("published") or "0000-01-01"
        return (
            0 if j.get("urgent") else 1,
            0 if j.get("pinned") else 1,
            has_local,
            dl,
            -int(pub.replace("-", "")) if pub[:4].isdigit() else 0,
        )

    jobs.sort(key=sort_key)
    return jobs[:MAX_TOTAL_JOBS]


def main() -> int:
    now_tr = dt.datetime.now(TR_TZ)
    today = now_tr.date()
    print(f"[INFO] Tarama başladı: {now_tr.strftime('%Y-%m-%d %H:%M')} (Europe/Istanbul)")

    existing = load_json_list(OUTPUT_PATH)
    manual = load_json_list(MANUAL_PATH)
    incoming: list[dict[str, Any]] = list(manual)
    source_status: list[dict[str, Any]] = []

    # 1) RSS Kaynakları
    for src in RSS_SOURCES:
        try:
            xml_text = fetch_url(src["url"])
            found = parse_rss_xml(
                xml_text,
                src["name"],
                is_google=(src["type"] == "google_news"),
                today=today,
            )
            incoming.extend(found)
            source_status.append({"name": src["name"], "ok": True, "count": len(found)})
            print(f"[OK] {src['name']}: {len(found)} uygun ilan")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            source_status.append({"name": src["name"], "ok": False, "count": 0, "error": str(exc)[:100]})
            print(f"[WARN] {src['name']} erişilemedi: {exc}", file=sys.stderr)

    # 2) ÖSYM Duyurular
    try:
        osym_html = fetch_url("https://www.osym.gov.tr/")
        found = parse_osym_announcements(osym_html, today)
        incoming.extend(found)
        source_status.append({"name": "ÖSYM", "ok": True, "count": len(found)})
        print(f"[OK] ÖSYM: {len(found)} duyuru")
    except Exception as exc:
        source_status.append({"name": "ÖSYM", "ok": False, "count": 0, "error": str(exc)[:100]})
        print(f"[WARN] ÖSYM erişilemedi: {exc}", file=sys.stderr)

    # 3) Memurlar.net İlanlar
    try:
        mem_html = fetch_url("https://ilan.memurlar.net/")
        found = parse_memurlar_ilan(mem_html, today)
        incoming.extend(found)
        source_status.append({"name": "Memurlar.net İlan", "ok": True, "count": len(found)})
        print(f"[OK] Memurlar.net İlan: {len(found)} uygun ilan")
    except Exception as exc:
        source_status.append({"name": "Memurlar.net İlan", "ok": False, "count": 0, "error": str(exc)[:100]})
        print(f"[WARN] Memurlar.net İlan erişilemedi: {exc}", file=sys.stderr)

    merged = merge_and_dedupe(existing, incoming, today)

    payload = {
        "updatedAt": now_tr.isoformat(timespec="minutes"),
        "updatedLabel": now_tr.strftime("%d.%m.%Y %H:%M"),
        "schedule": "Pazartesi, Çarşamba, Cuma • 09:00 (İstanbul)",
        "totalCount": len(merged),
        "counts": {
            "ben": sum(1 for j in merged if "ben" in j.get("profiles", [])),
            "abim": sum(1 for j in merged if "abim" in j.get("profiles", [])),
            "kardesim": sum(1 for j in merged if "kardesim" in j.get("profiles", [])),
            "kardesimFuture": sum(1 for j in merged if j.get("futureForKardesim")),
            "urgent": sum(1 for j in merged if j.get("urgent")),
        },
        "sources": source_status,
        "quickLinks": [
            {"label": "ÖSYM AİS", "url": "https://ais.osym.gov.tr", "desc": "KPSS tercih"},
            {"label": "Kariyer Kapısı", "url": "https://kariyerkapisi.gov.tr/isealim", "desc": "Kamu 4/B"},
            {"label": "İŞKUR e-Şube", "url": "https://esube.iskur.gov.tr", "desc": "Kamu & özel işçi"},
            {"label": "İBB Kariyer", "url": "https://kariyer.ibb.istanbul", "desc": "İstanbul belediye"},
            {"label": "Kariyer.net Karabük", "url": "https://www.kariyer.net/karabuk-is-ilanlari", "desc": "Özel sektör"},
            {"label": "Kariyer.net İST ÖGG", "url": "https://www.kariyer.net/is-ilanlari/istanbul+guvenlik-gorevlisi", "desc": "Güvenlik"},
            {"label": "Eleman.net Karabük", "url": "https://www.eleman.net/karabuk-is-ilanlari", "desc": "Şoför/Elektrik"},
            {"label": "Teknopark İstanbul", "url": "https://www.teknoparkistanbul.com.tr", "desc": "BT / Staj"},
            {"label": "Stajyeri.net", "url": "https://stajyeri.net", "desc": "17 yaş / Staj"},
        ],
        "jobs": merged,
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] {OUTPUT_PATH} yazıldı ({len(merged)} aktif ilan).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
