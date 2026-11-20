# Power BI panosu

Bu belge, kalite kontrol ve sürüm karşılaştırma sonuçlarını gösteren Power BI panosunun nasıl kurulacağını anlatır. Pano verisini doğrudan PostGIS veritabanındaki `bi` şemasından okur.

## 1. Veri kaynağı

Veritabanı Mac üzerinde Docker içinde çalışır. Power BI, Windows bilgisayardan aynı yerel ağ üzerinden bağlanır.

| Ayar | Değer |
|---|---|
| Sunucu | `192.168.1.6:5432` |
| Veritabanı | `mapqa` |
| Kullanıcı | `bi_okur` (sadece okuma yetkisi vardır) |
| Şifre | `bi_okur` |
| Bağlantı modu | Import |

Mac'in IP adresi ağa her bağlandığında değişebilir. Bağlanmadan önce Mac'te `ipconfig getifaddr en0` komutuyla güncel adres kontrol edilmelidir.

Bağlantıyı Power BI'dan önce Windows PowerShell ile test etmek gerekir:

```powershell
Test-NetConnection 192.168.1.6 -Port 5432
```

Sonuçta `TcpTestSucceeded : True` yazmalıdır. `False` çıkarsa Mac açık değildir, Docker kapalıdır ya da iki bilgisayar aynı ağda değildir.

Power BI'da bağlantı şu yoldan kurulur: **Get Data → PostgreSQL database**. Sunucu alanına `192.168.1.6:5432`, veritabanı alanına `mapqa` yazılır. Kimlik bilgisi sorulduğunda **Database** sekmesi seçilir.

## 2. Tablolar

Bütün tablolar `bi` şemasındadır. Konumlar `lon` ve `lat` sütunlarında tutulur, çünkü Power BI PostGIS geometrisini okuyamaz.

### Boyut tabloları

| Tablo | Satır | Anahtar | İçerik |
|---|---|---|---|
| `bi.surum` | 4 | `surum` | Sürüm kodu, tarih, sıra numarası (0-3), etiket |
| `bi.gecis` | 3 | `gecis` | İki sürüm arası geçiş, eski ve yeni sürüm, ay sayısı |
| `bi.ilce` | 25 | `ilce` | İlçe adı, alanı, merkez noktası |
| `bi.kural` | 12 | `kural_kodu` | Kural grubu, açıklaması, önemi ve baktığı tablo (poi, adres, yol) |

### Olgu tabloları

| Tablo | Satır | Bir satır neyi gösterir |
|---|---|---|
| `bi.hata` | 67.034 | Bir sürümde bir kurala takılan bir kayıt |
| `bi.kayit_sayisi` | 296 | Bir sürümde bir ilçedeki bir tablonun kayıt sayısı (oranların paydası) |
| `bi.poi_degisim` | 58.775 | Bir geçişte bir POI'nin durumu (eklendi, silindi, değişti, aynı) |
| `bi.anomali` | 209 | Bir geçişte bir ilçe ve ana kategori ikilisinin sapma skoru |
| `bi.toplu_giris` | 66 | Bir geçişte bir ilçede toplu giriş yapılan bir gün |

`bi.hata`, `bi.kayit_sayisi` ve `bi.poi_degisim` tablolarında il sınırının dışına taşan az sayıda kaydın ilçesi boştur. Bu kayıtlar silinmez, böylece toplamlar kaynak tablolarla tutar.

## 3. Model

Model yıldız şeklindedir. Boyut tabloları olgu tablolarını filtreler, ilişkilerin hepsi tek yönlüdür.

| Olgu tablosu | Sütun | Boyut tablosu | Sütun |
|---|---|---|---|
| `hata` | `surum` | `surum` | `surum` |
| `hata` | `ilce` | `ilce` | `ilce` |
| `hata` | `kural_kodu` | `kural` | `kural_kodu` |
| `kayit_sayisi` | `surum` | `surum` | `surum` |
| `kayit_sayisi` | `ilce` | `ilce` | `ilce` |
| `poi_degisim` | `gecis` | `gecis` | `gecis` |
| `poi_degisim` | `ilce` | `ilce` | `ilce` |
| `anomali` | `gecis` | `gecis` | `gecis` |
| `anomali` | `ilce` | `ilce` | `ilce` |
| `toplu_giris` | `gecis` | `gecis` | `gecis` |
| `toplu_giris` | `ilce` | `ilce` | `ilce` |
| `gecis` | `yeni_surum` | `surum` | `surum` |

Son ilişki sayesinde sürüm seçimi geçiş tablolarını da filtreler. R3 seçildiğinde değişim ve anomali sayfaları otomatik olarak R2 → R3 geçişini gösterir. Bu ilişki bire bir olduğu için Power BI çift yönlü önerebilir. Yönün **surum → gecis** olarak tek yönlü ayarlanması gerekir.

