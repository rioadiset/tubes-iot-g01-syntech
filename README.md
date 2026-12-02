# Tubes IoT — Monitoring Termal Ruang Server Lab & Perbandingan HTTP vs MQTT

**Kelompok G01 SYNTECH** · Kelas Gab 1 · Internet of Things: Protokol, Platform, dan AI (AAK4WBB3) · Telkom University Purwokerto

| Nama | NIM | Peran |
|---|---|---|
| Rio Adi Setiono (ketua) | 2311101001 | Perangkat, firmware, dataset |
| Krisdiana | 2311101011 | Eksperimen protokol |
| Asa Purwaningsih | 2311101012 | Analisis & laporan |

- **Bagian A:** ESP32 + DHT11 di ruang server Lab Network Security → WiFi lab → HTTP GET ke ThingSpeak **channel 3569769** tiap 30 s.
  Periode resmi: **11 Nov 2026 18:00 – 18 Nov 2026 18:00 WIB** (7 × 24 jam). AC #1 dikunci 20 °C; AC #2 dinyalakan manual (dicatat dari laporan grup WA).
  Kelas: `idle_siang`, `idle_malam` (hanya AC #1) dan `dual_ac` (AC #1 + AC #2).
- **Bagian B:** ESP32 + DHT11 fisik, server HTTP lokal (keep-alive, port 8080) dan broker Mosquitto (port 1883) di laptop pada LAN yang sama; 6 skenario × 100 pesan; capture tshark.

## Tautan
- GitHub: https://github.com/rioadiset/tubes-iot-g01-syntech
- ThingSpeak channel 3569769: https://thingspeak.mathworks.com/channels/3569769

## Pengolahan data
Data mentah (`data/feeds_*.csv`, `bagianB/data/serial_fisik.txt`, `bagianB/data/fisik.pcap`) tidak pernah diubah. Semua pengolahan dilakukan oleh skrip di bawah dan menulis berkas keluaran baru. Perubahan label tercatat di `PEDOMAN_LABEL.md` (bagian revisi) dan `data/label_log.csv`.

## Struktur
```
tubes_iot_bagianA/        firmware Bagian A (salin secrets.example.h -> secrets.h lalu isi)
bagianB/
  fisik/                  firmware Bagian B (versi final), server_lokal.py, mosquitto_g01.conf, README_FISIK.md
  wokwi/                  versi Wokwi (dipakai di run awal; gateway publik Wokwi gagal)
  analisis/               buat_exp_csv.py (serial -> exp_S1..S6), analisis_B.py (RTT, PDR, overhead, grafik), pcap_overhead.py (verifikasi pcap)
  data/                   serial_fisik.txt, fisik.pcap, exp/exp_S1..S6.csv, serial_run1.txt, wokwi_run1.pcap
  hasil/                  ringkasan_B.txt, tabel_B.md, B1_boxplot.png, B2_cdf.png, pcap_fisik.txt
data/                     feeds_*.csv (ekspor mentah ThingSpeak), label_log.csv, label_log_lampiran.csv, dataset_berlabel.csv
analisis/                 label_dataset.py, statistik_laporan.py, analisis_A.py, grafik_laporan.py, buat_dataset_uas.py, kalibrasi.py, hasil/
label/label.sh            pencatat kejadian (start/stop) ke data/label_log.csv
uas/                      dataset siap pakai untuk UAS (lihat uas/README_UAS.md)
bukti/                    foto instalasi, screenshot channel, bukti kejadian
kalibrasi/                foto bacaan alat acuan saat kalibrasi (nama berkas = jam)
laporan/                  laporan (DOCX/PDF) dan gambar laporan
pengolahan/               notebook pengolahan data, dataset_bersih.csv, tubes_iot.db (Minggu 11)
PEDOMAN_LABEL.md          definisi kelas, aturan overlap, sumber label
```

## Kebutuhan
- Arduino IDE / `arduino-cli` + core `esp32:esp32`; pustaka **DHT sensor library** (Adafruit), **Adafruit Unified Sensor**, **MQTT** (256dpi)
- Python 3.10+; `matplotlib` (`sudo apt install python3-matplotlib`) — skrip lain hanya pustaka standar
- Bagian B: `mosquitto`, `tshark`/Wireshark

**Kredensial tidak ada di repo.** Salin `secrets.example.h` menjadi `secrets.h` di folder firmware masing-masing lalu isi SSID, password, dan Write API Key / IP server. `secrets.h` ada di `.gitignore`.

## Reproduksi Bagian A
```bash
# 1. ekspor ThingSpeak: Data Import/Export -> Download, simpan sebagai data/feeds_<tanggal>.csv
python3 analisis/label_dataset.py --feeds data/feeds_<tanggal>.csv --log data/label_log.csv --out data/dataset_berlabel.csv
python3 analisis/statistik_laporan.py          # angka laporan -> analisis/hasil/statistik_laporan.txt/.json
python3 analisis/analisis_A.py --data data/dataset_berlabel.csv   # 4 grafik + ringkasan
python3 analisis/buat_dataset_uas.py           # uas/dataset_uas.csv
python3 analisis/grafik_laporan.py             # laporan/A_timeseries.png (Gambar C.2)
python3 analisis/kalibrasi.py --feeds data/feeds_20261201_kalibrasi.csv   # kalibrasi (Tabel A.4), foto di kalibrasi/
```

## Reproduksi Bagian B
```bash
python3 bagianB/analisis/buat_exp_csv.py --log bagianB/data/serial_fisik.txt   # exp_S1..S6.csv (format soal)
python3 bagianB/analisis/analisis_B.py --log bagianB/data/serial_fisik.txt
python3 bagianB/analisis/pcap_overhead.py bagianB/data/fisik.pcap "2026-11-16 16:23:50"
```
Hasil harus sama dengan `bagianB/hasil/` dan baris `SUM` di akhir `serial_fisik.txt`. Cara menjalankan ulang eksperimen: `bagianB/fisik/README_FISIK.md`.

## Firmware
```bash
arduino-cli compile --fqbn esp32:esp32:esp32 tubes_iot_bagianA
arduino-cli upload  -p /dev/ttyUSB0 --fqbn esp32:esp32:esp32 tubes_iot_bagianA
```

## Mencatat kejadian
```bash
export PIC=Rio
./label/label.sh start dual_ac "AC2 nyala"
./label/label.sh stop  dual_ac G01_log_ac2_wa.jpg
```
Kejadian `dual_ac` diambil dari laporan nyala/mati AC #2 di grup WA (lihat `PEDOMAN_LABEL.md` §3).

## Pengolahan lanjutan (Minggu 11): dataset_bersih.csv
Notebook `pengolahan/pengolahan_data_tubes.ipynb` mengolah `data/feeds_20261118_1801.csv` + `data/label_log.csv` (tidak diubah):
WIB, kelengkapan dan celah > 5 menit, outlier, resampling 1 menit, label, uji beda kelas, deteksi real-time (MA 10 menit),
ringkasan batch per jam, evaluasi terhadap label, visualisasi, dan database SQLite (`pengolahan/tubes_iot.db`).
```bash
pip install pandas numpy matplotlib scipy jupyter
cd pengolahan && jupyter nbconvert --to notebook --execute --inplace pengolahan_data_tubes.ipynb   # atau Restart & Run All
```
Keluaran: `pengolahan/dataset_bersih.csv` (bahan UAS), `ringkasan_per_jam.csv`, `ringkasan.json`, `gambar/`. Laporan: `laporan/Laporan_Lanjutan_Tubes_IoT_G01_SYNTECH.pdf`.

## Penggunaan AI
Claude (Anthropic) dipakai untuk membantu firmware, skrip analisis, dan draf laporan; rincian, bagian yang dikoreksi/ditolak, dan cara verifikasi ada di Tabel D.1 laporan.

## Keterbatasan dan kontribusi
- **Gangguan dan pengulangan:** gateway publik Wokwi terputus berulang kali (run 1 sampai 5), sehingga Bagian B dijalankan sekali penuh pada ESP32 fisik (16 Nov 2026 16.23 sampai 16.44 WIB). Perangkat Bagian A sempat gagal kirim 19 kali pada 9 Nov (di luar periode analisis).
- **Batasan:** resolusi DHT11 1 °C; kalibrasi perbandingan terhadap termo-higrometer digital tanpa sertifikat (1 Des 2026, 18 pasangan; bias −0,24 °C dan −1,25 %RH, dataset tidak dikoreksi); kelas occupied tidak memiliki kejadian sehingga tidak dipakai; eksperimen protokol di LAN dengan satu run.
- **Peran anggota:** Rio Adi Setiono 40 % (perangkat, firmware, dataset), Krisdiana 30 % (eksperimen protokol), Asa Purwaningsih 30 % (analisis dan laporan); form bertanda tangan ada di folder pengumpulan.
- **Log penggunaan AI:** Tabel D.1 dan Tabel L.2a pada laporan.
