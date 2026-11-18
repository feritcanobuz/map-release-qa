-- 03_qc_semalar.sql
-- ref: sürüme göre değişmeyen referans veriler (ilçe sınırları)
-- qc : kalite kontrol kuralları ve bulunan hatalar
CREATE SCHEMA IF NOT EXISTS ref;
CREATE SCHEMA IF NOT EXISTS qc;

-- Kural listesi: her kuralın kodu, grubu, açıklaması ve önemi
CREATE TABLE IF NOT EXISTS qc.kural (
    kural_kodu  text PRIMARY KEY,
    grup        text NOT NULL,   -- eksiklik, tekrar, tutarsizlik, konum
    aciklama    text NOT NULL,
    onem        text NOT NULL    -- yuksek, orta, dusuk
);

-- Bulunan hatalar: hangi sürümde, hangi kural, hangi kayıt, nerede
CREATE TABLE IF NOT EXISTS qc.hata (
    id          bigserial PRIMARY KEY,
    surum       text NOT NULL,
    kural_kodu  text NOT NULL REFERENCES qc.kural (kural_kodu),
    tablo       text NOT NULL,   -- poi, adres, yol
    osm_type    char(1),
    osm_id      bigint,
    detay       text,
    geom        geometry(Point, 4326)
);
