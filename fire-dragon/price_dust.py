import json, urllib.request, time, csv, base64, struct
WALLET="65GbvkTT5ksuR3mLNBiERcZeEMfGKjdfmZxraKQCYWQa"
PROGS={"SPL":"TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA","T22":"TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"}
def rpc(m,p):
    req=urllib.request.Request("https://api.mainnet-beta.solana.com",data=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),headers={"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(req,timeout=60))["result"]
AL="123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58e(b):
    n=int.from_bytes(b,'big'); s=""
    while n: n,r=divmod(n,58); s=AL[r]+s
    return "1"*(len(b)-len(b.lstrip(b"\0")))+(s or "")
accounts=[]
for name,prog in PROGS.items():
    res=rpc("getTokenAccountsByOwner",[WALLET,{"programId":prog},{"encoding":"base64"}])
    for a in res["value"]:
        data=base64.b64decode(a["account"]["data"][0])
        mint=b58e(data[0:32]); amount=struct.unpack("<Q",data[64:72])[0]
        accounts.append({"account":a["pubkey"],"mint":mint,"amount_raw":amount,"lamports":a["account"]["lamports"],"program":name})
nonzero=[a for a in accounts if a["amount_raw"]>0]
print(f"total {len(accounts)} nonzero {len(nonzero)}")
# decimals via getMultipleAccounts on mints (100/call)
mints=list({a["mint"] for a in nonzero})
dec={}
for i in range(0,len(mints),100):
    res=rpc("getMultipleAccounts",[mints[i:i+100],{"encoding":"base64"}])
    for mint,info in zip(mints[i:i+100],res["value"]):
        if info:
            d=base64.b64decode(info["data"][0])
            dec[mint]=d[44] if len(d)>44 else 0
    time.sleep(0.3)
# DexScreener prices, 30 mints/call
prices={}
for i in range(0,len(mints),30):
    url="https://api.dexscreener.com/tokens/v1/solana/"+",".join(mints[i:i+30])
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    try:
        pairs=json.load(urllib.request.urlopen(req,timeout=30))
    except Exception as e:
        print("dex err",i,e); pairs=[]
    if isinstance(pairs,dict): pairs=pairs.get("pairs") or []
    for p in pairs or []:
        mint=(p.get("baseToken") or {}).get("address")
        liq=(p.get("liquidity") or {}).get("usd") or 0
        if mint and (mint not in prices or liq>prices[mint]["liq"]):
            prices[mint]={"price":float(p.get("priceUsd") or 0),"liq":liq,"symbol":(p.get("baseToken") or {}).get("symbol"),"vol24":(p.get("volume") or {}).get("h24") or 0}
    time.sleep(0.35)
rows=[]
for a in nonzero:
    d=dec.get(a["mint"],0); bal=a["amount_raw"]/(10**d)
    pr=prices.get(a["mint"])
    val=bal*pr["price"] if pr else 0
    rows.append({**a,"decimals":d,"balance":bal,"symbol":pr["symbol"] if pr else "","price_usd":pr["price"] if pr else 0,"value_usd":val,"liquidity_usd":pr["liq"] if pr else 0,"vol24":pr["vol24"] if pr else 0,"rent_sol":a["lamports"]/1e9})
rows.sort(key=lambda r:-r["value_usd"])
with open("/home/hatch/workspace/solana-dust-miner/dust-priced.csv","w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
total=sum(r["value_usd"] for r in rows)
priced=[r for r in rows if r["price_usd"]>0]
print(f"priced mints with market: {len(priced)} of {len(rows)} accounts; total quoted value ${total:,.2f}")
for label,cond in [(">= $10",lambda r:r["value_usd"]>=10),("$1-$10",lambda r:1<=r["value_usd"]<10),("$0.10-$1",lambda r:0.1<=r["value_usd"]<1),("<$0.10 priced",lambda r:0<r["value_usd"]<0.1),("no market",lambda r:r["price_usd"]==0)]:
    sel=[r for r in rows if cond(r)]
    print(f"{label}: {len(sel)} accounts, value ${sum(r['value_usd'] for r in sel):,.2f}, rent {sum(r['rent_sol'] for r in sel):.4f} SOL")
print("\nTop 25:")
for r in rows[:25]:
    print(f"{r['symbol'] or '?':12} val ${r['value_usd']:>10,.2f} bal {r['balance']:>18,.4f} price ${r['price_usd']:.8f} liq ${r['liquidity_usd']:>10,.0f} rent {r['rent_sol']:.4f} mint {r['mint']}")
