# AUV + Mini ROV — Saha & Sistem El Kitabı (Jetson Orin NX 16GB)

TEKNOFEST insansız su altı yarışması yazılımı. Tek depo, iki alt-sistem:

- **Algı (ZED 2i / ROS 2 / Docker):** görsel-ataletsel odometri, derinlik, 3D haritalama,
  lokalizasyon. → `docker/`, `ros2_ws/src/zed-ros2-wrapper`, `ros2_ws/src/auv_bringup`, `maps/`.
- **Kontrol / Panel / Otonom (MAVLink / web):** ArduSub↔ROS2 köprüsü, görev durum makinesi,
  ölü-hesap navigasyon, dikey eksen, web arayüzü. → `ros2_ws/src/auv_*`, `jetson/`, `ui/`.

> **Bu README saha içindir.** Claude/internet olmadan sistemi tek başına ayağa kaldırıp
> çalıştırmak için gereken her komut burada. Sırayla oku: önce **⚡ Saha Hızlı Başlangıç**,
> takılırsan **🔧 Sorun Giderme**.

> Sürüm: **L4T r36.5 (JetPack 6.2) · Ubuntu 22.04 · ROS 2 Humble · ZED SDK 5.4.0 ·
> CUDA 12.6 + cuDNN 9.3 + TensorRT 10.3**. Kök disk: NVMe SSD. Carrier: AVerMedia D115S
> (device-tree `scripts/apply_d115s_dtb.sh` ile uygulanır — USB3/ZED için gerekli).

---

## ⚡ Saha Hızlı Başlangıç

Aracı çalıştırmak için normal akış — **kontrol PC'sinden (Windows)**:

### 1) Aracı/kartları aç, ~30 sn bekle
Jetson boot'ta servisleri otomatik başlatır (`mavlink-router`, `auv-stack`, `auv-ui`) — üçü de
`enabled`. Ama **söküp tüpe yerleştirdikten sonraki ilk açılışta buna güvenme**: FC/hub
Jetson'dan yavaş hazır olursa `auv-stack`, `mavlink-router` daha FC'yi bulmadan başlar,
`mav_bridge` bağlantısız kalır. Servisler "active" görünür ama **telemetri `null`** olur.
Bunu `saha` onarır — adım 2.

### 2) `saha` — tek kelimeyle başlat + doğrula + onar
Kontrol PC'sinde (Windows / PowerShell) herhangi bir dizinde:
```
saha
```
SSH'ı **kendi yapar**, zinciri sırayla doğrular, **bozuk halkayı onarır**, sonra menüyü açar:

```
A) Ağ / fiziksel       enP8p1s0 link + rx_packets>0   ← "bakır up ama fiber ölü" tuzağı
B) Uçuş kontrolcüsü    FC .20 pingi (60 sn'e kadar bekler)
C) mavlink-router      aktif değilse yeniden başlatır
D) Telemetri akışı     /sensors link_ok   ← belirleyici ölçüt (servis durumu değil)
E) auv-stack           telemetri yoksa yeniden başlatır + tekrar doğrular
F) ui/ paneli          :8080
   → ✔ SİSTEM HAZIR  ya da  ✗ SORUN VAR + numaralı yapılacaklar listesi
```

Çıkış kodu: **0 = HAZIR**, 1 = sorun var.

| Komut | Ne yapar |
|---|---|
| `saha` | Başlat + doğrula + onar, sonra menü (normal kullanım) |
| `saha bekle 120` | FC için 120 sn bekle (tüp / soğuk açılış, hub geç geliyorsa) |
| `saha menu` | Doğrudan menü — başlatma/onarma yapmaz |
| `saha test` | Tam sağlık testi (`health_check.sh`) |
| `saha kabuk` | Jetson Linux kabuğu |

Menü:

```
===================================================
            AUV  SAHA  KONTROL
===================================================
   0) BAŞLAT & DOĞRULA     (tüpten sonra ilk iş)
   1) Haberleşme kontrolü   (kartlar + FC + köprü)
   2) Sensör verileri       (var/yok + neden)
   3) Sensör — takılı olanları seç (-i)
   4) Tam test              (haberleşme + sensör + log)
   5) Jetson kabuğu         (Linux komutları)
   q) Çıkış
===================================================
Seçim:
```

