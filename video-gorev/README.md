# video-gorev — TEKNOFEST 2026 video görevi (İleri Kategori)

Şartname **2.4.3.3** otonom desen videosu için izole çalışma alanı. Mevcut sistemin
hiçbir dosyasına dokunmaz; `mission_node`, `bridge_node`, `ws_server`, panel ve
mavlink-router yapılandırması **değişmez**.

> **Neden ayrı klasör:** medya dönüştürücüler yandıktan sonra kurulan geçici düzenin
> eski/kalıcı sistemle karışmaması için. Video çekimi bitince bu klasör tek başına
> silinebilir veya arşivlenebilir.

---

## Dosyalar

| Dosya | İş |
|---|---|
| `missions/video_pattern_recorded.yaml` | Çekim deseni — `surface` yok, havuza göre küçültülmüş |
| `missions/turn90.yaml` | Kumanda switch'i ile tetiklenen tek adımlık 90° dönüş |
| `rc_mission_trigger.py` | RC switch → `start_mission` köprüsü |
| `check_pattern.py` | Ayak izi + havuz uyumu + kural denetimi + duyarlılık |
| `deploy.sh` | Görev YAML'larını `config/missions/`'a kopyalar |

---

## Çalışma mantığı

**2.4 GHz su altında çalışmaz** — tatlı suda ~2–4 dB/cm sönümlenir, anten detune
kaybıyla birlikte güvenilir menzil **~10 cm**, 50 cm'de sıfır. Görev derinliği 0.5 m
olduğu için kumanda su altında kumanda olarak kullanılamaz.

Bu yüzden kumandaya iki iş verildi:

1. **Yüzeyde konumlandırma** — aracı 1×1 m kutunun üzerine getir
2. **Başlatma düğmesi** — switch'i çevir, araç dalar ve otonom koşar

Dalınca link kopar; sorun değil (`FS_GCS_ENABLE=0`, kopma failsafe tetiklemez).
Şartname zaten görev boyunca otonomi ve dış müdahale olmaması istiyor.

---

## ⚠️ RC kanal şeması — kurulumda çözülmesi gereken çakışma

İstenen şema: **1–2 sağ/sol dönüş · 3 dalış/çıkış · 5 sağa 90° dönüş**

FC'de duran mevcut atama (`ardusub_params/auv_v6x_20260801.param`):

```
RCMAP_PITCH = 1     RCMAP_ROLL    = 2     RCMAP_THROTTLE = 3
RCMAP_YAW   = 4     RCMAP_FORWARD = 5     RCMAP_LATERAL  = 6
```

| İstek | Durum |
|---|---|
| Kanal 3 = dalış/çıkış | ✅ `RCMAP_THROTTLE=3` zaten dikey eksen — değişiklik gerekmez |
| Kanal 1–2 = sağ/sol dönüş | ⚠️ Şu an PITCH/ROLL. Dönüş **YAW**'dır (kanal 4). Ya `RCMAP_YAW` taşınmalı, ya da "1-2" ile sağ stick'in iki ekseni kastediliyorsa mevcut hâl zaten doğru |
| Kanal 5 = switch | 🔴 Şu an `RCMAP_FORWARD=5`. Switch olarak kullanılamaz |

**Önerilen çözüm:** analog eksenleri ArduSub'ın doğrulanmış haritasında bırakın,
tetik switch'ini **kanal 7 veya 8**'e alın (AT9S 9–10 kanal destekliyor). Böylece
`RCMAP` hiç değişmez — en az riskli yol.

QGC → Radio kalibrasyon ekranı hangi fiziksel stick/switch'in hangi kanalı sürdüğünü
canlı gösterir; 30 saniyede netleşir.

---

## Tek seferlik kurulum (araç açık, karada)

### CUAV — USB ile QGC

1. **İvmeölçer kalibrasyonu** — araç monteli, 6 pozisyon. Her pozisyonda gerçekten
   düz/dik dursun (köpük blok veya sehpa kullanın, elde tutmayın).
   > Mevcut kalibrasyon **bozuk**: üç IMU'nun da X/Y offset'i ~0.6'ya fırlamış
   > (≈3.5° sahte eğim). Masada, kart aracın dışındayken yapılmış.
2. **Pusula kalibrasyonu** — araç monteli, batarya ve kablolar bağlı, gerçek
   manyetik ortamda. `turn 90°` doğruluğu buna bağlı.
