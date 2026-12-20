# Saha Kontrol — tek komut

Sistemi söküp tüpe yerleştirdikten sonra, kontrol PC'sinde **tek kelime**:

```
saha
```

Bu komut SSH'ı **kendi yapar**, zinciri sırayla doğrular, **bozuk halkayı onarır** ve
sonunda `✔ SİSTEM HAZIR` ya da `✗ SORUN VAR + yapılacaklar listesi` verir.

## Neden sadece "başlatmak" yetmiyor

Jetson'da `mavlink-router`, `auv-stack`, `auv-ui` üçü de `enabled` — boot'ta kendiliğinden
gelirler. Ama tüpe yerleştirdikten sonraki ilk açılışta **boot yarışı** yaşanıyor:
FC ve hub Jetson'dan yavaş hazır olursa `auv-stack`, `mavlink-router` daha FC'yi bulmadan
başlar; `mav_bridge` bağlantısız kalır. Sonuç: `systemctl` üç servisi de **"active"**
gösterir ama `/sensors` **tamamen `null`**, panelde telemetri yok.

`saha` bunu yakalar çünkü **servis durumuna değil, `/sensors` → `link_ok`'a bakar** ve
gerekiyorsa `auv-stack`'i router hazır olduktan *sonra* yeniden başlatır.

## Akış

```
saha
 ├─ PC'den Jetson pingi          → ulaşılamazsa numaralı fiziksel kontrol listesi, çık
 ├─ A) enP8p1s0 carrier + rx_packets>0    ← "bakır up ama fiber ölü" tuzağı
 ├─ B) FC .20 pingi (60 sn'e kadar bekler; FC Jetson'dan yavaş açılır)
 ├─ C) mavlink-router aktif değilse restart
 ├─ D) /sensors link_ok  ← belirleyici ölçüt
 ├─ E) telemetri yoksa auv-stack restart + link_ok gelene kadar bekle (30 sn)
 ├─ F) ui/ :8080 yoksa auv-ui restart
 └─ ÖZET: mod/armed/link_ok + roll/pitch/yaw + GPS  →  HAZIR / SORUN
```

Çıkış kodu: **0 = HAZIR**, 1 = sorun var (scriptlerde kullanılabilir).

## Komutlar

| Komut | Ne yapar |
|---|---|
| `saha` | Başlat + doğrula + onar, sonra menü |
| `saha bekle 120` | FC için 120 sn bekle (tüp / soğuk açılış) |
| `saha menu` | Doğrudan menü — başlatma/onarma yapmaz |
| `saha test` | Tam sağlık testi |
| `saha kabuk` | Jetson Linux kabuğu |

## Güvenlik sınırı

`saha` **yalnız systemd servislerini yeniden başlatır**. Şunları **yapmaz**:
**ARM etmez · motor/servo sürmez · FC parametresi yazmaz · ağ ayarını kalıcı değiştirmez.**
Zincir sağlıklıysa **hiçbir şeye dokunmaz** — yüklü bir görevi boşuna öldürmesin.
Menüde 0 dışındaki tüm seçenekler salt-okunur.

## Jetson'a ulaşılamazsa

`saha` ekrana şu listeyi basar:

1. Jetson beslemesi var mı? (güç LED / fan)
2. Hub beslemesi var mı?
3. Jetson ↔ hub ethernet kablosu takılı mı?
4. Converter A (içeride) ve B (dışarıda) beslemeli mi, fiber takılı mı?
5. PC ethernet `192.168.2.1` mi? → `ipconfig`

**Converter tuzağı:** bakır taraf "link var" gösterse bile fiber tarafı ölü olabilir.
Gerçek veri akışını doğrula:

```powershell
Get-NetAdapterStatistics -Name Ethernet
```

`ReceivedBytes` 0 ise sorun **fiberde/converter'da**, kabloda değil.

## Topoloji

```
PC (.1) ──[converter B: dışarıda]══fiber══[converter A: içeride]──┐
                                                                 ▼
                                                        ┌──────  HUB  ──────┐
                                                        │        │          │
                                                   CUAV FC   Jetson    (converter A)
                                                    (.20)    (.135)
```

FC ↔ Jetson trafiği **hub'ın içinde kalır, fiberi kullanmaz**. Yani converter arızası
QGC/panel bağlantısını keser ama FC ↔ Jetson linkini kesmez.

## Dosyalar

| Nerede | Dosya | Rol |
|---|---|---|
| Kontrol PC | `saha/saha.cmd` | PATH'te; ping + SSH + dağıtım. **CRLF olmalı** (`.gitattributes` zorlar) |
| Jetson | `~/auv/scripts/saha_giris.sh` | Başlat → sonra menü |
| Jetson | `~/auv/scripts/saha_baslat.sh` | Doğrulama + onarma motoru |
| Jetson | `~/auv/scripts/saha_menu.sh` | Menü |
| Jetson | `~/auv/scripts/health_check.sh` | Sağlık testi (`system_health_check.py`) |

Jetson adresi `saha.cmd` içinde (`qayra@192.168.2.135`). Değiştirmek gerekirse orayı düzenle.

Scriptleri yeniden dağıtmak gerekirse (Jetson deposu depodan ayrışmış — `rsync --delete`
**kullanma**):

```bash
scp scripts/saha_baslat.sh scripts/saha_giris.sh scripts/saha_menu.sh qayra@192.168.2.135:/home/qayra/auv/scripts/
```

## Kurulum (bir kez yapıldı)

- `saha\` klasörü Windows PATH'ine eklendi → her dizinde `saha` çalışır.
- **Önemli:** PATH değişikliği sadece **yeni açılan** terminallerde geçerli.

## Geri alma (istersen)

PATH'ten çıkarmak için PowerShell'de:
```powershell
$d="C:\Users\yasin\auv-mini-rov-system\saha"; $u=[Environment]::GetEnvironmentVariable('Path','User'); [Environment]::SetEnvironmentVariable('Path', (($u -split ';' | Where-Object {$_ -ne $d}) -join ';'),'User')
```
