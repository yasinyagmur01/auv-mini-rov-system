#!/usr/bin/env bash
# video-gorev gorev dosyalarini calisma zamaninin bekledigi yere kopyalar.
#
# NEDEN GEREKLI: gorev dizini iki yerde sabit kodlu --
#   scripts/auv_stack_start.sh : mission_node -p missions_dir:=$AUV/config/missions
#   scripts/sim_video_pattern.py : config/missions/<ad>.yaml yolunu dogrudan acar
# YAML'lar video-gorev/missions/ altinda dururken ikisi de bulamaz. Bu betik
# repoda izolasyonu korur, calisma zamaninda dosyalari yerine koyar.
#
# GUVENLIK: hicbir sey SILMEZ. Mevcut bir dosyanin uzerine yazmadan once
# zaman damgali yedegini alir. Eski gorevler (video_pattern.yaml, task2_nav.yaml,
# lane_follow.yaml) hic ellenmez.
#
# Kullanim:  bash video-gorev/deploy.sh
#
# NOT: mission_node YENIDEN BASLATILMASINA GEREK YOK. Gorevler diskten istek
# aninda okunuyor (load_mission -> start_mission cagrisinda, list_missions ->
# her cagrida os.listdir). Kopyalama biter bitmez panel/tetikleyici gorur.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
SRC="$HERE/missions"
DST="$ROOT/config/missions"

echo "video-gorev deploy"
echo "  kaynak : $SRC"
echo "  hedef  : $DST"
echo

[ -d "$SRC" ] || { echo "HATA: kaynak dizin yok: $SRC" >&2; exit 1; }
[ -d "$DST" ] || { echo "HATA: hedef dizin yok: $DST" >&2; exit 1; }

# Eski sisteme ait, asla dokunulmayacak isimler
PROTECTED="video_pattern.yaml task2_nav.yaml lane_follow.yaml"

copied=0
for src_file in "$SRC"/*.yaml; do
  [ -e "$src_file" ] || { echo "kaynakta .yaml yok, yapilacak is kalmadi"; exit 0; }
  name="$(basename "$src_file")"

  # Eski sistemin dosya adlarindan biriyle cakisiyorsa DUR
  for p in $PROTECTED; do
    if [ "$name" = "$p" ]; then
      echo "HATA: '$name' eski sisteme ait korumali bir isim. Yeniden adlandirin." >&2
      exit 1
    fi
  done

  dst_file="$DST/$name"

  if [ -f "$dst_file" ]; then
    if cmp -s "$src_file" "$dst_file"; then
      echo "  = $name (degisiklik yok)"
      continue
    fi
    backup="$dst_file.yedek-$(date +%Y%m%d-%H%M%S)"
    cp -p "$dst_file" "$backup"
    echo "  ~ $name (guncellendi, yedek: $(basename "$backup"))"
  else
    echo "  + $name (yeni)"
  fi

  cp "$src_file" "$dst_file"
  copied=$((copied + 1))
done

echo
echo "$copied dosya yazildi."

# YAML sozdizimi ve adim tipi on kontrolu (python varsa)
if command -v python3 >/dev/null 2>&1; then
  python3 - "$DST" "$SRC" <<'PY' || echo "UYARI: on kontrol basarisiz (dosyalar yine de kopyalandi)"
import os, sys, glob
try:
    import yaml
except ImportError:
    print("  (pyyaml yok, sozdizimi kontrolu atlandi)")
    sys.exit(0)

dst, src = sys.argv[1], sys.argv[2]
# primitives.py'deki STEP_TYPES ile ayni liste
GECERLI = {'wait','countdown','arm','disarm','set_mode','set_depth','turn',
           'drive','spin','orbit','capture_origin','goto_target','surface','lane_follow'}
hata = False
for f in sorted(glob.glob(os.path.join(src, '*.yaml'))):
    ad = os.path.basename(f)
    with open(os.path.join(dst, ad), encoding='utf-8') as fh:
        veri = yaml.safe_load(fh)
    adimlar = (veri or {}).get('steps')
    if not adimlar:
        print(f"  HATA {ad}: 'steps' bulunamadi"); hata = True; continue
    tipler = [a.get('type') for a in adimlar]
    bilinmeyen = [t for t in tipler if t not in GECERLI]
    if bilinmeyen:
        print(f"  HATA {ad}: bilinmeyen adim tipi {bilinmeyen}"); hata = True; continue
    uyari = '  <-- YUZEYE CIKAR, cekimde kullanma' if 'surface' in tipler else ''
    print(f"  OK  {ad}: {len(adimlar)} adim{uyari}")
sys.exit(1 if hata else 0)
PY
fi

echo
echo "Sonraki adim: panelden veya rc_mission_trigger.py ile gorevi baslatin."
