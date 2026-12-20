#!/usr/bin/env python3
"""AT9S kumanda switch'i -> otonom gorev tetikleyicisi.

NE YAPAR
    mavlink-router'in TCP ucundan (varsayilan tcp:127.0.0.1:5760) RC_CHANNELS
    mesajlarini dinler. Izlenen bir kanal esigi yukari yonde gecince mission
    node'un WebSocket'ine (ws://127.0.0.1:8765) `start_mission` gonderir.

NEDEN VAR
    Fiber medya donusturuculer yandi; karadan araca telemetri yok. Ama AT9S
    alicisi CUAV'a bagli ve govde plastik -> arac YUZEYDEYKEN 2.4 GHz gecer.
    Yani kumanda su altinda kumanda olarak kullanilamaz (2.4 GHz suda ~2-4
    dB/cm soner; guvenilir menzil ~10 cm, 50 cm'de sifir) ama YUZEYDE
    BASLATMA DUGMESI olarak mukemmel calisir: pilot araci kutuya konumlandirir,
    switch'i cevirir, arac dalar ve otonom deseni kosar. Link kopmasi onemsiz
    (FS_GCS_ENABLE=0, kopma failsafe tetiklemez).

TAMAMEN EKLEMELI
    mission_node.py, bridge_node.py ve mavlink-router yapilandirmasi
    DEGISMEZ. Router'da zaten acik olan TcpServerPort=5760 kullanilir
    (bkz. config/mavlink-router/main-ethernet.conf), bu yuzden
    bridge_node'un 14551 baglantisiyla cakisma olmaz.

TIPIK KULLANIM
    # 1) Kurulumda: hangi switch hangi kanal? (komut gondermez)
    python3 rc_mission_trigger.py --dry-run

    # 2) Sahada: kanal 5 -> 90 derece donus, kanal 7 -> tam desen (tek sefer)
    python3 rc_mission_trigger.py \
        --map 5:turn90 --map 7:video_pattern_recorded --once 7

GUVENLIK
    Bu betik motoru DOGRUDAN surmez; yalnizca mission node'a bir gorev adi
    gonderir. Gorev mantigi, guvenlik kapilari ve STOP davranisi mission
    node'da kalir. --dry-run ile hicbir sey gonderilmez.
"""
import argparse
import asyncio
import json
import sys
import time
from datetime import datetime

try:
    from pymavlink import mavutil
except ImportError:
    print('HATA: pymavlink yok. Kurulum: pip3 install --user pymavlink', file=sys.stderr)
    raise SystemExit(2)

try:
    import websockets
except ImportError:
    print('HATA: websockets yok. Kurulum: pip3 install --user websockets', file=sys.stderr)
    raise SystemExit(2)


# RC_CHANNELS mesajinda kac kanal var (chan1_raw .. chan18_raw)
MAX_KANAL = 18
# Kanal okunmadiginda ArduPilot bu degeri gonderir
OKUNAMADI = 65535


class Gunluk:
    """Ekrana ve (verilmisse) dosyaya ayni anda yazar.

    Baglantisiz kosuda ekran kimse tarafindan gorulmeyecegi icin dosya sart:
    kosu sonrasi 'switch calisti mi, gorev tetiklendi mi' sorusu buradan
    cevaplanir.
    """

    def __init__(self, yol=None):
        self.dosya = open(yol, 'a', encoding='utf-8', buffering=1) if yol else None

    def __call__(self, mesaj):
        satir = f'{datetime.now().strftime("%H:%M:%S")} {mesaj}'
        print(satir, flush=True)
        if self.dosya:
            self.dosya.write(satir + '\n')


