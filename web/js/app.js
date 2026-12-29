/* SinyalAtlas web viewer - client-side only, no upload of raw data */
(function () {
  "use strict";

  const map = L.map("map", { zoomControl: true }).setView([-6.2, 106.8167], 17);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap",
    maxZoom: 20,
  }).addTo(map);

  let heatLayer = null;
  let markersLayer = L.layerGroup().addTo(map);
  let currentSurvey = null;

  const el = {
    stats: document.getElementById("stats"),
    band: document.getElementById("filter-band"),
    sec: document.getElementById("filter-sec"),
    heatmap: document.getElementById("mode-heatmap"),
    floorplan: document.getElementById("mode-floorplan"),
    netList: document.getElementById("network-list"),
    netSection: document.getElementById("network-list-section"),
    fileInput: document.getElementById("file-input"),
  };

  function hmacShort(h) {
    return h ? h.slice(0, 8) + "..." : "-";
  }

  function collectNetworks(survey) {
    const byBssid = new Map();
    for (const obs of survey.observations || []) {
      for (const n of obs.networks || []) {
        const key = n.bssid_hmac;
        if (!byBssid.has(key)) {
          byBssid.set(key, {
            bssid_hmac: key,
            ssid_hmac: n.ssid_hmac,
            security: n.security || "Unknown",
            band: n.band,
            channel: n.channel,
            rssi_samples: [],
            points: [],
          });
        }
        const entry = byBssid.get(key);
        entry.rssi_samples.push(n.rssi);
        entry.points.push({
          lat: obs.lat,
          lon: obs.lon,
          floor_x: obs.floor_x,
          floor_y: obs.floor_y,
          rssi: n.rssi,
        });
      }
    }
    return [...byBssid.values()];
  }

  function filterNets(nets) {
    const band = el.band.value;
    const sec = el.sec.value;
    return nets.filter((n) => {
      if (band !== "all" && n.band !== band) return false;
      if (sec !== "all" && !(n.security || "").includes(sec)) return false;
      return true;
    });
  }

  function render(survey) {
    currentSurvey = survey;
    markersLayer.clearLayers();
    if (heatLayer) {
      map.removeLayer(heatLayer);
      heatLayer = null;
    }

    const nets = filterNets(collectNetworks(survey));
    const heatPts = [];
    const bounds = [];

    for (const n of nets) {
      for (const p of n.points) {
        const lat = p.lat;
        const lon = p.lon;
        bounds.push([lat, lon]);
        const intensity = Math.max(0, Math.min(1, (p.rssi + 90) / 60));
        heatPts.push([lat, lon, intensity]);

        const color =
          n.security === "Open" || n.security === "WEP"
            ? "#f87171"
            : n.security.includes("WPA3")
            ? "#22c55e"
            : "#38bdf8";

        L.circleMarker([lat, lon], {
          radius: 5,
          color,
          fillColor: color,
          fillOpacity: 0.7,
          weight: 1,
        })
          .bindPopup(
            "<b>BSSID</b> " + hmacShort(n.bssid_hmac) + "<br/>" +
              "<b>SSID</b> " + hmacShort(n.ssid_hmac) + "<br/>" +
              "<b>RSSI</b> " + p.rssi + " dBm<br/>" +
              "<b>Ch</b> " + n.channel + " (" + n.band + " GHz)<br/>" +
              "<b>Sec</b> " + n.security
          )
          .addTo(markersLayer);
      }
    }

    if (el.heatmap.checked && heatPts.length) {
      heatLayer = L.heatLayer(heatPts, {
        radius: 25,
        blur: 18,
        maxZoom: 18,
        gradient: { 0.2: "#3b82f6", 0.5: "#22c55e", 0.8: "#eab308", 1: "#ef4444" },
      }).addTo(map);
    }

    if (bounds.length) {
      map.fitBounds(bounds, { padding: [30, 30], maxZoom: 18 });
    }

    const allNets = collectNetworks(survey);
    const openCount = allNets.filter((n) => n.security === "Open").length;
    el.stats.innerHTML =
      "<ul>" +
      "<li>Observasi: <span class=\"num\">" + survey.observations.length + "</span></li>" +
      "<li>Jaringan unik: <span class=\"num\">" + allNets.length + "</span></li>" +
      "<li>Open / lemah: <span class=\"num\">" + openCount + "</span></li>" +
      "<li>Mode: " + (survey.location_mode || "gps") + "</li>" +
      "<li>Platform: " + (survey.device && survey.device.platform ? survey.device.platform : "-") + "</li>" +
      "</ul>";

    el.netSection.hidden = false;
    el.netList.innerHTML = nets
      .slice(0, 40)
      .map((n) => {
        const avg =
          n.rssi_samples.reduce((a, b) => a + b, 0) / n.rssi_samples.length;
        const cls =
          n.security === "Open" || n.security === "WEP" ? "sec-open" : "sec-ok";
        return "<li><span class=\"" + cls + "\">" + n.security + "</span>" +
          "<span>" + hmacShort(n.bssid_hmac) + " · " + avg.toFixed(0) + " dBm · ch" + n.channel + "</span></li>";
      })
      .join("");
  }

  async function loadDemo() {
    const res = await fetch("data/demo_survey.json");
    if (!res.ok) throw new Error("Gagal memuat demo");
    const data = await res.json();
    render(data);
  }

  function parseCSV(text) {
    const lines = text.trim().split(/\r?\n/);
    if (lines.length < 2) throw new Error("CSV kosong");
    const header = lines[0].toLowerCase().split(",").map((h) => h.trim());
    const idx = (names) => {
      for (const n of names) {
        const i = header.indexOf(n);
        if (i >= 0) return i;
      }
      return -1;
    };
    const iLat = idx(["lat", "latitude", "y"]);
    const iLon = idx(["lon", "lng", "longitude", "x"]);
    const iRssi = idx(["rssi", "signal", "level"]);
    const iCh = idx(["channel", "chan"]);
    const iSec = idx(["security", "authmode", "capabilities"]);
    const iBssid = idx(["bssid", "mac"]);
    const iSsid = idx(["ssid", "essid"]);
    if (iLat < 0 || iLon < 0 || iRssi < 0) {
      throw new Error("CSV perlu kolom lat, lon, rssi");
    }

    const observations = [];
    for (let li = 1; li < lines.length; li++) {
      const cols = lines[li].split(",");
      const lat = parseFloat(cols[iLat]);
      const lon = parseFloat(cols[iLon]);
      const rssi = parseFloat(cols[iRssi]);
      if (Number.isNaN(lat) || Number.isNaN(lon) || Number.isNaN(rssi)) continue;
      const bssid = iBssid >= 0 ? cols[iBssid].trim() : "unknown-" + li;
      const ssid = iSsid >= 0 ? cols[iSsid].trim() : "";
      const fakeHmac = (s) =>
        Array.from(s)
          .reduce((a, c) => a + c.charCodeAt(0), 0)
          .toString(16)
          .padStart(64, "0")
          .slice(0, 64);
      observations.push({
        t: new Date().toISOString(),
        lat,
        lon,
        networks: [
          {
            bssid_hmac: fakeHmac(bssid),
            ssid_hmac: fakeHmac(ssid),
            rssi,
            channel: iCh >= 0 ? parseInt(cols[iCh], 10) || 1 : 1,
            freq_mhz: 2412,
            band: "2.4",
            security: iSec >= 0 ? cols[iSec].trim() || "Unknown" : "Unknown",
          },
        ],
      });
    }
    return {
      schema_version: "1.0.0",
      device: { platform: "import", collector_version: "0.1.0" },
      timestamp: new Date().toISOString(),
      location_mode: "gps",
      observations,
    };
  }

  document.getElementById("btn-demo").addEventListener("click", () => {
    loadDemo().catch((e) => alert(e.message));
  });

  document.getElementById("btn-import").addEventListener("click", () => {
    el.fileInput.click();
  });

  el.fileInput.addEventListener("change", async (ev) => {
    const file = ev.target.files && ev.target.files[0];
    if (!file) return;
    const text = await file.text();
    try {
      let data;
      if (file.name.endsWith(".json")) {
        data = JSON.parse(text);
      } else {
        data = parseCSV(text);
      }
      render(data);
    } catch (e) {
      alert("Gagal memproses file: " + e.message);
    }
    el.fileInput.value = "";
  });

  el.band.addEventListener("change", () => currentSurvey && render(currentSurvey));
  el.sec.addEventListener("change", () => currentSurvey && render(currentSurvey));
  el.heatmap.addEventListener("change", () => currentSurvey && render(currentSurvey));

  document.getElementById("btn-theme").addEventListener("click", () => {
    document.body.classList.toggle("dark");
    document.body.classList.toggle("light");
  });

  loadDemo().catch(function () {});
})();
