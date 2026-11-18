-- 06_qc_tekrar.sql
-- İki kez girilmiş POI ve adresleri bulur.

INSERT INTO qc.kural VALUES
 ('T01', 'tekrar', 'Aynı ad ve kategoride, 25 m içinde ikinci POI', 'yuksek'),
 ('T02', 'tekrar', 'Aynı sokak ve kapı numarasında, 30 m içinde ikinci adres', 'orta')
ON CONFLICT (kural_kodu) DO UPDATE
   SET grup = EXCLUDED.grup, aciklama = EXCLUDED.aciklama, onem = EXCLUDED.onem;

DELETE FROM qc.hata WHERE kural_kodu IN ('T01', 'T02');

-- T01: Tabloyu kendisiyle birleştirir (self join) ve aynı sürümde eşleşen POI çiftlerini bulur.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT a.surum, 'T01', 'poi', b.osm_type, b.osm_id,
       b.name || ' | eşi: ' || a.osm_type || a.osm_id || ' | '
              || round(ST_Distance(a.geom::geography, b.geom::geography)) || ' m',
       b.geom
FROM tum.poi a
JOIN tum.poi b
  ON  a.surum = b.surum
  AND a.kategori = b.kategori
  AND lower(trim(a.name)) = lower(trim(b.name))
  AND (a.osm_type, a.osm_id) < (b.osm_type, b.osm_id)
  AND ST_DWithin(a.geom::geography, b.geom::geography, 25);

-- T02: Aynı mantığı adres tablosuna uygular.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT a.surum, 'T02', 'adres', b.osm_type, b.osm_id,
       b.street || ' No:' || b.housenumber || ' | eşi: ' || a.osm_type || a.osm_id || ' | '
                || round(ST_Distance(a.geom::geography, b.geom::geography)) || ' m',
       b.geom
FROM tum.adres a
JOIN tum.adres b
  ON  a.surum = b.surum
  AND a.street = b.street
  AND a.housenumber = b.housenumber
  AND (a.osm_type, a.osm_id) < (b.osm_type, b.osm_id)
  AND ST_DWithin(a.geom::geography, b.geom::geography, 30);

-- Her kural için sürüm sürüm hata sayısını gösterir.
SELECT kural_kodu,
       count(*) FILTER (WHERE surum = 'r0') AS r0,
       count(*) FILTER (WHERE surum = 'r1') AS r1,
       count(*) FILTER (WHERE surum = 'r2') AS r2,
       count(*) FILTER (WHERE surum = 'r3') AS r3
FROM qc.hata
WHERE kural_kodu IN ('T01', 'T02')
GROUP BY kural_kodu
ORDER BY kural_kodu;

-- Son sürümden örnek hataları getirir.
SELECT kural_kodu, detay, geom
FROM qc.hata
WHERE kural_kodu IN ('T01', 'T02') AND surum = 'r3'
LIMIT 20;
