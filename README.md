# map-release-qa

Bir harita sürümü yayına çıkmadan önce şu sorulara cevap verilmelidir: Veri kaybı var mı? Kalite iyileşti mi, kötüleşti mi? Haritadaki büyüme gerçek mi, yoksa toplu girilmiş şüpheli kayıtlardan mı geliyor?

Bu proje bu kontrolü otomatik yapan bir veri hattıdır. Ankara ilinin OpenStreetMap verisi dört farklı tarihte alınmış ve her biri bir harita sürümü gibi ele alınmıştır.

| Sürüm | Tarih | Önceki sürümden fark |
|---|---|---|
| R0 | 2025-01-01 | |
| R1 | 2026-01-01 | 12 ay |
| R2 | 2026-09-01 | 8 ay |
| R3 | 2026-11-01 | 2 ay |

## Nasıl çalışır

1. OSM verisi Geofabrik'ten indirilir ve osmium ile Ankara sınırına göre kesilir.
2. osm2pgsql ile PostGIS'e yüklenir. POI, adres ve yol tabloları her sürüm için ayrı şemada tutulur (r0 - r3).
3. SQL ile 12 kalite kuralı çalıştırılır ve ardışık sürümler kayıt düzeyinde karşılaştırılır.
4. Python ile anomali skoru hesaplanır ve toplu girişler bulunur.
5. Sonuçlar HTML sürüm notuna ve Power BI raporuna aktarılır.

Her sürüm için üç yayın kontrolü yapılır:

| Kontrol | Eşik |
|---|---|
| POI sayısı değişimi | En fazla %2 azalma |
| Yüksek önemli hata oranı değişimi | En fazla %5 artış |
| Toplu girişe bağlı anomali | Hiç olmamalı |

## R3 sonucu

R3 ilk iki kontrolden geçer: POI sayısı %4,9 artar, yüksek önemli hata oranı 1.000 kayıtta 222,2'den 207,9'a düşer. Üçüncü kontrolde 4 anomali çıkar. Karar: **Sürüm, işaretli kayıtlar kontrol edildikten sonra yayınlanabilir.**

- Etimesgut'taki dükkân artışı üç geçişin üçünde de anomali olarak çıkar. R1-R2 geçişinde beklenen yaklaşık 480 iken sayı 1.146'ya çıkar. Eklenen 697 dükkânın %93'ü toplu giriş günlerine düşer, sadece 17 Haziran 2026'da 165 kayıt girilmiştir. Artış gerçek bir değişimden değil, toplu bir haritalama çalışmasından gelir.
- Yenimahalle'de aynı durum R0-R1 geçişinde görülür. Eklenen dükkânların %74'ü toplu giriş günlerine düşer.
- Güdül'de dükkân sayısı 3'ten 20'ye çıkar ama kayıtların hiçbiri toplu giriş gününe düşmez. Bu artış zamana yayılmış gönüllü katkısıdır, şüpheli sayılmaz.
- POI hata oranı en yüksek ilçe Çamlıdere'dir.

## Çıktılar

Sonuçlar iki farklı okuyucu için iki biçimde sunulur.

### Sürüm notu (HTML)

Yayın kararını verecek kişi içindir. `src/surum_raporu.py` her sürüm için tek dosyalık bir HTML üretir. Not, en önemli bulguyla başlar, kararı ve gerekçesini yazar, incelenmesi gereken kayıtları listeler. Açmak için Power BI gerekmez, e-postayla gönderilebilir. Örnekler `reports/` klasöründedir.

<img src="docs/img/00_surum_notu.png" width="600" alt="R3 sürüm notu">

### Power BI raporu

Sorunun kaynağını arayacak analist içindir. Rapor beş sayfadan oluşur. Her sayfa bir soruyu cevaplar ve bir sonraki sorunun yolunu açar.

#### 1. Sürüm özeti: Bu sürüm yayınlanabilir mi?

