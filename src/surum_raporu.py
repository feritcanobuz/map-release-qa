"""Bir harita sürümü için HTML sürüm notu üretir.

Kullanım:
    python src/surum_raporu.py --surum r3

Rapor bir önceki sürümle karşılaştırma yapar ve reports/ klasörüne yazılır.
"""

import argparse
import base64
import io
from datetime import date
from pathlib import Path

import folium
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from jinja2 import Environment, FileSystemLoader
from sqlalchemy import create_engine, text

PROJE = Path(__file__).resolve().parent.parent
SURUMLER = {
    "r0": date(2025, 1, 1),
    "r1": date(2026, 1, 1),
    "r2": date(2026, 9, 1),
    "r3": date(2026, 11, 1),
}

# Yayın kararı için eşikler
ESIK_HATA_ORANI_ARTISI = 0.05   # yüksek önemli hata oranı en fazla yüzde 5 artabilir
ESIK_POI_KAYBI = 0.02           # POI sayısı en fazla yüzde 2 azalabilir
ESIK_TOPLU_PAY = 0.5            # anomali hücresinde eklenenlerin yarısı toplu günlerdeyse incelenir

# Haritada gösterilecek kurallar (sayısı az, önemi yüksek, tek tek bakılabilir)
HARITA_KURALLARI = ["T01", "U03", "K02"]

VURGU = "#1d4e89"
GRI = "#b8bcc2"

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
         "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]

ANA_KATEGORI = {
    "amenity": "hizmet ve tesis", "shop": "dükkan", "office": "ofis",
    "tourism": "turizm", "craft": "zanaat", "healthcare": "sağlık",
}

KATEGORI = {
    "atm": "ATM", "bakery": "fırın", "bank": "banka", "bus_station": "otobüs hareket noktası",
    "cafe": "kafe", "car": "otomobil galerisi", "car_parts": "oto yedek parça", "clothes": "giyim",
    "convenience": "bakkal", "diplomatic": "büyükelçilik", "electrical": "elektrik malzemesi",
    "engineer": "mühendislik bürosu", "estate_agent": "emlakçı", "fast_food": "fast food",
    "fuel": "akaryakıt istasyonu", "furniture": "mobilya", "government": "kamu kurumu",
    "guest_house": "pansiyon", "hairdresser": "kuaför", "hardware": "hırdavat",
    "hospital": "hastane", "kiosk": "büfe", "pharmacy": "eczane",
    "place_of_worship": "ibadethane", "post_box": "posta kutusu", "pub": "bar",
    "publisher": "yayınevi", "restaurant": "restoran", "school": "okul",
    "supermarket": "süpermarket", "taxi": "taksi durağı", "truck_parts": "kamyon yedek parça",
    "waste_disposal": "çöp konteyneri", "artwork": "sanat eseri", "beauty": "güzellik salonu",
    "bicycle": "bisikletçi", "cosmetics": "kozmetik", "doityourself": "yapı market",
    "driver_training": "sürücü kursu", "electronics": "elektronik", "grocery": "manav",
    "ice_cream": "dondurmacı", "information": "bilgi noktası", "lawyer": "avukat",
    "lighting": "aydınlatma", "museum": "müze", "notary": "noter", "pastry": "pastane",
    "spices": "baharatçı", "university": "üniversite", "company": "şirket",
    "mobile_phone": "cep telefonu", "butcher": "kasap", "jewelry": "kuyumcu",
    "shoes": "ayakkabı", "optician": "optik", "dentist": "diş hekimi", "doctors": "muayenehane",
    "clinic": "klinik", "kindergarten": "anaokulu", "car_repair": "oto tamir",
    "hotel": "otel", "insurance": "sigorta", "accountant": "mali müşavir",
    "stationery": "kırtasiye", "books": "kitapçı", "gift": "hediyelik eşya", "florist": "çiçekçi",
    "greengrocer": "manav", "police": "karakol", "post_office": "postane", "library": "kütüphane",
    "townhall": "belediye", "marketplace": "pazar yeri", "community_centre": "toplum merkezi",
    "mall": "alışveriş merkezi", "attraction": "gezi noktası", "viewpoint": "seyir noktası",
    "fire_station": "itfaiye", "dry_cleaning": "kuru temizleme", "laundry": "çamaşırhane",
    "car_wash": "oto yıkama", "tyres": "lastikçi", "pet": "pet shop", "chemist": "kozmetik ve kişisel bakım",
    "toys": "oyuncakçı", "sports": "spor malzemesi", "computer": "bilgisayar", "tailor": "terzi",
    "variety_store": "züccaciye", "confectionery": "şekerci", "parking_entrance": "otopark girişi",
}

