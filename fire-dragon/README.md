# Fire_Dragon Solana Dust Miner

A safe tool to recover value from Solana token "dust" — the tiny leftover
balances and empty token accounts that pile up in a Phantom wallet.

## What "mining dust" means here

Solana cannot be mined like Bitcoin. It is proof of stake, so no phone, PC,
or GPU program can mine new SOL.

What this program does instead is recover SOL that is already yours:

1. **Empty token accounts** — every token you ever held created a token
   account holding a refundable SOL rent deposit (about 0.00204 SOL for
   accounts opened before September 2026; less for newer accounts after
   Solana's 2026 rent reduction). Closing an empty account returns the
   full deposit to your wallet.
2. **Dust balances** — tiny nonzero leftovers. These must be swapped to
   SOL, sent away, or burned first; only then can the account close and
   return its rent.
3. **Dead tokens** — no market, no swap route. Burning is the only way to
   empty the account. Burning is permanent, so it needs explicit
   per-token confirmation.

## Safety rules (non-negotiable)

- Public wallet address only for scanning.
- Never enter a seed phrase or private key anywhere. This program never
  asks for one.
- Every transaction is signed by Jimmy inside Phantom. The program only
  prepares transactions; it cannot move funds by itself.
- Rent always returns to Jimmy's own wallet address — the destination is
  shown before signing.
- No burn without Jimmy selecting that exact token.

## Phase 1 — read-only scanner (built)

```bash
python3 dust_scan.py <PUBLIC_WALLET_ADDRESS>
python3 dust_scan.py <PUBLIC_WALLET_ADDRESS> --csv dust-report.csv
```

Reports: total token accounts, accounts closeable now, SOL reclaimable
now, nonzero dust accounts, and rent locked behind dust. Covers both the
SPL Token and Token-2022 programs.

## Phase 2 — Phantom signing app (next, on Jimmy's go-ahead)

A mobile-friendly web page that:

1. Connects Phantom (Jimmy approves the connection).
2. Lists closeable empty accounts and batches their CloseAccount
   instructions into transactions Jimmy reviews and signs in Phantom.
3. Quotes each dust balance to SOL through Jupiter, shows the minimum
   output and price impact, and only swaps when the value beats the
   network fee.
4. Offers burn-and-close for dead tokens, one explicit confirmation each.
5. Shows a final total: dust swapped + rent reclaimed - network fees.
