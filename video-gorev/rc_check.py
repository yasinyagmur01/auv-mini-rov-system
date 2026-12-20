#!/usr/bin/env python3
"""RC girisi tek-atislik teshis araci.

Kullanim (Jetson uzerinde):
    python3 video-gorev/rc_check.py            # 15 sn izle
    python3 video-gorev/rc_check.py --sure 30  # daha uzun

NE SOYLER
    chancount = FC'nin cozdugu RC kanal sayisi. Bu sayi 0 ise FC hicbir RC
    cercevesi COZEMIYOR demektir -- kanal esleme/ayar sorunu degil, sinyal
    fiziksel olarak pine ulasmiyor. Protokol yanlis olsaydi bile bozuk
    cerceveler sayilirdi; 0 tam anlamiyla "hic veri yok" demektir.

    Sonra her kanalin min-max araligini gosterir; stickleri oynattiginizda
    hangi kanalin hareket ettigini boylece eslersiniz.
"""
import argparse
import sys
import time

try:
    from pymavlink import mavutil
except ImportError:
    print('HATA: pymavlink yok', file=sys.stderr)
    raise SystemExit(2)

HEDEF = {1: 'ileri/geri', 2: 'saga/sola donus', 3: 'dalis/cikis',
         5: '90 derece switch', 6: 'ARM switch'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='tcp:127.0.0.1:5760')
    ap.add_argument('--sure', type=float, default=15.0, help='izleme suresi (sn)')
    a = ap.parse_args()

    m = mavutil.mavlink_connection(a.url, source_system=254, source_component=204)
    if m.wait_heartbeat(timeout=20) is None:
        print('FC heartbeat yok'); return 1

    ilk, t0 = None, time.time()
    while time.time() - t0 < 8 and ilk is None:
        ilk = m.recv_match(type='RC_CHANNELS', blocking=True, timeout=1)
    if ilk is None:
        print('RC_CHANNELS mesaji gelmedi'); return 1

    print(f'chancount = {ilk.chancount}   rssi = {ilk.rssi}')
    if ilk.chancount == 0:
        print('')
        print('SONUC: HALA 0 - FC hic RC cercevesi cozemiyor.')
        print('       Sinyal fiziksel olarak RC IN pinine ulasmiyor.')
        return 2

    print('')
    print(f'SONUC: RC CALISIYOR - FC {ilk.chancount} kanal cozuyor.')
    print('')
    print(f'=== {a.sure:.0f} SN IZLEME - TUM STICK VE SWITCHLERI OYNATIN ===')

    n = min(ilk.chancount, 12)
    minv, maxv, son, t0 = {}, {}, 0.0, time.time()
    while time.time() - t0 < a.sure:
        msg = m.recv_match(type='RC_CHANNELS', blocking=True, timeout=0.5)
        if msg is None:
            continue
        d = {i: getattr(msg, f'chan{i}_raw', None) for i in range(1, n + 1)}
        d = {k: v for k, v in d.items() if v not in (None, 0, 65535)}
        for k, v in d.items():
            minv[k] = min(minv.get(k, v), v)
            maxv[k] = max(maxv.get(k, v), v)
        if time.time() - son >= 2.5:
            son = time.time()
            print('  ' + '  '.join(f'{k}:{v}' for k, v in sorted(d.items())))

    print('')
    print('=== HAREKET OZETI ===')
    hareket = []
    for k in sorted(minv):
        fark = maxv[k] - minv[k]
        oynadi = fark - 50 > 0
        if oynadi:
            hareket.append(k)
        etiket = HEDEF.get(k, '')
        isaret = '  HAREKET ETTI' if oynadi else ''
        print(f'  ch{k:<2} {minv[k]:4d}-{maxv[k]:4d}  aralik={fark:4d}  {etiket:18}{isaret}')

    print('')
    print(f'Hareket eden kanallar: {hareket if hareket else "HICBIRI"}')
    print('Hedef esleme: ch1=ileri/geri  ch2=donus  ch3=dalis/cikis  ch5=90deg  ch6=ARM')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