![Sürüm özeti](docs/img/01_ozet.png)

Üç yayın kontrolü eşiklerle karşılaştırılır ve tek cümlelik bir karar yazılır. Eşiği aşan kontrol kırmızı görünür.

#### 2. Kalite: Hatalar nerede?

![Kalite](docs/img/02_kalite.png)

İlçe haritası 1.000 kayıttaki hata sayısını gösterir. POI sayısı 50'nin altındaki ilçeler, oran yanıltıcı olacağı için boyanmaz. Önceki sürüme göre kötüleşen kural kırmızı görünür. Bir kurala tıklanınca hataların konumu haritada görünür.

#### 3. Değişim: Harita nerede büyüdü?

![Değişim](docs/img/03_degisim.png)

Isı haritası eklenen POI'lerin yoğunlaştığı yerleri gösterir. Geçişlerin süresi farklı olduğu için (12, 8 ve 2 ay) eklenen POI sayısı aylığa çevrilir. Tablo adı değişen POI'lerin eski ve yeni adını listeler.

#### 4. Anomali: Bu büyümenin hangisi şüpheli?

![Anomali](docs/img/04_anomali.png)

Eşiğin dışındaki ilçe ve kategori ikilileri kırmızı görünür. Z eşiği kaydırıcıyla değiştirilebilir, sayfa anında yeniden hesaplanır. Tablo her anomalide eklenen kayıtların ne kadarının toplu giriş günlerine düştüğünü gösterir.

#### 5. Kayıt listesi: Şüpheli kayıtlar hangileri?

Gizli bir detay sayfasıdır. Anomali haritasında bir ilçeye sağ tıklanıp **Drill through** seçilince o ilçede eklenen kayıtlar açılır. Her kaydın OpenStreetMap bağlantısı vardır, kayıt tek tek kontrol edilebilir.

Teknik notlar:

- Rapor PBIP biçiminde saklanır. Model TMDL, rapor PBIR dosyalarıdır, böylece her değişiklik git'te satır satır görünür.
- Veri PostGIS'teki `bi` şemasından Import moduyla okunur. Power BI PostGIS geometrisini okuyamadığı için konumlar enlem ve boylam sütunlarına ayrılır.
- Model yıldız şemasıdır. `gecis` tablosu `surum` tablosuna bağlıdır, böylece tek bir sürüm seçimi geçiş tablolarını da filtreler.
- Sayfa başlıkları ölçülerle yazılır ve bulguyu söyler, örneğin "POI hata oranı en yüksek Çamlıdere ilçesinde".
- Kırmızı sadece eşik aşıldığında, lacivert ana veri için kullanılır. Geri kalan her şey gridir.
- Kurulum ayrıntıları [docs/powerbi.md](docs/powerbi.md) dosyasındadır.

## Yöntem

### Kalite kuralları

12 kural dört grupta toplanır. Her kuralın hata sayısı, baktığı kayıt türünün sayısına bölünür. Böylece büyük ve küçük sürümler eşit şartlarda karşılaştırılır.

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

### Anomali tespiti

Analiz birimi ilçe ve ana kategori ikilisidir (dükkân, hizmet ve tesis, ofis, turizm, zanaat, sağlık).

- **Beklenen değer:** Eski sayı, o kategorinin ilçelerdeki medyan büyüme oranıyla çarpılır. Toplam oran yerine medyan kullanılır, çünkü Etimesgut gibi aykırı ilçeler toplam oranı şişirir.
- **Sapma skoru:** Poisson standart artığı kullanılır: z = (gerçekleşen - beklenen) / √beklenen. Böylece küçük ve büyük ilçelerdeki farklar aynı ölçekte değerlendirilir.
- **Eşik:** Tahminle değil, dağılımdan seçilir. Tukey'in çok uç değer sınırı (Q3 + 3·IQR) üst eşiği 2,95, alt eşiği -2,44 verir.
- **Toplu giriş:** Eklenen kayıtlar düzenlenme gününe göre sayılır. Aynı Tukey sınırını aşan ve en az 20 kaydı olan günler toplu giriş sayılır. Bir anomalide eklenen kayıtların yarısından fazlası bu günlere düşüyorsa ikili incelenmeli olarak işaretlenir.

