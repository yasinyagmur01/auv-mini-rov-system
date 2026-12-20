# RC ile sürüş — AT9S + SBUS kurulumu

CUAV V6X · ArduSub 4.7 · 8 motor Vectored 6DOF. **Baştan sona ~20 dakika.**

Bu klasör tek işe odaklı: aracı kumandayla sürebilir hâle getirmek. Video görevi
ayrı klasörde (`video-gorev/`).

---

## Motor düzeni — doğrulandı ✅

Gönderdiğiniz şema standart **Vectored 6DOF** (BlueROV2 Heavy) yerleşimi ve FC'deki
`FRAME_CONFIG = 2` ile birebir uyuşuyor. Çerçeve ayarı doğru, değiştirmeyin.

```
            baş (pruva)
              ▲
      ┌───────────────┐
      │  2 ╲     ╱ 1  │   1-2-3-4 : yatay, 45° açılı
      │               │              (ileri/geri, yanal, dönüş)
      │  6 ●       ● 5│
      │               │   5-6-7-8 : dikey
      │  8 ●       ● 7│              (dalış/çıkış, denge)
      │               │
      │  4 ╱     ╲ 3  │
      └───────────────┘
```

MAIN 1–8 çıkışları da doğru: `SERVO1-8_FUNCTION = 33..40` (Motor1..Motor8).
`MOT_1-8_DIRECTION = -1` — daha önce tezgahta düzeltilmiş, sağlam.

---

## 1. Önce kabloyu kontrol edin ⚠️

Alıcıya **harici güç** verdiğinizi söylediniz. Bu durumda en sık yapılan hata:

> **Alıcının GND'si ile uçuş kartının GND'si BİRBİRİNE BAĞLI OLMALI.**

Ortak toprak yoksa SBUS sinyalinin referansı olmaz; kablo takılı görünür ama FC
hiçbir kanal okumaz. Ayrı besleme kullanıyorsanız mutlaka bir GND teli daha çekin.

