#!/usr/bin/env python3
"""
TCS34725 Kalibrasyon Okuyucu

Kullanım:
  --read N            N adet RGBC okuması al, CSV yaz, istatistik göster
  --verify PAD_X      20 okuma yap, hepsi PAD_X mi kontrol et
                      Exit 0 = BAŞARI, Exit 1 = BAŞARISIZ
  --port PORT         Serial port (varsayılan: /dev/ttyUSB0)
  --baud BAUD         Baud rate (varsayılan: 115200)
"""

import serial
import sys
import argparse
import re
import time
import csv
import os
from datetime import datetime
from collections import Counter


def parse_sensor_line(line: str):
    """
    'PAD4 | R: 408 | G: 216 | B: 162 | C: 740' formatını parse eder.
    Döndürür: (pad_num: int, r: int, g: int, b: int, c: int) veya None
    """
    m = re.match(
        r'PAD(\d+)\s*\|\s*R:\s*(\d+)\s*\|\s*G:\s*(\d+)\s*\|\s*B:\s*(\d+)\s*\|\s*C:\s*(\d+)',
        line.strip()
    )
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
    return None


def read_samples(port: str, baud: int, count: int):
    """Serial porttan count adet geçerli RGBC okuması alır."""
    samples = []
    try:
        # dsrdtr=False: Arduino'yu resetleme
        ser = serial.Serial()
        ser.port = port
        ser.baudrate = baud
        ser.timeout = 2
        ser.dsrdtr = False
        ser.open()
        ser.rts = False  # RTS hattını düşür (CH340 reset tetiklemesin)
        time.sleep(2.5)  # Arduino bootloader bekle (CH340 hala reset tetikleyebilir)
        ser.reset_input_buffer()
        # İlk birkaç kirli satırı atla
        for _ in range(3):
            ser.readline()

        attempts = 0
        max_attempts = count * 10  # Boş satırlar için tolerans

        while len(samples) < count and attempts < max_attempts:
            attempts += 1
            raw = ser.readline()
            if not raw:
                continue
            line = raw.decode('utf-8', errors='ignore').strip()
            if not line:
                continue
            parsed = parse_sensor_line(line)
            if parsed:
                samples.append(parsed)

        ser.close()
    except serial.SerialException as e:
        print(f"SERIAL HATA: {e}", file=sys.stderr)
        sys.exit(2)

    return samples


def compute_stats(samples):
    """Okumaların istatistiklerini hesaplar."""
    if not samples:
        return None

    pads = [s[0] for s in samples]
    rs = [s[1] for s in samples]
    gs = [s[2] for s in samples]
    bs = [s[3] for s in samples]
    cs = [s[4] for s in samples]

    def stat(vals):
        n = len(vals)
        mean = sum(vals) / n
        variance = sum((x - mean) ** 2 for x in vals) / n
        std = variance ** 0.5
        cv = (std / mean * 100) if mean > 0 else 0
        return {
            'mean': round(mean, 1),
            'std': round(std, 2),
            'min': min(vals),
            'max': max(vals),
            'cv': round(cv, 2)
        }

    pad_counts = Counter(pads)

    # Q15 oranları
    rc_q15 = []
    gc_q15 = []
    bc_q15 = []
    for s in samples:
        _, r, g, b, c = s
        if c > 0:
            rc_q15.append(int(r * 32768 / c))
            gc_q15.append(int(g * 32768 / c))
            bc_q15.append(int(b * 32768 / c))

    return {
        'count': len(samples),
        'pad_distribution': dict(pad_counts),
        'R': stat(rs),
        'G': stat(gs),
        'B': stat(bs),
        'C': stat(cs),
        'R/C_Q15': stat(rc_q15) if rc_q15 else None,
        'G/C_Q15': stat(gc_q15) if gc_q15 else None,
        'B/C_Q15': stat(bc_q15) if bc_q15 else None,
    }