Kurulum sırasında yapılacak diğer ayarlar şunlardır:

- **File → Options → Current file → Data load** altında **Auto date/time** kapatılır.
- Olgu tablolarındaki anahtar sütunlar rapor görünümünde gizlenir.
- `surum[etiket]` sütunu `surum[sira]` sütununa göre sıralanır (**Sort by column**). `gecis[etiket]` için de aynısı yapılır.
- Ölçüler `_Olcumler` adlı boş bir tabloda toplanır.

## 4. Ölçüler

### Sayımlar

```dax
POI Sayısı = CALCULATE ( SUM ( kayit_sayisi[n] ), kayit_sayisi[tablo] = "poi" )

Adres Sayısı = CALCULATE ( SUM ( kayit_sayisi[n] ), kayit_sayisi[tablo] = "adres" )

Yol Sayısı = CALCULATE ( SUM ( kayit_sayisi[n] ), kayit_sayisi[tablo] = "yol" )

Hata Sayısı = COUNTROWS ( hata )
```

### Hata oranı

Her kuralın hatası, kuralın baktığı tablonun kayıt sayısına bölünür. POI kuralları POI sayısına, adres kuralları adres sayısına, yol kuralları yol sayısına bölünür. `kural` ile `kayit_sayisi` arasında ilişki olmadığı için payda `TREATAS` ile kurulur.

```dax
Kayıt Sayısı (Kurala Göre) =
VAR tablolar = VALUES ( kural[tablo] )
RETURN
    CALCULATE ( SUM ( kayit_sayisi[n] ), TREATAS ( tablolar, kayit_sayisi[tablo] ) )

Hata Oranı (1.000 Kayıtta) =
DIVIDE ( [Hata Sayısı], [Kayıt Sayısı (Kurala Göre)] ) * 1000

Yüksek Önemli Hata Oranı =
CALCULATE ( [Hata Oranı (1.000 Kayıtta)], kural[onem] = "Yüksek" )
```

### Önceki sürümle karşılaştırma

```dax
POI Sayısı (Önceki Sürüm) =
VAR s = SELECTEDVALUE ( surum[sira] )
RETURN
    IF ( s > 0, CALCULATE ( [POI Sayısı], REMOVEFILTERS ( surum ), surum[sira] = s - 1 ) )

Yüksek Önemli Hata Oranı (Önceki Sürüm) =
VAR s = SELECTEDVALUE ( surum[sira] )
RETURN
    IF ( s > 0, CALCULATE ( [Yüksek Önemli Hata Oranı], REMOVEFILTERS ( surum ), surum[sira] = s - 1 ) )

POI Değişimi % =
DIVIDE ( [POI Sayısı] - [POI Sayısı (Önceki Sürüm)], [POI Sayısı (Önceki Sürüm)] )

Hata Oranı Değişimi % =
DIVIDE (
    [Yüksek Önemli Hata Oranı] - [Yüksek Önemli Hata Oranı (Önceki Sürüm)],
    [Yüksek Önemli Hata Oranı (Önceki Sürüm)]
)
```

### Değişim

```dax
Eklenen POI = CALCULATE ( COUNTROWS ( poi_degisim ), poi_degisim[degisim] = "eklendi" )

Silinen POI = CALCULATE ( COUNTROWS ( poi_degisim ), poi_degisim[degisim] = "silindi" )

Değişen POI = CALCULATE ( COUNTROWS ( poi_degisim ), poi_degisim[degisim] = "degisti" )

Aynı Kalan POI = CALCULATE ( COUNTROWS ( poi_degisim ), poi_degisim[degisim] = "ayni" )

Aylık Eklenen POI = DIVIDE ( [Eklenen POI], MAX ( gecis[ay] ) )
```

### Anomali

```dax
Anomali Sayısı = CALCULATE ( COUNTROWS ( anomali ), anomali[yon] <> "normal" )

İncelenmesi Gereken = 
CALCULATE (
    COUNTROWS ( anomali ),
    anomali[yon] = "beklenenden fazla",
    anomali[toplu_pay] >= 0.5
)

En Yüksek Sapma = MAX ( anomali[z] )

Toplu Girişle Eklenen = SUM ( toplu_giris[eklenen] )
```

### Yayın kararı

Sürüm notundaki üç kontrolün aynısıdır. POI sayısı yüzde 2'den fazla azalırsa sürüm yayınlanmaz. Yüksek önemli hata oranı yüzde 5'ten fazla artarsa ya da toplu girişe bağlı bir anomali varsa sürüm incelemeye gider.

```dax
Yayın Kararı =
VAR poi_kaybi = [POI Değişimi %] < -0.02
VAR oran_artisi = [Hata Oranı Değişimi %] > 0.05
VAR toplu = [İncelenmesi Gereken] > 0
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( [POI Sayısı (Önceki Sürüm)] ), "İlk sürüm, karşılaştırma yapılmadı.",
        poi_kaybi, "Bu sürüm bu hâliyle yayınlanmamalı.",
        oran_artisi || toplu, "Sürüm, işaretli kayıtlar kontrol edildikten sonra yayınlanabilir.",
        "Sürüm yayına hazır."
    )
```

