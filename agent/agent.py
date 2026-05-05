"""
Windows print spooler monitor: detects new jobs via win32print, POSTs to /log-print.

Run (from this folder):
  pip install -r requirements.txt
  python agent.py

After deploying the API, set api_base_url in config.json to your public URL (https://...).
"""

from __future__ import annotations

import json
import logging
import os
import socket
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Set, Tuple

import requests

try:
    import win32print
except ImportError:
    win32print = None  # type: ignore

CONFIG_PATH = Path(__file__).resolve().parent / "config.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("print-agent")


def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def printer_name_from_entry(entry: Any) -> Optional[str]:
    if isinstance(entry, dict):
        return entry.get("pPrinterName") or entry.get("Name")
    if isinstance(entry, (list, tuple)) and len(entry) > 2:
        return str(entry[2])
    return None


def iter_printer_names(cfg: dict) -> Iterable[str]:
    if win32print is None:
        return
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    try:
        printers = win32print.EnumPrinters(flags, None, 2)
    except Exception as e:
        log.warning("EnumPrinters failed: %s", e)
        return
    needle = (cfg.get("monitor_only_printers_containing") or "").strip().lower()
    for p in printers:
        name = printer_name_from_entry(p)
        if not name:
            continue
        if needle and needle not in name.lower():
            continue
        yield name


def job_as_dict(job: Any) -> Dict[str, Any]:
    if isinstance(job, dict):
        return job
    return {}


def job_pages(job: Dict[str, Any]) -> int:
    for key in ("TotalPages", "PagesPrinted"):
        v = job.get(key)
        if isinstance(v, int) and v >= 0:
            return v
    return 0


def resolve_ip(machine_name: Optional[str], printer_name: str, printer_ip_map: dict) -> str:
    for key, ip in (printer_ip_map or {}).items():
        if key and str(key).lower() in printer_name.lower():
            return str(ip)
    if not machine_name:
        return ""
    mn = str(machine_name).strip()
    if mn.startswith("\\\\"):
        parts = mn.strip("\\").split("\\")
        mn = parts[0] if parts else mn
    try:
        return socket.gethostbyname(mn)
    except OSError:
        return ""


def collect_jobs(cfg: dict) -> Dict[Tuple[str, int], Dict[str, Any]]:
    out: Dict[Tuple[str, int], Dict[str, Any]] = {}
    if win32print is None:
        return out
    for printer_name in iter_printer_names(cfg):
        try:
            h = win32print.OpenPrinter(printer_name)
        except Exception as e:
            log.debug("OpenPrinter %s: %s", printer_name, e)
            continue
        try:
            try:
                raw_jobs = win32print.EnumJobs(h, 0, -1, 1)
            except Exception as e:
                log.debug("EnumJobs %s: %s", printer_name, e)
                raw_jobs = []
            for raw in raw_jobs or []:
                job = job_as_dict(raw)
                jid = job.get("JobId")
                if jid is None:
                    continue
                try:
                    jid_int = int(jid)
                except (TypeError, ValueError):
                    continue
                out[(printer_name, jid_int)] = job
        finally:
            try:
                win32print.ClosePrinter(h)
            except Exception:
                pass
    return out


_ALLOWED_PRINT_TYPES = (
    "Color, Single-Sided (Simplex)",
    "Color, Double-Sided (Duplex)",
    "Monochrome, Single-Sided (Simplex)",
    "Monochrome, Double-Sided (Duplex)",
)


def build_payload(job: Dict[str, Any], printer_name: str, cfg: dict) -> dict:
    username = job.get("pUserName") or os.environ.get("USERNAME") or "unknown"
    device_name = os.environ.get("COMPUTERNAME") or socket.gethostname()
    document_name = job.get("pDocument") or ""
    pages = job_pages(job)
    p_machine = job.get("pMachineName")
    ip_address = resolve_ip(p_machine, printer_name, cfg.get("printer_ip_defaults") or {})
    print_type = (cfg.get("default_print_type") or "Monochrome, Single-Sided (Simplex)").strip()
    if print_type not in _ALLOWED_PRINT_TYPES:
        print_type = "Monochrome, Single-Sided (Simplex)"
    return {
        "username": str(username)[:255],
        "device_name": str(device_name)[:255],
        "ip_address": str(ip_address)[:64],
        "printer_name": str(printer_name)[:512],
        "document_name": str(document_name)[:1024],
        "pages": int(pages),
        "print_type": print_type,
    }


def post_log(cfg: dict, payload: dict) -> None:
    base = str(cfg.get("api_base_url", "")).rstrip("/")
    if not base:
        raise ValueError("api_base_url missing in config.json")
    url = f"{base}/log-print"
    r = requests.post(url, json=payload, timeout=20)
    r.raise_for_status()


def run_loop(cfg: dict) -> None:
    interval = float(cfg.get("poll_interval_seconds") or 2)
    reported: Set[Tuple[str, int]] = set()

    while True:
        try:
            current = collect_jobs(cfg)
            current_keys = set(current.keys())

            for key, job in current.items():
                if key in reported:
                    continue
                payload = build_payload(job, key[0], cfg)
                try:
                    post_log(cfg, payload)
                    log.info(
                        "Logged print: user=%s printer=%s doc=%s pages=%s",
                        payload["username"],
                        payload["printer_name"],
                        payload["document_name"],
                        payload["pages"],
                    )
                    reported.add(key)
                except requests.RequestException as e:
                    log.error("POST failed (will retry while job is queued): %s", e)
                except Exception as e:
                    log.error("Unexpected POST error: %s\n%s", e, traceback.format_exc())

            reported &= current_keys
        except Exception as e:
            log.error("Loop error: %s\n%s", e, traceback.format_exc())

        time.sleep(max(0.5, interval))


def main() -> int:
    if win32print is None:
        log.error("pywin32 is required on Windows: pip install pywin32")
        return 1
    try:
        cfg = load_config()
    except Exception as e:
        log.error("Cannot read config.json: %s", e)
        return 1
    log.info(
        "Print agent started (API=%s). Default IP mapping for HP Smart Tank 660-670 → 192.168.1.131",
        cfg.get("api_base_url"),
    )
    run_loop(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