class KanalTakip:
    """Tek bir RC kanali icin kenar tetikleme + gurultu bagisikligi.

    Uc katmanli koruma (bir switch'in yanlislikla gorevi yeniden baslatmasi
    cok pahaliya patlar):
      1. Histerezis  - `high` esigini gecince YUKSEK, `low` altina dusunce
                       DUSUK sayilir. Aradaki bolgede durum degismez, yani
                       esik civarinda titreyen deger tetiklemez.
      2. Debounce    - durum degisikligi sayilmadan once N ardisik ornek
                       ayni yonu gostermeli (tek bozuk paket yeter degil).
      3. Cooldown    - iki tetik arasinda minimum sure.
    """

    def __init__(self, kanal, gorev, high, low, debounce, cooldown, tek_sefer):
        self.kanal = kanal
        self.gorev = gorev
        self.high = high
        self.low = low
        self.debounce = debounce
        self.cooldown = cooldown
        self.tek_sefer = tek_sefer

        self.yuksek = False          # onaylanmis mevcut durum
        self.aday = None             # onay bekleyen durum
        self.aday_sayac = 0
        self.son_tetik = 0.0
        self.tetik_sayisi = 0

    def guncelle(self, deger, simdi):
        """Yeni bir kanal degeri isle. Tetiklenmeliyse sebebi None, aksi halde
        atlama sebebini string olarak dondurur; tetik yoksa False doner."""
        if deger == OKUNAMADI or deger <= 0:
            return False

        if deger >= self.high:
            ham = True
        elif deger <= self.low:
            ham = False
        else:
            return False  # olu bolge - durumu degistirme

        # --- debounce ---
        if ham != self.yuksek:
            if self.aday == ham:
                self.aday_sayac += 1
            else:
                self.aday, self.aday_sayac = ham, 1
            if self.aday_sayac < self.debounce:
                return False
            self.yuksek = ham
            self.aday, self.aday_sayac = None, 0
            if not ham:
                return False  # dusen kenar: sadece yeniden kurulum
        else:
            self.aday, self.aday_sayac = None, 0
            return False

        # --- buraya gelindiyse: onaylanmis YUKSELEN kenar ---
        if self.tek_sefer and self.tetik_sayisi > 0:
            return 'tek-sefer kilidi'
        if simdi - self.son_tetik < self.cooldown:
            kalan = self.cooldown - (simdi - self.son_tetik)
            return f'cooldown ({kalan:.1f}s kaldi)'

        self.son_tetik = simdi
        self.tetik_sayisi += 1
        return None  # None = tetikle


async def _ws_gonder(uri, yuk, zaman_asimi=5.0):
    """Tek atislik WebSocket gonderimi. Varsa ilk yaniti geri dondurur."""
    async with websockets.connect(uri, open_timeout=zaman_asimi) as ws:
        await ws.send(json.dumps(yuk))
        try:
            return await asyncio.wait_for(ws.recv(), timeout=1.5)
        except asyncio.TimeoutError:
            return None


def ws_gonder(uri, yuk, log, zaman_asimi=5.0):
    """_ws_gonder'in senkron sarmalayicisi. Basarisizlikta program COKMEZ --
    tetikleyicinin ayakta kalmasi, tek bir gonderim hatasindan onemli."""
    try:
        yanit = asyncio.run(asyncio.wait_for(_ws_gonder(uri, yuk), timeout=zaman_asimi + 2))
        return True, yanit
    except Exception as exc:
        log(f'  !! WS gonderim hatasi: {type(exc).__name__}: {exc}')
        return False, None


def ws_onkontrol(uri, log):
    """Baslangicta WS'i dogrula ve mevcut gorev listesini al.

    Iki soruyu ayni anda cevaplar: (a) mission node ayakta mi, (b) deploy.sh
    calistirildi mi -- gorev listesinde bizim dosyalar goruluyor mu."""
    log(f'Mission WS kontrol ediliyor: {uri}')
    ok, yanit = ws_gonder(uri, {'cmd': 'list_missions'}, log)
    if not ok:
        log('  UYARI: mission WS su an ulasilamiyor. Tetikleyici yine de')
        log('         calisacak ve her tetikte yeniden baglanmayi deneyecek.')
        return None
    if yanit:
        try:
            veri = json.loads(yanit)
            if veri.get('type') == 'missions':
                gorevler = veri.get('missions', [])
                log(f'  OK - kullanilabilir gorevler: {", ".join(gorevler) or "(bos)"}')
                return gorevler
        except (ValueError, AttributeError):
            pass
    log('  OK - WS yanit verdi (gorev listesi okunamadi)')
    return None


