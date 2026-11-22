"""Power BI sayfaları için 1920x1080 arka plan görselleri üretir.

Görsellerde yazı yoktur. Bütün yazılar ve sayfa menüsü Power BI içinde eklenir.

Kullanım:
    python src/arka_plan.py

Her sayfa için yan menü, üst başlık alanı ve görsel kartları çizilir.
Görseller powerbi/arka_plan/ klasörüne, görsel yerleşim tablosu da
powerbi/arka_plan/yerlesim.md dosyasına yazılır.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROJE = Path(__file__).resolve().parent.parent
CIKTI = PROJE / "powerbi" / "arka_plan"

O = 1.5            # düzen 1280x720 birimle yazıldı, Power BI sayfası 1920x1080 olduğu için 1,5 ile büyütülür
G, Y = 1280, 720   # düzen birimi
S = 3              # kenarlar yumuşak olsun diye büyük çizip küçültüyoruz

# Renkler (tema.json ile aynı)
ZEMIN = "#F5F7FA"
MENU = "#1F2933"
VURGU = "#1D4E89"
KART = "#FFFFFF"
KENAR = "#E4E7EB"
YAZI = "#1F2933"
YAZI_2 = "#616E7C"
YAZI_3 = "#9AA5B1"

FONT_DIZIN = Path("C:/Windows/Fonts")


def font(ad, boyut):
    for dosya in ad:
        yol = FONT_DIZIN / dosya
        if yol.exists():
            return ImageFont.truetype(str(yol), int(boyut * S * O))
    return ImageFont.load_default()


F_NORMAL = ["segoeui.ttf"]
F_KALIN = ["seguisb.ttf", "segoeuib.ttf"]
F_KOYU = ["segoeuib.ttf"]

# Sayfa düzenleri: (başlık, x, y, genişlik, yükseklik, tür)
# tür: "kart" başlıklı görsel kartı, "kpi" küçük sayı kartı, "serit" yayın kararı şeridi,
#      "dilim" dilimleyici yeri, "kontrol" yayın kontrolleri listesi
SURUM_DILIM = ("Sürüm", 824, 16, 440, 56, "dilim")

SAYFALAR = {
    "ozet": {
        "ad": "Sürüm özeti",
        "ust": "SÜRÜM ÖZETİ",
        "kartlar": [
            SURUM_DILIM,
            ("Yayın kararı", 224, 88, 1040, 64, "serit"),
            ("POI sayısı", 224, 168, 248, 112, "kpi"),
            ("Eklenen POI", 488, 168, 248, 112, "kpi"),
            ("Yüksek önemli hata oranı", 752, 168, 248, 112, "kpi"),
            ("İncelenmesi gereken anomali", 1016, 168, 248, 112, "kpi"),
            ("Sürüm trendi", 224, 296, 512, 196, "grafik"),
            ("Geçişlere göre POI değişimi", 752, 296, 512, 196, "grafik"),
            ("Kural grubuna göre hata oranı", 224, 508, 512, 196, "grafik"),
            ("En çok POI eklenen 10 ilçe", 752, 508, 512, 196, "grafik"),
        ],
    },
    "kalite": {
        "ad": "Kalite",
        "ust": "KALİTE",
        "kartlar": [
            SURUM_DILIM,
            ("Kurallara göre hata oranı (1.000 kayıtta)", 224, 88, 512, 300, "kart"),
            ("Kural ve sürüme göre hata oranı", 752, 88, 512, 300, "kart"),
            ("İlçelere göre POI hata oranı", 224, 404, 512, 300, "kart"),
            ("Hata konumları (T01, U03, K02)", 752, 404, 512, 300, "kart"),
        ],
    },
    "degisim": {
        "ad": "Değişim",
        "ust": "DEĞİŞİM",
        "kartlar": [
            SURUM_DILIM,
            ("Eklenen POI", 224, 88, 248, 96, "kpi"),
            ("Silinen POI", 488, 88, 248, 96, "kpi"),
            ("Değişen POI", 752, 88, 248, 96, "kpi"),
            ("Aylık eklenen POI", 1016, 88, 248, 96, "kpi"),
            ("İlçelere göre eklenen ve silinen POI", 224, 200, 512, 248, "grafik"),
            ("Kategoriye göre eklenen ve silinen POI", 752, 200, 512, 248, "grafik"),
            ("Değişen POI'lerde ne değişti", 224, 464, 512, 240, "grafik"),
            ("Adı değişen POI'ler", 752, 464, 512, 240, "grafik"),
        ],
    },
    "anomali": {
        "ad": "Anomali",
        "ust": "ANOMALİ",
        "kartlar": [
            SURUM_DILIM,
            ("Kategori", 616, 16, 192, 56, "dilim"),
            ("İlçe ve geçişe göre en yüksek sapma (z)", 224, 88, 512, 368, "kart"),
            ("Beklenen ve gerçekleşen POI sayısı", 752, 88, 512, 368, "kart"),
            ("Anomali listesi", 224, 472, 680, 232, "kart"),
            ("Toplu giriş günleri", 920, 472, 344, 232, "kart"),
        ],
    },
}

KONTROLLER = [
    ("POI değişimi", "Eşik: en fazla %2 azalma"),
    ("Hata oranı değişimi", "Eşik: en fazla %5 artış"),
    ("Toplu girişli anomali", "Eşik: hiç olmamalı"),
]

MENU_SIRA = ["ozet", "kalite", "degisim", "anomali"]


def k(*v):
    return [int(round(x * S * O)) for x in v]


def golge(zemin, x, y, g, y_):
    """Kartın altına çok hafif bir gölge ekler."""
    katman = Image.new("RGBA", zemin.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(katman)
    d.rounded_rectangle(k(x, y + 2, x + g, y + y_ + 2), radius=12 * S * O, fill=(31, 41, 51, 22))
    katman = katman.filter(ImageFilter.GaussianBlur(6 * S * O))
    zemin.alpha_composite(katman)


def kart(zemin, x, y, g, y_):
    golge(zemin, x, y, g, y_)
    d = ImageDraw.Draw(zemin)
    d.rounded_rectangle(k(x, y, x + g, y + y_), radius=12 * S * O, fill=KART, outline=KENAR, width=int(S * O))


def ciz_menu(d, aktif):
    """Sadece koyu yan menü panelini çizer. Sayfa listesi Power BI'da Page navigator ile eklenir."""
    d.rectangle(k(0, 0, 208, Y), fill=MENU)


