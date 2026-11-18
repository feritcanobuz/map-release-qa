-- 07_qc_tutarsizlik.sql
-- Değeri dolu ama biçimi ya da anlamı yanlış olan kayıtları bulur.

INSERT INTO qc.kural VALUES
 ('U01', 'tutarsizlik', 'Kapı numarası beklenen formatta değil', 'orta'),
 ('U02', 'tutarsizlik', 'Telefon numarası geçerli formatta değil', 'dusuk'),
 ('U03', 'tutarsizlik', 'İşletme adı ile kategori çelişiyor', 'yuksek'),
 ('U04', 'tutarsizlik', 'Ad tamamen büyük harfle yazılmış', 'dusuk')
ON CONFLICT (kural_kodu) DO UPDATE
   SET grup = EXCLUDED.grup, aciklama = EXCLUDED.aciklama, onem = EXCLUDED.onem;

DELETE FROM qc.hata WHERE kural_kodu IN ('U01', 'U02', 'U03', 'U04');

-- U01: Kapı numarasının biçimini kontrol eder.
-- 12, 12A, 12/3, 12/A ve 12-14 geçerli sayılır, bunların dışındakiler hata olarak yazılır.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT surum, 'U01', 'adres', osm_type, osm_id, 'kapı no: ' || housenumber, geom
FROM tum.adres
WHERE housenumber !~ '^[0-9]+[A-Za-zÇĞİÖŞÜçğıöşü]?([/-]([0-9]+[A-Za-zÇĞİÖŞÜçğıöşü]?|[A-Za-zÇĞİÖŞÜçğıöşü]))?$';

-- U02: Telefon numarasının biçimini kontrol eder.
-- Boşluk ve parantezler silindikten sonra numara 0312xxxxxxx, +90312xxxxxxx veya 444xxxx biçiminde olmalıdır.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT surum, 'U02', 'poi', osm_type, osm_id, 'telefon: ' || phone, geom
FROM tum.poi
WHERE phone IS NOT NULL
  AND regexp_replace(split_part(phone, ';', 1), '[\s()\-.]', '', 'g') !~ '^(\+90|90|0)?[0-9]{10}$'
  AND regexp_replace(split_part(phone, ';', 1), '[\s()\-.]', '', 'g') !~ '^(\+90|0)?444[0-9]{4}$';

-- U03: İşletme adının kategoriyle uyuşup uyuşmadığını kontrol eder.
-- Adında "eczane" geçen bir yerin kategorisi pharmacy olmalıdır. Cami ve okul için de aynı mantık uygulanır.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT surum, 'U03', 'poi', osm_type, osm_id, name || ' | kategori: ' || kategori, geom
FROM tum.poi
WHERE (name ~* '\meczane' AND kategori <> 'pharmacy')
   OR (name ~* '\mcamii?$' AND kategori <> 'place_of_worship')
   OR (name ~* '\m(lisesi|ilkokulu|ortaokulu)$' AND kategori NOT IN ('school', 'college', 'kindergarten'));

-- U04: Tamamen büyük harfle yazılmış adları bulur.
-- HSBC gibi tek kelimelik kısaltmalar hata sayılmaz.
INSERT INTO qc.hata (surum, kural_kodu, tablo, osm_type, osm_id, detay, geom)
SELECT surum, 'U04', 'poi', osm_type, osm_id, name, geom
FROM tum.poi
WHERE name = upper(name)
  AND name ~ '[A-ZÇĞİÖŞÜ]{4,}'
  AND name LIKE '% %'
  AND length(name) >= 8;

-- Her kural için sürüm sürüm hata sayısını gösterir.
SELECT kural_kodu,
       count(*) FILTER (WHERE surum = 'r0') AS r0,
       count(*) FILTER (WHERE surum = 'r1') AS r1,
       count(*) FILTER (WHERE surum = 'r2') AS r2,
       count(*) FILTER (WHERE surum = 'r3') AS r3
FROM qc.hata
WHERE kural_kodu IN ('U01', 'U02', 'U03', 'U04')
GROUP BY kural_kodu
ORDER BY kural_kodu;

-- Son sürümden örnek hataları getirir.
SELECT kural_kodu, detay, geom
FROM qc.hata
WHERE kural_kodu IN ('U01', 'U02', 'U03', 'U04') AND surum = 'r3'
ORDER BY kural_kodu
LIMIT 50;
