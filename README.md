# AgentTill — x402 checkout + spend-guard for AI agents on Stellar

AgentTill lets an AI agent pay for HTTP resources on Stellar, with a
spend-guard policy enforced **before the agent signs anything**.

- **Merchant** (`merchant.py`): x402-style paywall. `GET /resource` returns
  `402` with payment requirements bound to a random nonce (the Stellar memo
  hash is `sha256(nonce)`). The agent retries with `X-Payment: <tx_hash>`;
  the merchant verifies settlement on Horizon (successful tx, memo matches
  nonce, payment op to the merchant for at least the price, tx not already
  redeemed) and returns the resource plus an HMAC-signed receipt.
- **Agent** (`agent.py`): reads the 402 requirements, runs the policy check,
  and only then signs and submits the payment on Stellar testnet.
- **Spend-guard** (`policy.py`): daily cap, per-transaction cap, recipient
  allowlist (empty = deny all), asset pinning, and policy expiry — all
  checked client-side before signing, with an append-only JSONL ledger
  tracking today's spend.

## Who it is for

Anyone running autonomous agents that need to buy API calls, data, or
compute without handing the agent an unbounded wallet. The human sets the
policy once; the agent can only spend inside it, and every payment leaves a
verifiable on-chain trail plus a signed receipt.

## Run it (one command)

```bash
python3 -m venv .venv && .venv/bin/pip install stellar-sdk && .venv/bin/python demo.py
```

The demo funds fresh merchant + agent testnet accounts via friendbot, then:

1. Agent buys the resource (402 → policy check → pay 1.5 XLM → receipt).
2. Spend-guard blocks a non-allowlisted merchant before signing.
3. Spend-guard blocks an over-cap price before signing.

## Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```

11 tests: policy caps/allowlist/expiry/asset, ledger accounting, nonce-memo
binding, unknown-nonce rejection.

## On-chain evidence (Stellar testnet)

- Payment tx: `7a44cea22688aa020920d826789657a8bb6c2b558f8ec60af5c5626f08e2a404`
  https://stellar.expert/explorer/testnet/tx/7a44cea22688aa020920d826789657a8bb6c2b558f8ec60af5c5626f08e2a404
- Merchant: `GB4NGZYI535ZCY7QGBF3PNIFQAAPEXZVUYS2EHW4YYUHLRQZBQVUG5ET`
- Agent: `GAVJWG2JMCIAAGZCM3S5BL5STCE7XGQEP6FXC6QEXSIYYBHI7NVD22WM`

## Design notes

- Nonce-bound memo prevents replaying someone else's payment for your
  resource; redeemed tx hashes are tracked so one payment buys one response.
- Policy is enforced before signing, so a compromised or prompt-injected
  agent cannot exceed caps or pay strangers — the worst case is bounded by
  the daily cap.
- Testnet only in this demo; mainnet needs the same code with the public
  network passphrase and a real receipt secret.

MIT licensed.