| Seçim | Ne yapar | Altında koşan komut |
|---|---|---|
| **0** | Zinciri doğrula, bozuksa servisleri yeniden başlat | `saha_baslat.sh` |
| **1** | Haberleşme: kart ping + FC MAVLink linki (`.20`) + köprüler (8000/8765/8080) | `health_check.sh --comms-only` |
| **2** | Sensör verileri var mı, yoksa nedeni | `health_check.sh --sample 8` |
| **3** | Yalnız takılı sensörleri seçerek test (interaktif) | `health_check.sh -i` |
| **4** | Tam test (haberleşme + sensör) + log dosyasına yaz | `health_check.sh` |
| **5** | Jetson Linux kabuğu (çıkmak için `exit`) | `bash` |
| **q** | Çıkış → kontrol PC'ye döner | — |

- **0 dışındaki her seçim salt-okunur.** **0** yalnız systemd servislerini yeniden başlatır —
  **ARM etmez, motor/servo sürmez, FC parametresi yazmaz, ağ ayarını kalıcı değiştirmez.**
  Zincir sağlıklıysa **hiçbir şeye dokunmaz** (yüklü görevi boşuna öldürmesin).
- Her seçim raporu ekranda gösterir, **Enter** ile menüye döner.
- Her rapor Jetson'da otomatik loglanır: `~/auv/logs/health_check_*.log`.
- Sensör durumları: `BAĞLI·VERİ AKIYOR` / `BAĞLANTI VAR AMA VERİ GELMİYOR` / `BAĞLANTI YOK`.
- **`saha` Jetson'a ulaşamazsa** ekrana numaralı fiziksel kontrol listesi basar (besleme, hub,
  kablo, converter A/B, fiber). Converter tuzağı için: `Get-NetAdapterStatistics -Name Ethernet`
  → `ReceivedBytes` 0 ise sorun fiberde/converter'da, kabloda değil.
- **`saha` çalışmıyorsa:** PATH değişikliği sadece **yeni** terminallerde geçerli — yeni bir
  PowerShell aç. Ayrıntı: [`saha/README.md`](saha/README.md).

### 3) Arayüzü (paneli) aç
Sağlık testi yeşilse, kontrol PC'sinin tarayıcısında:

| Arayüz | Adres | Ne için |
|---|---|---|
| **Kokpit (ana panel)** | `http://192.168.2.135:8000/` | Telemetri, ZED kamera, 3D nokta bulutu, manuel sürüş, motor test |
| **Mini ROV kamera** | `http://192.168.2.135:8000/minirov` | Mini ROV WebRTC canlı görüntü (kokpit içinden de gömülü gelir) |
| **ui/ (three.js panel)** | `http://192.168.2.135:8080/` | Alternatif 3D görev kontrol paneli |
| **QGroundControl** | (ayrı uygulama) | Tam yer kontrol istasyonu; FC'ye `.1:14550` üzerinden bağlanır |

> Kokpit tek sayfadır; `/`, `/ops`, `/control`, `/test` yolları **aynı** paneli açar
> (Operasyon / Kontrol / Motor Test sekmeleri sayfa içinde).

### 4) Sorun mu var?
Doğrudan **Jetson'da** (SSH ile veya `saha` → **5** kabuğu):
```bash
ssh qayra@192.168.2.135                          # şifre: takımdan alınır (repoda yok)

bash ~/auv/scripts/saha_menu.sh                  # menüyü Jetson'da aç
bash ~/auv/scripts/health_check.sh               # haberleşme + sensör (tam)
bash ~/auv/scripts/health_check.sh --comms-only  # sadece haberleşme
bash ~/auv/scripts/health_check.sh -i            # takılı sensörleri seç

sudo systemctl status auv-stack                  # çekirdek yığın durumu
sudo systemctl restart auv-stack                 # yeniden başlat
sudo journalctl -u auv-stack -n 100 --no-pager   # son loglar
ls -lt ~/auv/logs/                               # başlatıcı + sağlık logları
```
Belirti→çözüm için aşağıdaki **🔧 Sorun Giderme** bölümüne bak.

---

## Ağ ve Adresler

