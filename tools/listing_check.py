"""Pre-checkout listing check: what you'd really pay on TCGplayer vs the market price.

    python3 tools/listing_check.py prepare [--set TEXT] [--min 5] [--limit 60] [--all-sets] [--state Buy|Wait]
        prints a JavaScript line to run in a tcgplayer.com tab before tools/listing_check.js
    python3 tools/listing_check.py report RESULTS.txt
        reads the lines from window.__lcOut and prints a table: cheapest standard English Near Mint
        listing (price + shipping) vs market, sorted by how far above market it is.

Run on request in the Claude app's browser (it needs a real tcgplayer.com page); nothing is bought.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def cards():
    r = json.loads((ROOT / "report" / "latest.json").read_text())
    return r, {(c["id"], c["printing"]): c for c in r["cards"]}


def prepare(args):
    r, by = cards()
    opt = {"--set": "", "--min": "5", "--limit": "60", "--state": ""}
    for i, a in enumerate(args):
        if a in opt and i + 1 < len(args):
            opt[a] = args[i + 1]
    sel = [c for c in r["cards"] if (c["need"] or "--all-sets" in args) and c["price"] >= float(opt["--min"])
           and opt["--set"].lower() in c["set"].lower() and (not opt["--state"] or c["state"] == opt["--state"])]
    sel.sort(key=lambda c: -c["price"])
    sel = sel[: int(opt["--limit"])]
    print(f"// {len(sel)} cards, ${sum(c['price'] for c in sel):,.0f} at market", file=sys.stderr)
    print("window.__lc = " + json.dumps([[c["id"], c["printing"]] for c in sel]) + ";")


def report(path):
    r, by = cards()
    rows = []
    for line in Path(path).read_text().split():
        f = line.split("|")
        if len(f) < 7:
            continue
        c = by.get((int(f[0]), f[1]))
        if not c:
            continue
        best = float(f[2]) if f[2] and not f[2].startswith("ERR") else None
        trusted = float(f[7]) if len(f) > 7 and f[7] else None
        rows.append((c, best, f[4], float(f[5]) if f[5] else None, int(f[6] or 0), f[2], trusted))
    rows.sort(key=lambda x: -((x[1] / x[0]["price"] - 1) if x[1] else 9))
    tot_m = sum(x[0]["price"] for x in rows if x[1])
    tot_b = sum(x[1] for x in rows if x[1])
    print(f"{len(rows)} cards checked ({r['date']} market prices). Cheapest standard English Near Mint, price + shipping:")
    print(f"  total {tot_b:,.2f} vs {tot_m:,.2f} at market ({(tot_b / tot_m - 1) * 100:+.1f}%)" if tot_m else "")
    for c, best, n, direct, cheaper_custom, raw, trusted in rows:
        name = f"{c['name']} · {c['set'].split(': ', 1)[-1]} · {c['printing']}"
        if best is None:
            print(f"  NONE  {name}: no standard Near Mint listing ({raw or 'none'})")
            continue
        gap = (best / c["price"] - 1) * 100
        flag = "HIGH" if gap >= 15 else "LOW " if gap <= -5 else "ok  "
        extra = []
        if trusted and trusted > best + 0.005:
            extra.append(f"from a 99%+ rated seller {trusted:,.2f}")
        if direct and direct > best + 0.005:
            extra.append(f"TCGplayer Direct from {direct:,.2f}")
        if cheaper_custom:
            extra.append(f"{cheaper_custom} cheaper photo listings (often other-language or damaged)")
        print(f"  {flag} {name}: {best:,.2f} vs market {c['price']:,.2f} ({gap:+.0f}%), {n} listings" + ("; " + "; ".join(extra) if extra else ""))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "prepare":
        prepare(sys.argv[2:])
    elif len(sys.argv) > 2 and sys.argv[1] == "report":
        report(sys.argv[2])
    else:
        print(__doc__)