ONEM = {"yuksek": "yüksek", "orta": "orta", "dusuk": "düşük"}

ADRES_SORUNU = {
    "E02": "kapı numarası girilmiş ama sokak adı boş",
    "U01": "kapı numarası standart dışı yazılmış",
    "T02": "aynı adres iki kez girilmiş",
    "K02": "adreste yazan ilçe yanlış",
}


# ---------- biçimlendirme ----------

def sayi(x):
    return f"{int(round(x)):,}".replace(",", ".")


def ondalik(x, n=1):
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def tarih(d):
    return f"{d.day} {AYLAR[d.month - 1]} {d.year}"


def yuzde_degisim(eski, yeni):
    if eski == 0:
        return None
    return (yeni - eski) / eski


def kategori_tr(kod):
    return KATEGORI.get(kod)


# ---------- veri ----------

def sorgu(engine, sql, **parametreler):
    return pd.read_sql(text(sql), engine, params=parametreler)


def onceki_surum(surum):
    kodlar = list(SURUMLER)
    i = kodlar.index(surum)
    if i == 0:
        raise SystemExit(f"{surum} ilk sürüm, karşılaştırılacak önceki sürüm yok.")
    return kodlar[i - 1]


def kayit_sayilari(engine, eski, yeni):
    sql = """
    SELECT 'poi' AS tablo, surum, count(*) AS n FROM tum.poi WHERE surum IN (:eski, :yeni) GROUP BY surum
    UNION ALL
    SELECT 'adres', surum, count(*) FROM tum.adres WHERE surum IN (:eski, :yeni) GROUP BY surum
    UNION ALL
    SELECT 'yol', surum, count(*) FROM tum.yol WHERE surum IN (:eski, :yeni) GROUP BY surum
    """
    df = sorgu(engine, sql, eski=eski, yeni=yeni)
    return df.pivot(index="tablo", columns="surum", values="n")[[eski, yeni]]


def degisim_ozeti(engine, gecis):
    sql = "SELECT degisim, count(*) AS n FROM fark.poi_degisim WHERE gecis = :gecis GROUP BY degisim"
    df = sorgu(engine, sql, gecis=gecis)
    return dict(zip(df.degisim, df.n))


def kural_tablosu(engine, eski, yeni, kayitlar):
    sql = """
    SELECT k.kural_kodu, k.grup, k.aciklama, k.onem, max(h.tablo) AS tablo,
           count(*) FILTER (WHERE h.surum = :eski) AS eski,
           count(*) FILTER (WHERE h.surum = :yeni) AS yeni
    FROM qc.kural k
    LEFT JOIN qc.hata h ON h.kural_kodu = k.kural_kodu
    GROUP BY k.kural_kodu, k.grup, k.aciklama, k.onem
    ORDER BY k.kural_kodu
    """
    df = sorgu(engine, sql, eski=eski, yeni=yeni)
    # Her kuralın hatası kendi tablosunun kayıt sayısına bölünür:
    # POI kuralları POI sayısına, adres kuralları adres sayısına, yol kuralları yol sayısına.
    df["oran_eski"] = df.eski / df.tablo.map(lambda t: kayitlar.loc[t, eski]) * 1000
    df["oran_yeni"] = df.yeni / df.tablo.map(lambda t: kayitlar.loc[t, yeni]) * 1000
    df["kotulesti"] = df.oran_yeni.round(1) > df.oran_eski.round(1)
    df["iyilesti"] = df.oran_yeni.round(1) < df.oran_eski.round(1)
    return df


