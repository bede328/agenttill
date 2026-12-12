"""AgentTill merchant: x402-style paywall settled on Stellar testnet.

GET /resource            -> 402 + payment requirements (nonce-bound)
GET /resource + X-Payment: <tx_hash> -> verifies settlement on Horizon,
                                        returns resource + signed receipt
"""
from __future__ import annotations
import hashlib, hmac, json, secrets, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from stellar_sdk import Server

HORIZON = "https://horizon-testnet.stellar.org"

class Merchant:
    def __init__(self, public_key: str, price: str = "1.5", asset: str = "XLM",
                 receipt_secret: bytes = b"agenttill-demo-secret"):
        self.public_key = public_key
        self.price = price
        self.asset = asset
        self.secret = receipt_secret
        self.pending: dict[str, dict] = {}   # nonce -> requirements
        self.redeemed: set[str] = set()      # tx hashes already used

    def requirements(self) -> dict:
        nonce = secrets.token_hex(16)
        req = {"scheme": "stellar-exact", "network": "stellar-testnet",
               "asset": self.asset, "amount": self.price,
               "payTo": self.public_key, "nonce": nonce,
               "memo": hashlib.sha256(nonce.encode()).hexdigest(),
               "maxTimeoutSeconds": 300}
        self.pending[nonce] = req
        return req

    def verify(self, tx_hash: str, nonce: str) -> dict:
        """Verify settlement via Horizon. Raises ValueError on any mismatch."""
        req = self.pending.get(nonce)
        if req is None:
            raise ValueError("unknown nonce")
        if tx_hash in self.redeemed:
            raise ValueError("payment already redeemed")
        server = Server(HORIZON)
        tx = server.transactions().transaction(tx_hash).call()
        if not tx["successful"]:
            raise ValueError("transaction not successful")
        memo = tx.get("memo") or ""
        try:
            import base64
            memo = base64.b64decode(memo).hex()
        except Exception:
            pass
        if tx.get("memo_type") != "hash" or memo != req["memo"]:
            raise ValueError("memo does not match nonce")
        ops = server.operations().for_transaction(tx_hash).call()["_embedded"]["records"]
        for op in ops:
            if (op["type"] == "payment" and op["to"] == self.public_key
                    and op["asset_type"] == "native"
                    and float(op["amount"]) >= float(self.price)):
                self.redeemed.add(tx_hash)
                receipt = {"resource": "/resource", "amount": op["amount"],
                           "asset": self.asset, "from": op["from"],
                           "to": self.public_key, "tx": tx_hash,
                           "nonce": nonce, "ts": int(time.time())}
                body = json.dumps(receipt, sort_keys=True).encode()
                receipt["signature"] = hmac.new(self.secret, body, hashlib.sha256).hexdigest()
                return receipt
        raise ValueError("no matching payment operation")

def make_handler(merchant: Merchant):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass
        def _json(self, code: int, obj: dict):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            if self.path != "/resource":
                return self._json(404, {"error": "not found"})
            tx = self.headers.get("X-Payment")
            nonce = self.headers.get("X-Payment-Nonce")
            if not tx:
                return self._json(402, {"x402Version": 1,
                                        "accepts": [merchant.requirements()]})
            try:
                receipt = merchant.verify(tx, nonce or "")
            except Exception as e:
                return self._json(402, {"error": str(e)})
            self._json(200, {"data": "premium agent resource", "receipt": receipt})
    return Handler

def serve(merchant: Merchant, port: int = 8402) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(merchant))
    return httpd
