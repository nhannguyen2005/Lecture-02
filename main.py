"""Lecture 02 — Communication & Naming Lab (Hierarchical DNS + TCP RPC Stub)."""

from __future__ import annotations

from pathlib import Path
from dns_resolver import HierarchicalDNSResolver
from rpc_stub import RPCClientStub, RPCServer


def main() -> None:
    print("=" * 76)
    print("INT1405 Lecture 02 — Communication & Naming Lab (DNS Hierarchy + TCP RPC)")
    print("=" * 76)

    zone_path = Path(__file__).parent / "zones.json"
    dns = HierarchicalDNSResolver(zone_path)

    # 1. Iterative DNS Resolution (CNAME chain -> A record via Root -> TLD -> Auth)
    print("\n[1] ITERATIVE DNS RESOLUTION: api.lab.ptithcm.edu.vn. (CNAME -> CNAME -> A)")
    iter_res = dns.resolve_iterative("api.lab.ptithcm.edu.vn.", "A")
    for line in iter_res["trace"]:
        print(" ", line)
    print(f"  => Final: status={iter_res['status']}, canonical={iter_res['canonical']}, IP={iter_res['answer']}")

    # 2. Recursive DNS Resolution + TTL Cache Hit + NXDOMAIN
    print("\n[2] RECURSIVE DNS RESOLUTION + TTL CACHE + NXDOMAIN")
    rec_miss = dns.resolve_recursive("rpc.lab.ptithcm.edu.vn.", "A")
    for line in rec_miss["trace"]:
        print(" ", line)
    rec_hit = dns.resolve_recursive("rpc.lab.ptithcm.edu.vn.", "A")
    for line in rec_hit["trace"]:
        print(" ", line)
    nx = dns.resolve_iterative("missing.lab.ptithcm.edu.vn.", "A")
    print(f"  [NXDOMAIN check] missing.lab.ptithcm.edu.vn. -> {nx['status']}")

    # 3. End-to-End TCP RPC Stub using DNS-resolved endpoint
    print("\n[3] END-TO-END TCP RPC MARSHALING STUB (using DNS-resolved IP)")
    server = RPCServer(host=rec_hit["answer"], port=0)
    server.register("add", lambda a, b: a + b)
    server.register("multiply", lambda a, b: a * b)
    server.register("student_info", lambda sid: {"student_id": sid, "course": "INT1405", "status": "VERIFIED"})
    port = server.start()

    try:
        print(f"  RPC Server bound to {rec_hit['answer']}:{port} (resolved from rpc.lab.ptithcm.edu.vn.)")
        stub = RPCClientStub(rec_hit["answer"], port)
        calls = [
            ("add", (17, 25)),
            ("multiply", (6, 7)),
            ("student_info", ("N23DCCN178",)),
            ("unknown_proc", (1,)),
        ]
        for method, args in calls:
            trace = stub.call(method, *args)
            resp = trace["response"]
            outcome = f"result={resp['result']}" if resp["ok"] else f"ERROR={resp['error']['code']}"
            print(
                f"  RPC #{trace['request']['id']} {method}{args} -> {outcome} "
                f"| wire={trace['bytes_sent']}B sent / {trace['bytes_recv']}B recv | RTT={trace['rtt_ms']} ms"
            )
    finally:
        server.stop()

    print("\n[4] SHORT LAB SUMMARY")
    print("  - Naming (DNS): Separates logical service names (rpc.lab.ptithcm.edu.vn) from")
    print("    host IPs via NS delegation + CNAME indirection; recursive caching eliminates")
    print("    repeated hierarchy traversal during TTL.")
    print("  - Communication (RPC): Length-prefixed binary framing + JSON marshaling hides")
    print("    TCP socket byte-stream boundaries behind a typed procedure-call interface.")


if __name__ == "__main__":
    main()

