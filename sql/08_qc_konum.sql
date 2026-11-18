-- 08_qc_konum.sql
-- Haritadaki yeri şüpheli olan kayıtları bulur.

INSERT INTO qc.kural VALUES
 ('K01', 'konum', 'POI en yakın yoldan 150 m uzakta', 'orta'),
 ('K02', 'konum', 'Adresteki ilçe ile noktanın bulunduğu ilçe farklı', 'yuksek')
ON CONFLICT (kural_kodu) DO UPDATE
   SET grup = EXCLUDED.grup, aciklama = EXCLUDED.aciklama, onem = EXCLUDED.onem;

DELETE FROM qc.hata WHERE kural_kodu IN ('K01', 'K02');

-- K01: Her POI için en yakın yolu bulur (KNN araması).
-- Yol 150 metreden uzaksa kayıt hata olarak yazılır.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT p.surum, 'K01', 'poi', p.osm_type, p.osm_id,
       coalesce(p.name, p.kategori) || ' | en yakın yol: ' || round(y.mesafe) || ' m',
       p.geom
FROM tum.poi p
CROSS JOIN LATERAL (
    SELECT ST_Distance(p.geom::geography, t.geom::geography) AS mesafe
    FROM tum.yol t
    WHERE t.surum = p.surum
    ORDER BY t.geom <-> p.geom
    LIMIT 1
) y
WHERE y.mesafe > 150;

-- K02: Noktanın düştüğü ilçeyi bulur ve adreste yazan ilçeyle karşılaştırır.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT x.surum, 'K02', x.tablo, x.osm_type, x.osm_id,
       'adreste: ' || x.ilce_adres || ' | konumda: ' || i.ilce,
       x.geom
FROM (
    SELECT surum, 'poi' AS tablo, osm_type, osm_id, addr_district AS ilce_adres, geom
    FROM tum.poi WHERE addr_district IS NOT NULL
    UNION ALL
    SELECT surum, 'adres', osm_type, osm_id, district, geom
    FROM tum.adres WHERE district IS NOT NULL
) x
JOIN ref.ilce i ON ST_Within(x.geom, i.geom)
WHERE lower(translate(x.ilce_adres, 'İIı', 'iii')) <> lower(translate(i.ilce, 'İIı', 'iii'));

-- Her kural için sürüm sürüm hata sayısını gösterir.
SELECT kural_kodu,
       count(*) FILTER (WHERE surum = 'r0') AS r0,
       count(*) FILTER (WHERE surum = 'r1') AS r1,
       count(*) FILTER (WHERE surum = 'r2') AS r2,
       count(*) FILTER (WHERE surum = 'r3') AS r3
FROM qc.hata
WHERE kural_kodu IN ('K01', 'K02')
GROUP BY kural_kodu
ORDER BY kural_kodu;

-- Son sürümden örnek hataları getirir.
SELECT kural_kodu, detay, geom
FROM qc.hata
WHERE kural_kodu IN ('K01', 'K02') AND surum = 'r3'
ORDER BY kural_kodu;
