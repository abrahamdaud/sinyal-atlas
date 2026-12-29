# SinyalAtlas

**Platform pemetaan, analisis, audit keamanan, dan optimasi Wi-Fi**  
Gratis, open source (MIT), tanpa server berbayar. Cocok untuk rumah, kantor, sekolah, dan bahan belajar.

> Hanya **pemindaian pasif**. Tidak ada fitur cracking, deauth, sniffing, jamming, atau akses tanpa izin.

## Fitur (Phase 1 - inti)

| Modul | Status |
|-------|--------|
| Model path-loss + kalibrasi regresi | OK |
| Median filter + Kalman 1-D | OK |
| Estimasi posisi AP (WLS + Particle Filter) + elips ketidakpastian | OK |
| Penolakan geometri buruk / titik kurang | OK |
| Simulator + laporan error median | OK |
| Skema data JSON + HMAC BSSID/SSID | OK |
| Peta Leaflet (OSM) + heatmap + impor file | OK |
| Unit test pytest + CI GitHub Actions | OK |
| Kolektor Android/Linux/Windows | Phase 2 |
| Audit Evil Twin, AI, optimasi kanal | Phase 3-4 |
| PWA offline, ekspor PDF | Phase 5 |

### Akurasi simulator (diukur, bukan klaim)

Dengan skenario 30x30 m, 3 AP, noise sigma~3.5 dB, 30 titik survei (seed=42):

| Metode | Median error |
|--------|----------------|
| Weighted NLS (setelah kalibrasi) | **~1.8 m** |
| Particle filter | **~2.5 m** |

Lihat `data/demo/calibration_report.json` untuk detail per-AP. Angka ini **hanya valid untuk skenario sintetis tersebut**.

## Arsitektur & privasi

- **Repo publik** `sinyal-atlas`: kode, dokumentasi, data demo sintetis. Host di GitHub Pages.
- **Repo privat** `sinyal-atlas-data` (Phase 2): data asli; token fine-grained hanya di Secrets.
- BSSID/SSID disamarkan dengan **HMAC-SHA256** sebelum dikirim ke repo data.
- Jaringan di luar allowlist hanya disimpan sebagai **statistik agregat per kanal**.
- Web memproses file di browser tanpa upload ke server.

## Instalasi cepat

```bash
git clone https://github.com/abrahamdaud/sinyal-atlas.git
cd sinyal-atlas
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest
python -m simulator.calibrate
cd web && python -m http.server 8080
```

Aktifkan GitHub Pages: Settings -> Pages -> branch `main` / folder `/web`.

## Rumus jarak

    d = 10 ** ((RSSI_1m - RSSI) / (10 * n))

## Keterbatasan

- Browser tidak memindai SSID/BSSID/RSSI.
- GPS indoor buruk -> mode denah.
- iOS kolektor tidak didukung.
- Windows RSSI dari % ditandai rssi_estimated.
- Estimasi posisi butuh >= 3 titik tidak segaris.

## Lisensi

MIT (c) 2026 abrahamdaud
