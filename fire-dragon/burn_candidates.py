import json,urllib.request,time,base64,struct
W="65GbvkTT5ksuR3mLNBiERcZeEMfGKjdfmZxraKQCYWQa"
def rpc(m,p):
    req=urllib.request.Request("https://api.mainnet-beta.solana.com",data=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),headers={"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(req,timeout=60))["result"]
AL="123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58e(b):
    n=int.from_bytes(b,'big');s=""
    while n: n,r=divmod(n,58);s=AL[r]+s
    return "1"*(len(b)-len(b.lstrip(b"\0")))+(s or "")
accts=[]
for name,prog in [("spl","TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"),("t22","TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb")]:
    res=rpc("getTokenAccountsByOwner",[W,{"programId":prog},{"encoding":"base64"}])
    for a in res["value"]:
        d=base64.b64decode(a["account"]["data"][0])
        accts.append({"account":a["pubkey"],"mint":b58e(d[0:32]),"raw":struct.unpack("<Q",d[64:72])[0],"lamports":a["account"]["lamports"],"program":name})
nonzero=[a for a in accts if a["raw"]>0]
mints=list({a["mint"] for a in nonzero})
dec={}
for i in range(0,len(mints),100):
    res=rpc("getMultipleAccounts",[mints[i:i+100],{"encoding":"base64"}])
    for mint,info in zip(mints[i:i+100],res["value"]):
        if info:
            d=base64.b64decode(info["data"][0]); dec[mint]=d[44] if len(d)>44 else 0
    time.sleep(0.2)
prices={}; failed=set(mints)
for round_ in range(4):
    todo=sorted(failed); failed=set()
    for i in range(0,len(todo),10):
        batch=todo[i:i+10]
        try:
            req=urllib.request.Request("https://api.dexscreener.com/tokens/v1/solana/"+",".join(batch),headers={"User-Agent":"Mozilla/5.0"})
            pairs=json.load(urllib.request.urlopen(req,timeout=30))
            if isinstance(pairs,dict): pairs=pairs.get("pairs") or []
            seen=set()
            for p in pairs or []:
                mint=(p.get("baseToken") or {}).get("address"); liq=(p.get("liquidity") or {}).get("usd") or 0
                if mint:
                    seen.add(mint)
                    if mint not in prices or liq>prices[mint][1]:
                        prices[mint]=(float(p.get("priceUsd") or 0),liq,(p.get("baseToken") or {}).get("symbol"))
            # mints with no pair returned = no market, resolved
        except Exception:
            failed.update(batch)
        time.sleep(0.5)
    print(f"round {round_}: unresolved {len(failed)}")
    if not failed: break
    time.sleep(5)
rows=[]
for a in nonzero:
    d=dec.get(a["mint"],0); bal=a["raw"]/(10**d); pr=prices.get(a["mint"])
    val=bal*pr[0] if pr else 0
    rows.append({**a,"decimals":d,"balance":bal,"symbol":pr[2] if pr else None,"price":pr[0] if pr else 0,"value":val,"liq":pr[1] if pr else 0,"priced":a["mint"] not in failed})
# burn candidates: priced-resolved, value < $0.10, decimals > 0 (exclude possible NFTs), not wSOL
cand=[r for r in rows if r["priced"] and r["value"]<0.10 and r["decimals"]>0]
keep=[r for r in rows if r not in cand]
json.dump({"wallet":W,"generated":"2026-12-13","candidates":cand,"keep":[{"mint":r["mint"],"symbol":r["symbol"],"value":r["value"],"balance":r["balance"],"liq":r["liq"],"priced":r["priced"],"decimals":r["decimals"]} for r in sorted(keep,key=lambda x:-x["value"])]},open("/home/hatch/workspace/solana-dust-miner/burn-candidates.json","w"))
print(f"nonzero {len(rows)} candidates {len(cand)} rent {sum(r['lamports'] for r in cand)/1e9:.4f} SOL")
print(f"keep {len(keep)} rent {sum(r['lamports'] for r in keep)/1e9:.4f} SOL, unresolved-price {sum(1 for r in rows if not r['priced'])}")
for r in sorted(keep,key=lambda x:-x["value"])[:20]:
    print(f" KEEP {r['symbol']} ${r['value']:.2f} liq ${r['liq']:.0f} priced={r['priced']} dec={r['decimals']} {r['mint']}")
