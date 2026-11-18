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


def sorgu(engine, sql, **parametreler):
    return pd.read_sql(text(sql), engine, params=parametreler)


def onceki_surum(surum):
    kodlar = list(SURUMLER)
    i = kodlar.index(surum)
    if i == 0:
        raise SystemExit(f"{surum} ilk sürüm, karşılaştırılacak önceki sürüm yok.")
    return kodlar[i - 1]


def yuzde_degisim(eski, yeni):
    if eski == 0:
        return None
    return (yeni - eski) / eski


def tr(metin):
    """Ondalık noktayı Türkçedeki gibi virgüle çevirir."""
    return metin.replace(".", ",")


def grafik_base64(fig):
    tampon = io.BytesIO()
    fig.savefig(tampon, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(tampon.getvalue()).decode()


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
    sql = """
    SELECT degisim, count(*) AS n
    FROM fark.poi_degisim
    WHERE gecis = :gecis
    GROUP BY degisim
    """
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
    df["fark"] = df.yeni - df.eski
    df["degisim"] = [yuzde_degisim(e, y) for e, y in zip(df.eski, df.yeni)]
    # Her kuralın hatası kendi tablosunun kayıt sayısına bölünür:
    # POI kuralları POI sayısına, adres kuralları adres sayısına, yol kuralları yol sayısına.
    df["payda_eski"] = df.tablo.map(lambda t: kayitlar.loc[t, eski])
    df["payda_yeni"] = df.tablo.map(lambda t: kayitlar.loc[t, yeni])
    df["oran_eski"] = df.eski / df.payda_eski * 1000
    df["oran_yeni"] = df.yeni / df.payda_yeni * 1000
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
    LIMIT :n
    """
    return sorgu(engine, sql, gecis=gecis, tur=tur, n=n)


def ad_degisiklikleri(engine, gecis, n=10):
    sql = """
    SELECT d.eski_ad, d.yeni_ad, d.yeni_kategori AS kategori, i.ilce
    FROM fark.poi_degisim d
    JOIN ref.ilce i ON ST_Within(d.geom, i.geom)
    WHERE d.gecis = :gecis AND d.ad_degisti
      AND d.eski_ad IS NOT NULL AND d.yeni_ad IS NOT NULL
    ORDER BY d.osm_id DESC
    LIMIT :n
    """
    return sorgu(engine, sql, gecis=gecis, n=n)


def anomaliler(engine, gecis):
    sql = """
    SELECT ilce, ana_kategori, eski, yeni, round(beklenen::numeric, 0) AS beklenen,
           round(z::numeric, 1) AS z, yon, eklenen, toplu_gunlerde, toplu_pay
    FROM fark.anomali_skor
    WHERE gecis = :gecis AND yon <> 'normal'
    ORDER BY abs(z) DESC
    """
    return sorgu(engine, sql, gecis=gecis)


def toplu_girisler(engine, gecis):
    sql = """
    SELECT ilce, gun, eklenen
    FROM fark.anomali_toplu_giris
    WHERE gecis = :gecis
    ORDER BY eklenen DESC
    LIMIT 10
    """
    return sorgu(engine, sql, gecis=gecis)


def harita_hatalari(engine, yeni):
    sql = """
    SELECT h.kural_kodu, k.aciklama, h.detay, h.osm_type, h.osm_id, h.geom
    FROM qc.hata h JOIN qc.kural k USING (kural_kodu)
    WHERE h.surum = :yeni AND h.kural_kodu = ANY(:kurallar)
    """
    return gpd.read_postgis(text(sql), engine, geom_col="geom",
                            params={"yeni": yeni, "kurallar": HARITA_KURALLARI})


def yayin_karari(kayitlar, kurallar, anomali, eski, yeni):
    kontroller = []

    poi_degisim = yuzde_degisim(kayitlar.loc["poi", eski], kayitlar.loc["poi", yeni])
    kontroller.append({
        "ad": "POI kaybı",
        "kural": f"POI sayısı en fazla %{ESIK_POI_KAYBI * 100:.0f} azalabilir.",
        "deger": tr(f"%{poi_degisim * 100:+.1f}"),
        "durum": "kritik" if poi_degisim < -ESIK_POI_KAYBI else "gecti",
    })

    # Yüksek önemli hataların toplamı, bu kuralların baktığı tabloların kayıt toplamına bölünür.
    yuksek = kurallar[kurallar.onem == "yuksek"]
    tablolar = yuksek.tablo.dropna().unique()
    oran_eski = yuksek.eski.sum() / sum(kayitlar.loc[t, eski] for t in tablolar) * 1000
    oran_yeni = yuksek.yeni.sum() / sum(kayitlar.loc[t, yeni] for t in tablolar) * 1000
    oran_degisim = yuzde_degisim(oran_eski, oran_yeni)
    kontroller.append({
        "ad": "Yüksek önemli hata oranı",
        "kural": f"1.000 kayıtta yüksek önemli hata en fazla %{ESIK_HATA_ORANI_ARTISI * 100:.0f} artabilir.",
        "deger": tr(f"{oran_eski:.1f} → {oran_yeni:.1f} (%{oran_degisim * 100:+.1f})"),
        "durum": "inceleme" if oran_degisim > ESIK_HATA_ORANI_ARTISI else "gecti",
    })

    toplu = anomali[(anomali.yon == "beklenenden fazla") & (anomali.toplu_pay >= ESIK_TOPLU_PAY)]
    kontroller.append({
        "ad": "Toplu girişli anomali",
        "kural": f"Eklenenlerin en az %{ESIK_TOPLU_PAY * 100:.0f}'si toplu giriş günlerine düşen anomali hücresi olmamalı.",
        "deger": f"{len(toplu)} hücre",
        "durum": "inceleme" if len(toplu) > 0 else "gecti",
    })

    durumlar = [k["durum"] for k in kontroller]
    if "kritik" in durumlar:
        karar = ("kritik", "Yayına uygun değil")
    elif "inceleme" in durumlar:
        karar = ("inceleme", "İnceleme sonrası yayınlanabilir")
    else:
        karar = ("gecti", "Yayına uygun")
    return karar, kontroller, toplu


def kural_grafigi(kurallar, eski, yeni):
    df = kurallar.set_index("kural_kodu")
    fig, ax = plt.subplots(figsize=(8, 3.2))
    x = range(len(df))
    ax.bar([i - 0.2 for i in x], df.oran_eski, width=0.4, label=eski.upper(), color="#A9B8C9")
    ax.bar([i + 0.2 for i in x], df.oran_yeni, width=0.4, label=yeni.upper(), color="#2F5D8A")
    ax.set_xticks(list(x), df.index)
    ax.set_ylabel("1.000 kayıtta hata")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False)
    return grafik_base64(fig)


def harita_olustur(ilceler, ilce_df, hatalar):
    # OSM karo sunucuları yerel dosyadan gelen istekleri engellediği için Esri altlığı kullanılır.
    harita = folium.Map(location=[39.93, 32.85], zoom_start=9, tiles=None)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        attr="Esri, HERE, Garmin, OpenStreetMap katkıcıları",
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
        fill_color="OrRd",
        fill_opacity=0.55,
        line_opacity=0.4,
        legend_name="1.000 POI başına POI hatası",
        name="İlçe hata yoğunluğu",
    ).add_to(harita)

    folium.GeoJson(
        veri.to_json(),
        style_function=lambda _: {"fillOpacity": 0, "weight": 0},
        tooltip=folium.GeoJsonTooltip(fields=["ilce", "poi", "poi_hata_1000"],
                                      aliases=["İlçe", "POI", "POI hatası / 1.000 POI"],
                                      localize=True),
        control=False,
    ).add_to(harita)

    sinir = veri.total_bounds
    harita.fit_bounds([[sinir[1], sinir[0]], [sinir[3], sinir[2]]])

    renkler = {"T01": "#8E44AD", "U03": "#D35400", "K02": "#C0392B"}
    for kod, grup in hatalar.groupby("kural_kodu"):
        katman = folium.FeatureGroup(name=f"{kod}: {grup.aciklama.iloc[0]}")
        for _, r in grup.iterrows():
            osm_link = f"https://www.openstreetmap.org/{ {'N': 'node', 'W': 'way'}.get(r.osm_type, 'node') }/{r.osm_id}"
            folium.CircleMarker(
                location=[r.geom.y, r.geom.x],
                radius=4,
                color=renkler.get(kod, "#333"),
                fill=True,
                fill_opacity=0.9,
                popup=folium.Popup(f"<b>{kod}</b><br>{r.detay}<br><a href='{osm_link}' target='_blank'>OSM'de aç</a>",
                                   max_width=300),
            ).add_to(katman)
        katman.add_to(harita)

    folium.LayerControl(collapsed=False).add_to(harita)
    return harita.get_root().render()


def main():
    parser = argparse.ArgumentParser(description="Harita sürümü için HTML sürüm notu üretir.")
    parser.add_argument("--surum", default="r3", choices=list(SURUMLER)[1:])
    parser.add_argument("--db", default="postgresql+psycopg2://mrq:mrq@localhost:5432/mapqa")
    args = parser.parse_args()

    yeni = args.surum
    eski = onceki_surum(yeni)
    gecis = f"{eski}>{yeni}"
    engine = create_engine(args.db)

    kayitlar = kayit_sayilari(engine, eski, yeni)
    degisim = degisim_ozeti(engine, gecis)
    kurallar = kural_tablosu(engine, eski, yeni, kayitlar)
    ilce_df = ilce_tablosu(engine, yeni)
    anomali = anomaliler(engine, gecis)
    karar, kontroller, inceleme_listesi = yayin_karari(kayitlar, kurallar, anomali, eski, yeni)

    ilceler = gpd.read_file(PROJE / "data" / "boundary" / "ankara_ilceler.geojson")
    harita_html = harita_olustur(ilceler, ilce_df, harita_hatalari(engine, yeni))

    ortam = Environment(loader=FileSystemLoader(PROJE / "src" / "sablon"), autoescape=True)
    ortam.filters["sayi"] = lambda x: f"{int(x):,}".replace(",", ".")
    ortam.filters["ondalik"] = lambda x, n=1: f"{x:.{n}f}".replace(".", ",")
    ortam.filters["yuzde"] = lambda x: "-" if x is None or pd.isna(x) else f"%{x * 100:+.1f}".replace(".", ",")

    html = ortam.get_template("surum_notu.html").render(
        eski=eski, yeni=yeni,
        eski_tarih=SURUMLER[eski], yeni_tarih=SURUMLER[yeni],
        ay=(SURUMLER[yeni].year - SURUMLER[eski].year) * 12 + SURUMLER[yeni].month - SURUMLER[eski].month,
        uretim=date.today(),
        kayitlar=kayitlar, degisim=degisim,
        toplam_hata_eski=int(kurallar.eski.sum()), toplam_hata_yeni=int(kurallar.yeni.sum()),
        kurallar=kurallar.to_dict("records"),
        kural_grafik=kural_grafigi(kurallar, eski, yeni),
        ilceler=ilce_df.to_dict("records"),
        eklenen=kategori_degisimleri(engine, gecis, "eklendi").to_dict("records"),
        silinen=kategori_degisimleri(engine, gecis, "silindi").to_dict("records"),
        ad_degisiklikleri=ad_degisiklikleri(engine, gecis).to_dict("records"),
        anomaliler=anomali.to_dict("records"),
        toplu=toplu_girisler(engine, gecis).to_dict("records"),
        karar=karar, kontroller=kontroller,
        inceleme_listesi=inceleme_listesi.to_dict("records"),
        harita_html=harita_html,
        harita_kurallari=HARITA_KURALLARI,
    )

    cikti = PROJE / "reports" / f"surum_notu_{yeni}.html"
    cikti.write_text(html, encoding="utf-8")
    print(f"Rapor yazıldı: {cikti}")
    print(f"Yayın kararı: {karar[1]}")


if __name__ == "__main__":
    main()