Düz L2 (`192.168.2.0/24`, DHCP yok, gateway yok). Ayrıntı: [`docs/ag-kurulumu.md`](docs/ag-kurulumu.md).

| Cihaz | IP | Portlar / notlar |
|---|---|---|
| Kontrol PC | `192.168.2.1` | QGC `14550`, panel `14552` (mavlink-router buraya push eder) |
| Mini ROV (RPi4 + Navigator / BlueOS) | `192.168.2.2` | mavlink2rest `6040`, WebRTC/MCM `6021`, BlueOS `80`, RTSP `8554` |
| **Jetson Orin NX (AUV)** | **`192.168.2.135`** | arayüz `enP8p1s0` (statik). Kokpit `8000`, mission WS `8765`, ui `8080` |
| CUAV V6X FC (AUV) | `192.168.2.20` | ethernet UDP `14550` (`NET_P1_TYPE=2` UDP Server) |
| Yedek laptop | `192.168.2.4` | — |

- Jetson statik IP: `config/netplan/01-auv-static.yaml` → `sudo cp ... /etc/netplan/ && sudo netplan apply`
  (⚠️ `netplan apply` interneti kesebilir — en son yap).
- FC bağlantısı iki yolla: **ethernet** (`main-ethernet.conf`, aktif) veya **USB seri**
  (`main.conf`, yedek). Geçiş için bkz. Sorun Giderme → MAVLink.

---

## Sistemi Başlatma / Deploy / Boot

### Boot servisleri (bir kez kur — sonra her açılışta otomatik)
Üç servis: `mavlink-router` (FC portu paylaşımı) + `auv-stack` (çekirdek + kokpit :8000) +
`auv-ui` (:8080).
```bash
sudo cp ~/auv/scripts/auv-stack.service ~/auv/ui/auv-ui.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now mavlink-router auv-stack auv-ui
```

### Deploy (kod güncelleme) — repo tek doğruluk kaynağı
```bash
# Jetson'da:
cd ~/auv && git pull origin main
cd ros2_ws && colcon build --symlink-install     # YALNIZ ROS2 paketleri değiştiyse
sudo systemctl restart auv-stack
```
> HTML/panel değişikliği için `colcon build` gerekmez — köprü dosyayı diskten okur;
> `sudo systemctl restart auv-stack` yeter.
> Cerrahi dosya kopyalama gerekirse **`scp`** kullan, **asla `rsync --delete` değil**
> (Jetson deposu ıraksamış olabilir).

### Elle başlatma (servis yerine, hata ayıklama için)
`auv-stack` aslında `scripts/auv_stack_start.sh`'i çağırır. İçindeki gerçek komutlar:
```bash
source /opt/ros/humble/setup.bash
source ~/auv/ros2_ws/install/setup.bash
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export FASTRTPS_DEFAULT_PROFILES_FILE=~/auv/config/fastdds/udp_only.xml

# 1) MAVLink köprüsü (mavlink-router UDP ucundan)
ros2 run auv_mav_bridge bridge_node --ros-args \
  -p connection_url:=udpout:127.0.0.1:14551 \
  -p depth_source:=pressure2 -p water_density_kgm3:=997.0

# 2) Dikey durum (Bar30 derinlik + Ping sonar)
ros2 run auv_vertical_state vertical_state_node

# 3) Ölü-hesap navigasyon
ros2 run auv_dead_reckoning dr_node --ros-args \
  -p speed_table_csv:=~/auv/config/speed_table.csv

# 4) Görev düğümü + panel WebSocket :8765
ros2 run auv_mission mission_node --ros-args \
  -p missions_dir:=~/auv/config/missions \
  -p speed_table_csv:=~/auv/config/speed_table.csv -p ws_port:=8765

# 5) Web köprüsü (kokpit :8000)
python3 ~/auv/jetson/ros2_web_bridge.py --port 8000
```
Ya da hepsini tek seferde: `bash ~/auv/scripts/auv_stack_start.sh`

### mavlink-router yoksa (yedek başlatıcı)
`run_stack.sh` `bridge_node`'u doğrudan V6X seri portuna bağlar (router'a ihtiyaç duymaz):
```bash
bash ~/auv/run_stack.sh
```