def ilce_tablosu(engine, yeni):
    sql = """
    WITH kayit AS (
        SELECT i.ilce, 'poi' AS tablo, count(*) AS n
        FROM tum.poi p JOIN ref.ilce i ON ST_Within(p.geom, i.geom)
        WHERE p.surum = :yeni GROUP BY i.ilce
        UNION ALL
        SELECT i.ilce, 'adres', count(*)
        FROM tum.adres a JOIN ref.ilce i ON ST_Within(a.geom, i.geom)
        WHERE a.surum = :yeni GROUP BY i.ilce
    ), hata AS (
        SELECT i.ilce, h.tablo, count(*) AS n
        FROM qc.hata h JOIN ref.ilce i ON ST_Within(h.geom, i.geom)
        WHERE h.surum = :yeni AND h.tablo IN ('poi', 'adres')
        GROUP BY i.ilce, h.tablo
    )
    SELECT k.ilce,
           max(k.n) FILTER (WHERE k.tablo = 'poi')   AS poi,
           max(k.n) FILTER (WHERE k.tablo = 'adres') AS adres,
           coalesce(max(h.n) FILTER (WHERE h.tablo = 'poi'), 0)   AS poi_hata,
           coalesce(max(h.n) FILTER (WHERE h.tablo = 'adres'), 0) AS adres_hata
    FROM kayit k
    LEFT JOIN hata h ON h.ilce = k.ilce AND h.tablo = k.tablo
    GROUP BY k.ilce
    """
    df = sorgu(engine, sql, yeni=yeni).fillna({"poi": 0, "adres": 0})
    df["poi_hata_1000"] = df.poi_hata / df.poi.where(df.poi > 0) * 1000
    df["adres_hata_1000"] = df.adres_hata / df.adres.where(df.adres > 0) * 1000
    return df.sort_values("poi", ascending=False)


def kategori_degisimleri(engine, gecis, tur, n=8):
    kolon = "yeni_kategori" if tur == "eklendi" else "eski_kategori"
    sql = f"""
    SELECT {kolon} AS kategori, count(*) AS n
    FROM fark.poi_degisim
    WHERE gecis = :gecis AND degisim = :tur
    GROUP BY {kolon}
    ORDER BY n DESC
    LIMIT 30
    """
    df = sorgu(engine, sql, gecis=gecis, tur=tur)
    # Türkçe karşılığı olmayan anlamsız kodlar (ör. "yes") listeden çıkarılır.
    df["ad"] = df.kategori.map(kategori_tr)
    return df.dropna(subset=["ad"]).head(n)


def ad_degisiklikleri(engine, gecis, n=10):
    # Aynı zincirin birden fazla şubesi aynı şekilde değiştiyse tek satırda gösterilir.
    sql = """
    SELECT d.eski_ad, d.yeni_ad, min(d.yeni_kategori) AS kategori,
           count(*) AS adet, min(i.ilce) AS ilce, count(DISTINCT i.ilce) AS ilce_sayisi
    FROM fark.poi_degisim d
    JOIN ref.ilce i ON ST_Within(d.geom, i.geom)
    WHERE d.gecis = :gecis AND d.ad_degisti
      AND d.eski_ad IS NOT NULL AND d.yeni_ad IS NOT NULL
      AND lower(d.eski_ad) <> lower(d.yeni_ad)
    GROUP BY d.eski_ad, d.yeni_ad
    ORDER BY count(*) DESC, max(d.osm_id) DESC
    LIMIT :n
    """
    df = sorgu(engine, sql, gecis=gecis, n=n)
    df["kategori_ad"] = df.kategori.map(kategori_tr).fillna("")
    df["yer"] = [f"{ilce}" if k == 1 else f"{k} ilçe" for ilce, k in zip(df.ilce, df.ilce_sayisi)]
    return df


def anomaliler(engine, gecis):
    sql = """
    SELECT ilce, ana_kategori, eski, yeni, beklenen, z, yon, eklenen, toplu_gunlerde, toplu_pay
    FROM fark.anomali_skor
    WHERE gecis = :gecis AND yon <> 'normal'
    ORDER BY z DESC
    """
    df = sorgu(engine, sql, gecis=gecis)
    df["kategori_ad"] = df.ana_kategori.map(ANA_KATEGORI)
    df["incelenmeli"] = (df.yon == "beklenenden fazla") & (df.toplu_pay >= ESIK_TOPLU_PAY)
    return df


def toplu_girisler(engine, gecis):
    sql = """
    SELECT ilce, gun, eklenen FROM fark.anomali_toplu_giris
    WHERE gecis = :gecis ORDER BY eklenen DESC LIMIT 8
    """
    df = sorgu(engine, sql, gecis=gecis)
    df["gun_ad"] = pd.to_datetime(df.gun).dt.date.map(tarih)
    return df


