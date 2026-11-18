-- 03_qc_semalar.sql
-- ref şeması sürüme göre değişmeyen referans verileri (ilçe sınırları) tutar.
-- qc şeması kalite kontrol kurallarını ve bulunan hataları tutar.
CREATE SCHEMA IF NOT EXISTS ref;
CREATE SCHEMA IF NOT EXISTS qc;

-- Bu tablo her kuralın kodunu, grubunu, açıklamasını ve önemini saklar.
CREATE TABLE IF NOT EXISTS qc.kural (
    kural_kodu  text PRIMARY KEY,
    grup        text NOT NULL,   -- eksiklik, tekrar, tutarsizlik, konum
    aciklama    text NOT NULL,
    onem        text NOT NULL    -- yuksek, orta, dusuk
);

-- Bu tablo bulunan her hatanın sürümünü, kuralını, kaydını ve konumunu saklar.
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