### Donanımsız önizleme (evde / geliştirme — kart gerekmez, Windows'ta da çalışır)
```bash
pip install pillow                         # demo sahte kamera görüntüsü için
cd jetson
python3 ros2_web_bridge.py --demo          # http://localhost:8000/  (sahte sensör verisi)
```
- Alternatif sahte host: `python3 jetson/mock_host.py` → `http://127.0.0.1:8001/` ("MOCK VERİ" bandı).
- Demo modda AUV WebSocket (`:8765`) YOK — buton/sürgü aksiyonları yanıt vermez ama düzen,
  stil, akış tam görünür (tasarım/önizleme için yeterli).

---

## Görev Sistemi (otonom)

Görev mantığı `auv_mission` düğümündeki durum makinesidir (FSM). Görevler YAML:
`config/missions/{video_pattern,task2_nav,lane_follow}.yaml`.

**Durumlar:** `IDLE` · `MANUAL` · `VIDEO_PATTERN` · `LANE_FOLLOW` · `AUTONOMOUS_NAV` · `ABORTED`.

Panel (kokpit) ve dış araçlar görev düğümüne **WebSocket `ws://192.168.2.135:8765`** üzerinden
komut gönderir. Komutlar `/mav/cmd/*` topic'lerine dönüşür; fiziksel MAVLink'i `auv_mav_bridge` üretir.

| WS komutu | Etki |
|---|---|
| `start_mission` | `mission` adıyla YAML görevi başlatır |
| `list_missions` | Mevcut görevleri listeler |
| `arm` / `disarm` | Aracı arm/disarm eder |
| `set_mode` | Uçuş modu (vars. MANUAL) |
| `goto` | `lat, lon, speed, radius` ile bir noktaya git |
| `set_targets` / `set_current_bias` | Dönüş/bitiş koordinatı, akıntı ön-yargısı |
| `capture_origin` | Yüzeyde GPS origin yakala (ölü-hesap için) |
| `motor_test` / `motor_test_stop` | Tek motor testi (yalnız IDLE/MANUAL) / durdur |
| `direct_output` / `direct_output_stop` | 8 motora doğrudan PWM (yalnız IDLE/MANUAL) / durdur |

Görev mantığını **ARM'sız, salt-okunur** prova etmek için (FC'ye yazmaz):
```bash
python3 scripts/faz3_mission_dryrun.py       # ROS source'lu Jetson'da
python3 scripts/sim_video_pattern.py         # ROS'suz masaüstü sim (sadece PyYAML)
```

---

## Motor Yerleşimi ve PWM

ArduSub **Vectored 6DOF** (`FRAME_CONFIG=2`), 8 motor:

- **Motor 1–4: yatay** — köşe itki (yaw / ileri-geri / yanal), açılı yerleşim.
- **Motor 5–8: dikey** — derinlik / heave / roll / pitch.

**PWM anlamı (çift yönlü ESC):** `1100 = tam geri · 1500 = nötr/dur · 1900 = tam ileri`.
Motor test formülü: `PWM = 1500 + throttle% × 4` (ör. %10 ≈ 1540 ileri), 1000–2000'e clamp.

- **Motor test:** UI "Motor N" (1..8) → 0-tabanlı test sırası (N-1) → fiziksel `SERVO` çıkışı N.
  `motor=0` → **durdur + disarm**. FC watchdog için 20 Hz `DO_MOTOR_TEST` tekrarı; ARM onayı beklenir.
- **Doğrudan çıkış modu:** `DO_SET_SERVO` ile 8 motoru aynı anda; arm gerekmez, cooldown yok;
  çıkışta `SERVO*_FUNCTION` geri yüklenir.
- **Mini ROV** ayrı: çıkış 1..6, mavlink2rest `DO_MOTOR_TEST`, PWM 1100–1900, >2 sn'de nötrleme.

> ⚠️ **Güvenlik:** Motorlar fiziksel döner. Test öncesi pervanelerin çevresini boşalt,
> araç sabitli olsun. Panel motor testi güvenlik kilidi (`mrovUnlocked`) ve cooldown içerir.

---

## 🔧 Sorun Giderme

Her madde: **belirti → neden → çözüm.** Derin detay ilgili dokümanda.

