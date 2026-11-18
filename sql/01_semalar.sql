-- 01_semalar.sql
-- Her harita sürümü için ayrı bir şema oluşturur.
-- Böylece sürümler birbirine karışmaz.
CREATE SCHEMA IF NOT EXISTS r0;  -- 2025-01-01
CREATE SCHEMA IF NOT EXISTS r1;  -- 2026-01-01
CREATE SCHEMA IF NOT EXISTS r2;  -- 2026-09-01
CREATE SCHEMA IF NOT EXISTS r3;  -- 2026-11-01
