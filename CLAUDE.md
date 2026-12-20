# CLAUDE.md — AUV + Mini ROV Yazılım Sistemi

TEKNOFEST 2026 insansız su altı yarışması yazılımı: **AUV** (8 motor, Jetson Orin NX +
CUAV V6X, ArduSub) ve **Mini ROV** (RPi4 + Navigator, BlueOS). Kontrol PC tarafı:
QGroundControl + özel **web paneli**.

---

> **Saha & çalıştırma referansı için `README.md`'ye bak** — tüm başlatma/deploy/sağlık
> testi/sorun giderme komutları orada.

## Web paneli (mevcut durum)

Web paneli **tek dosyaya konsolide edildi**: `jetson/cockpit.html`. Eski çok-sayfalı yapı
(`dashboard.html`, `motortest.html`, `web/templates/control.html`) **kaldırıldı**; `web/` ve
`panel/` dizinleri **boş**. İkinci (bağımsız) panel: `ui/` (FastAPI + three.js, :8080).

| Sayfa / rol | Dosya | URL |
|---|---|---|
| Kokpit (Operasyon + Kontrol + Motor Test sekmeleri) | `jetson/cockpit.html` | `/`, `/ops`, `/control`, `/test` (hepsi aynı dosya) |
| Mini ROV kamera (WebRTC) | `jetson/minirov.html` | `/minirov` |

Sunucu: `jetson/ros2_web_bridge.py` (**Flask** + rclpy + PIL, port 8000).

### ⚠️ UI/panel işine başlamadan (zorunlu)
1. Ne anladığını **Türkçe özetle** + kısa **plan** ver.
2. **Açık onay bekle** — kullanıcı "başla/onaylıyorum" demeden dosya değiştirme.

### Donanımsız önizleme
```bash
pip install pillow          # demo sahte kamera görüntüsü için
cd jetson
python3 ros2_web_bridge.py --demo      # http://localhost:8000  (sahte sensör verisi)
```
Demo modda AUV WebSocket (`:8765`) YOK — buton/sürgü yanıt vermez ama düzen/stil/akış tam görünür.

### 🔒 BOZMA — arka uç sözleşmeleri (canlı backend ile uyum şart)
Yalnız **sunum/tasarımı** değiştir; şunları **AYNEN KORU** (mevcut JS'ten oku):
- `/sensors` JSON anahtarları (panel bunları çeker).
- WebSocket `:8765` komut adları: `motor_test`, `motor_test_stop`, `direct_output`,
  `direct_output_stop`, `start_mission`, `arm`/`disarm`/`set_mode`/`goto`/`list_missions`.
- Endpoint yolları: `/`, `/ops`, `/control`, `/test`, `/minirov`, `/sensors`,
  `/pointcloud`, `/video/<ad>`, `/minirov/motor`, `/minirov/direct`.
- Motor diyagramı yerleşimi (`MOTORS` dizisi) ve PWM anlamı (**1100 geri · 1500 dur ·
  1900 ileri**) değişmez.

---

## Mimari (özet)
- **Jetson** (ArduSub'a bağlı CUAV V6X — ethernet `.20:14550`, USB yedek): ROS 2 Humble
  düğümleri + `mavlink-router` (FC portunu QGC ve köprü arasında paylaştırır).
- **`ros2_web_bridge.py`** (:8000): ROS2 topic'lerini + kameraları web'e sunar; kokpit servis eder.
- **`auv_mav_bridge`** (`ros2_ws/src/...`): pymavlink ↔ ROS2 köprüsü (MAVROS yok). Motor test,
  doğrudan çıkış, sensör telemetri.
- **`auv_mission`**: görev durum makinesi + panel WebSocket sunucusu (`:8765`). Şerit takibi
  ve video görevi **burada** (primitive / mission YAML) — ayrı paket değil.
- Diğer: `auv_vertical_state`, `auv_dead_reckoning`, `auv_bringup` (ZED), `auv_msgs`.

## Dizinler
| Dizin | İçerik |
|---|---|
| `jetson/` | Web köprüsü `ros2_web_bridge.py` (:8000) + `cockpit.html` + `minirov.html` + `mock_host.py` |
| `ui/` | Ayrı FastAPI + three.js panel (:8080), `auv-ui.service` |
| `ros2_ws/src/` | ROS 2 paketleri (Jetson'da koşar) |
| `scripts/`, `saha/` | Başlatma/kurulum/saha scriptleri + kontrol PC'sinden tek komut `saha` |
| `web/`, `panel/` | **Boş** (tarihsel; panel `jetson/cockpit.html`'e taşındı) |
| `ardusub_params/`, `config/`, `docker/`, `maps/`, `logs/`, `docs/` | Parametreler, ağ/router/görev yapıl., ZED konteyner, harita/log çıktıları, doküman |

## Kurallar / konvansiyonlar
- Kod yorumları ve UI metinleri **Türkçe**.
- Donanımsız görevlerde `ros2_ws` derlemesi/çalıştırması gerekmez; UI için sadece
  `ros2_web_bridge.py --demo` yeter.
- Donanıma dokunan işler (FC parametreleri, canlı motor/sensör testi, Jetson deploy) **bu
  depoda geliştirilir ama kartlara bağlı PC'de** yürütülür — sende donanım yoksa yapma.
