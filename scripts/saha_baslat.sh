#!/usr/bin/env bash
# =============================================================================
# AUV SAHA BAŞLATMA + DOĞRULAMA — Jetson'da çalışır, kontrol PC'sinden `saha`
# komutuyla otomatik tetiklenir. Sistem söküp tüpe yerleştirildikten sonra
# "tek komutla çalışır hale getir" işini yapar.
#
# NE YAPAR: zinciri sırayla doğrular, bozuk halkayı ONARIR (servis restart),
#           sonunda HAZIR / SORUN raporu verir.
# NE YAPMAZ: ARM etmez, motor/servo sürmez, FC parametresi YAZMAZ,
#            ağ ayarı kalıcı değiştirmez. Sağlıklı halkaya DOKUNMAZ
#            (yüklü görevi boşuna öldürmemek için).
#
# Kullanım (Jetson'da):
#   bash ~/auv/scripts/saha_baslat.sh              # normal (FC için 60 sn bekler)
#   bash ~/auv/scripts/saha_baslat.sh --fc-bekle 120
#   bash ~/auv/scripts/saha_baslat.sh --onarma-yok # sadece rapor, restart etme
#
# Çıkış kodu: 0 = HAZIR · 1 = SORUN VAR
# =============================================================================
# DİKKAT: 'set -u' yok — ROS setup.bash unbound değişken kullanır.

FC_IP="192.168.2.20"
PC_IP="192.168.2.1"
IFACE="enP8p1s0"
WEB_PORT=8000
WS_PORT=8765
UI_PORT=8080

FC_BEKLE=60
ONAR=1

while [ $# -gt 0 ]; do
  case "$1" in
    --fc-bekle)   FC_BEKLE="$2"; shift 2 ;;
    --onarma-yok) ONAR=0; shift ;;
    -h|--help)    sed -n '2,20p' "$0"; exit 0 ;;
    *)            echo "Bilinmeyen seçenek: $1"; exit 2 ;;
  esac
done

if [ -t 1 ]; then
  Y=$'\e[32m'; K=$'\e[31m'; S=$'\e[33m'; M=$'\e[36m'; G=$'\e[90m'; N=$'\e[0m'; B=$'\e[1m'
else
  Y=; K=; S=; M=; G=; N=; B=
fi

SORUN=0
SUDO_YOK=
declare -a YAPILACAK

ok()    { echo "  ${Y}✔${N} $1"; }
uyar()  { echo "  ${S}!${N} $1"; }
kotu()  { echo "  ${K}✗${N} $1"; SORUN=1; }
bilgi() { echo "  ${G}·${N} $1"; }
adim()  { echo; echo "${B}${M}$1${N}"; }
yap()   { YAPILACAK+=("$1"); }

# sudo şifresiz mi? değilse restart denemeyiz
if ! sudo -n true 2>/dev/null; then
  ONAR=0
  SUDO_YOK=1
fi

echo "${B}=====================================================${N}"
echo "${B}   AUV SAHA BAŞLATMA + DOĞRULAMA${N}   $(date '+%Y-%m-%d %H:%M:%S')"
echo "${B}=====================================================${N}"
bilgi "host: $(hostname)  ·  uptime: $(uptime -p 2>/dev/null)"
[ -n "$SUDO_YOK" ] && uyar "sudo şifre istiyor → onarma kapalı, yalnız rapor."

# ---------------------------------------------------------------- A) fiziksel
adim "A) Ağ / fiziksel bağlantı ($IFACE)"
if [ ! -e "/sys/class/net/$IFACE" ]; then
  kotu "$IFACE arayüzü YOK — Jetson taşıyıcı kartı/sürücü sorunu."
  yap "Jetson'u yeniden başlat; sürmezse kartı kontrol et."
