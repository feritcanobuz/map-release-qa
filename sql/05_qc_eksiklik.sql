-- 05_qc_eksiklik.sql
-- Eksik bilgi taşıyan kayıtları bulur.
-- Önce kuralları tanımlar, sonra eski sonuçları siler ve yeni hataları yazar.

-- 1) Kuralları tanımlar.
INSERT INTO qc.kural VALUES
 ('E01', 'eksiklik', 'Adı ve markası olmayan POI', 'yuksek'),
 ('E02', 'eksiklik', 'Kapı numarası var ama sokak adı yok', 'yuksek'),
 ('E03', 'eksiklik', 'POI sokak adresi var ama kapı numarası yok', 'orta'),
 ('E04', 'eksiklik', 'Ana yol sınıfında adı olmayan yol', 'orta')
ON CONFLICT (kural_kodu) DO UPDATE
   SET grup = EXCLUDED.grup, aciklama = EXCLUDED.aciklama, onem = EXCLUDED.onem;

-- 2) Eski sonuçları siler. Script tekrar çalışırsa aynı hatalar iki kez yazılmaz.
DELETE FROM qc.hata WHERE kural_kodu IN ('E01', 'E02', 'E03', 'E04');

-- 3) E01: Adı ve markası olmayan POI'leri bulur.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT surum, 'E01', 'poi', osm_type, osm_id, ana_kategori || '=' || kategori, geom
FROM tum.poi
WHERE name IS NULL AND brand IS NULL
  AND kategori NOT IN ('atm', 'toilets', 'post_box', 'telephone', 'clock', 'fountain',
                       'grave_yard', 'hunting_stand', 'charging_station', 'water_point',
                       'compressed_air', 'letter_box');

-- 4) E02: Kapı numarası olan ama sokak adı olmayan adresleri bulur.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT surum, 'E02', 'adres', osm_type, osm_id, 'kapı no: ' || housenumber, geom
FROM tum.adres
WHERE street IS NULL;

-- 5) E03: Sokak adı olan ama kapı numarası olmayan POI'leri bulur.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT surum, 'E03', 'poi', osm_type, osm_id, 'sokak: ' || addr_street, geom
FROM tum.poi
WHERE addr_street IS NOT NULL AND addr_housenumber IS NULL;

-- 6) E04: Adı olmayan ana yolları bulur. Hata konumu olarak yolun orta noktası yazılır.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT surum, 'E04', 'yol', 'W', osm_id, 'highway=' || highway,
       ST_LineInterpolatePoint(geom, 0.5)
FROM tum.yol
WHERE name IS NULL AND ref IS NULL
  AND highway IN ('motorway', 'trunk', 'primary', 'secondary', 'tertiary');

-- 7) Her kural için sürüm sürüm hata sayısını gösterir.
SELECT h.kural_kodu, k.aciklama,
       count(*) FILTER (WHERE surum = 'r0') AS r0,
       count(*) FILTER (WHERE surum = 'r1') AS r1,
       count(*) FILTER (WHERE surum = 'r2') AS r2,
       count(*) FILTER (WHERE surum = 'r3') AS r3
FROM qc.hata h
JOIN qc.kural k USING (kural_kodu)
GROUP BY h.kural_kodu, k.aciklama
ORDER BY h.kural_kodu;
