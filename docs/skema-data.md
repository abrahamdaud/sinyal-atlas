# Skema data survei

File: `schema/survey.schema.json` (JSON Schema 2020-12).

## Ringkasan field wajib

```json
{
  "schema_version": "1.0.0",
  "device": { "platform": "android|linux|windows|simulator", "collector_version": "..." },
  "timestamp": "ISO-8601 UTC",
  "observations": [
    {
      "t": "...",
      "lat": 0,
      "lon": 0,
      "networks": [
        {
          "bssid_hmac": "64 hex",
          "ssid_hmac": "64 hex",
          "rssi": -65,
          "channel": 6,
          "freq_mhz": 2437,
          "band": "2.4",
          "security": "WPA2"
        }
      ]
    }
  ]
}
```

## Mode lokasi

- `gps` - lat/lon dari GPS (akurasi rendah indoor)
- `floorplan` - `floor_x` / `floor_y` dari ketukan pengguna pada denah
- `manual` - koordinat dimasukkan manual

## Windows RSSI

Nilai % dari `netsh` dikonversi ke dBm perkiraan dan ditandai `"rssi_estimated": true`.
