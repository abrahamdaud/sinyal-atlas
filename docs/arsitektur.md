# Arsitektur SinyalAtlas

## Prinsip

1. **Client-first**: analisis utama di browser atau skrip lokal; server tidak wajib.
2. **Privasi by design**: identitas jaringan (BSSID/SSID) di-HMAC sebelum keluar perangkat.
3. **Pasif only**: tidak ada transmisi frame manajemen yang mengubah jaringan orang lain.
4. **Dua repo**: publik (kode + demo) dan privat (data asli + Actions).

## Alur data

1. Kolektor (Termux / nmcli / netsh) mengambil scan + lokasi (GPS atau denah).
2. Hasil disimpan lokal sebagai JSON sesuai `schema/survey.schema.json`.
3. Opsional: antrean offline - push ke `sinyal-atlas-data` dengan token fine-grained.
4. Web (GitHub Pages) membaca file yang dipilih pengguna (`<input type=file>`) atau demo JSON.

## Komponen inti (Python)

| Modul | Fungsi |
|-------|--------|
| `core.distance` | Path-loss, kalibrasi LS, redaman tembok |
| `core.filters` | Median + Kalman 1-D |
| `core.positioning` | WLS + particle filter, elips ketidakpastian |
| `core.security` | Label Open/WEP/WPA/WPA2/WPA3, skor Evil Twin heuristik |
| `simulator` | Ground-truth AP, noise, laporan median error |

## Frontend

- Leaflet + OpenStreetMap tiles
- leaflet.heat untuk heatmap RSSI
- Filter band & keamanan di klien
- Siap PWA (manifest sudah ada; service worker Phase 5)

## CI

GitHub Actions menjalankan pytest pada Python 3.10 dan 3.12, plus laporan kalibrasi simulator.