else
  CARRIER=$(cat "/sys/class/net/$IFACE/carrier" 2>/dev/null)
  RX=$(cat "/sys/class/net/$IFACE/statistics/rx_packets" 2>/dev/null)
  if [ "$CARRIER" != "1" ]; then
    kotu "$IFACE link YOK (carrier=0) — kablo hub'a takılı değil ya da hub enerjisiz."
    yap "Jetson↔hub ethernet kablosunu ve hub beslemesini kontrol et."
  elif [ "${RX:-0}" -eq 0 ]; then
    # Bu tuzağı sahada yaşadık: bakır taraf link verir, fiber tarafı ölüdür.
    kotu "$IFACE link VAR ama hiç paket GELMEMİŞ (rx_packets=0)."
    yap "Media converter tuzağı: bakır link 'up' görünür, fiber tarafı ölü olabilir."
    yap "Converter A/B eşlemesini ve fiber ucunu kontrol et. RX>0 olmalı."
  else
    ok "$IFACE link var, rx_packets=$RX (veri akıyor)"
  fi
fi

if ping -c1 -W2 "$PC_IP" >/dev/null 2>&1; then
  ok "Kontrol PC ($PC_IP) erişilebilir — fiber zinciri sağlam"
else
  uyar "Kontrol PC ($PC_IP) ping'e cevap vermiyor (Windows güvenlik duvarı olabilir; SSH çalışıyorsa sorun değil)"
fi

# ---------------------------------------------------------------------- B) FC
adim "B) Uçuş kontrolcüsü (CUAV V6X @ $FC_IP)"
FC_VAR=0
if ping -c1 -W1 "$FC_IP" >/dev/null 2>&1; then
  ok "FC $FC_IP cevap veriyor"
  FC_VAR=1
else
  echo -n "  ${G}·${N} FC henüz yok, ${FC_BEKLE} sn bekleniyor "
  for _ in $(seq 1 "$FC_BEKLE"); do
    if ping -c1 -W1 "$FC_IP" >/dev/null 2>&1; then FC_VAR=1; break; fi
    echo -n "."
    sleep 1
  done
  echo
  if [ "$FC_VAR" = "1" ]; then
    ok "FC $FC_IP geldi"
  else
    kotu "FC $FC_IP ${FC_BEKLE} sn içinde gelmedi"
    yap "FC beslemesini, FC↔hub ethernet kablosunu ve hub portunu kontrol et."
    yap "FC ethernet ayarı: NET_ENABLE=1, NET_IPADDR=$FC_IP (USB+QGC ile bakılır)."
  fi
fi

# ------------------------------------------------------------ C) mavlink-router
adim "C) mavlink-router (FC ↔ QGC/panel/ROS dağıtıcı)"
router_durum() { systemctl is-active mavlink-router 2>/dev/null; }
if [ "$(router_durum)" = "active" ]; then
  ok "mavlink-router aktif"
elif [ "$FC_VAR" != "1" ]; then
  # FC yokken restart anlamsız: ExecStartPre .20 pingini bekler, döngüye girer.
  kotu "mavlink-router aktif değil ($(router_durum)) — ama önce FC gelmeli"
  yap "FC erişimi düzelince mavlink-router kendiliğinden başlar (Restart=always)."
elif [ "$ONAR" = "1" ]; then
  uyar "mavlink-router aktif değil ($(router_durum)) → yeniden başlatılıyor"
  sudo -n systemctl restart mavlink-router 2>/dev/null
  for _ in $(seq 1 20); do
    [ "$(router_durum)" = "active" ] && break
    sleep 1
  done
  if [ "$(router_durum)" = "active" ]; then
    ok "mavlink-router başladı"
  else
    kotu "mavlink-router başlatılamadı"
    yap "Log: journalctl -u mavlink-router -n 40"
  fi
else
  kotu "mavlink-router aktif değil ($(router_durum)) — onarma kapalı"
fi

# ------------------------------------------------- D/E) telemetri + auv-stack
# Belirleyici ölçüt servis durumu DEĞİL, /sensors link_ok'tur.
sensor_al() { curl -s --max-time 6 "http://127.0.0.1:$WEB_PORT/sensors" 2>/dev/null; }
link_ok() {
  sensor_al | python3 -c 'import sys,json
try: print("true" if json.load(sys.stdin).get("link_ok") else "false")
except Exception: print("yok")' 2>/dev/null
}
port_var() { ss -ltn 2>/dev/null | grep -q ":$1 "; }

adim "D) Telemetri akışı (panel köprüsü :$WEB_PORT)"
if port_var "$WEB_PORT"; then
  ok "web köprüsü :$WEB_PORT dinliyor"
