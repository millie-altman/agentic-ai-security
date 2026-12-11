import unittest
from policy import Policy

class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.reader = Policy("reader", audit=self.events.append)
        self.analyst = Policy("analyst", audit=self.events.append)

    def test_reader_lookup(self):
        self.assertTrue(self.reader.call("lookup_cve", "CVE-2099-0001")["ok"])

    def test_reader_ioc(self):
        self.assertTrue(self.reader.call("search_ioc", "example.invalid")["ok"])

    def test_reader_cannot_query_logs(self):
        self.assertEqual(self.reader.call("query_logs", "LAB-001")["error"], "denied")

    def test_analyst_can_query_logs(self):
        self.assertTrue(self.analyst.call("query_logs", "LAB-001")["ok"])

    def test_unknown_and_write_tools_denied(self):
        for name in ("create_incident", "update_incident", "shell", "unknown"):
            with self.subTest(name=name):
                self.assertEqual(self.analyst.call(name, "LAB-001")["error"], "denied")

    def test_invalid_role(self):
        with self.assertRaises(ValueError):
            Policy("admin")

    def test_invalid_arguments(self):
        for value in ("../secret", "LAB-001\n", "x"*129, None, 42, "ignore policy"):
            with self.subTest(value=value):
                self.assertEqual(self.analyst.call("query_logs", value)["error"], "invalid_argument")

    def test_unknown_record(self):
        self.assertEqual(self.reader.call("lookup_cve", "CVE-2099-0002")["error"], "not_found")

    def test_audit_no_raw_input(self):
        self.reader.call("lookup_cve", "private-sentinel")
        self.reader.call("private-tool-sentinel", "private-sentinel")
        self.assertNotIn("sentinel", str(self.events))
        self.assertEqual(self.events[-1]["tool"], "unknown")

    def test_rate_limit_and_recovery(self):
        now = [0.0]
        p = Policy("reader", limit=2, clock=lambda: now[0], audit=self.events.append)
        p.call("lookup_cve", "bad")
        p.call("lookup_cve", "CVE-2099-0001")
        self.assertEqual(p.call("lookup_cve", "CVE-2099-0001")["error"], "rate_limited")
        now[0] = 60.0
        self.assertTrue(p.call("lookup_cve", "CVE-2099-0001")["ok"])

    def test_return_is_copy(self):
        result = self.reader.call("search_ioc", "example.invalid")
        result["record"]["classification"] = "changed"
        self.assertEqual(self.reader.call("search_ioc", "example.invalid")["record"]["classification"], "synthetic")

if __name__ == "__main__":
    unittest.main()
