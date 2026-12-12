"""AgentTill spend-guard policy: enforced client-side BEFORE signing."""
from __future__ import annotations
import json, os, time
from dataclasses import dataclass, field

class PolicyViolation(Exception):
    pass

@dataclass
class Policy:
    daily_cap: float                 # max total per UTC day, in asset units
    per_tx_cap: float                # max single payment
    allowlist: list[str]             # allowed recipient public keys; empty = deny all
    expires_at: float                # unix ts; policy dead after this
    asset: str = "XLM"

    def check(self, recipient: str, amount: float, asset: str,
              spent_today: float, now: float | None = None) -> None:
        now = time.time() if now is None else now
        if now > self.expires_at:
            raise PolicyViolation("policy expired")
        if asset != self.asset:
            raise PolicyViolation(f"asset {asset} not allowed (policy asset {self.asset})")
        if recipient not in self.allowlist:
            raise PolicyViolation(f"recipient {recipient} not in allowlist")
        if amount <= 0:
            raise PolicyViolation("amount must be positive")
        if amount > self.per_tx_cap:
            raise PolicyViolation(f"amount {amount} exceeds per-tx cap {self.per_tx_cap}")
        if spent_today + amount > self.daily_cap:
            raise PolicyViolation(
                f"daily cap exceeded: spent {spent_today} + {amount} > {self.daily_cap}")

class Ledger:
    """Append-only JSONL spend ledger; computes today's spend."""
    def __init__(self, path: str):
        self.path = path
    def spent_today(self, now: float | None = None) -> float:
        now = time.time() if now is None else now
        day = time.strftime("%Y-%m-%d", time.gmtime(now))
        total = 0.0
        if os.path.exists(self.path):
            for line in open(self.path):
                if not line.strip():
                    continue
                e = json.loads(line)
                if time.strftime("%Y-%m-%d", time.gmtime(e["ts"])) == day:
                    total += e["amount"]
        return total
    def record(self, recipient: str, amount: float, asset: str, tx_hash: str) -> None:
        with open(self.path, "a") as f:
            f.write(json.dumps({"ts": time.time(), "recipient": recipient,
                                "amount": amount, "asset": asset, "tx": tx_hash}) + "\n")
