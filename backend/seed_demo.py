"""POST sample print logs to a running API (stdlib only)."""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")

SAMPLES = [
    {
        "username": "Admin",
        "device_name": "CKP-DESKTOP",
        "ip_address": "192.168.1.131",
        "printer_name": "HP Smart Tank 660-670 series [12607E]",
        "document_name": "Quarterly_Report.pdf",
        "pages": 12,
        "print_type": "Color, Double-Sided (Duplex)",
    },
    {
        "username": "Admin",
        "device_name": "CKP-DESKTOP",
        "ip_address": "192.168.1.131",
        "printer_name": "HP Smart Tank 660-670 series",
        "document_name": "Invoice_May.pdf",
        "pages": 2,
        "print_type": "Monochrome, Single-Sided (Simplex)",
    },
    {
        "username": "guest",
        "device_name": "LAPTOP-01",
        "ip_address": "192.168.1.50",
        "printer_name": "HP Smart Tank 660-670 series [12607E]",
        "document_name": "scan_001.png",
        "pages": 1,
        "print_type": "Color, Single-Sided (Simplex)",
    },
]


def post(payload: dict) -> None:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE}/log-print",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        if resp.status not in (200, 201):
            raise SystemExit(f"Unexpected status {resp.status}")


def main() -> int:
    for row in SAMPLES:
        try:
            post(row)
            print("OK:", row.get("document_name") or row.get("username"))
        except urllib.error.HTTPError as e:
            print("HTTP error:", e.code, e.read().decode()[:500])
            return 1
        except urllib.error.URLError as e:
            print("Is the API running?", e)
            return 1
    print("Seeded", len(SAMPLES), "rows at", BASE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
