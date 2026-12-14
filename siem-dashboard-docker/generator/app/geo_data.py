"""
Approximate country centroids for geo_point in OpenSearch Dashboard maps.
Synthetic IPs are mapped to countries via hashing for stable enrichment.
"""
from __future__ import annotations

# lat, lon — rough geographic centers for demo visualization only
COUNTRY_CENTROIDS: dict[str, tuple[float, float]] = {
    "US": (39.8283, -98.5795),
    "GB": (54.7023, -3.2766),
    "DE": (51.1657, 10.4515),
    "FR": (46.6034, 1.8883),
    "JP": (36.2048, 138.2529),
    "BR": (-14.235, -51.9253),
    "IN": (20.5937, 78.9629),
    "CN": (35.8617, 104.1954),
    "RU": (61.524, 105.3188),
    "NL": (52.1326, 5.2913),
    "CA": (56.1304, -106.3468),
    "AU": (-25.2744, 133.7751),
    "KR": (35.9078, 127.7669),
    "MX": (23.6345, -102.5528),
    "IT": (41.8719, 12.5674),
    "ES": (40.4637, -3.7492),
    "PL": (51.9194, 19.1451),
    "SE": (60.1282, 18.6435),
    "SG": (1.3521, 103.8198),
    "UNKNOWN": (0.0, 0.0),
}

COUNTRY_CODES = list(COUNTRY_CENTROIDS.keys())
