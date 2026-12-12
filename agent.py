"""AgentTill agent client: policy-checked x402 payment on Stellar testnet."""
from __future__ import annotations
import json, urllib.request
from stellar_sdk import Asset, Keypair, HashMemo, Network, Server, TransactionBuilder
from policy import Ledger, Policy

HORIZON = "https://horizon-testnet.stellar.org"

def http_get(url: str, headers: dict | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())

class Agent:
    def __init__(self, keypair: Keypair, policy: Policy, ledger: Ledger):
        self.kp = keypair
        self.policy = policy
        self.ledger = ledger
        self.server = Server(HORIZON)

    def pay(self, req: dict) -> str:
        """Policy check FIRST, then sign+submit. Returns tx hash."""
        amount = float(req["amount"])
        self.policy.check(req["payTo"], amount, req["asset"],
                          self.ledger.spent_today())
        account = self.server.load_account(self.kp.public_key)
        tx = (TransactionBuilder(account, Network.TESTNET_NETWORK_PASSPHRASE,
                                 base_fee=100)
              .add_memo(HashMemo(bytes.fromhex(req["memo"])))
              .append_payment_op(req["payTo"], Asset.native(), req["amount"])
              .set_timeout(300).build())
        tx.sign(self.kp)
        resp = self.server.submit_transaction(tx)
        self.ledger.record(req["payTo"], amount, req["asset"], resp["hash"])
        return resp["hash"]

    def buy(self, url: str) -> dict:
        status, body = http_get(url)
        if status != 402:
            raise RuntimeError(f"expected 402, got {status}: {body}")
        req = body["accepts"][0]
        tx_hash = self.pay(req)
        status, body = http_get(url, {"X-Payment": tx_hash,
                                      "X-Payment-Nonce": req["nonce"]})
        if status != 200:
            raise RuntimeError(f"redemption failed {status}: {body}")
        return body