def save_csv(samples, filename):
    """Okumaları CSV'ye kaydet."""
    with open(filename, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['timestamp', 'classified_pad', 'R', 'G', 'B', 'C',
                         'R/C_Q15', 'G/C_Q15', 'B/C_Q15'])
        for s in samples:
            pad, r, g, b, c = s
            rc = int(r * 32768 / c) if c > 0 else 0
            gc = int(g * 32768 / c) if c > 0 else 0
            bc = int(b * 32768 / c) if c > 0 else 0
            writer.writerow([datetime.now().isoformat(), pad, r, g, b, c, rc, gc, bc])


def print_stats(stats):
    """İstatistikleri yazdır."""
    print(f"\n{'='*60}")
    print(f"  TOPLAM OKUMA: {stats['count']}")
    print(f"  PAD DAĞILIMI: {stats['pad_distribution']}")
    print(f"{'='*60}")

    for ch in ['R', 'G', 'B', 'C']:
        s = stats[ch]
        print(f"  {ch}: mean={s['mean']:>7} std={s['std']:>6} "
              f"min={s['min']:>5} max={s['max']:>5} CV={s['cv']:>5}%")

    print(f"  {'─'*56}")
    for ch in ['R/C_Q15', 'G/C_Q15', 'B/C_Q15']:
        s = stats[ch]
        if s:
            print(f"  {ch}: mean={s['mean']:>7} std={s['std']:>6} "
                  f"min={s['min']:>5} max={s['max']:>5}")
    print(f"{'='*60}\n")


def cmd_read(args):
    """N adet okuma al, CSV yaz, istatistik göster."""
    print(f"📡 {args.read} okuma alınıyor ({args.port} @ {args.baud})...")
    samples = read_samples(args.port, args.baud, args.read)

    if not samples:
        print("❌ HİÇ OKUMA ALINAMADI", file=sys.stderr)
        sys.exit(2)

    # CSV kaydet
    csv_file = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            f"calibration_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
    save_csv(samples, csv_file)
    print(f"📁 CSV: {csv_file}")

    stats = compute_stats(samples)
    print_stats(stats)

    return samples, stats


def cmd_verify(args):
    """
    20 okuma yap. Hepsi beklenen pad'e atanmışsa exit 0, değilse exit 1.
    """
    expected = args.verify
    count = 20

    print(f"🔍 DOĞRULAMA: {expected} bekleniyor, {count} okuma yapılıyor...")
    samples = read_samples(args.port, args.baud, count)

    if len(samples) < count:
        print(f"❌ YETERSIZ OKUMA: {len(samples)}/{count}", file=sys.stderr)
        sys.exit(1)

    correct = 0
    wrong = []
    for s in samples:
        pad, r, g, b, c = s
        pad_str = f"PAD{pad}"
        if pad_str == expected:
            correct += 1
        else:
            wrong.append(pad_str)

    accuracy = correct / count * 100
    print(f"\n{'='*60}")
    print(f"  SONUÇ: {correct}/{count} doğru ({accuracy:.0f}%)")

    if wrong:
        wrong_counts = Counter(wrong)
        print(f"  YANLIŞ OKUYANLAR: {dict(wrong_counts)}")

    print(f"{'='*60}\n")

    if correct == count:
        print(f"✅ BAŞARILI: {expected} doğrulandı!")
        sys.exit(0)
    else:
        print(f"❌ BAŞARISIZ: {count - correct} yanlış okuma var")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description='TCS34725 Kalibrasyon Okuyucu')
    parser.add_argument('--port', default='/dev/ttyUSB0', help='Serial port')
    parser.add_argument('--baud', type=int, default=115200, help='Baud rate')
    parser.add_argument('--read', type=int, metavar='N', help='N adet okuma al')
    parser.add_argument('--verify', type=str, metavar='PAD_X',
                        help='Doğrulama modu: tüm okumaların PAD_X olması beklenir')
    parser.add_argument('--stats', action='store_true',
                        help='Sadece son CSV dosyasının istatistiklerini göster')

    args = parser.parse_args()

    if args.read:
        cmd_read(args)
    elif args.verify:
        cmd_verify(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == '__main__':
    main()