def baskin_adres_sorunu(engine, yeni, ilce):
    sql = """
    SELECT h.kural_kodu, count(*) AS n
    FROM qc.hata h JOIN ref.ilce i ON ST_Within(h.geom, i.geom)
    WHERE h.surum = :yeni AND h.tablo = 'adres' AND i.ilce = :ilce
    GROUP BY h.kural_kodu ORDER BY n DESC
    """
    df = sorgu(engine, sql, yeni=yeni, ilce=ilce)
    ilk = df.iloc[0]
    return ADRES_SORUNU.get(ilk.kural_kodu, ilk.kural_kodu), round(ilk.n / df.n.sum() * 100)


def harita_hatalari(engine, yeni):
    sql = """
    SELECT h.kural_kodu, k.aciklama, h.detay, h.osm_type, h.osm_id, h.geom
    FROM qc.hata h JOIN qc.kural k USING (kural_kodu)
    WHERE h.surum = :yeni AND h.kural_kodu = ANY(:kurallar)
    """
    return gpd.read_postgis(text(sql), engine, geom_col="geom",
                            params={"yeni": yeni, "kurallar": HARITA_KURALLARI})


# ---------- metin ----------

def one_cikan_bulgu(anomali, kayitlar, eski, yeni, ay):
    """Raporun başına konacak bulguyu ve açıklamasını üretir."""
    fazla = anomali[anomali.yon == "beklenenden fazla"]
    if len(fazla):
        a = fazla.iloc[0]
        baslik = f"{a.ilce} ilçesinde {a.kategori_ad} sayısı beklenenin çok üstünde arttı"
        metin = (f"Sayı {ay} ayda {sayi(a.eski)} iken {sayi(a.yeni)} oldu. "
                 f"Diğer ilçelerin büyüme hızına göre beklenen değer {sayi(a.beklenen)} civarındaydı.")
        if pd.notna(a.toplu_pay) and a.toplu_pay >= ESIK_TOPLU_PAY:
            metin += (f" Eklenen {sayi(a.eklenen)} kaydın yüzde {round(a.toplu_pay * 100)} kadarı birkaç güne "
                      f"toplanmış. Artışın çoğu yeni açılan işletmelerden değil, toplu bir veri girişinden geliyor.")
        return baslik, metin

    p0, p1 = kayitlar.loc["poi", eski], kayitlar.loc["poi", yeni]
    return (f"POI sayısı {sayi(p0)} iken {sayi(p1)} oldu",
            "Bu sürümde ilçeler arasında olağan dışı bir değişim görülmedi.")


def yayin_karari(kayitlar, kurallar, anomali, eski, yeni):
    cumleler = []
    durumlar = []

    poi_degisim = yuzde_degisim(kayitlar.loc["poi", eski], kayitlar.loc["poi", yeni])
    if poi_degisim < -ESIK_POI_KAYBI:
        durumlar.append("kritik")
        cumleler.append(f"POI sayısı yüzde {ondalik(-poi_degisim * 100)} azaldı. "
                        f"Kabul edilen kayıp sınırı yüzde {ESIK_POI_KAYBI * 100:.0f} olduğu için bu ciddi bir veri kaybı sayılır.")
    elif poi_degisim < 0:
        cumleler.append(f"POI sayısı yüzde {ondalik(-poi_degisim * 100)} azaldı, kayıp sınırın altında kaldı.")
    else:
        cumleler.append(f"POI sayısı yüzde {ondalik(poi_degisim * 100)} arttı, veri kaybı yok.")

    yuksek = kurallar[kurallar.onem == "yuksek"]
    tablolar = yuksek.tablo.dropna().unique()
    oran_eski = yuksek.eski.sum() / sum(kayitlar.loc[t, eski] for t in tablolar) * 1000
    oran_yeni = yuksek.yeni.sum() / sum(kayitlar.loc[t, yeni] for t in tablolar) * 1000
    oran_degisim = yuzde_degisim(oran_eski, oran_yeni)
    yon = "düştü" if oran_yeni < oran_eski else "yükseldi"
    cumle = (f"Yüksek önemli hataların oranı 1.000 kayıtta {ondalik(oran_eski)} iken "
             f"{ondalik(oran_yeni)} oldu, yani {yon}.")
    if oran_degisim > ESIK_HATA_ORANI_ARTISI:
        durumlar.append("inceleme")
        cumle += f" Artış yüzde {ESIK_HATA_ORANI_ARTISI * 100:.0f} sınırını aştığı için kalite gerilemiş sayılır."
    cumleler.append(cumle)

    toplu = anomali[anomali.incelenmeli]
    if len(toplu):
        durumlar.append("inceleme")
        cumleler.append(f"{len(toplu)} ilçe ve kategori ikilisinde eklenen kayıtların yarıdan fazlası "
                        f"toplu giriş günlerine düşüyor. Bu kayıtlardan örneklem alınıp kontrol edilmeli.")
    else:
        cumleler.append("Toplu girişe bağlı bir artış görülmedi.")

    if "kritik" in durumlar:
        karar = "Bu sürüm bu hâliyle yayınlanmamalı."
    elif "inceleme" in durumlar:
        karar = "Sürüm, aşağıda incelenmeli olarak işaretlenen kayıtlar kontrol edildikten sonra yayınlanabilir."
    else:
        karar = "Sürüm yayına hazır."
    return karar, cumleler, oran_eski, oran_yeni


