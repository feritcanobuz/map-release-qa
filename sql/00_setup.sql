-- 00_setup.sql
-- PostGIS ve hstore eklentilerini açar.
-- Kurulumun çalıştığını kontrol eder.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS hstore;

SELECT version();
SELECT postgis_full_version();

-- Kızılay ile ODTÜ Teknokent arasındaki kuş uçuşu mesafeyi metre cinsinden hesaplar.
SELECT ST_Distance(
    ST_SetSRID(ST_MakePoint(32.8541, 39.9208), 4326)::geography,
    ST_SetSRID(ST_MakePoint(32.7738, 39.9015), 4326)::geography
) AS mesafe_metre;
