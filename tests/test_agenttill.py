import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from policy import Ledger, Policy, PolicyViolation

MERCHANT = "G" + "A" * 55
ROGUE = "G" + "B" * 55

def policy(**kw):
    base = dict(daily_cap=10.0, per_tx_cap=5.0, allowlist=[MERCHANT],
                expires_at=time.time() + 3600)
    base.update(kw)
    return Policy(**base)

class TestPolicy(unittest.TestCase):
    def test_ok(self):
        policy().check(MERCHANT, 1.5, "XLM", spent_today=0)
    def test_allowlist(self):
        with self.assertRaises(PolicyViolation):
            policy().check(ROGUE, 1.5, "XLM", 0)
    def test_empty_allowlist_denies_all(self):
        with self.assertRaises(PolicyViolation):
            policy(allowlist=[]).check(MERCHANT, 1.5, "XLM", 0)
    def test_per_tx_cap(self):
        with self.assertRaises(PolicyViolation):
            policy().check(MERCHANT, 5.01, "XLM", 0)
    def test_daily_cap(self):
        with self.assertRaises(PolicyViolation):
            policy().check(MERCHANT, 1.5, "XLM", spent_today=9.0)
    def test_expired(self):
        with self.assertRaises(PolicyViolation):
            policy(expires_at=time.time() - 1).check(MERCHANT, 1.5, "XLM", 0)
    def test_wrong_asset(self):
        with self.assertRaises(PolicyViolation):
            policy().check(MERCHANT, 1.5, "USDC", 0)
    def test_zero_amount(self):
        with self.assertRaises(PolicyViolation):
            policy().check(MERCHANT, 0, "XLM", 0)

class TestLedger(unittest.TestCase):
    def test_spent_today(self):
        with tempfile.TemporaryDirectory() as d:
            led = Ledger(os.path.join(d, "l.jsonl"))
            self.assertEqual(led.spent_today(), 0)
            led.record(MERCHANT, 1.5, "XLM", "abc")
            led.record(MERCHANT, 2.0, "XLM", "def")
            self.assertEqual(led.spent_today(), 3.5)

class TestMerchantRequirements(unittest.TestCase):
    def test_nonce_memo_binding(self):
        import hashlib
        from merchant import Merchant
        m = Merchant(MERCHANT, price="1.5")
        req = m.requirements()
        self.assertEqual(req["memo"],
                         hashlib.sha256(req["nonce"].encode()).hexdigest())
        self.assertEqual(req["payTo"], MERCHANT)
    def test_unknown_nonce_rejected(self):
        from merchant import Merchant
        m = Merchant(MERCHANT)
        with self.assertRaises(ValueError):
            m.verify("deadbeef", "unknown-nonce")

if __name__ == "__main__":
    unittest.main()
