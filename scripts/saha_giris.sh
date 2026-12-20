#!/usr/bin/env bash
# =====================================================================
# SAHA GİRİŞİ — kontrol PC'sinden `saha` yazınca çalışan ilk şey.
# Önce BAŞLAT & DOĞRULA (saha_baslat.sh), sonra istenirse menü.
# Amaç: tüpten sonra tek komutla sistemi çalışır hale getirmek.
# =====================================================================
BASLAT="$HOME/auv/scripts/saha_baslat.sh"
MENU="$HOME/auv/scripts/saha_menu.sh"

bash "$BASLAT" "$@"
DURUM=$?

echo
if [ "$DURUM" = "0" ]; then
  echo "Sistem hazır. Menü için Enter, çıkmak için q."
else
  echo "Sorun var (yukarıdaki listeye bak). Menü için Enter, çıkmak için q."
fi
read -rp "> " c || exit "$DURUM"
c="${c%$'\r'}"          # Windows'tan boru ile gelen CR'yi at
case "$c" in
  q|Q) exit "$DURUM" ;;
esac
exec bash "$MENU"
