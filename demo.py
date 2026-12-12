"""One-command demo: fund testnet accounts, run merchant, agent buys.

Usage: .venv/bin/python demo.py
"""
import json, threading, time, urllib.request
from stellar_sdk import Keypair
from agent import Agent
from merchant import Merchant, serve
from policy import Ledger, Policy, PolicyViolation

def friendbot(pub: str) -> None:
    req = urllib.request.Request(
        f"https://friendbot.stellar.org/?addr={pub}",
        headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        r.read()

def main() -> None:
    merchant_kp, agent_kp = Keypair.random(), Keypair.random()
    print("funding testnet accounts via friendbot...")
    friendbot(merchant_kp.public_key)
    friendbot(agent_kp.public_key)
    print(f"merchant {merchant_kp.public_key}")
    print(f"agent    {agent_kp.public_key}")

    merchant = Merchant(merchant_kp.public_key, price="1.5")
    httpd = serve(merchant, port=8402)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:8402/resource"

    policy = Policy(daily_cap=10.0, per_tx_cap=5.0,
                    allowlist=[merchant_kp.public_key],
                    expires_at=time.time() + 3600)
    agent = Agent(agent_kp, policy, Ledger("ledger.jsonl"))

    print("\n1) agent buys resource (x402 -> pay -> receipt):")
    result = agent.buy(url)
    print(json.dumps(result, indent=2))
    tx = result["receipt"]["tx"]
    print(f"explorer: https://stellar.expert/explorer/testnet/tx/{tx}")

    print("\n2) spend-guard blocks a non-allowlisted merchant:")
    rogue = Merchant(Keypair.random().public_key, price="1.5")
    httpd2 = serve(rogue, port=8403)
    threading.Thread(target=httpd2.serve_forever, daemon=True).start()
    try:
        agent.buy("http://127.0.0.1:8403/resource")
        print("ERROR: rogue payment went through")
    except PolicyViolation as e:
        print(f"blocked before signing: {e}")

    print("\n3) spend-guard blocks over-cap price:")
    pricey = Merchant(merchant_kp.public_key, price="99")
    httpd3 = serve(pricey, port=8404)
    threading.Thread(target=httpd3.serve_forever, daemon=True).start()
    try:
        agent.buy("http://127.0.0.1:8404/resource")
        print("ERROR: over-cap payment went through")
    except PolicyViolation as e:
        print(f"blocked before signing: {e}")

    httpd.shutdown(); httpd2.shutdown(); httpd3.shutdown()
    print("\ndemo OK")

if __name__ == "__main__":
    main()
