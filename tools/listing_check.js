// Run in a www.tcgplayer.com tab. Read-only: looks up listings, never adds to cart.
// Input: window.__lc = [[productId, printing], ...] (set by the snippet tools/listing_check.py prints).
// Starts a background job; poll window.__lcDone, then read window.__lcOut (one line per card):
//   productId|printing|cheapest standard NM price+shipping|its shipping|standard NM listings|cheapest Direct NM|cheaper custom listings|cheapest from a seller rated 99%+
// "Standard" = normal listings. Custom (photo) listings are left out of the cheapest price because they
// are often other-language or problem copies; how many of them undercut the cheapest standard one is reported.
window.__lcOut = []; window.__lcDone = false; window.__lcErr = 0;
(async () => {
  const one = async ([pid, printing]) => {
    const body = { filters: { term: { sellerStatus: "Live", channelId: 0, language: ["English"], condition: ["Near Mint"], printing: [printing] },
                              range: { quantity: { gte: 1 } }, exclude: { channelExclusion: 0 } },
                   from: 0, size: 50, sort: { field: "price+shipping", order: "asc" }, context: { shippingCountry: "US", cart: {} }, aggregations: ["listingType"] };
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        const r = await fetch(`https://mp-search-api.tcgplayer.com/v1/product/${pid}/listings`,
          { method: "POST", headers: { "Content-Type": "application/json" }, credentials: "include", body: JSON.stringify(body) });
        if (r.status === 429 || r.status >= 500) { await new Promise((s) => setTimeout(s, 4000)); continue; }
        if (!r.ok) return `${pid}|${printing}|ERR${r.status}|||||`;
        const res = ((await r.json()).results || [])[0] || {};
        const L = (res.results || []).map((x) => ({ t: x.listingType, p: +x.price + +(x.shippingPrice || 0), s: +(x.shippingPrice || 0), d: !!x.directListing,
                                                    ok: (+x.sellerRating >= 99 && x.sellerSales && x.sellerSales !== "NA") || !!x.directListing }));
        const std = L.filter((x) => x.t === "standard");
        const best = std[0];
        const direct = std.find((x) => x.d);
        const cheaperCustom = best ? L.filter((x) => x.t !== "standard" && x.p < best.p).length : L.length;
        const trusted = std.find((x) => x.ok);
        return `${pid}|${printing}|${best ? best.p.toFixed(2) : ""}|${best ? best.s.toFixed(2) : ""}|${std.length}${std.length === 50 ? "+" : ""}|${direct ? direct.p.toFixed(2) : ""}|${cheaperCustom}|${trusted ? trusted.p.toFixed(2) : ""}`;
      } catch (e) { await new Promise((s) => setTimeout(s, 2000)); }
    }
    window.__lcErr++;
    return `${pid}|${printing}|ERR|||||`;
  };
  const q = (window.__lc || []).slice();
  while (q.length) {
    const batch = q.splice(0, 3);                       // gentle: 3 at a time, then a pause
    window.__lcOut.push(...(await Promise.all(batch.map(one))));
    await new Promise((s) => setTimeout(s, 600));
  }
  window.__lcDone = true;
})();
`started ${(window.__lc || []).length} cards`;
