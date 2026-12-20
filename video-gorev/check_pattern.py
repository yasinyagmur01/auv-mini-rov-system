#!/usr/bin/env python3
"""Desen denetleyici: ayak izi + havuz uyumu + sartname kurallari + duyarlilik.

NEDEN VAR
    scripts/sim_video_pattern.py kapanis hatasini ve daire capini dogruluyor,
    ama AYAK IZINI (desenin kapladigi alan) RAPORLAMIYOR -- "SONUC: BASARILI"
    yalnizca baslangica donus mesafesine bakiyor, havuz duvarina bakmiyor.
    12 m genisliginde bir desen icin de BASARILI yazar. Bu betik o bosluğu
    doldurur.

    Ayrica en kritik belirsizligi olcer: config/speed_table.csv kendi icinde
    "KABA TAHMINDIR" diyor. Gercek hiz tahminden saparsa desen nasil degisir?
    Duyarlilik tablosu bunu gosterir -- havuzda hangi hassasiyetle olcmeniz
    gerektigini onceden soyler.

KULLANIM
    python check_pattern.py                          # video_pattern_recorded, 10x15 m
    python check_pattern.py video_pattern            # baska bir gorev
    python check_pattern.py --pool 8 12              # baska havuz
    python check_pattern.py --scale 1.5              # hiz %50 yuksek cikarsa

NOT: Ideal kinematik varsayar (atalet, akinti, asiri salinim yok) --
     tipki sim_video_pattern.py gibi. Gercek sonuc havuzda dogrulanmali.
"""
import argparse
import math
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / 'ros2_ws' / 'src' / 'auv_dead_reckoning'))

try:
    import yaml
except ImportError:
    print('HATA: pyyaml yok. Kurulum: pip install pyyaml', file=sys.stderr)
    raise SystemExit(2)

from auv_dead_reckoning.speed_table import SpeedTable  # noqa: E402

# mission_node.py'deki ROS parametre varsayilanlariyla ayni tutulmali
YAW_FULL_DPS = 60.0     # r=1000'de donus hizi (kodda "kalibre!" diye isaretli)
HEADING_KP = 12.0
MAX_YAW_CMD = 400

# Sartname 2.4.3.3 kurallari
MIN_BACAK_SN = 15.0
MIN_DAIRE_M = 1.0
MIN_VIDEO_SN = 60.0
MAX_VIDEO_SN = 300.0


def gorev_yukle(ad):
    """Gorev YAML'ini bul. Once video-gorev/missions/, sonra config/missions/."""
    for aday in (Path(__file__).resolve().parent / 'missions' / f'{ad}.yaml',
                 KOK / 'config' / 'missions' / f'{ad}.yaml'):
        if aday.exists():
            with open(aday, encoding='utf-8') as f:
                return yaml.safe_load(f)['steps'], aday
    raise SystemExit(f'HATA: gorev bulunamadi: {ad}.yaml')


def donus_suresi(delta_deg):
    """TurnStep sabit yerde doner; PID 90 derece hatada hemen doyar (kp=12 ->
    12*90=1080, max_yaw_cmd=400'e kirpilir). Hata kuculdukce yavaslar, ustune
    settle_s=1.0 eklenir. Simulasyon olcumu ~7.7 sn; onu referans aliyoruz."""
    return abs(delta_deg) / 90.0 * 7.7