3. **Doğrulama** — araç düz zeminde dururken QGC roll/pitch ≈ 0 göstermeli.
   Sağlanmadan ilerlemeyin.
4. **`RC_PROTOCOLS` aç** — şu an `0` (kapalı). Alıcı SBUS ise ilgili değeri verin.
5. **QGC Radio kalibrasyonu** — her stick/switch'i oynatıp kanal numarasını not edin.
6. **Kanal şemasını kesinleştirin** (yukarıdaki çakışma tablosu).
7. **`FS_PILOT_INPUT = 0` KALSIN.** `2` (Disarm) yapılırsa araç dalıp RC'yi
   kaybettiği an disarm olur ve görev ölür.
8. **RC ↔ MANUAL_CONTROL çakışma testi** (tezgahta, pervaneler serbest) — görev
   çalışırken `mission_node` `/mav/manual_control` yazar; aynı anda RC stick girdisi
   varsa çakışabilir. Çakışma görülürse RC eksen kontrolü kapatılıp yalnızca switch
   okuması bırakılır (aracı kutuya elle/halatla konumlandırmak zaten kolay).
9. **Motor yön doğrulaması** — eşleme sağlam (`SERVO1-8_FUNCTION=33-40`,
   `MOT_*_DIRECTION=-1`), sadece 8 motoru düşük gazda çevirip gözle teyit edin.
10. Param dump alın → repoya commit.

### Jetson — doğrudan kablo veya HDMI

```bash
cd ~/auv && git pull            # veya scp — asla rsync --delete değil
bash video-gorev/deploy.sh
./scripts/health_check.sh
```

`deploy.sh` görev dosyalarını `config/missions/`'a kopyalar. **Hiçbir şey silmez**;
mevcut bir dosyanın üzerine yazmadan önce zaman damgalı yedek alır. Eski görevler
(`video_pattern.yaml`, `task2_nav.yaml`, `lane_follow.yaml`) korumalı listede —
aynı isim kullanılmaya çalışılırsa betik durur.

> `mission_node` **yeniden başlatılmasına gerek yok**: görevler diskten istek anında
> okunuyor (`load_mission` → `start_mission` çağrısında, `list_missions` → her çağrıda
> `os.listdir`).

Sonra hangi switch'in hangi kanal olduğunu bulun (komut göndermez):

```bash
python3 video-gorev/rc_mission_trigger.py --dry-run
```

Switch'leri çevirin, değişen kanalı not edin. `*` işaretli kanallar izlenenlerdir.

---

## Saha prosedürü (her koşu)

Tetikleyiciyi başlatın (kanal numaralarını kendi şemanıza göre değiştirin):

```bash
python3 video-gorev/rc_mission_trigger.py \
    --map 5:turn90 \
    --map 7:video_pattern_recorded --once 7 \
    --log ~/auv/logs/rc_trigger.log
```

- `--once 7` → tam desen kanalı koşu boyunca **yalnızca bir kez** tetikler
- Kanal 5 (90° dönüş) tekrar tetiklenebilir; iki tetik arası en az 5 sn (cooldown)
- Üç katmanlı gürültü koruması: histerezis (1700/1300) + debounce (3 örnek) + cooldown

Sonra:

1. Aracı suya bırakın, yüzerken kumandayla 1×1 m kutunun üzerine getirin
2. Kamerayı başlatın
3. Switch'i çevirin → geri sayım 10 sn → arm → dal → desen
4. **Kutuya dönüş görülür görülmez kaydı kesin** (araç su altında ve kare içindeyken)

Görev `disarm` ile biter, `surface` **yoktur** — şartname gösterim boyunca yüzeye
çıkmayı yasaklıyor. Araç hafif pozitif yüzerlikteyse kendiliğinden yavaşça yükselir;
kayıt o andan önce kesilmiş olmalı.

---

## Havuzda hız ölçtükten sonra

`config/speed_table.csv` kendi içinde **"KABA TAHMİNDİR"** diyor. Gerçek hızı
ölçün (havuz tabanına işaretli mesafe + kronometre, sabit gazda), sonra:

```bash
python3 video-gorev/check_pattern.py --scale <gercek_hiz / tablo_hizi>
```

Mevcut tasarımın duyarlılığı (10×15 m havuz):