# ---------- görsel ----------

def grafik_base64(fig):
    tampon = io.BytesIO()
    fig.savefig(tampon, format="png", dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return base64.b64encode(tampon.getvalue()).decode()


def kural_grafigi(kurallar):
    df = kurallar.sort_values("oran_yeni")
    plt.rcParams["font.family"] = "Helvetica"
    fig, ax = plt.subplots(figsize=(7.2, 0.32 * len(df) + 0.4))
    renk = [VURGU if k else GRI for k in df.kotulesti]
    ax.barh(df.kural_kodu, df.oran_yeni, color=renk, height=0.62)
    ust = df.oran_yeni.max()
    for i, (y, e) in enumerate(zip(df.oran_yeni, df.oran_eski)):
        ax.text(y + ust * 0.01, i, f"{ondalik(y)}  (önceki {ondalik(e)})",
                va="center", fontsize=8.5, color="#333")
    ax.set_xlim(0, ust * 1.35)
    ax.set_xticks([])
    for kenar in ["top", "right", "bottom", "left"]:
        ax.spines[kenar].set_visible(False)
    ax.tick_params(axis="y", length=0, labelsize=9, colors="#333")
    return grafik_base64(fig)


def harita_olustur(ilceler, ilce_df, hatalar):
    # OSM karo sunucuları yerel dosyadan gelen istekleri engellediği için Esri altlığı kullanılır.
    harita = folium.Map(location=[39.93, 32.85], zoom_start=9, tiles=None)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        attr="Esri, OpenStreetMap katkıcıları",
        name="Altlık",
        control=False,
    ).add_to(harita)

    veri = ilceler.merge(ilce_df[["ilce", "poi", "poi_hata_1000"]], on="ilce", how="left")
    veri["poi_hata_1000"] = veri.poi_hata_1000.round(1)
    folium.Choropleth(
        geo_data=veri.to_json(),
        data=veri,
        columns=["ilce", "poi_hata_1000"],
        key_on="feature.properties.ilce",
        fill_color="Greys",
        fill_opacity=0.45,
        line_color="#888",
        line_opacity=0.5,
        line_weight=0.6,
        legend_name="1.000 POI'de POI hatası",
        name="İlçelerde hata yoğunluğu",
    ).add_to(harita)

    folium.GeoJson(
        veri.to_json(),
        style_function=lambda _: {"fillOpacity": 0, "weight": 0},
        tooltip=folium.GeoJsonTooltip(fields=["ilce", "poi", "poi_hata_1000"],
                                      aliases=["İlçe", "POI", "1.000 POI'de hata"],
                                      localize=True),
        control=False,
    ).add_to(harita)

    for kod, grup in hatalar.groupby("kural_kodu"):
        katman = folium.FeatureGroup(name=grup.aciklama.iloc[0])
        for _, r in grup.iterrows():
            tur = {"N": "node", "W": "way"}.get(r.osm_type, "node")
            link = f"https://www.openstreetmap.org/{tur}/{r.osm_id}"
            folium.CircleMarker(
                location=[r.geom.y, r.geom.x],
                radius=3.5,
                color=VURGU,
                weight=1,
                fill=True,
                fill_opacity=0.85,
                popup=folium.Popup(f"{r.detay}<br><a href='{link}' target='_blank'>OpenStreetMap'te aç</a>",
                                   max_width=280),
            ).add_to(katman)
        katman.add_to(harita)

    sinir = veri.total_bounds
    harita.fit_bounds([[sinir[1], sinir[0]], [sinir[3], sinir[2]]])
    folium.LayerControl(collapsed=True).add_to(harita)
    return harita.get_root().render()


