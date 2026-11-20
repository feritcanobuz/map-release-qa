-- 09_surum_farki.sql
-- Ardışık iki sürüm arasında her POI'nin eklendiğini, silindiğini, değiştiğini ya da aynı kaldığını bulur.
-- Sürüm notu ve pano bu tablodan beslenir.

CREATE SCHEMA IF NOT EXISTS fark;

DROP TABLE IF EXISTS fark.poi_degisim;
CREATE TABLE fark.poi_degisim (
    gecis            text NOT NULL,      -- r0>r1, r1>r2, r2>r3
    osm_type         char(1) NOT NULL,
    osm_id           bigint NOT NULL,
    degisim          text NOT NULL,      -- eklendi, silindi, degisti, ayni
    ad_degisti       boolean,
    kategori_degisti boolean,
    konum_kaydi_m    numeric,            -- nokta kaç metre kaymış
    eski_ad          text,
    yeni_ad          text,
    eski_kategori    text,
    yeni_kategori    text,
    geom             geometry(Point, 4326)
);

INSERT INTO fark.poi_degisim
SELECT g.eski || '>' || g.yeni, d.*
FROM (VALUES ('r0', 'r1'), ('r1', 'r2'), ('r2', 'r3')) AS g(eski, yeni)
CROSS JOIN LATERAL (
    SELECT
        coalesce(y.osm_type, e.osm_type),
        coalesce(y.osm_id, e.osm_id),
        CASE
            WHEN e.osm_id IS NULL THEN 'eklendi'
            WHEN y.osm_id IS NULL THEN 'silindi'
            WHEN e.version <> y.version
              OR ST_Distance(e.geom::geography, y.geom::geography) > 1 THEN 'degisti'
            ELSE 'ayni'
        END,
        e.name IS DISTINCT FROM y.name,
        e.kategori IS DISTINCT FROM y.kategori,
        round(ST_Distance(e.geom::geography, y.geom::geography)::numeric, 1),
        e.name, y.name, e.kategori, y.kategori,
        coalesce(y.geom, e.geom)
    FROM (SELECT * FROM tum.poi WHERE surum = g.eski) e
    FULL JOIN (SELECT * FROM tum.poi WHERE surum = g.yeni) y
      ON e.osm_type = y.osm_type AND e.osm_id = y.osm_id
) d;

-- Özet 1: her geçişte kaç kayıt eklendi, silindi, değişti, aynı kaldı
SELECT gecis,
       count(*) FILTER (WHERE degisim = 'eklendi') AS eklendi,
       count(*) FILTER (WHERE degisim = 'silindi') AS silindi,
       count(*) FILTER (WHERE degisim = 'degisti') AS degisti,
       count(*) FILTER (WHERE degisim = 'ayni')    AS ayni
FROM fark.poi_degisim
GROUP BY gecis
ORDER BY gecis;

-- Özet 2: değişenlerde neyin değiştiği
SELECT gecis,
       count(*) FILTER (WHERE ad_degisti)          AS ad,
       count(*) FILTER (WHERE kategori_degisti)    AS kategori,
       count(*) FILTER (WHERE konum_kaydi_m > 10)  AS konum_10m_ustu
FROM fark.poi_degisim
WHERE degisim = 'degisti'
GROUP BY gecis
ORDER BY gecis;
