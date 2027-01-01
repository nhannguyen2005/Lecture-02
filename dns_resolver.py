"""Hierarchical DNS zone simulator supporting iterative & recursive resolution."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any


def normalize_fqdn(name: str) -> str:
    name = name.strip().lower()
    return name if name.endswith(".") else f"{name}."


class HierarchicalDNSResolver:
    def __init__(self, zone_file: str | Path) -> None:
        raw = json.loads(Path(zone_file).read_text(encoding="utf-8"))
        self.zones: dict[str, dict[str, Any]] = raw["zones"]
        self.cache: dict[tuple[str, str], tuple[dict[str, Any], float]] = {}

    def _query_zone(self, zone_name: str, qname: str, qtype: str) -> dict[str, Any]:
        zone = self.zones[zone_name]
        records = zone["records"]

        # Exact match for requested type or CNAME alias
        if qname in records:
            for rec in records[qname]:
                if rec["type"] == qtype:
                    return {"status": "ANSWER", "zone": zone_name, "record": rec}
            for rec in records[qname]:
                if rec["type"] == "CNAME":
                    return {"status": "CNAME", "zone": zone_name, "record": rec}

        # Check NS delegation for longest matching suffix
        labels = [lbl for lbl in qname.rstrip(".").split(".") if lbl]
        for i in range(len(labels)):
            suffix = ".".join(labels[i:]) + "."
            if suffix in records:
                ns_recs = [r for r in records[suffix] if r["type"] == "NS"]
                if ns_recs:
                    ns_host = ns_recs[0]["value"]
                    glue = next(
                        (r["value"] for r in records.get(ns_host, []) if r["type"] == "A"),
                        None,
                    )
                    return {
                        "status": "REFERRAL",
                        "zone": zone_name,
                        "delegated_zone": suffix,
                        "ns": ns_host,
                        "glue_ip": glue,
                    }

        return {"status": "NXDOMAIN", "zone": zone_name}

    def resolve_iterative(self, qname: str, qtype: str = "A", max_hops: int = 16) -> dict[str, Any]:
        """Client walks Root -> TLD -> Authoritative directly, following NS referrals & CNAMEs."""
        target = normalize_fqdn(qname)
        trace: list[str] = []
        visited_cnames: set[str] = set()
        current_zone = "."

        for step in range(1, max_hops + 1):
            resp = self._query_zone(current_zone, target, qtype)
            status = resp["status"]

            if status == "REFERRAL":
                trace.append(
                    f"[Iter #{step}] Query({current_zone}) {target} {qtype} -> "
                    f"REFERRAL NS={resp['ns']} (glue={resp['glue_ip']}) for zone {resp['delegated_zone']}"
                )
                current_zone = resp["delegated_zone"]
                continue

            if status == "CNAME":
                alias = resp["record"]["value"]
                trace.append(
                    f"[Iter #{step}] Query({current_zone}) {target} {qtype} -> "
                    f"CNAME {alias} (TTL={resp['record']['ttl']}s)"
                )
                if alias in visited_cnames:
                    return {"status": "SERVFAIL", "error": "CNAME loop detected", "trace": trace}
                visited_cnames.add(target)
                target = normalize_fqdn(alias)
                current_zone = "."
                continue

            if status == "ANSWER":
                rec = resp["record"]
                trace.append(
                    f"[Iter #{step}] Query({current_zone}) {target} {qtype} -> "
                    f"ANSWER {rec['type']} {rec['value']} (TTL={rec['ttl']}s)"
                )
                return {
                    "status": "NOERROR",
                    "qname": normalize_fqdn(qname),
                    "canonical": target,
                    "type": rec["type"],
                    "answer": rec["value"],
                    "ttl": rec["ttl"],
                    "cached": False,
                    "trace": trace,
                }

            trace.append(f"[Iter #{step}] Query({current_zone}) {target} {qtype} -> NXDOMAIN")
            return {"status": "NXDOMAIN", "qname": normalize_fqdn(qname), "answer": None, "trace": trace}

        return {"status": "SERVFAIL", "error": "Max hops exceeded", "trace": trace}

    def resolve_recursive(self, qname: str, qtype: str = "A") -> dict[str, Any]:
        """Local recursive resolver checks TTL cache first, then performs full hierarchy lookup."""
        key = (normalize_fqdn(qname), qtype.upper())
        now = time.monotonic()
        if key in self.cache:
            cached_res, expires_at = self.cache[key]
            if now < expires_at:
                remaining = int(expires_at - now)
                return {
                    **cached_res,
                    "cached": True,
                    "trace": [
                        f"[Recursive CACHE HIT] {key[0]} {key[1]} -> "
                        f"{cached_res['answer']} (remaining TTL={remaining}s)"
                    ],
                }
            del self.cache[key]

        result = self.resolve_iterative(qname, qtype)
        rec_trace = [f"[Recursive Resolver] Accepted query {key[0]} {key[1]} (CACHE MISS)"]
        rec_trace.extend(f"  {line}" for line in result["trace"])
        result["trace"] = rec_trace

        if result["status"] == "NOERROR":
            self.cache[key] = (dict(result), now + result["ttl"])
        return result
