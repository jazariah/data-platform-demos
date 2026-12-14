"""
Synthetic security event generator: baseline noise + scripted attack scenarios.
"""
from __future__ import annotations

import hashlib
import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from .geo_data import COUNTRY_CENTROIDS, COUNTRY_CODES

# Demo watchlist — any hit bumps threat_score and sets watchlist_hit
WATCHLIST_IPS = frozenset(
    {
        "185.220.101.45",
        "45.142.212.61",
        "192.0.2.100",  # TEST-NET-1 style stand-in
        "203.0.113.77",
    }
)

HOSTNAMES = [
    "corp-laptop-042",
    "vpn-gw-west-01",
    "file-srv-finance",
    "dc01.corp.internal",
    "web-prod-07",
    "hr-workstation-12",
    "dev-k8s-node-03",
    "sql-legacy-01",
]

USERNAMES = [
    "jdoe",
    "asmith",
    "mgarcia",
    "svc_backup",
    "svc_jenkins",
    "admin",
    "contractor_blee",
    "intern_ckim",
    "root",
    "app_runtime",
]

MALWARE_FAMILIES = ["Emotet", "CobaltStrike", "QakBot", "RedLine", "AgentTesla", "Mirai"]


def _random_public_ipv4() -> str:
    # Avoid reserved / documentation blocks for realism
    first_octets = [random.randint(1, 223)]
    while first_octets[0] in (10, 127, 169, 172, 192, 0):
        first_octets = [random.randint(1, 223)]
    return ".".join(str(x) for x in first_octets + [random.randint(0, 255) for _ in range(3)])


def _private_ipv4() -> str:
    return f"10.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"


def _country_for_ip(ip: str) -> str:
    h = int(hashlib.sha256(ip.encode()).hexdigest(), 16)
    return COUNTRY_CODES[h % len(COUNTRY_CODES)]


def _location_for_country(code: str) -> dict[str, float]:
    lat, lon = COUNTRY_CENTROIDS.get(code, COUNTRY_CENTROIDS["UNKNOWN"])
    jitter = lambda v: max(-90.0, min(90.0, v + random.uniform(-2.5, 2.5)))
    lon_j = max(-180.0, min(180.0, lon + random.uniform(-3.5, 3.5)))
    return {"lat": jitter(lat), "lon": lon_j}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass
