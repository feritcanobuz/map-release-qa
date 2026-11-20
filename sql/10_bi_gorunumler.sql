-- 10_bi_gorunumler.sql
-- Power BI için sade görünümler oluşturur.
-- Power BI PostGIS geometrisini okuyamadığı için konumlar enlem ve boylam sütunlarına ayrılır.
-- Her nokta ilçesiyle birlikte verilir, böylece Power BI tarafında mekânsal işlem gerekmez.
-- İl sınırının biraz dışına taşan kayıtlarda ilçe boş kalır, böylece toplamlar kaynak tablolarla tutar.

CREATE SCHEMA IF NOT EXISTS bi;

-- Boyut: sürümler
CREATE OR REPLACE VIEW bi.surum AS
SELECT * FROM (VALUES
    ('r0', DATE '2025-01-01', 0, 'R0 · Oca 2025'),
    ('r1', DATE '2026-01-01', 1, 'R1 · Oca 2026'),
    ('r2', DATE '2026-09-01', 2, 'R2 · Eyl 2026'),
    ('r3', DATE '2026-11-01', 3, 'R3 · Kas 2026')
) AS t(surum, tarih, sira, etiket);

-- Boyut: geçişler
CREATE OR REPLACE VIEW bi.gecis AS
SELECT * FROM (VALUES
    ('r0>r1', 'r0', 'r1', 12, 1, 'R0 → R1'),
    ('r1>r2', 'r1', 'r2', 8, 2, 'R1 → R2'),
    ('r2>r3', 'r2', 'r3', 2, 3, 'R2 → R3')
) AS t(gecis, eski_surum, yeni_surum, ay, sira, etiket);

-- Boyut: ilçeler (alan ve merkez noktasıyla)
CREATE OR REPLACE VIEW bi.ilce AS
SELECT ilce,
       round(alan_km2::numeric, 1) AS alan_km2,
       round(ST_X(ST_PointOnSurface(geom))::numeric, 5) AS lon,
       round(ST_Y(ST_PointOnSurface(geom))::numeric, 5) AS lat
FROM ref.ilce;

-- Boyut: kurallar (kuralın hangi tabloya baktığı ve Türkçe grup adıyla)
CREATE OR REPLACE VIEW bi.kural AS
SELECT k.kural_kodu, k.grup,
       CASE k.grup WHEN 'eksiklik' THEN 'Eksiklik' WHEN 'tekrar' THEN 'Tekrar'
                   WHEN 'tutarsizlik' THEN 'Tutarsızlık' WHEN 'konum' THEN 'Konum' END AS grup_ad,
       k.aciklama,
       CASE k.onem WHEN 'yuksek' THEN 'Yüksek' WHEN 'orta' THEN 'Orta' ELSE 'Düşük' END AS onem,
       CASE k.onem WHEN 'yuksek' THEN 1 WHEN 'orta' THEN 2 ELSE 3 END AS onem_sira,
       (SELECT max(h.tablo) FROM qc.hata h WHERE h.kural_kodu = k.kural_kodu) AS tablo
FROM qc.kural k;

-- Olgu: her sürümde, her ilçede, her tablodaki kayıt sayısı (oranların paydası)
CREATE OR REPLACE VIEW bi.kayit_sayisi AS
SELECT p.surum, i.ilce, 'poi' AS tablo, count(*) AS n
FROM tum.poi p LEFT JOIN ref.ilce i ON ST_Within(p.geom, i.geom) GROUP BY p.surum, i.ilce
UNION ALL
SELECT a.surum, i.ilce, 'adres', count(*)
FROM tum.adres a LEFT JOIN ref.ilce i ON ST_Within(a.geom, i.geom) GROUP BY a.surum, i.ilce
UNION ALL
SELECT y.surum, i.ilce, 'yol', count(*)
FROM tum.yol y LEFT JOIN ref.ilce i ON ST_Within(ST_LineInterpolatePoint(y.geom, 0.5), i.geom) GROUP BY y.surum, i.ilce;

