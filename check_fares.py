"""Find Ryanair one-way fares under a price threshold and report new ones.

Reads config.json, queries Ryanair's public fare-finder API week by week,
and writes new cheap fares to alert.md (used by the workflow to open an issue).
Optionally sends a Telegram message if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are set.
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import date, timedelta

API = "https://www.ryanair.com/api/farfnd/v4/oneWayFares"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
SEEN_FILE = "seen.json"


def fetch(origin, start, end, cfg):
    params = {
        "departureAirportIataCode": origin,
        "outboundDepartureDateFrom": start.isoformat(),
        "outboundDepartureDateTo": end.isoformat(),
        "market": cfg.get("market", "en-gb"),
        "currency": cfg.get("currency", "EUR"),
        "priceValueTo": cfg["max_price"],
    }
    req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("fares", [])


def fetch_per_day(origin, dest, month, cfg):
    """Every day's cheapest fare for one route in one month."""
    url = f"{API}/{origin}/{dest}/cheapestPerDay?" + urllib.parse.urlencode(
        {"outboundMonthOfDate": month.isoformat(), "currency": cfg.get("currency", "EUR"), "market": cfg.get("market", "en-gb")})
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        days = json.load(r).get("outbound", {}).get("fares", [])
    names = {"AGA": "Agadir", "FEZ": "Fez", "RAK": "Marrakesh", "TNG": "Tangier", "NDR": "Nador", "OUD": "Oujda", "RBA": "Rabat", "CMN": "Casablanca"}
    out = []
    for d in days:
        if not d.get("price") or d.get("unavailable") or d.get("soldOut"):
            continue
        out.append({"outbound": {"price": d["price"], "departureDate": d.get("departureDate") or d["day"],
                    "departureAirport": {"iataCode": origin, "name": names.get(origin, origin)},
                    "arrivalAirport": {"iataCode": dest, "name": names.get(dest, dest), "countryName": ""}}})
    return out


def windows(start, end, dests):
    """With specific destinations, go month by month (one price per day). Otherwise, week by week."""
    day = start
    while day <= end:
        if dests:
            nxt = (day.replace(day=1) + timedelta(days=32)).replace(day=1)
        else:
            nxt = day + timedelta(days=7)
        yield day, min(nxt - timedelta(days=1), end)
        day = nxt


def main():
    cfg = json.load(open("config.json"))
    seen = json.load(open(SEEN_FILE)) if os.path.exists(SEEN_FILE) else {}
    today = date.today()
    start = max(date.fromisoformat(cfg["date_from"]), today)
    end = date.fromisoformat(cfg["date_to"])
    dests = {d.upper() for d in cfg.get("destinations", [])}

    found = {}
    errors = 0
    for origin in cfg["origins"]:
        for day, stop in windows(start, end, dests):
            fares = []
            try:
                if dests:
                    for d in sorted(dests):
                        fares += fetch_per_day(origin, d, day.replace(day=1), cfg)
                else:
                    fares = fetch(origin, day, stop, cfg)
            except Exception as e:
                errors += 1
                print(f"warning: {origin} {day}..{stop}: {e}", file=sys.stderr)
            for f in fares:
                o = f["outbound"]
                price = o["price"]["value"]
                to = o["arrivalAirport"]
                dep = o["departureDate"][:16]
                if price > cfg["max_price"] or (dests and to["iataCode"] not in dests) or not (day.isoformat() <= dep[:10] <= stop.isoformat()):
                    continue
                key = f"{o['departureAirport']['iataCode']}-{to['iataCode']}-{dep}"
                found[key] = {
                    "from": o["departureAirport"]["name"],
                    "to": f"{to['name']} ({to['iataCode']})",
                    "country": to.get("countryName", ""),
                    "date": dep.replace("T", " "),
                    "price": price,
                    "currency": o["price"]["currencyCode"],
                    "link": f"https://www.ryanair.com/gb/en/trip/flights/select?adults=1&dateOut={dep[:10]}&isReturn=false&originIata={o['departureAirport']['iataCode']}&destinationIata={to['iataCode']}",
                }

    if errors and not found:
        sys.exit("Ryanair API failed for every request")

    # New = not seen before, or cheaper than last time
    new = {k: v for k, v in found.items() if k not in seen or v["price"] < seen[k]}
    json.dump({k: v["price"] for k, v in found.items()}, open(SEEN_FILE, "w"), indent=1, sort_keys=True)
    print(f"{len(found)} fares under {cfg['max_price']} {cfg['currency']}, {len(new)} new")

    if not new:
        return
    rows = sorted(new.values(), key=lambda v: (v["price"], v["date"]))
    lines = [f"Found {len(rows)} new Ryanair fares under {cfg['max_price']} {cfg['currency']}:", "",
             "| Price | Route | Date | Book |", "|---|---|---|---|"]
    for v in rows:
        lines.append(f"| **{v['price']} {v['currency']}** | {v['from']} → {v['to']} {v['country']} | {v['date']} | [link]({v['link']}) |")
    text = "\n".join(lines)
    open("alert.md", "w").write(text)

    token = os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID") or os.getenv("CHAT_ID")
    if token and chat:
        msg = "\n".join(f"{v['price']} {v['currency']}  {v['from']} → {v['to']}  {v['date']}" for v in rows[:40])
        data = urllib.parse.urlencode({"chat_id": chat, "text": f"✈️ Cheap Ryanair fares:\n{msg}"}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=30)


if __name__ == "__main__":
    main()