| Ölçek | Ayak izi | Daire | Duvar payı | Durum |
|---|---|---|---|---|
| 0.50× | 2.32 m | 0.95 m | +3.84 m | daire < 1 m ✗ |
| 0.75× | 3.48 m | 1.43 m | +3.26 m | ok |
| **1.00×** | **4.65 m** | **1.91 m** | **+2.68 m** | **ok** |
| 1.50× | 6.97 m | 2.86 m | +1.52 m | ok |
| 2.00× | 9.29 m | 3.82 m | +0.35 m | pay dar ✗ |

**Tasarım 0.75×–1.5× aralığında sağlam.** Dışına çıkarsa:

- **Hız yüksek çıktı (ayak izi büyük):** bacaklardaki `speed` değerini düşürün.
  Süre ≥15 sn kalmalı — şartname süreyi sınırlıyor, mesafeyi değil, yani yavaşlamak
  bedava.
- **Hız düşük çıktı (daire < 1 m):** `spin` adımında `forward` değerini yükseltin
  veya `yaw_rate`'i düşürün. Daire çapı = `2 × ileri_hız / açısal_hız`.
- **Her iki durumda** 1. ve 4. bacaklardaki telafi süresi yeniden hesaplanmalı:
  `telafi = daire_yarıçapı / bacak_hızı`. Bu bağ kodda zorlanmıyor, elle korunmalı —
  bozulursa kare 1×1 m kutuya kapanmaz.

Değişiklikten sonra:

```bash
python3 video-gorev/check_pattern.py            # kural + ayak izi
python3 scripts/sim_video_pattern.py video_pattern_recorded   # kapanış hatası
bash video-gorev/deploy.sh                      # Jetson'a taşı
```

---

## Mevcut tasarımın sayıları

Şartname 2.4.3.3 karşılıkları (`check_pattern.py` çıktısı, ölçek 1.0):

| Gereksinim | Tasarım | Durum |
|---|---|---|
| Her bacak ≥ 15 sn | 20.2 / 16.0 / 16.0 / 20.2 sn | ✅ |
| Daire ≥ 1 m çap, ≥ 1 tur | 1.91 m, 1.25 tur (450°) | ✅ |
| Bitişte 1×1 m kutuda | kapanış hatası 0.02 m | ✅ |
| Hiç yüzeye çıkmama | `surface` adımı yok, 0.5 m'de biter | ✅ |
| Video 1–5 dk | 2:12 (görev kısmı) | ✅ |

Daire neden 1.25 tur: 450° hem "en az 1 tur" kuralını sağlar hem de karenin üçüncü
90° dönüşünü tek harekette yapar.

---

## Sorun giderme

**`RC_CHANNELS gelmiyor` uyarısı** — Alıcı CUAV'ın RC girişine bağlı mı?
`RC_PROTOCOLS` açıldı mı (dump'ta `0` idi)? Kumanda açık ve bağlı mı?

**`bu görevler listede YOK` uyarısı** — `deploy.sh` çalıştırılmamış.

**WS gönderim hatası** — `mission_node` ayakta mı? `./scripts/health_check.sh`
port 8765'i kontrol eder. Tetikleyici çökmez, her tetikte yeniden bağlanmayı dener.

**Switch çevriliyor ama görev başlamıyor** — Log'a bakın (`--log`). "atlandı:
cooldown" veya "atlandı: tek-sefer kilidi" görüyorsanız koruma devrede demektir.
`mission_node` ayrıca IDLE/MANUAL dışındaki durumlarda yeni görev başlatmaz —
önce STOP gerekir.

**Görev başlıyor ama araç düzgün gitmiyor** — Neredeyse her zaman kalibrasyon:
pusula (dönüşler tutmaz) veya ivmeölçer (derinlik/denge bozulur). Kurulum
adım 1–3'e dönün.

---

## Güvenlik

- `rc_mission_trigger.py` motoru **doğrudan sürmez**; yalnızca mission node'a görev
  adı gönderir. Görev mantığı, güvenlik kapıları ve STOP davranışı mission node'da kalır.
- `--dry-run` hiçbir şey göndermez.
- Şartname gereği ≥50 m güvenlik halatı bağlı olmalı; görev sırasında hareketi
  etkilemeyecek bollukta tutulur.
- Bağlantısız koşuda **abort imkânı yoktur**. Her primitifin kendi timeout'u var ve
  toplam süre ~2:12 ile sınırlı, ama duvar payını geniş tutmak tek gerçek koruma.