## 5. Sayfalar

Sayfaların hepsinde üstte tek seçimli bir sürüm dilimleyicisi (`surum[etiket]`) bulunur ve varsayılan seçim R3'tür. Sayfa başlıkları etiket değil, bulguyu söyleyen cümlelerdir.

### Sayfa 1: Sürüm özeti

- **Başlık** `Yayın Kararı` ölçüsünden gelir (Card ya da Text box içinde dinamik değer).
- **Büyük kart:** `POI Sayısı`, altında küçük yazıyla önceki sürümdeki değer.
- **İki küçük kart:** `Eklenen POI` ve `Yüksek Önemli Hata Oranı`.
- **Çizgi grafik:** Sürümlere göre `POI Sayısı` ve `Yüksek Önemli Hata Oranı`. Bu grafik dilimleyiciden etkilenmemelidir (**Edit interactions → None**).

### Sayfa 2: Kalite

- **Yatay çubuk grafik:** Kurallara göre `Hata Oranı (1.000 Kayıtta)`. Sadece önceki sürüme göre yükselen kurallar vurgu renginde gösterilir, diğerleri gri kalır (koşullu biçimlendirme).
- **Matris:** Satırda kural, sütunda sürüm, değer olarak hata oranı yer alır. Arka plan rengi tek renkli bir skala olur.
- **İlçe çubuk grafiği:** POI kurallarıyla filtrelenmiş hata oranı gösterilir.
- **Harita (Azure Maps):** `hata[lat]` ve `hata[lon]` noktaları gösterilir, filtre olarak T01, U03 ve K02 kuralları seçilir. İpucuna `detay` ve `osm_link` eklenir.

### Sayfa 3: Değişim

- **Kümelenmiş sütun grafik:** Geçişlere göre eklenen, silinen ve değişen POI sayıları gösterilir. Geçiş süreleri farklı olduğu için yanında `Aylık Eklenen POI` de yer alır.
- **İki çubuk grafik:** En çok eklenen ve en çok silinen kategoriler (Top N = 10) gösterilir.
- **Tablo:** Adı değişen POI'ler listelenir (`ad_degisti = TRUE`).

### Sayfa 4: Anomali

- **Isı haritası (matris):** Satırda ilçe, sütunda geçiş, değer olarak `En Yüksek Sapma` yer alır. Arka plan rengi ıraksak bir skala olur, 0 beyaz kalır. Üstte ana kategori dilimleyicisi (`anomali[kategori_ad]`) bulunur.
- **Dağılım grafiği:** X ekseninde `beklenen`, Y ekseninde `yeni` yer alır. Çizginin çok üstünde kalan noktalar anomalilerdir.
- **Tablo:** `yon` değeri normal olmayan satırlar listelenir. `toplu_pay` en az 0,5 olan satırlar vurgulanır.
- **Sütun grafik:** Seçili ilçe için toplu giriş günleri gösterilir.

## 6. Görünüm

- Tema dosyası `powerbi/tema.json` olarak repoda bulunur. **View → Themes → Browse for themes** yoluyla yüklenir.
- Tek bir vurgu rengi (`#1D4E89`) kullanılır, diğer her şey gri tonlarındadır.
- Gölge, gradyan ve ikon kullanılmaz. Kenarlıklar ince ve gridir.
- Kartlarda önemli sayı büyük, ikincil bilgi küçük ve gri yazılır.

## 7. Kontrol değerleri

Pano kurulduktan sonra aşağıdaki değerlerin görülmesi gerekir. Farklı bir değer çıkarsa ilişki ya da ölçü hatalıdır.

| Sürüm | POI | Adres | Toplam hata | Yüksek önemli hata oranı |
|---|---|---|---|---|
| R0 | 14.942 | 17.249 | 15.770 | 247,4 |
| R1 | 17.209 | 17.974 | 16.242 | 233,6 |
| R2 | 19.909 | 19.891 | 17.434 | 222,2 |
| R3 | 20.888 | 22.064 | 17.588 | 207,9 |

| Geçiş | Anomali | İncelenmesi gereken | En yüksek sapma |
|---|---|---|---|
| R0 → R1 | 7 | 1 | 18,1 |
| R1 → R2 | 10 | 5 | 30,2 |
| R2 → R3 | 4 | 4 | 8,3 |

R3 seçildiğinde yayın kararı "Sürüm, işaretli kayıtlar kontrol edildikten sonra yayınlanabilir." olmalıdır.

## 8. Dosya

Pano `powerbi/map_release_qa.pbix` olarak kaydedilir.
