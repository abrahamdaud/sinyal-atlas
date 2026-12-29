# Privasi & keamanan data

## Yang kami lakukan

- **HMAC-SHA256** pada BSSID dan SSID dengan salt lokal sebelum data dikirim ke repo privat.
- Salt dan token **tidak pernah** di-commit; hanya environment / GitHub Secrets.
- Jaringan di luar allowlist pengguna hanya masuk statistik agregat (channel occupancy, security counts).
- Pemrosesan file survei di browser: data tidak diunggah ke server SinyalAtlas (karena tidak ada server aplikasi).

## Yang tidak kami lakukan

- Tidak menyimpan raw BSSID/SSID di repo publik.
- Tidak menyediakan cracking, deauth, packet injection, jamming, atau fitur akses tanpa izin.
- Tidak mengirim lokasi atau identitas jaringan ke layanan pihak ketiga kecuali pengguna secara eksplisit mengaktifkan ringkasan Gemini (hanya statistik agregat).

## Rekomendasi pengguna

1. Gunakan allowlist untuk mesh / AP milik sendiri agar tidak terflag sebagai Evil Twin.
2. Jangan commit file `.env` atau hasil scan mentah ke repo publik.
3. Untuk data sensitif, tetap di perangkat atau di repo privat `sinyal-atlas-data`.