**GPS fix gelmiyor (masada)**
Neden: `GPS1_TYPE=9` DroneCAN F9P; fix için açık gök + ≥3 uydu gerekir — masada fix almaması
normaldir. `GPS_RAW_INT` 5 Hz garanti edilir. → Açık alanda tekrar dene; canlı GPS paneli:
`python scripts/gps_web.py`. Ayrıntı: [`docs/KARAR-GECMISI.md`](docs/KARAR-GECMISI.md).

**MAVLink linki yok / kopuyor**
Neden: USB seri kopmaları. Çözüm: ethernet'e geç.
```bash
# Ethernet (aktif, FC .20:14550):
sudo cp ~/auv/config/mavlink-router/main-ethernet.conf /etc/mavlink-router/main.conf
sudo systemctl restart mavlink-router
# USB seri yedeğe dönmek için: main.conf'u kopyala (aynı komut, dosya adı main.conf)
```
Ön-koşul: FC `.20` pinglenebilmeli. Ayrıntı: [`docs/ardusub-kurulum.md`](docs/ardusub-kurulum.md).

**Motor test "bad test type 0.00"**
Firmware bug'ı DEĞİL. Neden: yanlış çağrı biçimi. Çözüm: `param6=2` (BOARD sırası) + 20 Hz
tekrar + ARM. Panel/köprü bunu zaten doğru yapar. Ayrıntı: [`docs/tezgah-testi.md`](docs/tezgah-testi.md).