else
  uyar "web köprüsü :$WEB_PORT dinlemiyor"
fi
port_var "$WS_PORT" && ok "görev WS :$WS_PORT dinliyor" || uyar "görev WS :$WS_PORT dinlemiyor"

LINK=$(link_ok)
if [ "$LINK" = "true" ]; then
  ok "MAVLink telemetrisi AKIYOR (link_ok=true)"
else
  bilgi "link_ok=$LINK → mav_bridge FC'ye bağlanamamış"
fi

adim "E) auv-stack (ROS düğümleri + web köprüsü)"
if [ "$LINK" = "true" ] && port_var "$WS_PORT" && port_var "$WEB_PORT"; then
  ok "auv-stack sağlıklı — dokunulmuyor (yüklü görev korunur)"
elif [ "$FC_VAR" != "1" ]; then
  kotu "auv-stack doğrulanamıyor — önce FC gelmeli"
elif [ "$ONAR" = "1" ]; then
  # Bu, boot sırası yarışının tam onarımı: router hazır, stack'i ona bağla.
  uyar "telemetri yok → auv-stack yeniden başlatılıyor (router artık hazır)"
  sudo -n systemctl restart auv-stack 2>/dev/null
  echo -n "  ${G}·${N} düğümler ayağa kalkıyor "
  for _ in $(seq 1 30); do
    echo -n "."
    sleep 1
    [ "$(link_ok)" = "true" ] && break
  done
  echo
  LINK=$(link_ok)
  if [ "$LINK" = "true" ]; then
    ok "auv-stack onarıldı — telemetri akıyor"
  else
    kotu "auv-stack yeniden başlatıldı ama telemetri hâlâ yok (link_ok=$LINK)"
    yap "Log: tail -40 ~/auv/logs/mav_bridge.log  ·  journalctl -u auv-stack -n 40"
  fi
else
  kotu "telemetri yok — onarma kapalı"
fi

adim "F) ui/ paneli (:$UI_PORT)"
if port_var "$UI_PORT"; then
  ok "ui/ :$UI_PORT dinliyor"
elif [ "$ONAR" = "1" ]; then
  uyar "ui/ :$UI_PORT yok → auv-ui yeniden başlatılıyor"
  sudo -n systemctl restart auv-ui 2>/dev/null
  sleep 5
  port_var "$UI_PORT" && ok "ui/ geldi" || { kotu "ui/ :$UI_PORT gelmedi"; yap "Log: journalctl -u auv-ui -n 30"; }
else
  kotu "ui/ :$UI_PORT dinlemiyor — onarma kapalı"
fi

# ------------------------------------------------------------------- özet
adim "ÖZET"
S_JSON=$(sensor_al)
if [ -n "$S_JSON" ]; then
  echo "$S_JSON" | python3 -c 'import sys,json
try: d=json.load(sys.stdin)
except Exception: sys.exit(0)
def g(k,b=""):
    v=d.get(k)
    return b if v is None else v
print("  mod=%s  armed=%s  link_ok=%s" % (g("mode","?"), g("armed","?"), g("link_ok","?")))
print("  roll=%s pitch=%s yaw=%s  derinlik=%s" % (g("roll","-"),g("pitch","-"),g("yaw","-"),g("depth_m","-")))
print("  GPS fix=%s sats=%s" % (g("gps_fix","-"), g("gps_sats","-")))' 2>/dev/null
fi

echo
if [ "$SORUN" = "0" ]; then
  echo "${Y}${B}  ✔ SİSTEM HAZIR${N}"
  echo "  ${G}Kokpit : http://192.168.2.135:$WEB_PORT/${N}"
  echo "  ${G}ui/    : http://192.168.2.135:$UI_PORT/${N}"
  echo "  ${G}QGC    : otomatik (mavlink-router → $PC_IP:14550)${N}"
else
  echo "${K}${B}  ✗ SORUN VAR — yapılacaklar:${N}"
  for i in "${!YAPILACAK[@]}"; do
    echo "  ${K}$((i+1)).${N} ${YAPILACAK[$i]}"
  done
fi
echo
exit "$SORUN"
