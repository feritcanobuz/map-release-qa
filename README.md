# map-release-qa

Harita verisinin yeni sürümlerini yayından önce kontrol eden bir veri hattı.

Her sürüm için kalite kontrolleri yapılır, önceki sürümle karşılaştırılır, olağan dışı değişimler işaretlenir ve sonuçlar raporlanır. Örnek bölge olarak Ankara ili ve OpenStreetMap verisi kullanılır.

## Klasörler

- `data/` ham ve işlenmiş veri (repoya dahil değil)
- `sql/` PostGIS sorguları
- `src/` Python kodları
- `notebooks/` analiz defterleri
- `reports/` sürüm raporları
- `exports/powerbi/` Power BI için tablolar
