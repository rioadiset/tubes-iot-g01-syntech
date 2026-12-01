#!/usr/bin/env python3
"""
kalibrasi.py — kalibrasi perbandingan DHT11 Bagian A terhadap termo-higrometer digital (alat acuan).

Masukan:
  data/kalibrasi_manual.csv   bacaan alat acuan, satu baris per pengamatan:
      waktu_wib,ref_suhu_c,ref_suhu_f,ref_rh,kondisi,catatan
      2026-12-02 10:00,25.4,,52,dual_ac,foto IMG_0101
    * isi ref_suhu_c ATAU ref_suhu_f (°F otomatis dikonversi ke °C); ref_rh boleh kosong.
  data/feeds_<tanggal>.csv    ekspor ThingSpeak (UTC) yang mencakup waktu pengamatan
  --koreksi-rh X              (opsional) koreksi alat acuan dari uji garam, %RH; ditambahkan ke ref_rh

Metode:
  * Tiap pengamatan dipasangkan dengan RERATA sampel DHT11 dalam ±2 menit (biasanya 8 sampel),
    karena resolusi DHT11 1 °C / 1 %RH membuat satu sampel tunggal berosilasi.
    Sampel dengan uptime < 60 s (baru boot) atau field7 = 0 tidak dipakai.
  * error = DHT11 − acuan. Dilaporkan: n, bias (rerata error), SD error, MAE, |error| maks,
    dan apakah semua error dalam akurasi datasheet DHT11 (±2 °C, ±5 %RH).
  * Koreksi 1 (offset):  nilai_terkoreksi = DHT11 − bias
  * Koreksi 2 (linier, bila rentang acuan >= 2 °C / 5 %RH dan n >= 5):
        acuan = a × DHT11 + b   (regresi kuadrat terkecil), beserta R² dan MAE sesudah koreksi.
  * Koreksi hanya berlaku pada rentang yang diuji. Alat acuan tidak bersertifikat (tidak tertelusur),
    sehingga hasil adalah kalibrasi perbandingan; ketidakpastian alat acuan ikut dilaporkan.

Keluaran:
  analisis/hasil/kalibrasi.txt            ringkasan
  analisis/hasil/kalibrasi_pasangan.csv   pasangan DHT11 vs acuan (untuk tabel laporan)

Pakai:
  python3 analisis/kalibrasi.py --feeds data/feeds_<tanggal>.csv [--ref data/kalibrasi_manual.csv] \
      [--akurasi-ref-suhu 1.0] [--akurasi-ref-rh 5] [--koreksi-rh 0]
Hanya pustaka standar Python.
"""
import argparse
import csv
import os
import statistics as st
from datetime import datetime, timedelta, timezone

WIB = timezone(timedelta(hours=7))
JENDELA = timedelta(minutes=2)
AKURASI = {"suhu": 2.0, "rh": 5.0}
SATUAN = {"suhu": "°C", "rh": "%RH"}
RENTANG_MIN = {"suhu": 2.0, "rh": 5.0}
BOOT_S = 60  # sampel dengan uptime (field5) < 60 s setelah boot diabaikan


def waktu(s):
    s = s.strip()
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S" if len(s) > 16 else "%Y-%m-%d %H:%M")


def angka(r, k):
    v = (r.get(k) or "").strip().replace(",", ".")
    return float(v) if v else None


