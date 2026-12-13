#!/usr/bin/env python3
"""Read-only Solana dust scanner.

Scans a PUBLIC wallet address for SPL Token and Token-2022 accounts.
It never asks for, accepts, or uses a seed phrase or private key.
It does not sign or send transactions.

Phase 1 (this file): find zero-balance accounts that can be closed to
reclaim their SOL rent deposit, and nonzero dust accounts that must be
swapped, sent, or burned before they can be closed.
"""

import argparse
import csv
import json
import sys
import urllib.request

RPC_DEFAULT = "https://api.mainnet-beta.solana.com"
TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
WRAPPED_SOL_MINT = "So11111111111111111111111111111111111111112"
LAMPORTS_PER_SOL = 1_000_000_000


def rpc(url, method, params):
    payload = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    ).encode()
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "FireDragon-DustScanner/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if "error" in body:
        raise RuntimeError(f"RPC error: {body['error']}")
    return body["result"]


def scan(url, wallet):
    rows = []
    for program_id, program_name in [
        (TOKEN_PROGRAM, "SPL Token"),
        (TOKEN_2022_PROGRAM, "Token-2022"),
    ]:
        result = rpc(
            url,
            "getTokenAccountsByOwner",
            [wallet, {"programId": program_id}, {"encoding": "jsonParsed"}],
        )
        for item in result.get("value", []):
            account = item["account"]
            info = account["data"]["parsed"]["info"]
            amount = info["tokenAmount"]
            raw = int(amount["amount"])
            lamports = int(account["lamports"])
            if raw == 0:
                action = "close_now_reclaim_rent"
            elif info["mint"] == WRAPPED_SOL_MINT:
                action = "close_wrapped_sol_reclaim_sol_and_rent"
            else:
                action = "swap_send_or_burn_then_close"
            rows.append(
                {
                    "token_account": item["pubkey"],
                    "mint": info["mint"],
                    "program": program_name,
                    "balance_ui": amount.get("uiAmountString", "0"),
                    "balance_raw": raw,
                    "decimals": amount["decimals"],
                    "rent_lamports": lamports,
                    "rent_sol": lamports / LAMPORTS_PER_SOL,
                    "action": action,
                }
            )
    return sorted(rows, key=lambda r: (r["action"], -r["rent_lamports"]))


def main():
    parser = argparse.ArgumentParser(description="Read-only Solana dust scanner")
    parser.add_argument("wallet", help="PUBLIC Solana wallet address only")
    parser.add_argument("--rpc", default=RPC_DEFAULT)
    parser.add_argument("--csv", help="optional CSV output path")
    args = parser.parse_args()

    if len(args.wallet) < 32 or len(args.wallet) > 44:
        sys.exit("That does not look like a public Solana address. Never paste a seed phrase or private key.")

    rows = scan(args.rpc, args.wallet)
    closeable = [r for r in rows if r["action"].startswith("close")]
    dust = [r for r in rows if r["action"] == "swap_send_or_burn_then_close"]

    print(f"Token accounts found: {len(rows)}")
    print(f"Closeable now: {len(closeable)}")
    print(f"Rent reclaimable now: {sum(r['rent_sol'] for r in closeable):.9f} SOL")
    print(f"Nonzero dust accounts: {len(dust)}")
    print(f"Rent locked behind dust: {sum(r['rent_sol'] for r in dust):.9f} SOL")
    print()
    for r in rows:
        print(
            f"{r['action']:42} balance={r['balance_ui']:>18} "
            f"rent={r['rent_sol']:.9f} SOL mint={r['mint']}"
        )

    if args.csv:
        with open(args.csv, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else
                                    ["token_account", "mint", "program", "balance_ui",
                                     "balance_raw", "decimals", "rent_lamports",
                                     "rent_sol", "action"])
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nCSV written: {args.csv}")


if __name__ == "__main__":
    main()
