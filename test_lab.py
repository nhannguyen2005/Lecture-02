"""Automated tests for Lecture 02 — Hierarchical DNS & TCP RPC Marshaling Stub."""

from pathlib import Path
import unittest

from dns_resolver import HierarchicalDNSResolver
from rpc_stub import RPCClientStub, RPCServer


class TestLecture02(unittest.TestCase):
    def setUp(self) -> None:
        self.dns = HierarchicalDNSResolver(Path(__file__).parent / "zones.json")

    def test_iterative_dns_cname_chain_and_ns_delegation(self) -> None:
        res = self.dns.resolve_iterative("api.lab.ptithcm.edu.vn.", "A")
        self.assertEqual(res["status"], "NOERROR")
        self.assertEqual(res["canonical"], "calc-01.lab.ptithcm.edu.vn.")
        self.assertEqual(res["answer"], "127.0.0.1")
        self.assertTrue(any("REFERRAL" in line for line in res["trace"]))
        self.assertTrue(any("CNAME" in line for line in res["trace"]))

    def test_recursive_dns_caches_answer(self) -> None:
        first = self.dns.resolve_recursive("rpc.lab.ptithcm.edu.vn.", "A")
        second = self.dns.resolve_recursive("rpc.lab.ptithcm.edu.vn.", "A")
        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(second["answer"], "127.0.0.1")

    def test_dns_nxdomain(self) -> None:
        res = self.dns.resolve_iterative("nonexistent.lab.ptithcm.edu.vn.", "A")
        self.assertEqual(res["status"], "NXDOMAIN")
        self.assertIsNone(res["answer"])

    def test_end_to_end_rpc_stub_and_errors(self) -> None:
        resolved = self.dns.resolve_recursive("rpc.lab.ptithcm.edu.vn.", "A")
        server = RPCServer(host=resolved["answer"], port=0)
        server.register("add", lambda a, b: a + b)
        port = server.start()
        try:
            stub = RPCClientStub(resolved["answer"], port)
            ok_call = stub.call("add", 19, 23)
            self.assertTrue(ok_call["response"]["ok"])
            self.assertEqual(ok_call["response"]["result"], 42)
            self.assertGreater(ok_call["bytes_sent"], 4)

            err_call = stub.call("does_not_exist", 1)
            self.assertFalse(err_call["response"]["ok"])
            self.assertEqual(err_call["response"]["error"]["code"], "METHOD_NOT_FOUND")
        finally:
            server.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)

