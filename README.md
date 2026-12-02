# map-release-qa

Harita verisinin yeni sürümünü yayından önce kontrol eden bir veri hattı ve Power BI raporu.

Ankara ilinin OpenStreetMap verisi dört farklı tarihte alındı ve her biri bir harita sürümü gibi ele alındı (R0 - R3). Her sürüm için kalite kuralları çalıştırılır, önceki sürümle kayıt düzeyinde karşılaştırma yapılır, olağan dışı büyüme istatistiksel olarak işaretlenir. Sonuçlar Power BI raporunda tek bir soruyla başlar: **Bu sürüm yayınlanabilir mi?**

| Sürüm | Tarih | Önceki sürümden fark |
|---|---|---|
| R0 | 2025-01-01 | |
| R1 | 2026-01-01 | 12 ay |
| R2 | 2026-09-01 | 8 ay |
| R3 | 2026-11-01 | 2 ay |

## Rapor

Rapor beş sayfadan oluşur. Her sayfa bir soruyu cevaplar ve bir sonraki sorunun yolunu açar.

### 1. Sürüm özeti: Bu sürüm yayınlanabilir mi?

![Sürüm özeti](docs/img/01_ozet.png)

Üç yayın kontrolü eşiklerle karşılaştırılır ve tek cümlelik bir karar yazılır.

| Kontrol | Eşik |
|---|---|
| POI sayısı değişimi | En fazla %2 azalma |
| Yüksek önemli hata oranı değişimi | En fazla %5 artış |
| Toplu girişe bağlı anomali | Hiç olmamalı |

R3 ilk iki kontrolden geçer, üçüncüsünde 4 anomali çıkar. Karar "İşaretli kayıtlar kontrol edildikten sonra yayınlanabilir" olur.

### 2. Kalite: Hatalar nerede?

![Kalite](docs/img/02_kalite.png)

- İlçe haritası 1.000 kayıttaki hata sayısını gösterir. POI sayısı 50'nin altındaki ilçeler oran yanıltıcı olacağı için boyanmaz.
- Kural grafiği hangi kuralın en çok hata ürettiğini gösterir. Önceki sürüme göre kötüleşen kural kırmızı görünür.
- Bir kurala tıklanınca o kuralın hatalarının haritadaki konumu görünür.

### 3. Değişim: Harita nerede büyüdü?

![Değişim](docs/img/03_degisim.png)

- Isı haritası eklenen POI'lerin yoğunlaştığı yerleri gösterir.
- Geçişlerin süresi farklı olduğu için (12, 8 ve 2 ay) eklenen POI sayısı aylığa çevrilerek karşılaştırılır.
- Kelebek grafik eklenen ve silinen POI'leri kategoriye göre yan yana gösterir.
- Tablo adı değişen POI'lerin eski ve yeni adını listeler.

### 4. Anomali: Bu büyümenin hangisi şüpheli?

![Anomali](docs/img/04_anomali.png)

- Her ilçe ve kategori ikilisi için beklenen POI sayısı hesaplanır, gerçekleşenin sapması z skoruyla ölçülür.
- Eşiğin dışındaki ikililer kırmızı görünür. Eşik kaydırıcıyla değiştirilebilir, sayfa anında yeniden hesaplanır.
- Tablo her anomali için eklenen kayıtların ne kadarının toplu giriş günlerine düştüğünü gösterir.

### 5. Kayıt listesi: Şüpheli kayıtlar hangileri?

Gizli bir detay sayfasıdır. Anomali haritasında bir ilçeye sağ tıklanıp **Drill through** seçilince o ilçede o geçişte eklenen kayıtlar listelenir. Her kaydın OpenStreetMap bağlantısı vardır, kayıt tek tek açılıp kontrol edilebilir.

## Bulgular

- Etimesgut'taki dükkân artışı üç geçişin üçünde de anomali olarak çıkar. R1 → R2 geçişinde beklenen yaklaşık 480 iken sayı 1.146'ya çıkar. Eklenen 697 dükkânın %93'ü toplu giriş günlerine düşer, sadece 17 Haziran 2026'da 165 kayıt girilmiştir. Artışın büyük kısmı gerçek bir değişimden değil, toplu bir haritalama çalışmasından gelir.
- Yenimahalle'de aynı durum R0 → R1 geçişinde görülür. Eklenen dükkânların %74'ü toplu giriş günlerine düşer.
- Güdül'de dükkân sayısı 3'ten 20'ye çıkar ama kayıtların hiçbiri toplu giriş gününe düşmez. Bu artış zamana yayılmış gönüllü katkısını gösterir, şüpheli sayılmaz.
- POI hata oranı en yüksek ilçe Çamlıdere'dir.

## Veri hattı

```
Geofabrik OSM (.pbf)
  → osmium: Ankara sınırına göre kesme
  → osm2pgsql: POI, adres ve yol tabloları (her sürüm ayrı şema: r0 - r3)
  → SQL: kalite kuralları (qc), sürüm farkı (fark)
  → Python: anomali skoru ve toplu giriş tespiti
  → SQL: Power BI görünümleri (bi)
  → Power BI raporu ve HTML sürüm notu
```