Ayrıntılı analiz [notebooks/03_anomali.ipynb](notebooks/03_anomali.ipynb) dosyasındadır.

## Çalıştırma

```bash
conda env create -f environment.yml
conda activate mapqa
```

1. PostGIS'i Docker'da başlatın, `sql/00_setup.sql` ve `sql/01_semalar.sql` dosyalarını çalıştırın.
2. `notebooks/01_veri_hazirlama.ipynb` ile verileri indirip Ankara'ya göre kesin, `src/osm_tablolar.lua` stiliyle osm2pgsql üzerinden yükleyin.
3. `sql/` klasöründeki dosyaları numara sırasıyla çalıştırın. `notebooks/02_ilce_sinirlari.ipynb` dosyası `03` dosyasından sonra, `notebooks/03_anomali.ipynb` dosyası `09` ile `10` arasında çalıştırılır.
4. Sürüm notu için `python src/surum_raporu.py --surum r3` komutunu çalıştırın.
5. `powerbi/map_release_qa.pbip` dosyasını Power BI Desktop ile açın.

## Proje yapısı

```
map-release-qa/
├── sql/
│   ├── 00_setup.sql                   # PostGIS ve hstore eklentileri
│   ├── 01_semalar.sql                 # Her sürüm için ayrı şema (r0 - r3)
│   ├── 02_yukleme_kontrol.sql         # Yüklenen kayıt sayılarının kontrolü
│   ├── 03_qc_semalar.sql              # Kural, hata ve ilçe sınırı tabloları
│   ├── 04_birlesik_gorunumler.sql     # Dört sürümü tek görünümde birleştirme
│   ├── 05_qc_eksiklik.sql             # E01 - E04 kuralları
│   ├── 06_qc_tekrar.sql               # T01 - T02 kuralları
│   ├── 07_qc_tutarsizlik.sql          # U01 - U04 kuralları
│   ├── 08_qc_konum.sql                # K01 - K02 kuralları
│   ├── 09_surum_farki.sql             # Ardışık sürümler arasında POI farkı
│   └── 10_bi_gorunumler.sql           # Power BI'ın okuduğu bi şeması
├── notebooks/
│   ├── 01_veri_hazirlama.ipynb        # OSM verisinin indirilmesi ve Ankara'ya göre kesilmesi
│   ├── 02_ilce_sinirlari.ipynb        # 25 ilçe sınırının yüklenmesi
│   └── 03_anomali.ipynb               # Beklenen değer, sapma skoru ve toplu giriş tespiti
├── src/
│   ├── osm_tablolar.lua               # osm2pgsql stili (POI, adres, yol)
│   ├── surum_raporu.py                # HTML sürüm notu üreticisi
│   ├── sablon/surum_notu.html         # Sürüm notu şablonu
│   └── arka_plan.py                   # Power BI sayfa arka planları
├── reports/                           # Üretilmiş sürüm notları (R1, R2, R3)
├── powerbi/
│   ├── map_release_qa.pbip            # Power BI projesi
│   ├── map_release_qa.SemanticModel/  # Model (TMDL)
│   ├── map_release_qa.Report/         # Rapor sayfaları (PBIR)
│   ├── arka_plan/                     # Sayfa arka planları
│   ├── tema.json                      # Renk teması
│   └── ankara_ilceler.topojson        # İlçe haritası için sınırlar
├── data/
│   └── boundary/                      # Ankara il ve ilçe sınırları (ham veri repoda yok)
├── docs/
│   ├── powerbi.md                     # Power BI kurulum belgesi
│   └── img/                           # README görselleri
└── environment.yml                    # Conda ortamı
```