def mavlink_baglan(url, log, akis_iste, hedef_sistem=1):
    """MAVLink baglantisi kur ve ilk heartbeat'i bekle."""
    log(f'MAVLink baglaniyor: {url}')
    # source_system=255: yer istasyonu kimligi. FS_GCS_ENABLE=0 oldugu icin
    # bu betigin baglanip kopmasi failsafe tetiklemez.
    baglanti = mavutil.mavlink_connection(url, source_system=255, source_component=190)
    hb = baglanti.wait_heartbeat(timeout=15)
    if hb is None:
        log('  HATA: 15 sn icinde heartbeat gelmedi.')
        return None
    log(f'  OK - heartbeat alindi (sysid={baglanti.target_system})')

    if akis_iste:
        # RC_CHANNELS akisi kapali olabilir; 10 Hz iste. Bu SADECE telemetri
        # hizi ayarlar, aracin davranisini degistirmez. (bridge_node.py ayni
        # yontemi GPS_RAW_INT icin kullaniyor.)
        try:
            baglanti.mav.command_long_send(
                baglanti.target_system, baglanti.target_component,
                mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                mavutil.mavlink.MAVLINK_MSG_ID_RC_CHANNELS,
                100000,  # mikrosaniye -> 10 Hz
                0, 0, 0, 0, 0)
            log('  RC_CHANNELS akisi istendi (10 Hz)')
        except Exception as exc:
            log(f'  UYARI: akis istegi gonderilemedi: {exc}')
    return baglanti


def kanal_degerleri(msg):
    """RC_CHANNELS veya RC_CHANNELS_RAW mesajindan {kanal_no: deger} cikar."""
    sonuc = {}
    for i in range(1, MAX_KANAL + 1):
        deger = getattr(msg, f'chan{i}_raw', None)
        if deger is not None:
            sonuc[i] = deger
    return sonuc