class EventBuilder:
    """Builds a single log document with watchlist + simple rule tagging."""

    base_time: datetime = field(default_factory=_now)

    def _apply_watchlist(self, doc: dict[str, Any]) -> dict[str, Any]:
        sip = doc.get("source_ip", "")
        if sip in WATCHLIST_IPS:
            doc["watchlist_hit"] = True
            doc["threat_score"] = min(100, int(doc.get("threat_score", 0)) + 35)
            flags = list(doc.get("anomaly_flags") or [])
            flags.append("watchlist_ip")
            doc["anomaly_flags"] = flags
        else:
            doc.setdefault("watchlist_hit", False)
        return doc

    def _apply_detection_rules(self, doc: dict[str, Any]) -> dict[str, Any]:
        rules: list[str] = []
        if doc.get("event_type") == "auth_failure" and int(doc.get("threat_score", 0)) >= 40:
            rules.append("AUTH_BRUTE_FORCE_THRESHOLD")
        if doc.get("event_type") == "malware_alert":
            rules.append("MALWARE_SIGNATURE_MATCH")
        if doc.get("bytes_transferred", 0) > 500_000_000:
            rules.append("LARGE_EXFIL_CANDIDATE")
        if doc.get("event_type") == "privilege_escalation":
            rules.append("PRIV_ESC_MONITOR")
        if doc.get("anomaly_flags") and "impossible_travel" in doc["anomaly_flags"]:
            rules.append("IMPOSSIBLE_TRAVEL_LOGIN")
        if doc.get("event_type") == "port_scan":
            rules.append("PORT_SCAN_HEURISTIC")
        if rules:
            doc["detection_rule"] = rules[0]
        return doc

    def baseline_event(self) -> dict[str, Any]:
        t = self.base_time + timedelta(seconds=random.randint(0, 2))
        source_ip = _random_public_ipv4()
        dest_ip = _private_ipv4()
        country = _country_for_ip(source_ip)
        etype = random.choices(
            [
                "firewall_allow",
                "firewall_deny",
                "vpn_login",
                "auth_success",
                "auth_failure",
                "dns_query",
                "file_download",
            ],
            weights=[35, 8, 12, 25, 5, 10, 5],
            k=1,
        )[0]
        severity = "low"
        threat = random.randint(0, 15)
        action = "allow"
        if etype == "firewall_deny":
            action = "deny"
            severity = "medium"
            threat = random.randint(10, 35)
        elif etype == "auth_failure":
            action = "block"
            severity = "medium"
            threat = random.randint(15, 40)
        bytes_xfer = random.randint(64, 50_000_000) if etype == "file_download" else random.randint(0, 9000)

        doc: dict[str, Any] = {
            "@timestamp": _iso(t),
            "timestamp": _iso(t),
            "source_ip": source_ip,
            "destination_ip": dest_ip,
            "username": random.choice(USERNAMES),
            "hostname": random.choice(HOSTNAMES),
            "event_type": etype,
            "severity": severity,
            "country": country,
            "bytes_transferred": bytes_xfer,
            "action": action,
            "threat_score": threat,
            "destination_port": random.choice([22, 80, 443, 3389, 53, 445, 8080]),
            "protocol": random.choice(["TCP", "UDP", "ICMP"]),
            "message": f"{etype} observed for {random.choice(USERNAMES)}@{random.choice(HOSTNAMES)}",
            "location": _location_for_country(country),
            "geo_enriched": True,
            "anomaly_flags": [],
            "watchlist_hit": False,
        }
        return self._apply_detection_rules(self._apply_watchlist(doc))

    # --- Attack scenarios ---

    def scenario_failed_login_storm(self) -> list[dict[str, Any]]:
        attacker = _random_public_ipv4()
        victim_ip = _private_ipv4()
        country = _country_for_ip(attacker)
        events: list[dict[str, Any]] = []
        base = self.base_time
        for i in range(random.randint(25, 60)):
            t = base + timedelta(seconds=i)
            doc = {
                "@timestamp": _iso(t),
                "timestamp": _iso(t),
                "source_ip": attacker,
                "destination_ip": victim_ip,
                "username": random.choice(USERNAMES),
                "hostname": "vpn-gw-west-01",
                "event_type": "auth_failure",
                "severity": "high",
                "country": country,
                "bytes_transferred": random.randint(200, 800),
                "action": "deny",
                "threat_score": min(100, 55 + i // 3),
                "destination_port": 443,
                "protocol": "TCP",
                "message": "Repeated VPN authentication failure (storm)",
                "location": _location_for_country(country),
                "geo_enriched": True,
                "anomaly_flags": ["failed_login_burst"],
                "watchlist_hit": False,
            }
            events.append(self._apply_detection_rules(self._apply_watchlist(doc)))
        return events

    def scenario_credential_stuffing(self) -> list[dict[str, Any]]:
        attacker = _random_public_ipv4()
        country = _country_for_ip(attacker)
        events: list[dict[str, Any]] = []
        base = self.base_time
        for i in range(random.randint(40, 90)):
            t = base + timedelta(milliseconds=50 * i)
            user = f"user_{uuid.uuid4().hex[:8]}"
            doc = {
                "@timestamp": _iso(t),
                "timestamp": _iso(t),
                "source_ip": attacker,
                "destination_ip": _private_ipv4(),
                "username": user,
                "hostname": "web-prod-07",
                "event_type": "auth_failure",
                "severity": "high",
                "country": country,
                "bytes_transferred": random.randint(100, 400),
                "action": "deny",
                "threat_score": min(100, 48 + (i % 20)),
                "destination_port": 443,
                "protocol": "TCP",
                "message": "Credential stuffing attempt — rotating usernames",
                "location": _location_for_country(country),
                "geo_enriched": True,
                "anomaly_flags": ["credential_stuffing"],
                "watchlist_hit": False,
            }
            events.append(self._apply_detection_rules(self._apply_watchlist(doc)))
        return events

    def scenario_malware_beaconing(self) -> list[dict[str, Any]]:
        host = random.choice(HOSTNAMES)
        internal = _private_ipv4()
        c2 = _random_public_ipv4()
        country = _country_for_ip(c2)
        family = random.choice(MALWARE_FAMILIES)
        events: list[dict[str, Any]] = []
        base = self.base_time
        for i in range(12):
            t = base + timedelta(minutes=5 * i)
            doc = {
                "@timestamp": _iso(t),
                "timestamp": _iso(t),
                "source_ip": internal,
                "destination_ip": c2,
                "username": "app_runtime",
                "hostname": host,
                "event_type": "malware_alert",
                "severity": "critical",
                "country": country,
                "bytes_transferred": random.randint(500, 2000),
                "action": "alert",
                "threat_score": 92,
                "destination_port": 443,
                "protocol": "TCP",
                "message": f"Beaconing pattern to C2 — family={family}",
                "location": _location_for_country("US"),
                "geo_enriched": True,
                "anomaly_flags": ["beaconing_interval", "rare_destination"],
                "watchlist_hit": False,
            }
            events.append(self._apply_detection_rules(self._apply_watchlist(doc)))
        return events

    def scenario_large_download(self) -> dict[str, Any]:
        t = self.base_time
        sip = _private_ipv4()
        dip = _random_public_ipv4()
        country = _country_for_ip(dip)
        doc = {
            "@timestamp": _iso(t),
            "timestamp": _iso(t),
            "source_ip": sip,
            "destination_ip": dip,
            "username": random.choice(USERNAMES),
            "hostname": random.choice(HOSTNAMES),
            "event_type": "file_download",
            "severity": "high",
            "country": country,
            "bytes_transferred": random.randint(600_000_000, 1_200_000_000),
            "action": "allow",
            "threat_score": 78,
            "destination_port": 443,
            "protocol": "TCP",
            "message": "Unusually large outbound download session",
            "location": _location_for_country(country),
            "geo_enriched": True,
            "anomaly_flags": ["large_transfer"],
            "watchlist_hit": False,
        }
        return self._apply_detection_rules(self._apply_watchlist(doc))

    def scenario_privilege_escalation(self) -> dict[str, Any]:
        t = self.base_time
        sip = _private_ipv4()
        doc = {
            "@timestamp": _iso(t),
            "timestamp": _iso(t),
            "source_ip": sip,
            "destination_ip": _private_ipv4(),
            "username": "intern_ckim",
            "hostname": "corp-laptop-042",
            "event_type": "privilege_escalation",
            "severity": "critical",
            "country": "US",
            "bytes_transferred": 0,
            "action": "alert",
            "threat_score": 88,
            "destination_port": 0,
            "protocol": "LOCAL",
            "message": "sudo escalation to root from unexpected session",
            "location": _location_for_country("US"),
            "geo_enriched": True,
            "anomaly_flags": ["priv_esc_local"],
            "watchlist_hit": False,
        }
        return self._apply_detection_rules(self._apply_watchlist(doc))

    def scenario_impossible_travel(self) -> list[dict[str, Any]]:
        user = "asmith"
        t0 = self.base_time
        t1 = t0 + timedelta(minutes=12)
        e1 = {
            "@timestamp": _iso(t0),
            "timestamp": _iso(t0),
            "source_ip": _random_public_ipv4(),
            "destination_ip": _private_ipv4(),
            "username": user,
            "hostname": "vpn-gw-west-01",
            "event_type": "auth_success",
            "severity": "low",
            "country": "US",
            "bytes_transferred": 1200,
            "action": "allow",
            "threat_score": 8,
            "destination_port": 443,
            "protocol": "TCP",
            "message": "VPN login success",
            "location": _location_for_country("US"),
            "geo_enriched": True,
            "anomaly_flags": [],
            "watchlist_hit": False,
        }
        e2 = {
            "@timestamp": _iso(t1),
            "timestamp": _iso(t1),
            "source_ip": _random_public_ipv4(),
            "destination_ip": _private_ipv4(),
            "username": user,
            "hostname": "vpn-gw-west-01",
            "event_type": "auth_success",
            "severity": "medium",
            "country": "JP",
            "bytes_transferred": 900,
            "action": "allow",
            "threat_score": 62,
            "destination_port": 443,
            "protocol": "TCP",
            "message": "VPN login success shortly after distant geography",
            "location": _location_for_country("JP"),
            "geo_enriched": True,
            "anomaly_flags": ["impossible_travel"],
            "watchlist_hit": False,
        }
        return [
            self._apply_detection_rules(self._apply_watchlist(e1)),
            self._apply_detection_rules(self._apply_watchlist(e2)),
        ]

    def scenario_port_scan(self) -> list[dict[str, Any]]:
        scanner = _random_public_ipv4()
        target = _private_ipv4()
        country = _country_for_ip(scanner)
        events: list[dict[str, Any]] = []
        base = self.base_time
        ports = list(range(20, 120))
        random.shuffle(ports)
        for i, p in enumerate(ports[: random.randint(35, 80)]):
            t = base + timedelta(milliseconds=30 * i)
            doc = {
                "@timestamp": _iso(t),
                "timestamp": _iso(t),
                "source_ip": scanner,
                "destination_ip": target,
                "username": "unknown",
                "hostname": "edge-fw-01",
                "event_type": "port_scan",
                "severity": "high",
                "country": country,
                "bytes_transferred": 40,
                "action": "deny",
                "threat_score": min(100, 50 + i // 2),
                "destination_port": p,
                "protocol": "TCP",
                "message": "Sequential SYN probes across many ports",
                "location": _location_for_country(country),
                "geo_enriched": True,
                "anomaly_flags": ["port_sweep"],
                "watchlist_hit": False,
            }
            events.append(self._apply_detection_rules(self._apply_watchlist(doc)))
        return events

    def scenario_watchlist_activity(self) -> dict[str, Any]:
        """Force a hit against a known-bad IP for demo alerting."""
        ip = random.choice(list(WATCHLIST_IPS))
        t = self.base_time
        country = _country_for_ip(ip)
        doc = {
            "@timestamp": _iso(t),
            "timestamp": _iso(t),
            "source_ip": ip,
            "destination_ip": _private_ipv4(),
            "username": "svc_backup",
            "hostname": random.choice(HOSTNAMES),
            "event_type": "firewall_deny",
            "severity": "critical",
            "country": country,
            "bytes_transferred": random.randint(64, 2000),
            "action": "deny",
            "threat_score": 70,
            "destination_port": 445,
            "protocol": "TCP",
            "message": "Inbound connection attempt from watchlisted address",
            "location": _location_for_country(country),
            "geo_enriched": True,
            "anomaly_flags": ["tor_exit_like"],
            "watchlist_hit": False,
        }
        return self._apply_detection_rules(self._apply_watchlist(doc))


def generate_batch(size: int) -> list[dict[str, Any]]:
    """Mix normal traffic with weighted attack scenarios."""
    out: list[dict[str, Any]] = []
    scenarios = [
        ("storm", 0.04),
        ("stuffing", 0.03),
        ("beacon", 0.02),
        ("exfil", 0.03),
        ("priv", 0.02),
        ("travel", 0.02),
        ("scan", 0.03),
        ("watch", 0.01),
    ]
    while len(out) < size:
        roll = random.random()
        eb = EventBuilder()
        cumulative = 0.0
        picked = None
        for name, p in scenarios:
            cumulative += p
            if roll < cumulative:
                picked = name
                break
        if picked == "storm":
            out.extend(eb.scenario_failed_login_storm())
        elif picked == "stuffing":
            out.extend(eb.scenario_credential_stuffing())
        elif picked == "beacon":
            out.extend(eb.scenario_malware_beaconing())
        elif picked == "exfil":
            out.append(eb.scenario_large_download())
        elif picked == "priv":
            out.append(eb.scenario_privilege_escalation())
        elif picked == "travel":
            out.extend(eb.scenario_impossible_travel())
        elif picked == "scan":
            out.extend(eb.scenario_port_scan())
        elif picked == "watch":
            out.append(eb.scenario_watchlist_activity())
        else:
            for _ in range(min(25, size - len(out))):
                out.append(EventBuilder().baseline_event())
        # pad with baseline
        if len(out) >= size:
            break
    return out[:size]