**ZED kamera görüntüsü yok / USB3 kopması**
Neden: ZED 2i **USB 3.0** ister (USB 2.0'da numaralanmaz). Kopma sonrası kamera daemon takılır.
```bash
bash ~/auv/scripts/check_zed_usb.sh          # USB 3.0 tanısı (lsusb 2b03:f880/f881)
sudo systemctl restart nvargus-daemon        # kamera daemon tazele
docker compose -f ~/auv/docker/compose.yaml restart zed
```
Ayrıntı: [`docs/kamera-leak-sicaklik-arac-dogrulama.md`](docs/kamera-leak-sicaklik-arac-dogrulama.md).

**Leak / sıcaklık verisi akmıyor**
Neden: `LEAK1_PIN=-1` (kapalı), `TEMP1_SRC=0` → `board_temp` yayınlanmıyor; 5V↔3.3V devre uyumu.
Bilinen bir donanım/param açığı. Ayrıntı: [`docs/DEVIR-web-panel-guvenlik-P0.md`](docs/DEVIR-web-panel-guvenlik-P0.md).

**Mini ROV + AUV aynı anda QGC'de çakışıyor**
Neden: Navigator'a `minirov_navigator.param` yüklenmediyse Mini ROV sysid=1 ilan eder;
AUV de sysid=1. Çözüm: QGC ile `ardusub_params/minirov_navigator.param` yükle
(→ `SYSID_THISMAV=2`). Ayrıntı: [`docs/ardusub-kurulum.md`](docs/ardusub-kurulum.md).

**Panel açılmıyor / :8000 veya :8765 yok**
```bash
sudo systemctl status auv-stack
sudo systemctl restart auv-stack
tail -n 50 ~/auv/logs/web.log ~/auv/logs/mission.log
```

---

# ZED 2i Algı Alt-sistemi

İlk entegre sensör: **ZED 2i** stereo kamera (görsel-ataletsel odometri, derinlik, 3D haritalama).
Taban imaj `stereolabs/zed:5.4.0-devel-l4t-r36.5` · zed-ros2-wrapper v5.4.0.

```
docker/                  # Konteyner mimarisi (Dockerfile.zed, compose.yaml, ros_entrypoint.sh)
ros2_ws/src/auv_bringup/ # ZED launch + config + map_saver düğümü (zed2i_auv.launch.py)
ros2_ws/src/zed-ros2-wrapper/  # Resmi Stereolabs sarmalayıcı (v5.4.0)
maps/                    # .area (lokalizasyon) + .ply (3D harita) çıktıları
scripts/install_host.sh · check_zed_usb.sh · build_native.sh · run_native.sh
docs/ARCHITECTURE.md     # Mimari kararlar + sensör füzyon planı
```

## Kurulum (bir kez)
```bash
sudo bash scripts/install_host.sh   # CUDA/TensorRT + Docker + nvidia-container-toolkit (sonra oturum aç/kapa)
bash scripts/check_zed_usb.sh       # ZED 2i USB 3.0 tanısı
docker compose -f docker/compose.yaml build zed
```

## Çalıştırma + doğrulama
```bash
docker compose -f docker/compose.yaml up -d zed
# Host'ta (network_mode: host): konteyner root ↔ host kullanıcı → FastDDS SHM uyuşmaz, UDP zorunlu:
source /opt/ros/humble/setup.bash
export FASTDDS_BUILTIN_TRANSPORTS=UDPv4
ros2 topic hz /zed/zed_node/rgb/color/rect/image
ros2 topic echo /zed/zed_node/odom --once
ros2 topic hz /zed/zed_node/mapping/fused_cloud
```

## Harita / lokalizasyon
```bash
ros2 service call /map_saver/save_map std_srvs/srv/Trigger          # 3D .ply kaydet (60 sn'de otomatik de)
ros2 service call /zed/zed_node/reset_odometry std_srvs/srv/Trigger # odometriyi sıfırla
```

### ⚠️ Tracking modu takası (SDK 5.4.0'da doğrulandı)
| Mod | VIO/Odometri | 3D haritalama | Area memory (relocalization) |
|---|---|---|---|
| `GEN_1` (varsayılan) | ✅ | ✅ | ❌ ("FILE EMPTY") |
| `GEN_3` | ✅ | ❌ (hep 0 nokta — SDK) | ✅ |
```bash
ros2 launch auv_bringup zed2i_auv.launch.py                    # haritalama (GEN_1)
ros2 launch auv_bringup zed2i_auv.launch.py tracking_mode:=GEN_3  # relocalization
```
- Area dosyaları nesile özgü: GEN_3 kaydını GEN_1 yükleyemez (`mv maps/auv_area.area{,.bak}`).

## Notlar
- ZED 2i **USB 3.0** ister (USB 2.0'da kamera numaralanmaz — yalnız 2b03:f881 HID). `check_zed_usb.sh`.
- SDK 5.x derinlik modları NEURAL ailesi → TensorRT gerektirir (`install_host.sh` kurar; Docker'da hazır).
- İlk açılışta AI modeli optimize edilir (dakikalar; `zed_resources` volume'unda önbelleklenir).
- GNSS füzyonu hazır ama kapalı: `ros2 launch auv_bringup zed2i_auv.launch.py enable_gnss:=true`.
- Docker root yazar → `sudo chown -R $USER ~/auv/maps` (native'e geçmeden).

---

## Repo Dizin Haritası

| Dizin / dosya | İçerik |
|---|---|
| `README.md` | Bu el kitabı (saha + sistem) |
| `CLAUDE.md` | Proje talimatı ve kuralları (Claude Code için) |
| `jetson/` | Web köprüsü `ros2_web_bridge.py` (Flask :8000) + `cockpit.html` (ana panel) + `minirov.html` (WebRTC) + `mock_host.py` (donanımsız test) |
| `ui/` | Ayrı FastAPI + three.js panel (:8080), `auv-ui.service` |
| `ros2_ws/src/` | ROS 2 paketleri (aşağıda) |
| `scripts/` | Başlatma/kurulum/saha scriptleri (`auv_stack_start.sh`, `saha_menu.sh`, `health_check.sh`, `calibrate_speed.py`, `gps_web.py`, `faz3_mission_dryrun.py` …) + `auv-stack.service` |
| `saha/` | Kontrol PC'sinden tek komut `saha` (SSH → Jetson menüsü) |
| `config/` | Ağ/router/görev yapılandırmaları (`mavlink-router/`, `netplan/`, `fastdds/`, `missions/`, `speed_table.csv`) |
| `ardusub_params/` | ArduSub parametre dosyaları (`auv_v6x_baseline.param`, tarihli dump'lar, `minirov_navigator.param`) |
| `docker/` | ZED konteyneri (Dockerfile.zed, compose.yaml) |
| `maps/` | ZED lokalizasyon/harita çıktıları |
| `logs/` | Başlatıcı + saha sağlık logları |
| `run_stack.sh` | mavlink-router yoksa yedek başlatıcı |
| `system_health_check.py` | `health_check.sh`'in çağırdığı büyük sağlık testi motoru |
| `web/`, `panel/` | **Boş** (tarihsel; web paneli `jetson/cockpit.html`'e konsolide edildi) |

### ROS 2 paketleri (`ros2_ws/src/`)
| Paket | Görev |
|---|---|
| `auv_mav_bridge` | pymavlink ↔ ROS2 köprüsü (MAVROS yok). Telemetri yayını + motor/arm komutları. |
| `auv_mission` | Görev durum makinesi (FSM) + panel WebSocket `:8765`. Şerit takibi ve video **burada** (ayrı paket değil). |
| `auv_vertical_state` | Bar30 derinlik + Ping sonar füzyonu → `/vertical_state`. |
| `auv_dead_reckoning` | Ölü-hesap navigasyon (GPS origin + pusula + hız tablosu). |
| `auv_bringup` | ZED 2i launch + config + `map_saver`. |
| `auv_msgs` | Özel mesajlar (MissionState, VerticalState, GpsInfo, LaneStatus …). |
| `zed-ros2-wrapper` | Üçüncü parti Stereolabs sürücüsü. |

---

## Doküman Haritası (`docs/`)

| Doküman | Konu |
|---|---|
| [`KARAR-GECMISI.md`](docs/KARAR-GECMISI.md) | **Tek doğruluk kaynağı** — çelişki çözümleri, USB→ethernet kararı |
| [`DURUM-RAPORU-2026-07-28.md`](docs/DURUM-RAPORU-2026-07-28.md) | Ana durum raporu — yapılanlar + şartname engel envanteri |
| [`AKSIYON-PLANI.md`](docs/AKSIYON-PLANI.md) | Suya atma yol haritası (zorunlu / havuz / sonraya) |
| [`ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Mimari + sensör füzyon planı |
| [`DEVIR-web-panel-guvenlik-P0.md`](docs/DEVIR-web-panel-guvenlik-P0.md) | GCS devir brifi — P0 güvenlik telemetrisi, bozulmayacak sözleşmeler |
| [`ardusub-kurulum.md`](docs/ardusub-kurulum.md) | ArduSub 4.7 flaşlama + parametre yükleme (AUV + Mini ROV) |
| [`kablolama.md`](docs/kablolama.md) | Bağlantı şeması (Bar30, Ping, GPS, ESC) |
| [`ag-kurulumu.md`](docs/ag-kurulumu.md) | Ağ (IP/port tablosu, Görev 2 kablo prosedürü) |
| [`tezgah-testi.md`](docs/tezgah-testi.md) · [`havuz-kontrol-listesi.md`](docs/havuz-kontrol-listesi.md) | Bench testi + dalış öncesi/sonrası checklist |
| [`video-gorev-plani.md`](docs/video-gorev-plani.md) | Görev 1 video deseni planı |
| [`kamera-leak-sicaklik-arac-dogrulama.md`](docs/kamera-leak-sicaklik-arac-dogrulama.md) | Kamera/leak/sıcaklık araç-üzeri doğrulama |
| [`TAKIM-BASLANGIC.md`](docs/TAKIM-BASLANGIC.md) | Donanımsız UI geliştirme hızlı başlangıç |

---

## Parametre Yükleme (ArduSub)
QGC üzerinden yüklenir (Parameters → Tools → Load). Detay: [`docs/ardusub-kurulum.md`](docs/ardusub-kurulum.md).
- **AUV (CUAV V6X):** `ardusub_params/auv_v6x_baseline.param` → `FRAME_CONFIG=2` doğrula.
  Her havuz günü tam döküm al → `ardusub_params/auv_v6x_YYYYAAGG.param`.
- **Mini ROV (Navigator):** `ardusub_params/minirov_navigator.param` → `FRAME_CONFIG=5`, `SYSID_THISMAV=2`.

## Yedekler / tarihçe
Bu depo iki çatalın birleşimidir (`main` = jetson-master araç kodu + web-kokpit graft, 2026-07-13).
Eski durumlar: `origin/jetson-master`, `origin/web-kokpit-devir` dalları + `pre-unify-*` tag'leri.
Tam proje talimatı: **`CLAUDE.md`**.