### Kalite kuralları

12 kural dört grupta toplanır. Her hata kuralın baktığı tablonun kayıt sayısına bölünür, böylece büyük ve küçük sürümler eşit şartlarda karşılaştırılır.

| Kod | Grup | Kural | Önem |
|---|---|---|---|
| E01 | Eksiklik | Adı ve markası olmayan POI | Yüksek |
| E02 | Eksiklik | Kapı numarası var ama sokak adı yok | Yüksek |
| E03 | Eksiklik | POI sokak adresi var ama kapı numarası yok | Orta |
| E04 | Eksiklik | Ana yol sınıfında adı olmayan yol | Orta |
| T01 | Tekrar | Aynı ad ve kategoride, 25 m içinde ikinci POI | Yüksek |
| T02 | Tekrar | Aynı sokak ve kapı numarasında, 30 m içinde ikinci adres | Orta |
| U01 | Tutarsızlık | Kapı numarası beklenen formatta değil | Orta |
| U02 | Tutarsızlık | Telefon numarası geçerli formatta değil | Düşük |
| U03 | Tutarsızlık | İşletme adı ile kategori çelişiyor | Yüksek |
| U04 | Tutarsızlık | Ad tamamen büyük harfle yazılmış | Düşük |
| K01 | Konum | POI en yakın yoldan 150 m uzakta | Orta |
| K02 | Konum | Adresteki ilçe ile noktanın bulunduğu ilçe farklı | Yüksek |

### Anomali yöntemi

- **Beklenen değer:** Eski sayı, o kategorinin ilçelerdeki medyan büyüme oranıyla çarpılır. Toplam oran yerine medyan kullanılır, çünkü Etimesgut gibi aykırı ilçeler toplam oranı şişirir.
- **Sapma skoru:** Poisson standart artığı kullanılır: z = (gerçekleşen - beklenen) / √beklenen. Böylece küçük ve büyük ilçelerdeki farklar aynı ölçekte değerlendirilir.
- **Eşik:** Tahminle değil, dağılımdan seçilir. Tukey'in çok uç değer sınırı (Q3 + 3·IQR) üst eşiği 2,95, alt eşiği -2,44 verir.
- **Toplu giriş:** Kayıtlar düzenlenme gününe göre sayılır. Aynı kural tek günde en az 20 kaydı olan uç günleri toplu giriş olarak işaretler.

## Power BI

- Rapor PBIP biçiminde saklanır. Model TMDL, rapor PBIR dosyalarıdır, böylece her değişiklik git'te satır satır görünür.
- Veri PostGIS'teki `bi` şemasından Import moduyla okunur. Power BI PostGIS geometrisini okuyamadığı için konumlar enlem ve boylam sütunlarına ayrılır.
- Model yıldız şemasıdır. `gecis → surum` ilişkisi sayesinde tek bir sürüm seçimi geçiş tablolarını da filtreler. R3 seçilince değişim ve anomali sayfaları R2 → R3 geçişini gösterir.
- Sayfa başlıkları ölçülerle yazılır ve bulguyu söyler, örneğin "POI hata oranı en yüksek Çamlıdere ilçesinde".
- Renk kuralı tektir: kırmızı sadece eşik aşıldığında, lacivert ana veri için, gri geri kalan her şey için kullanılır.
- Sayfa arka planları `src/arka_plan.py` ile üretilir. Görsellerde yazı yoktur, bütün metinler Power BI içindedir.

Kurulum ayrıntıları ve tablo açıklamaları [docs/powerbi.md](docs/powerbi.md) dosyasındadır.

## Çalıştırma

```bash
conda env create -f environment.yml
conda activate mapqa
```

1. PostGIS'i Docker'da başlatın ve `sql/00_setup.sql` ile `sql/01_semalar.sql` dosyalarını çalıştırın.
2. `notebooks/01_veri_hazirlama.ipynb` ile verileri indirip Ankara'ya göre kesin, `src/osm_tablolar.lua` ile osm2pgsql üzerinden yükleyin.
3. `sql/` klasöründeki dosyaları numara sırasıyla çalıştırın. `notebooks/02_ilce_sinirlari.ipynb` dosyası `03` dosyasından sonra, `notebooks/03_anomali.ipynb` dosyası `09` ile `10` arasında çalıştırılır.
4. HTML sürüm notu için `python src/surum_raporu.py --surum r3` komutunu çalıştırın.
5. `powerbi/map_release_qa.pbip` dosyasını Power BI Desktop ile açın.

## Klasörler

| Klasör | İçerik |
|---|---|
| `sql/` | Şemalar, kalite kuralları, sürüm farkı ve Power BI görünümleri |
| `notebooks/` | Veri hazırlama, ilçe sınırları ve anomali analizi |
| `src/` | osm2pgsql stili, sürüm notu ve arka plan üreticisi |
| `powerbi/` | PBIP raporu, tema ve ilçe sınırları (TopoJSON) |
| `docs/` | Power BI kurulum belgesi ve rapor görselleri |
| `data/` | Ham ve işlenmiş veri (repoya dahil değil) |
