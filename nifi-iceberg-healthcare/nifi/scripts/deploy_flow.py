#!/usr/bin/env python3
"""Deploy Healthcare Ingestion NiFi flow via REST API."""
from __future__ import annotations

import os
import sys
import time
import urllib.parse

import httpx

NIFI_URL = os.environ.get("NIFI_URL", "http://nifi:8080").rstrip("/")
NIFI_USER = os.environ.get("NIFI_USER", "admin")
NIFI_PASSWORD = os.environ.get("NIFI_PASSWORD", "ctsBtRBKHRAx69EqUghvvgavvUtlXDee")
FLOW_NAME = "Healthcare Ingestion"
BUNDLE_STD = {"group": "org.apache.nifi", "artifact": "nifi-standard-nar", "version": "2.0.0"}
BUNDLE_ICEBERG = {"group": "org.apache.nifi", "artifact": "nifi-iceberg-processors-nar", "version": "2.0.0"}
BUNDLE_SCRIPT = {"group": "org.apache.nifi", "artifact": "nifi-scripting-nar", "version": "2.0.0"}

ICEBERG_URI = os.environ.get("ICEBERG_REST_URI", "http://iceberg-rest:8181")
WAREHOUSE = os.environ.get("CATALOG_WAREHOUSE", "s3://healthcare-warehouse/")
S3_ENDPOINT = os.environ.get("S3_ENDPOINT", "http://minio:9000")
S3_KEY = os.environ.get("AWS_ACCESS_KEY_ID", "minioadmin")
S3_SECRET = os.environ.get("AWS_SECRET_ACCESS_KEY", "minioadmin")

ROUTE_PROPS = {
    "Routing Strategy": "Route to Property name",
    "hl7_adt": "${event_type:equals('hl7_adt')}",
    "vitals": "${event_type:equals('vitals')}",
    "medication": "${event_type:equals('medication')}",
    "alert": "${event_type:equals('alert')}",
    "fhir_patient": "${event_type:equals('fhir_patient')}",
}


class NiFiClient:
    def __init__(self):
        self.client = httpx.Client(
            base_url=f"{NIFI_URL}/nifi-api",
            timeout=90.0,
            verify=False,
        )
        token = httpx.post(
            f"{NIFI_URL}/nifi-api/access/token",
            content=urllib.parse.urlencode({"username": NIFI_USER, "password": NIFI_PASSWORD}),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=30.0,
            verify=False,
        )
        token.raise_for_status()
        self.client.headers["Authorization"] = f"Bearer {token.text}"

    def get(self, path: str) -> dict:
        r = self.client.get(path)
        r.raise_for_status()
        return r.json()

    def post(self, path: str, body: dict) -> dict:
        r = self.client.post(path, json=body)
        if r.status_code >= 400:
            raise RuntimeError(f"POST {path}: {r.status_code} {r.text}")
        return r.json()

    def put(self, path: str, body: dict) -> dict:
        r = self.client.put(path, json=body)
        if r.status_code >= 400:
            raise RuntimeError(f"PUT {path}: {r.status_code} {r.text}")
        return r.json()


