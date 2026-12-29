"""Security labeling and lightweight Evil Twin scoring.

Hanya analisis pasif berdasarkan metadata yang dikumpulkan.
Tidak ada fitur cracking, deauth, sniffing, atau jamming.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence


@dataclass
class SecurityLabel:
    raw: str
    normalized: str  # Open | WEP | WPA | WPA2 | WPA3 | WPA2/WPA3 | Unknown
    is_open: bool
    is_legacy_weak: bool  # WEP or pure WPA
    score: int  # 0 (sangat lemah) - 100 (kuat)


def classify_security(raw: str | None) -> SecurityLabel:
    """Normalisasi string keamanan dari berbagai OS/kolektor."""
    if not raw:
        return SecurityLabel(raw="", normalized="Unknown", is_open=False, is_legacy_weak=False, score=50)

    s = raw.strip().upper().replace("-", "").replace("_", "").replace(" ", "")

    if s in ("OPEN", "NONE", "ESS", "IBSS"):
        return SecurityLabel(raw=raw, normalized="Open", is_open=True, is_legacy_weak=True, score=0)
    if "WEP" in s:
        return SecurityLabel(raw=raw, normalized="WEP", is_open=False, is_legacy_weak=True, score=10)
    if "WPA3" in s and "WPA2" in s:
        return SecurityLabel(raw=raw, normalized="WPA2/WPA3", is_open=False, is_legacy_weak=False, score=95)
    if "WPA3" in s:
        return SecurityLabel(raw=raw, normalized="WPA3", is_open=False, is_legacy_weak=False, score=100)
    if "WPA2" in s or "RSN" in s or "CCMP" in s:
        return SecurityLabel(raw=raw, normalized="WPA2", is_open=False, is_legacy_weak=False, score=80)
    if "WPA" in s or "TKIP" in s:
        return SecurityLabel(raw=raw, normalized="WPA", is_open=False, is_legacy_weak=True, score=40)

    return SecurityLabel(raw=raw, normalized="Unknown", is_open=False, is_legacy_weak=False, score=50)


@dataclass
class EvilTwinScore:
    score: float  # 0.0 - 1.0
    reasons: list[str] = field(default_factory=list)
    is_suspect: bool = False

    def to_dict(self) -> dict:
        return {
            "score": round(self.score, 3),
            "is_suspect": self.is_suspect,
            "reasons": self.reasons,
        }


def score_evil_twin(
    ssid_hmac: str,
    bssid_hmac: str,
    security: str,
    channel: int,
    rssi: float,
    known_allowlist: Sequence[dict] | None = None,
    same_ssid_others: Sequence[dict] | None = None,
) -> EvilTwinScore:
    """Skor dugaan Evil Twin berdasarkan heuristik pasif.

    Heuristik (bukan deteksi pasti):
    - SSID sama dengan jaringan allowlist tetapi BSSID berbeda
    - Keamanan lebih lemah dari yang diharapkan (Open/WEP vs WPA2+)
    - Channel tidak biasa untuk band yang sama
    - RSSI sangat kuat di lokasi yang tidak seharusnya (perlu konteks posisi)

    allowlist item: {"ssid_hmac", "bssid_hmac", "expected_security", "channels"}
    same_ssid_others: list observasi lain dengan ssid_hmac sama
    """
    reasons: list[str] = []
    score = 0.0

    allow = list(known_allowlist or [])
    others = list(same_ssid_others or [])

    # Cek allowlist: SSID dikenal tapi BSSID tidak cocok
    matching_ssid = [a for a in allow if a.get("ssid_hmac") == ssid_hmac]
    if matching_ssid:
        known_bssids = {a.get("bssid_hmac") for a in matching_ssid}
        if bssid_hmac not in known_bssids:
            score += 0.45
            reasons.append("SSID ada di allowlist tetapi BSSID tidak dikenali")

        expected_sec = matching_ssid[0].get("expected_security", "WPA2")
        label = classify_security(security)
        exp_label = classify_security(expected_sec)
        if label.score < exp_label.score - 20:
            score += 0.30
            reasons.append(
                f"Keamanan lebih lemah dari yang diharapkan "
                f"({label.normalized} vs {exp_label.normalized})"
            )

        expected_channels = matching_ssid[0].get("channels") or []
        if expected_channels and channel not in expected_channels:
            score += 0.10
            reasons.append(f"Channel {channel} tidak termasuk channel yang diharapkan {expected_channels}")

    # Banyak BSSID berbeda untuk SSID yang sama (bisa mesh legimit, tapi flag)
    unique_bssids = {o.get("bssid_hmac") for o in others if o.get("bssid_hmac")}
    unique_bssids.add(bssid_hmac)
    if len(unique_bssids) >= 4 and not matching_ssid:
        score += 0.05
        reasons.append(f"Terdapat {len(unique_bssids)} BSSID berbeda untuk SSID yang sama")

    # Open network dengan SSID yang terlihat "resmi"
    label = classify_security(security)
    if label.is_open and matching_ssid:
        score += 0.25
        reasons.append("Jaringan Open padahal SSID ada di allowlist (sangat mencurigakan)")

    score = min(score, 1.0)
    is_suspect = score >= 0.40

    if not reasons and score == 0.0:
        reasons.append("Tidak ada indikator mencurigakan berdasarkan data pasif")

    return EvilTwinScore(score=score, reasons=reasons, is_suspect=is_suspect)