def regresi(x, y):
    mx, my = st.mean(x), st.mean(y)
    sxx = sum((xi - mx) ** 2 for xi in x)
    if sxx == 0:
        return None
    a = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y)) / sxx
    b = my - a * mx
    sst = sum((yi - my) ** 2 for yi in y)
    sse = sum((yi - (a * xi + b)) ** 2 for xi, yi in zip(x, y))
    return a, b, (1 - sse / sst) if sst else 1.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--feeds", required=True)
    ap.add_argument("--ref", default="data/kalibrasi_manual.csv")
    ap.add_argument("--out", default="analisis/hasil")
    ap.add_argument("--akurasi-ref-suhu", type=float, default=1.0, help="akurasi alat acuan (manual), °C")
    ap.add_argument("--akurasi-ref-rh", type=float, default=5.0, help="akurasi alat acuan (manual), %%RH")
    ap.add_argument("--koreksi-rh", type=float, default=0.0, help="koreksi alat acuan dari uji garam, %%RH")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    data = []
    for r in csv.DictReader(open(a.feeds)):
        try:
            t = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00").replace(" UTC", "+00:00"))
            t = t.astimezone(WIB).replace(tzinfo=None)
            if float(r.get("field5") or 999) < BOOT_S or r.get("field7", "1").strip() == "0":
                continue  # bacaan awal setelah boot / gagal plausibilitas tidak dipakai
            data.append((t, float(r["field1"]), float(r["field2"])))
        except (ValueError, KeyError, TypeError):
            continue

    pas, baris = [], []
    for r in csv.DictReader(open(a.ref)):
        if not (r.get("waktu_wib") or "").strip():
            continue
        t = waktu(r["waktu_wib"])
        rs = angka(r, "ref_suhu_c")
        if rs is None and angka(r, "ref_suhu_f") is not None:
            rs = (angka(r, "ref_suhu_f") - 32) * 5 / 9
        rh = angka(r, "ref_rh")
        rh = rh + a.koreksi_rh if rh is not None else None
        win = [(s, h) for ti, s, h in data if abs(ti - t) <= JENDELA]
        if not win or rs is None:
            baris.append(f"{r['waktu_wib']}: tidak ada data DHT11 dalam ±2 menit / acuan kosong — dilewati")
            continue
        ds, dh = st.mean(s for s, _ in win), st.mean(h for _, h in win)
        pas.append({"waktu_wib": r["waktu_wib"].strip(), "kondisi": (r.get("kondisi") or "").strip(),
                    "n_dht": len(win), "dht_suhu": ds, "ref_suhu": rs, "e_suhu": ds - rs,
                    "dht_rh": dh, "ref_rh": rh, "e_rh": (dh - rh) if rh is not None else None})

    with open(os.path.join(a.out, "kalibrasi_pasangan.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["waktu_wib", "kondisi", "n_dht", "dht_suhu_c", "ref_suhu_c", "error_suhu_c",
                    "dht_rh", "ref_rh", "error_rh"])
        for p in pas:
            w.writerow([p["waktu_wib"], p["kondisi"], p["n_dht"], f"{p['dht_suhu']:.2f}", f"{p['ref_suhu']:.2f}",
                        f"{p['e_suhu']:+.2f}", f"{p['dht_rh']:.1f}",
                        "" if p["ref_rh"] is None else f"{p['ref_rh']:.1f}",
                        "" if p["e_rh"] is None else f"{p['e_rh']:+.1f}"])

    L = ["Kalibrasi perbandingan DHT11 vs termo-higrometer digital (rerata DHT11 ±2 menit)"]
    for p in pas:
        s = f"{p['waktu_wib']} [{p['kondisi'] or '-'}] DHT11 {p['dht_suhu']:5.2f} °C vs acuan {p['ref_suhu']:5.2f} °C (e {p['e_suhu']:+.2f})"
        if p["e_rh"] is not None:
            s += f" | DHT11 {p['dht_rh']:5.1f} vs acuan {p['ref_rh']:5.1f} %RH (e {p['e_rh']:+.1f})"
        L.append(s + f"  n={p['n_dht']}")
    L += [b for b in baris] + [""]

    akr = {"suhu": a.akurasi_ref_suhu, "rh": a.akurasi_ref_rh}
    for k, kd, kr in (("suhu", "dht_suhu", "ref_suhu"), ("rh", "dht_rh", "ref_rh")):
        P = [p for p in pas if p[kr] is not None]
        if not P:
            continue
        e = [p[kd] - p[kr] for p in P]
        x, y = [p[kd] for p in P], [p[kr] for p in P]
        sd = st.stdev(e) if len(e) > 1 else 0.0
        bias = st.mean(e)
        ok = all(abs(v) <= AKURASI[k] for v in e)
        u = SATUAN[k]
        L.append(f"{k.upper()}: n={len(e)}, rentang acuan {min(y):.1f} s.d. {max(y):.1f} {u}")
        L.append(f"  bias={bias:+.2f} {u}  SD={sd:.2f}  MAE={st.mean(abs(v) for v in e):.2f}  |e|maks={max(abs(v) for v in e):.2f}")
        L.append(f"  {'DALAM' if ok else 'DI LUAR'} akurasi datasheet DHT11 ±{AKURASI[k]:.0f} {u}")
        L.append(f"  Koreksi offset: nilai_terkoreksi = DHT11 {(-bias):+.2f} {u}")
        mae_off = st.mean(abs(yi - (xi - bias)) for xi, yi in zip(x, y))
        L.append(f"    MAE sesudah koreksi offset = {mae_off:.2f} {u}")
        if len(P) >= 5 and max(y) - min(y) >= RENTANG_MIN[k]:
            g = regresi(x, y)
            if g:
                ga, gb, r2 = g
                mae_lin = st.mean(abs(yi - (ga * xi + gb)) for xi, yi in zip(x, y))
                L.append(f"  Koreksi linier: nilai_terkoreksi = {ga:.3f} × DHT11 {gb:+.2f}  (R² = {r2:.3f})")
                L.append(f"    MAE sesudah koreksi linier = {mae_lin:.2f} {u}")
        else:
            L.append(f"  Koreksi linier tidak dihitung (butuh n >= 5 dan rentang acuan >= {RENTANG_MIN[k]:.0f} {u})")
        L.append(f"  Catatan: akurasi alat acuan ±{akr[k]:g} {u} (manual); selisih lebih kecil dari ini tidak bermakna.")
        L.append("")
    if a.koreksi_rh:
        L.append(f"ref_rh sudah ditambah koreksi uji garam {a.koreksi_rh:+.1f} %RH")
    txt = "\n".join(L)
    print(txt)
    open(os.path.join(a.out, "kalibrasi.txt"), "w").write(txt + "\n")


if __name__ == "__main__":
    main()