# ---------- ana akış ----------

def main():
    parser = argparse.ArgumentParser(description="Harita sürümü için HTML sürüm notu üretir.")
    parser.add_argument("--surum", default="r3", choices=list(SURUMLER)[1:])
    parser.add_argument("--db", default="postgresql+psycopg2://mrq:mrq@localhost:5432/mapqa")
    args = parser.parse_args()

    yeni = args.surum
    eski = onceki_surum(yeni)
    gecis = f"{eski}>{yeni}"
    ay = (SURUMLER[yeni].year - SURUMLER[eski].year) * 12 + SURUMLER[yeni].month - SURUMLER[eski].month
    engine = create_engine(args.db)

    kayitlar = kayit_sayilari(engine, eski, yeni)
    degisim = degisim_ozeti(engine, gecis)
    kurallar = kural_tablosu(engine, eski, yeni, kayitlar)
    ilce_df = ilce_tablosu(engine, yeni)
    anomali = anomaliler(engine, gecis)
    toplu = toplu_girisler(engine, gecis)

    bulgu_baslik, bulgu_metin = one_cikan_bulgu(anomali, kayitlar, eski, yeni, ay)
    karar, karar_cumleleri, oran_eski, oran_yeni = yayin_karari(kayitlar, kurallar, anomali, eski, yeni)

    iyilesen = int(kurallar.iyilesti.sum())
    adres_ilce = ilce_df[ilce_df.adres >= 500].sort_values("adres_hata_1000", ascending=False).iloc[0]
    adres_sorunu, adres_sorun_pay = baskin_adres_sorunu(engine, yeni, adres_ilce.ilce)

    ilceler = gpd.read_file(PROJE / "data" / "boundary" / "ankara_ilceler.geojson")
    harita_html = harita_olustur(ilceler, ilce_df, harita_hatalari(engine, yeni))

    ortam = Environment(loader=FileSystemLoader(PROJE / "src" / "sablon"), autoescape=True)
    ortam.filters["sayi"] = sayi
    ortam.filters["ondalik"] = ondalik
    ortam.globals["ONEM"] = ONEM

    html = ortam.get_template("surum_notu.html").render(
        eski=eski.upper(), yeni=yeni.upper(),
        eski_tarih=tarih(SURUMLER[eski]), yeni_tarih=tarih(SURUMLER[yeni]), ay=ay,
        bulgu_baslik=bulgu_baslik, bulgu_metin=bulgu_metin,
        karar=karar, karar_cumleleri=karar_cumleleri,
        anomali_once=bool((anomali.yon == "beklenenden fazla").any()),
        poi_eski=kayitlar.loc["poi", eski], poi_yeni=kayitlar.loc["poi", yeni],
        adres_eski=kayitlar.loc["adres", eski], adres_yeni=kayitlar.loc["adres", yeni],
        yol_eski=kayitlar.loc["yol", eski], yol_yeni=kayitlar.loc["yol", yeni],
        degisim=degisim, oran_eski=oran_eski, oran_yeni=oran_yeni,
        kurallar=kurallar.to_dict("records"), kural_sayisi=len(kurallar), iyilesen=iyilesen,
        kural_grafik=kural_grafigi(kurallar),
        ilceler=ilce_df.to_dict("records"), adres_ilce=adres_ilce,
        adres_sorunu=adres_sorunu, adres_sorun_pay=adres_sorun_pay,
        eklenen=kategori_degisimleri(engine, gecis, "eklendi").to_dict("records"),
        silinen=kategori_degisimleri(engine, gecis, "silindi").to_dict("records"),
        ad_degisiklikleri=ad_degisiklikleri(engine, gecis).to_dict("records"),
        anomaliler=anomali.to_dict("records"),
        toplu=toplu.to_dict("records"),
        harita_html=harita_html,
    )

    cikti = PROJE / "reports" / f"surum_notu_{yeni}.html"
    cikti.write_text(html, encoding="utf-8")
    print(f"Rapor yazıldı: {cikti}")
    print(f"Karar: {karar}")


if __name__ == "__main__":
    main()