def ciz_sayfa(anahtar):
    sayfa = SAYFALAR[anahtar]
    zemin = Image.new("RGBA", (int(G * S * O), int(Y * S * O)), ZEMIN)
    d = ImageDraw.Draw(zemin)
    ciz_menu(d, anahtar)

    for baslik, x, y, g, y_, tur in sayfa["kartlar"]:
        kart(zemin, x, y, g, y_)
        d = ImageDraw.Draw(zemin)
        if tur == "serit":
            d.rounded_rectangle(k(x, y, x + 6, y + y_), radius=3 * S * O, fill=VURGU)
        if tur == "kontrol":
            for i, (ad, esik) in enumerate(KONTROLLER):
                ry = y + 48 + i * 112
                if i:
                    d.line(k(x + 16, ry, x + g - 16, ry), fill=KENAR, width=int(S * O))

    resim = zemin.convert("RGB").resize((int(G * O), int(Y * O)), Image.LANCZOS)
    resim.save(CIKTI / f"{anahtar}.png", optimize=True)


def gorsel_yeri(baslik, x, y, g, y_, tur):
    """Kartın içinde Power BI görselinin konacağı alanı verir (Height, Width, Horizontal, Vertical)."""
    if tur == "kart":
        return y_ - 52, g - 16, x + 8, y + 44
    if tur == "grafik":
        return y_ - 16, g - 16, x + 8, y + 8
    if tur == "kpi":
        return y_ - 16, g - 16, x + 8, y + 8
    if tur == "serit":
        return y_ - 16, g - 32, x + 20, y + 8
    if tur == "dilim":
        return y_ - 16, g - 16, x + 8, y + 8
    if tur == "kontrol":
        return None
    raise ValueError(tur)


def yerlesim_md():
    satirlar = ["# Görsel yerleşimi", "",
                "Değerler Power BI'da Format → General → Properties alanına girilir. "
                "Önce Horizontal ve Vertical, sonra Height ve Width yazılır.", ""]
    for anahtar in MENU_SIRA:
        sayfa = SAYFALAR[anahtar]
        satirlar += [f"## {sayfa['ad']} (`{anahtar}.png`)", "",
                     "| Görsel | Height | Width | Horizontal | Vertical |", "|---|---|---|---|---|"]
        for kayit in sayfa["kartlar"]:
            yer = gorsel_yeri(*kayit)
            if yer:
                h, w, x_, y_ = (round(v * O) for v in yer)
                satirlar.append(f"| {kayit[0]} | {h} | {w} | {x_} | {y_} |")
            if kayit[5] == "kontrol":
                _, x, y, g, _, _ = kayit
                for i, (ad, _) in enumerate(KONTROLLER):
                    ry = y + 48 + i * 112
                    satirlar.append(f"| {ad} (değer) | {round(48 * O)} | {round(136 * O)} | {round((x + g - 152) * O)} | {round((ry + 20) * O)} |")
        satirlar.append("")
    satirlar += ["## Sayfa başlığı", "", "Bulguyu söyleyen başlık metni için kullanılır.", "",
                 "| Sayfa | Height | Width | Horizontal | Vertical |", "|---|---|---|---|---|",
                 "| Sürüm özeti, Kalite, Değişim | 54 | 876 | 336 | 51 |",
                 "| Anomali | 54 | 564 | 336 | 51 |", ""]
    (CIKTI / "yerlesim.md").write_text("\n".join(satirlar), encoding="utf-8")


if __name__ == "__main__":
    CIKTI.mkdir(parents=True, exist_ok=True)
    for anahtar in MENU_SIRA:
        ciz_sayfa(anahtar)
    yerlesim_md()
    print("Arka planlar yazıldı:", CIKTI)