def analiz(adimlar, tablo, olcek):
    """Deseni 2B'de yurut. Doner: (olaylar, sinir_kutusu, toplam_sure)."""
    x = y = 0.0
    pruva = 0.0          # derece, 0 = +y ekseni, saat yonunde artar
    t = 0.0
    olaylar = []
    xs, ys = [0.0], [0.0]

    def hiz(norm):
        return tablo.speed(int(1000 * norm)) * olcek

    for adim in adimlar:
        tip = adim.get('type')

        if tip in ('wait', 'countdown'):
            t += float(adim.get('seconds', 1.0))

        elif tip in ('arm', 'disarm', 'set_mode'):
            t += 0.1

        elif tip == 'set_depth':
            t += 4.1  # simulasyon olcumu

        elif tip == 'drive':
            sn = float(adim.get('seconds', 0.0))
            v = hiz(float(adim.get('speed', 0.4)))
            mesafe = v * sn
            h = math.radians(pruva)
            x += mesafe * math.sin(h)
            y += mesafe * math.cos(h)
            xs.append(x); ys.append(y)
            t += sn
            olaylar.append(('bacak', sn, mesafe, v))

        elif tip == 'turn':
            delta = float(adim.get('delta_deg', 0.0))
            pruva = (pruva + delta) % 360.0
            t += donus_suresi(delta)

        elif tip == 'spin':
            turlar = float(adim.get('turns', 1.0))
            yaw_norm = abs(float(adim.get('yaw_rate', 0.25)))
            ileri = float(adim.get('forward', 0.0))
            isaret = 1.0 if adim.get('direction', 'cw') == 'cw' else -1.0

            omega = math.radians(yaw_norm * YAW_FULL_DPS)   # rad/s
            v = hiz(ileri)
            yaricap = v / omega if omega > 0 else 0.0
            cap = 2 * yaricap
            sure = (turlar * 360.0) / (yaw_norm * YAW_FULL_DPS)

            # Yay merkezi: cw'de aracin sagi, ccw'de solu
            h = math.radians(pruva)
            merkez_x = x + isaret * yaricap * math.cos(h)
            merkez_y = y - isaret * yaricap * math.sin(h)

            # Yayi ornekle (sinir kutusu icin) ve bitis noktasini bul
            baslangic_aci = math.atan2(y - merkez_y, x - merkez_x)
            toplam = math.radians(turlar * 360.0)
            for i in range(1, 73):
                a = baslangic_aci - isaret * toplam * i / 72.0
                xs.append(merkez_x + yaricap * math.cos(a))
                ys.append(merkez_y + yaricap * math.sin(a))
            son_aci = baslangic_aci - isaret * toplam
            x = merkez_x + yaricap * math.cos(son_aci)
            y = merkez_y + yaricap * math.sin(son_aci)
            pruva = (pruva + isaret * turlar * 360.0) % 360.0
            t += sure
            olaylar.append(('daire', sure, cap, v))

        elif tip == 'surface':
            t += 5.0
            olaylar.append(('yuzey', 0.0, 0.0, 0.0))

        else:
            t += 1.0

    kutu = (min(xs), max(xs), min(ys), max(ys))
    return olaylar, kutu, t, math.hypot(x, y)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('gorev', nargs='?', default='video_pattern_recorded')
    ap.add_argument('--pool', nargs=2, type=float, default=[10.0, 15.0],
                    metavar=('KISA', 'UZUN'), help='Havuz olculeri (varsayilan 10 15)')
    ap.add_argument('--scale', type=float, default=1.0,
                    help='Hiz olcegi: gercek hiz tablodakinin kac kati (varsayilan 1.0)')
    args = ap.parse_args(argv)

    adimlar, yol = gorev_yukle(args.gorev)
    tablo = SpeedTable(str(KOK / 'config' / 'speed_table.csv'))
    kisa, uzun = sorted(args.pool)

    print(f"Gorev : {args.gorev}  ({yol.relative_to(KOK)})")
    print(f"Havuz : {kisa:.1f} x {uzun:.1f} m")
    print(f"Olcek : {args.scale:.2f}x  (hiz tablosu carpani)")
    print()

    olaylar, kutu, sure, kapanis = analiz(adimlar, tablo, args.scale)
    xmin, xmax, ymin, ymax = kutu
    g, b = xmax - xmin, ymax - ymin

    print('ADIMLAR')
    for tur, sn, olcu, v in olaylar:
        if tur == 'bacak':
            bayrak = '' if sn >= MIN_BACAK_SN else '  <-- 15 sn ALTINDA!'
            print(f'  bacak  {sn:5.1f} sn  {olcu:5.2f} m  ({v:.2f} m/s){bayrak}')
        elif tur == 'daire':
            bayrak = '' if olcu >= MIN_DAIRE_M else '  <-- 1 m ALTINDA!'
            print(f'  daire  {sn:5.1f} sn  cap {olcu:5.2f} m  ({v:.2f} m/s){bayrak}')
        elif tur == 'yuzey':
            print('  YUZEY ADIMI VAR  <-- cekimde yasak (sartname 2.4.3.3)')
    print()

    print(f'AYAK IZI      : {g:.2f} x {b:.2f} m')
    pay_kisa = (kisa - max(g, b)) / 2
    pay_uzun = (uzun - min(g, b)) / 2
    print(f'Duvar payi    : kisa kenarda {pay_kisa:+.2f} m/yan, '
          f'uzun kenarda {pay_uzun:+.2f} m/yan')
    print(f'Kapanis hatasi: {kapanis:.2f} m  (1x1 m kutu icin < 0.50 m)')
    print(f'Toplam sure   : {sure:.0f} sn  ({int(sure // 60)}:{int(sure % 60):02d})')
    print()

    # --- kural denetimi ---
    sorunlar = []
    if max(g, b) > kisa:
        sorunlar.append(f'Desen havuza SIGMIYOR ({max(g, b):.2f} m > {kisa:.1f} m)')
    elif pay_kisa < 1.0:
        sorunlar.append(f'Duvar payi dar ({pay_kisa:.2f} m) - carpma riski')
    if kapanis > 0.5:
        sorunlar.append(f'Kapanis hatasi buyuk ({kapanis:.2f} m) - kutuda bitmeyebilir')
    for tur, sn, olcu, _ in olaylar:
        if tur == 'bacak' and sn < MIN_BACAK_SN:
            sorunlar.append(f'Bacak {sn:.1f} sn < 15 sn (sartname)')
        if tur == 'daire' and olcu < MIN_DAIRE_M:
            sorunlar.append(f'Daire capi {olcu:.2f} m < 1 m (sartname)')
        if tur == 'yuzey':
            sorunlar.append('surface adimi var - cekim varyantindan cikarilmali')
    if not MIN_VIDEO_SN <= sure <= MAX_VIDEO_SN:
        sorunlar.append(f'Sure {sure:.0f} sn, 60-300 sn araligi disinda')

    if sorunlar:
        print('SORUNLAR')
        for s in sorunlar:
            print(f'  ! {s}')
    else:
        print('KURAL DENETIMI: hepsi gecti')
    print()

    # --- duyarlilik ---
    if args.scale == 1.0:
        print('DUYARLILIK  (speed_table.csv "KABA TAHMINDIR" -- gercek hiz saparsa)')
        print(f'  {"olcek":>6}  {"ayak izi":>13}  {"daire":>7}  {"pay/yan":>8}   durum')
        for o in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0):
            _ol, _kt, _sr, _kp = analiz(adimlar, tablo, o)
            _g, _b = _kt[1] - _kt[0], _kt[3] - _kt[2]
            _cap = next((m for t, _, m, _ in _ol if t == 'daire'), 0.0)
            _pay = (kisa - max(_g, _b)) / 2
            if max(_g, _b) > kisa:
                durum = 'SIGMIYOR'
            elif _cap < MIN_DAIRE_M:
                durum = 'daire < 1 m'
            elif _pay < 1.0:
                durum = 'pay dar'
            else:
                durum = 'ok'
            print(f'  {o:>5.2f}x  {_g:5.2f} x {_b:5.2f} m  {_cap:5.2f} m  '
                  f'{_pay:+7.2f} m   {durum}')
        print()
        print('  Havuzda hizi olctukten sonra: olcek = gercek_hiz / tablo_hizi.')
        print('  Bu satirdaki "durum" sutunu ayar gerekip gerekmedigini soyler.')

    return 1 if sorunlar else 0


if __name__ == '__main__':
    raise SystemExit(main())
