-- 00_setup.sql
-- Veritabanı ilk kurulum adımı.
-- PostGIS eklentisini açar ve kurulumun çalıştığını kontrol eder.

-- 1) PostGIS eklentisini aç
CREATE EXTENSION IF NOT EXISTS postgis;

-- 2) hstore eklentisini aç
-- OSM etiketlerini (anahtar=değer) tek sütunda tutmak için kullanılır.
CREATE EXTENSION IF NOT EXISTS hstore;

-- 3) Kurulumu kontrol et
SELECT version();
SELECT postgis_full_version();

-- 4) Küçük bir coğrafi test
-- Kızılay ile ODTÜ Teknokent arasındaki kuş uçuşu mesafe (metre)
SELECT ST_Distance(
    ST_SetSRID(ST_MakePoint(32.8541, 39.9208), 4326)::geography,  -- Kızılay
    ST_SetSRID(ST_MakePoint(32.7738, 39.9015), 4326)::geography   -- ODTÜ Teknokent
) AS mesafe_metre;