def dry_run_satiri(degerler, takipler):
    """Kurulumda kullanilan canli kanal gorunumu."""
    parcalar = []
    for kanal in sorted(degerler):
        deger = degerler[kanal]
        if deger == OKUNAMADI or deger == 0:
            continue
        isaret = '*' if kanal in takipler else ' '
        parcalar.append(f'{isaret}{kanal:2d}:{deger:4d}')
    return ' '.join(parcalar)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='AT9S switch -> otonom gorev tetikleyicisi',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__)
    ap.add_argument('--url', default='tcp:127.0.0.1:5760',
                    help='MAVLink kaynagi (varsayilan: mavlink-router TCP ucu)')
    ap.add_argument('--ws', default='ws://127.0.0.1:8765',
                    help='Mission node WebSocket adresi')
    ap.add_argument('--map', action='append', default=[], metavar='KANAL:GOREV',
                    help='Kanal -> gorev eslemesi (tekrarlanabilir). Or: --map 5:turn90')
    ap.add_argument('--once', action='append', type=int, default=[], metavar='KANAL',
                    help='Bu kanal kosu boyunca yalnizca BIR kez tetiklesin')
    ap.add_argument('--high', type=int, default=1700, help='Yuksek esik (varsayilan 1700)')
    ap.add_argument('--low', type=int, default=1300, help='Dusuk esik (varsayilan 1300)')
    ap.add_argument('--debounce', type=int, default=3,
                    help='Durum degisikligi icin gereken ardisik ornek (varsayilan 3)')
    ap.add_argument('--cooldown', type=float, default=5.0,
                    help='Ayni kanalda iki tetik arasi min saniye (varsayilan 5)')
    ap.add_argument('--dry-run', action='store_true',
                    help='Hicbir komut GONDERME, kanal degerlerini canli bas')
    ap.add_argument('--log', metavar='YOL', help='Log dosyasi (ekleme modunda)')
    ap.add_argument('--no-request-rate', action='store_true',
                    help='RC_CHANNELS akis hizi isteme')
    args = ap.parse_args(argv)

    log = Gunluk(args.log)
    log('=' * 62)
    log('rc_mission_trigger baslatildi')
    if args.dry_run:
        log('*** DRY-RUN: hicbir gorev komutu GONDERILMEYECEK ***')

    # --- kanal eslemelerini coz ---
    takipler = {}
    for girdi in args.map:
        if ':' not in girdi:
            ap.error(f'--map bicimi KANAL:GOREV olmali, alinan: {girdi!r}')
        kanal_s, gorev = girdi.split(':', 1)
        try:
            kanal = int(kanal_s)
        except ValueError:
            ap.error(f'--map kanal numarasi sayi olmali, alinan: {kanal_s!r}')
        if not 1 <= kanal <= MAX_KANAL:
            ap.error(f'--map kanal 1-{MAX_KANAL} arasinda olmali, alinan: {kanal}')
        if not gorev:
            ap.error(f'--map gorev adi bos olamaz: {girdi!r}')
        takipler[kanal] = KanalTakip(
            kanal, gorev, args.high, args.low, args.debounce,
            args.cooldown, kanal in args.once)

    if takipler:
        log('Kanal eslemeleri:')
        for kanal in sorted(takipler):
            t = takipler[kanal]
            kilit = ' [tek-sefer]' if t.tek_sefer else ''
            log(f'  kanal {kanal} -> {t.gorev}{kilit}')
        log(f'Esikler: yuksek >= {args.high}, dusuk <= {args.low}, '
            f'debounce {args.debounce} ornek, cooldown {args.cooldown}s')
    elif not args.dry_run:
        ap.error('--map verilmedi ve --dry-run yok: yapacak bir sey yok. '
                 'Kanallari kesfetmek icin --dry-run kullanin.')
    else:
        log('Esleme verilmedi - yalnizca kanal gozlemi.')

    # --- mission WS on kontrolu ---
    if not args.dry_run:
        mevcut = ws_onkontrol(args.ws, log)
        if mevcut is not None:
            eksik = [t.gorev for t in takipler.values() if t.gorev not in mevcut]
            if eksik:
                log(f'  UYARI: bu gorevler listede YOK: {", ".join(eksik)}')
                log('         video-gorev/deploy.sh calistirildi mi?')

    # --- ana dongu ---
    baglanti = None
    son_dry_basim = 0.0
    son_mesaj = 0.0
    uyarildi_sessiz = False

    try:
        while True:
            if baglanti is None:
                baglanti = mavlink_baglan(args.url, log, not args.no_request_rate)
                if baglanti is None:
                    log('  3 sn sonra yeniden denenecek...')
                    time.sleep(3)
                    continue
                son_mesaj = time.time()
                uyarildi_sessiz = False

            try:
                msg = baglanti.recv_match(
                    type=['RC_CHANNELS', 'RC_CHANNELS_RAW'], blocking=True, timeout=1.0)
            except Exception as exc:
                log(f'  MAVLink okuma hatasi: {type(exc).__name__}: {exc} - yeniden baglaniliyor')
                baglanti = None
                continue

            simdi = time.time()

            if msg is None:
                # RC akisi yoksa bunu bir kez soyle - sessiz kalip sasirtmasin
                if not uyarildi_sessiz and simdi - son_mesaj > 8:
                    log('  UYARI: RC_CHANNELS gelmiyor. Alici bagli mi, '
                        'RC_PROTOCOLS acik mi? (param dump: RC_PROTOCOLS=0 idi)')
                    uyarildi_sessiz = True
                continue

            son_mesaj = simdi
            uyarildi_sessiz = False
            degerler = kanal_degerleri(msg)

            if args.dry_run:
                if simdi - son_dry_basim >= 0.5:
                    son_dry_basim = simdi
                    log(dry_run_satiri(degerler, takipler))
                continue

            for kanal, takip in takipler.items():
                deger = degerler.get(kanal)
                if deger is None:
                    continue
                sonuc = takip.guncelle(deger, simdi)
                if sonuc is False:
                    continue
                if sonuc is not None:
                    log(f'kanal {kanal} yukselen kenar ({deger}) - atlandi: {sonuc}')
                    continue

                log(f'>>> TETIK: kanal {kanal} = {deger} -> gorev "{takip.gorev}"')
                ok, yanit = ws_gonder(
                    args.ws, {'cmd': 'start_mission', 'mission': takip.gorev}, log)
                if ok:
                    log(f'  gonderildi{" | yanit: " + str(yanit) if yanit else ""}')
                else:
                    # Gonderim basarisiz: tetigi geri al ki switch tekrar
                    # cevrildiginde yeniden denenebilsin
                    takip.tetik_sayisi -= 1
                    takip.son_tetik = 0.0
                    log('  tetik geri alindi, switch tekrar cevrilebilir')

    except KeyboardInterrupt:
        log('Kullanici durdurdu (Ctrl-C)')
    finally:
        log('rc_mission_trigger kapaniyor')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