def wait_for_nifi(max_wait: int = 300) -> None:
    for attempt in range(max_wait // 5):
        try:
            r = httpx.post(
                f"{NIFI_URL}/nifi-api/access/token",
                content=urllib.parse.urlencode({"username": NIFI_USER, "password": NIFI_PASSWORD}),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=5.0,
                verify=False,
            )
            if r.status_code == 200 and r.text:
                print(f"NiFi is ready (attempt {attempt + 1})")
                return
        except Exception as exc:
            print(f"Waiting for NiFi... {exc}")
        time.sleep(5)
    raise RuntimeError("NiFi not ready")


def find_flow(client: NiFiClient, root_id: str) -> str | None:
    data = client.get(f"/flow/process-groups/{root_id}")
    for pg in data.get("processGroupFlow", {}).get("flow", {}).get("processGroups", []):
        if pg.get("component", {}).get("name") == FLOW_NAME:
            return pg["component"]["id"]
    return None


def create_pg(client: NiFiClient, parent_id: str, name: str, x: float, y: float) -> str:
    return client.post(
        f"/process-groups/{parent_id}/process-groups",
        {"revision": {"version": 0}, "component": {"name": name, "position": {"x": x, "y": y}}},
    )["id"]


def create_processor(
    client: NiFiClient,
    pg_id: str,
    ptype: str,
    bundle: dict,
    name: str,
    x: float,
    y: float,
    props: dict,
    scheduling_period: str = "0 sec",
    auto_terminated: list[str] | None = None,
) -> str:
    config: dict = {
        "schedulingPeriod": scheduling_period,
        "schedulingStrategy": "TIMER_DRIVEN",
        "concurrentlySchedulableTaskCount": 1,
        "properties": props,
    }
    if auto_terminated:
        config["autoTerminatedRelationships"] = auto_terminated
    return client.post(
        f"/process-groups/{pg_id}/processors",
        {
            "revision": {"version": 0},
            "component": {
                "type": ptype,
                "bundle": bundle,
                "name": name,
                "position": {"x": x, "y": y},
                "config": config,
            },
        },
    )["id"]


def create_cs(client: NiFiClient, pg_id: str, stype: str, bundle: dict, name: str, props: dict) -> str:
    return client.post(
        f"/process-groups/{pg_id}/controller-services",
        {
            "revision": {"version": 0},
            "component": {"type": stype, "bundle": bundle, "name": name, "properties": props},
        },
    )["id"]


def enable_cs(client: NiFiClient, cs_id: str) -> None:
    entity = client.get(f"/controller-services/{cs_id}")
    rev = entity["revision"]
    client.put(
        f"/controller-services/{cs_id}/run-status",
        {"revision": {"version": rev["version"], "clientId": rev.get("clientId")}, "state": "ENABLED"},
    )


def connect(client: NiFiClient, pg_id: str, src: str, dst: str, rels: list[str]) -> None:
    client.post(
        f"/process-groups/{pg_id}/connections",
        {
            "revision": {"version": 0},
            "component": {
                "source": {"id": src, "groupId": pg_id, "type": "PROCESSOR"},
                "destination": {"id": dst, "groupId": pg_id, "type": "PROCESSOR"},
                "selectedRelationships": rels,
            },
        },
    )


def start_all_processors(client: NiFiClient, pg_id: str) -> None:
    flow = client.get(f"/flow/process-groups/{pg_id}")
    for proc in flow.get("processGroupFlow", {}).get("flow", {}).get("processors", []):
        pid = proc["id"]
        entity = client.get(f"/processors/{pid}")
        rev = entity["revision"]
        client.put(
            f"/processors/{pid}/run-status",
            {"revision": {"version": rev["version"], "clientId": rev.get("clientId")}, "state": "RUNNING"},
        )


def read_jolt(filename: str) -> str:
    with open(f"/opt/nifi/nifi-current/jolt/{filename}") as f:
        return f.read()


def deploy_flow(client: NiFiClient, pg_id: str) -> None:
    catalog_id = create_cs(
        client,
        pg_id,
        "org.apache.nifi.services.iceberg.IcebergRestCatalogService",
        BUNDLE_ICEBERG,
        "Healthcare Iceberg Catalog",
        {
            "catalog-name": "healthcare",
            "uri": ICEBERG_URI,
            "warehouse": WAREHOUSE,
            "s3-endpoint": S3_ENDPOINT,
            "s3-path-style-access": "true",
            "s3-access-key": S3_KEY,
            "s3-secret-key": S3_SECRET,
        },
    )
    reader_id = create_cs(
        client,
        pg_id,
        "org.apache.nifi.json.JsonTreeReader",
        BUNDLE_STD,
        "Healthcare JSON Reader",
        {"schema-access-strategy": "infer-schema"},
    )
    enable_cs(client, catalog_id)
    enable_cs(client, reader_id)

    gen = create_processor(
        client, pg_id,
        "org.apache.nifi.processors.standard.GenerateFlowFile", BUNDLE_STD,
        "Generate Trigger", 0, 300,
        {"File Size": "0B", "Batch Size": "1"},
        scheduling_period="2 sec",
    )
    gen_script = create_processor(
        client, pg_id,
        "org.apache.nifi.processors.script.ExecuteScript", BUNDLE_SCRIPT,
        "Generate Synthetic Event", 200, 300,
        {"Script Engine": "Groovy", "Script File": "/opt/nifi/nifi-current/scripts/generate_synthetic_event.groovy"},
    )
    evaljp = create_processor(
        client, pg_id,
        "org.apache.nifi.processors.standard.EvaluateJsonPath", BUNDLE_STD,
        "Extract Event Attributes", 400, 300,
        {
            "Destination": "flowfile-attribute",
            "event_type": "$.event_type",
            "is_critical": "$.payload.is_critical",
            "severity": "$.payload.severity",
        },
    )
    router1 = create_processor(
        client, pg_id,
        "org.apache.nifi.processors.standard.RouteOnAttribute", BUNDLE_STD,
        "Route By Event Type", 600, 300, ROUTE_PROPS,
        auto_terminated=["unmatched"],
    )
    critical_filter = create_processor(
        client, pg_id,
        "org.apache.nifi.processors.standard.RouteOnAttribute", BUNDLE_STD,
        "Filter Critical Vitals", 800, 150,
        {
            "Routing Strategy": "Route to Property name",
            "critical": "${is_critical:equals('true')}",
            "normal": "${is_critical:equals('false')}",
        },
    )
    obfuscate = create_processor(
        client, pg_id,
        "org.apache.nifi.processors.script.ExecuteScript", BUNDLE_SCRIPT,
        "Obfuscate PII", 1000, 300,
        {"Script Engine": "Groovy", "Script File": "/opt/nifi/nifi-current/scripts/obfuscate_pii.groovy"},
    )
    stamp = create_processor(
        client, pg_id,
        "org.apache.nifi.processors.attributes.UpdateAttribute", BUNDLE_STD,
        "Add Ingest Timestamp", 1200, 300,
        {"ingested_at": "${now():toString()}", "Store State": "Do not store state"},
    )
    router2 = create_processor(
        client, pg_id,
        "org.apache.nifi.processors.standard.RouteOnAttribute", BUNDLE_STD,
        "Route To Iceberg Table", 1400, 300, ROUTE_PROPS,
        auto_terminated=["fhir_patient", "unmatched"],
    )
    log_fhir = create_processor(
        client, pg_id,
        "org.apache.nifi.processors.standard.LogAttribute", BUNDLE_STD,
        "Log FHIR Events", 800, 500,
        {"Log Level": "info", "Attributes to Log": "event_type,patient_id"},
        auto_terminated=["success"],
    )

    def jolt(name: str, spec: str, x: float, y: float) -> str:
        return create_processor(
            client, pg_id,
            "org.apache.nifi.processors.standard.JoltTransformJSON", BUNDLE_STD,
            name, x, y,
            {"Jolt Transform": "jolt-transform-chain", "Jolt Specification": read_jolt(spec)},
        )

    def put_iceberg(name: str, table: str, x: float, y: float) -> str:
        return create_processor(
            client, pg_id,
            "org.apache.nifi.processors.iceberg.PutIceberg", BUNDLE_ICEBERG,
            name, x, y,
            {
                "iceberg-catalog-service": catalog_id,
                "record-reader": reader_id,
                "table-namespace": "healthcare",
                "table-name": table,
                "File Format": "PARQUET",
                "Append Only": "true",
            },
        )

    jolt_enc = jolt("Convert Encounters", "encounters_iceberg.json", 1650, 80)
    jolt_vit = jolt("Convert Vitals", "vitals_iceberg.json", 1650, 220)
    jolt_med = jolt("Convert Medications", "medication_iceberg.json", 1650, 360)
    jolt_alt = jolt("Convert Alerts", "alerts_iceberg.json", 1650, 500)
    put_enc = put_iceberg("PutIceberg Encounters", "patient_encounters", 1900, 80)
    put_vit = put_iceberg("PutIceberg Vitals", "patient_vitals", 1900, 220)
    put_med = put_iceberg("PutIceberg Medications", "medication_orders", 1900, 360)
    put_alt = put_iceberg("PutIceberg Alerts", "clinical_alerts", 1900, 500)

    connect(client, pg_id, gen, gen_script, ["success"])
    connect(client, pg_id, gen_script, evaljp, ["success"])
    connect(client, pg_id, evaljp, router1, ["matched"])
    connect(client, pg_id, router1, critical_filter, ["vitals"])
    connect(client, pg_id, critical_filter, obfuscate, ["critical", "normal"])
    connect(client, pg_id, router1, obfuscate, ["hl7_adt", "medication", "alert"])
    connect(client, pg_id, router1, log_fhir, ["fhir_patient"])
    connect(client, pg_id, obfuscate, stamp, ["success"])
    connect(client, pg_id, stamp, router2, ["success"])
    connect(client, pg_id, router2, jolt_enc, ["hl7_adt"])
    connect(client, pg_id, router2, jolt_vit, ["vitals"])
    connect(client, pg_id, router2, jolt_med, ["medication"])
    connect(client, pg_id, router2, jolt_alt, ["alert"])
    connect(client, pg_id, jolt_enc, put_enc, ["success"])
    connect(client, pg_id, jolt_vit, put_vit, ["success"])
    connect(client, pg_id, jolt_med, put_med, ["success"])
    connect(client, pg_id, jolt_alt, put_alt, ["success"])

    start_all_processors(client, pg_id)
    print("All processors started.")


def main() -> None:
    wait_for_nifi()
    client = NiFiClient()
    root_id = client.get("/flow/process-groups/root")["processGroupFlow"]["id"]
    existing = find_flow(client, root_id)
    if existing:
        print(f"Flow exists ({existing}), starting processors...")
        start_all_processors(client, existing)
        return
    pg_id = create_pg(client, root_id, FLOW_NAME, 200, 200)
    print(f"Created process group {pg_id}")
    deploy_flow(client, pg_id)
    print("Healthcare Ingestion flow deployed successfully.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Deploy failed: {exc}", file=sys.stderr)
        sys.exit(1)
