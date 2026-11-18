-- 02_yukleme_kontrol.sql
-- Her sürümdeki POI, adres ve yol kayıtlarını sayar.
-- Yüklemenin eksiksiz yapıldığını doğrular.
SELECT 'r0' AS surum,
       (SELECT count(*) FROM r0.poi)   AS poi,
       (SELECT count(*) FROM r0.adres) AS adres,
       (SELECT count(*) FROM r0.yol)   AS yol
UNION ALL
SELECT 'r1', (SELECT count(*) FROM r1.poi), (SELECT count(*) FROM r1.adres), (SELECT count(*) FROM r1.yol)
UNION ALL
SELECT 'r2', (SELECT count(*) FROM r2.poi), (SELECT count(*) FROM r2.adres), (SELECT count(*) FROM r2.yol)
UNION ALL
SELECT 'r3', (SELECT count(*) FROM r3.poi), (SELECT count(*) FROM r3.adres), (SELECT count(*) FROM r3.yol);

-- Son sürümden örnek eczaneleri getirir.
SELECT osm_type, osm_id, version, ts, name, addr_street, geom
FROM r3.poi
WHERE kategori = 'pharmacy'
LIMIT 50;