-- Olgu: kalite hataları
CREATE OR REPLACE VIEW bi.hata AS
SELECT h.id, h.surum, h.kural_kodu, h.tablo, i.ilce, h.osm_type, h.osm_id, h.detay,
       round(ST_X(h.geom)::numeric, 6) AS lon,
       round(ST_Y(h.geom)::numeric, 6) AS lat,
       'https://www.openstreetmap.org/' || CASE h.osm_type WHEN 'W' THEN 'way' ELSE 'node' END || '/' || h.osm_id AS osm_link
FROM qc.hata h
LEFT JOIN ref.ilce i ON ST_Within(h.geom, i.geom);

-- Olgu: sürümler arası POI değişimi
CREATE OR REPLACE VIEW bi.poi_degisim AS
SELECT d.gecis, i.ilce, d.osm_type, d.osm_id, d.degisim,
       coalesce(y.ana_kategori, e.ana_kategori) AS ana_kategori,
       coalesce(d.yeni_kategori, d.eski_kategori) AS kategori,
       d.ad_degisti, d.kategori_degisti, d.konum_kaydi_m,
       d.eski_ad, d.yeni_ad,
       round(ST_X(d.geom)::numeric, 6) AS lon,
       round(ST_Y(d.geom)::numeric, 6) AS lat
FROM fark.poi_degisim d
LEFT JOIN ref.ilce i ON ST_Within(d.geom, i.geom)
LEFT JOIN tum.poi y ON y.surum = split_part(d.gecis, '>', 2) AND y.osm_type = d.osm_type AND y.osm_id = d.osm_id
LEFT JOIN tum.poi e ON e.surum = split_part(d.gecis, '>', 1) AND e.osm_type = d.osm_type AND e.osm_id = d.osm_id;

-- Olgu: anomali skorları (209 hücre)
CREATE OR REPLACE VIEW bi.anomali AS
SELECT s.*,
       CASE s.ana_kategori WHEN 'amenity' THEN 'Hizmet ve tesis' WHEN 'shop' THEN 'Dükkan'
            WHEN 'office' THEN 'Ofis' WHEN 'tourism' THEN 'Turizm' WHEN 'craft' THEN 'Zanaat'
            WHEN 'healthcare' THEN 'Sağlık' END AS kategori_ad
FROM fark.anomali_skor s;

-- Olgu: toplu giriş günleri
CREATE OR REPLACE VIEW bi.toplu_giris AS
SELECT gecis, ilce, gun::date AS gun, eklenen FROM fark.anomali_toplu_giris;

-- Power BI için sadece okuma yetkisi olan bir kullanıcı
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bi_okur') THEN
        CREATE ROLE bi_okur LOGIN PASSWORD 'bi_okur';
    END IF;
END $$;
GRANT USAGE ON SCHEMA bi, tum, ref, qc, fark, r0, r1, r2, r3 TO bi_okur;
GRANT SELECT ON ALL TABLES IN SCHEMA bi, tum, ref, qc, fark, r0, r1, r2, r3 TO bi_okur;

-- Kontrol: her görünümün satır sayısını gösterir.
SELECT 'surum' AS gorunum, count(*) FROM bi.surum
UNION ALL SELECT 'gecis', count(*) FROM bi.gecis
UNION ALL SELECT 'ilce', count(*) FROM bi.ilce
UNION ALL SELECT 'kural', count(*) FROM bi.kural
UNION ALL SELECT 'kayit_sayisi', count(*) FROM bi.kayit_sayisi
UNION ALL SELECT 'hata', count(*) FROM bi.hata
UNION ALL SELECT 'poi_degisim', count(*) FROM bi.poi_degisim
UNION ALL SELECT 'anomali', count(*) FROM bi.anomali
UNION ALL SELECT 'toplu_giris', count(*) FROM bi.toplu_giris;
