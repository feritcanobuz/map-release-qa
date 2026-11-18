-- 04_birlesik_gorunumler.sql
-- Dört sürümü tek bir görünümde birleştirir.
-- Her satıra hangi sürümden geldiğini gösteren surum etiketi ekler.
CREATE SCHEMA IF NOT EXISTS tum;

CREATE OR REPLACE VIEW tum.poi AS
    SELECT 'r0' AS surum, * FROM r0.poi UNION ALL
    SELECT 'r1', * FROM r1.poi UNION ALL
    SELECT 'r2', * FROM r2.poi UNION ALL
    SELECT 'r3', * FROM r3.poi;

CREATE OR REPLACE VIEW tum.adres AS
    SELECT 'r0' AS surum, * FROM r0.adres UNION ALL
    SELECT 'r1', * FROM r1.adres UNION ALL
    SELECT 'r2', * FROM r2.adres UNION ALL
    SELECT 'r3', * FROM r3.adres;

CREATE OR REPLACE VIEW tum.yol AS
    SELECT 'r0' AS surum, * FROM r0.yol UNION ALL
    SELECT 'r1', * FROM r1.yol UNION ALL
    SELECT 'r2', * FROM r2.yol UNION ALL
    SELECT 'r3', * FROM r3.yol;

-- Birleşik görünümdeki kayıt sayılarını kontrol eder.
SELECT surum, count(*) FROM tum.poi GROUP BY surum ORDER BY surum;