Kontrol listesi:
- [ ] Alıcı SBUS çıkışı → V6X **RC IN / SBUS** portunun sinyal pini
- [ ] Alıcı GND → V6X GND (**ortak toprak**)
- [ ] Alıcı güç LED'i yanıyor
- [ ] Verici (AT9S) açık ve alıcıyla bağlı (bind LED'i sabit)

---

## 2. Parametreleri girin (USB ile QGC)

QGC → **Vehicle Setup → Parameters** → arama kutusuna adı yazın → değeri girin.
Sekiz parametre, elle girmek dosya yüklemekten hızlı ve güvenli.

| Parametre | Yeni değer | Önceki | Ne işe yarar |
|---|---|---|---|
| `RC_PROTOCOLS` | **1** | 0 | RC girişini açar (otomatik algılama, SBUS dahil) |
| `RCMAP_FORWARD` | **1** | 5 | Ch1 → ileri/geri |
| `RCMAP_YAW` | **2** | 4 | Ch2 → sağa/sola dönüş |
| `RCMAP_THROTTLE` | **3** | 3 | Ch3 → dalış/çıkış *(zaten doğru)* |
| `RCMAP_PITCH` | **15** | 1 | Kullanılmıyor, parklandı |
| `RCMAP_ROLL` | **16** | 2 | Kullanılmıyor, parklandı |
| `RCMAP_LATERAL` | **14** | 6 | Kullanılmıyor, parklandı |
| `FS_PILOT_INPUT` | **0** | 0 | **Değiştirmeyin** — aşağıdaki nota bakın |

**Neden 15/16/14'e parklıyoruz:** `RCMAP_PITCH` şu an Ch1'de, `RCMAP_ROLL` Ch2'de.
Oraya FORWARD ve YAW taşındığı için aynı stick hem "ileri git" hem "burnunu eğdir"
komutu üretirdi — araç yalpalayarak giderdi. Vericinin göndermediği yüksek kanallara
park edilince nötr (1500) okunur, etkisiz kalır.

**`FS_PILOT_INPUT = 0` neden kritik:** `2` (Disarm) yaparsanız araç dalıp RC'yi
kaybettiği an motorları keser. 2.4 GHz suda ~10 cm'de biter, yani araç **her dalışta
disarm olur**. Bu değer 0 kalmalı.

Bittiğinde **aracı yeniden başlatın** — `RC_PROTOCOLS` değişikliği bunu ister.

---

## 3. ARM switch'i atayın (bu olmadan suda çalışamazsınız)

Araç suya girdiğinde USB bağlı olmayacak, yani QGC'nin ARM butonuna basamayacaksınız.
**Kumandadan ARM edebilmeniz şart.**

QGC → Parameters → `RC6_OPTION` ara → açılan listeden **"Arm/Disarm"** seçin.
(Numara yerine listeden seçin; sürümler arası numara değişiyor.)

Artık AT9S'te 6. kanala atadığınız switch aracı arm/disarm eder.

> Ch6 yerine başka bir switch kullanacaksanız `RC<numara>_OPTION` parametresini
> ayarlayın ve yukarıdaki `RCMAP_LATERAL` parkını o kanalla çakışmayacak şekilde seçin.

---

## 4. Radio kalibrasyonu

QGC → **Vehicle Setup → Radio**.

Ekranda kanal çubukları hareket etmeye başlamalı. **Hareket yoksa** RC gelmiyor
demektir → adım 1'e (ortak toprak) dönün.

Kalibrasyonu tamamlayın, sonra her stick'i tek tek oynatıp **hangi kanalın
hareket ettiğini not edin**. Beklenen:

| Fiziksel hareket | Hareket eden kanal olmalı |
|---|---|
| İleri/geri istediğiniz stick | Ch1 |
| Sağa/sola dönüş istediğiniz stick | Ch2 |
| Yukarı/aşağı istediğiniz stick | Ch3 |
| 90° dönüş switch'i | Ch5 |
| ARM switch'i | Ch6 |

**Uyuşmuyorsa** iki seçenek var — hangisi kolaysa:
- **AT9S'te düzeltin:** verici menüsünden kanal atamalarını değiştirin
- **FC'de düzeltin:** `RCMAP_*` değerlerini gerçek kanal numaralarına göre yazın

Yön ters çıkarsa (ileri ittiğinizde geri gidiyor) `RC1_REVERSED = 1` yapın
(ilgili kanal numarasıyla).

---

## 5. Motor yön testi (araç SUDA, pervaneler serbest)

⚠️ Bu adımı **araç suda** yapın. T200'ler havada uzun süre dönmemeli.

Modun **MANUAL** olduğundan emin olun (`FLTMODE1 = 19` zaten MANUAL).

ARM edin, sonra her ekseni **çok kısa** ve düşük kuvvette deneyin:

| Stick | Beklenen davranış | Yanlışsa |
|---|---|---|
| Ch1 ileri | Araç **ileri** gider, burnu eğilmez | `RC1_REVERSED` |
| Ch1 geri | Araç **geri** gider | — |
| Ch2 sağ | Araç **sağa döner** (yerinde), yana kaymaz | `RC2_REVERSED` |
| Ch2 sol | Araç **sola döner** | — |
| Ch3 yukarı | Araç **yükselir** | `RC3_REVERSED` |
| Ch3 aşağı | Araç **dalar** | — |

**Araç dönmek yerine yana kayıyorsa** → Ch2 yaw yerine lateral'e bağlanmış;
`RCMAP_YAW = 2` girildiğini doğrulayın.

**Araç ileri giderken burnu aşağı/yukarı eğiliyorsa** → `RCMAP_PITCH` parkı
uygulanmamış; 15 olduğunu doğrulayın.

**Tek bir motor ters dönüyorsa** → QGC → Motors sayfasından tek tek çevirip bulun,
`MOT_x_DIRECTION` değerini ters çevirin. (Mevcut değerler `-1`, sağlam görünüyor.)

---

## 6. Ch3 (dikey) hakkında önemli uyarı

AT9S'in gaz stick'i genelde **yaylı değildir** — bıraktığınız yerde kalır.
Denizaltıda Ch3 çift yönlüdür: **1500 = dur, 1900 = yüksel, 1100 = dal**.

Yani stick aşağıdayken ARM ederseniz **araç tam güçle dalmaya başlar**.

> **ARM etmeden önce Ch3 stick'ini daima ortaya alın.**

Vericide bu kanala yay taktırmak veya orta detent eklemek uzun vadede iyi olur.

---

## 7. Ch5 — 90° dönüş

Bu **FC'de değil, Jetson'da** çalışır. ArduSub'da hazır bir "90 derece dön"
fonksiyonu yok; hassas dönüşü otopilotun pusula PID'i yapar.

Jetson ayaktayken:

```bash
bash video-gorev/deploy.sh
python3 video-gorev/rc_mission_trigger.py --map 5:turn90 --log ~/auv/logs/rc.log
```

Switch'i çevirdiğinizde araç kapalı çevrim olarak tam 90° sağa döner (~8 saniye).
Ayrıntı: [video-gorev/README.md](../video-gorev/README.md)

**Jetson kapalıysa Ch5 hiçbir şey yapmaz** — kumandayla sürüş (Ch1/2/3) etkilenmez,
o tamamen FC üzerinde çalışır.

---

## 8. Dönüşlerin tutması için: pusula kalibrasyonu

Ch5'in 90° dönüşü ve otonom görev **pusulaya** bağlı. FC'de duran kalibrasyon
**bozuk** — masada, kart araç dışındayken yapılmış (üç IMU'nun da X/Y offset'i
~0.6'ya fırlamış, ≈3.5° sahte eğim).

Manuel sürüş için sorun değil, ama Ch5 ve otonom desen öncesinde:

1. QGC → Sensors → **Accelerometer** — araç monteli, 6 pozisyon, her pozisyonda
   gerçekten düz/dik (köpük blok kullanın, elde tutmayın)
2. QGC → Sensors → **Compass** — araç monteli, batarya ve kablolar bağlı
3. Doğrulama: araç düz zeminde dururken roll/pitch ≈ 0

---

## Hızlı sorun giderme

| Belirti | Bak |
|---|---|
| QGC Radio ekranında hiç hareket yok | Ortak toprak (adım 1) · `RC_PROTOCOLS=1` · araç yeniden başlatıldı mı |
| Kanallar oynuyor ama araç tepki vermiyor | ARM edildi mi · mod MANUAL mi · `ARMING_SKIPCHK` engelliyor mu |
| Araç ileri giderken yalpalıyor | `RCMAP_PITCH=15`, `RCMAP_ROLL=16` girildi mi |
| Dönmek yerine yana kayıyor | `RCMAP_YAW=2` girildi mi |
| ARM edince aniden dalıyor | Ch3 stick'i ortada değil (adım 6) |
| Suya girince kontrol kayboluyor | Normal — 2.4 GHz suda ~10 cm'de biter, tasarım böyle |
| Ch5 switch'i bir şey yapmıyor | Jetson ayakta mı · `rc_mission_trigger.py` çalışıyor mu · `deploy.sh` çalıştırıldı mı |

---

## Güvenlik

- İlk ARM'ı **araç suda, herkes sudan uzakta, halat tutulurken** yapın
- İlk denemelerde stick'leri **çok az** oynatın — 8 motorlu araç hızlıdır
- ≥50 m güvenlik halatı bağlı olsun (şartname zorunlu)
- Batarya izleme kapalı (`BATT_MONITOR = 0`) — **voltajı göremiyorsunuz**, süreyi
  saatle takip edin. Batarya daha önce bir kez dibe inmiş.
