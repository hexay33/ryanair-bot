import requests
import time
import os
from datetime import datetime, timedelta

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

PRICE_LIMIT = 190
CHECK_EVERY_HOURS = 3

ROUTES = [
    ("FEZ", "AGA"),
    ("AGA", "FEZ"),
]

sent_alerts = set()

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json"
}

def send_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": text}, timeout=10)

def check_route(origin, dest):
    today = datetime.today()
    end = today + timedelta(days=365)

    url = "https://www.ryanair.com/api/farfnd/3/roundTripFares"
    params = {
        "departureAirportIataCode": origin,
        "arrivalAirportIataCode": dest,
        "outboundDepartureDateFrom": today.strftime("%Y-%m-%d"),
        "outboundDepartureDateTo": end.strftime("%Y-%m-%d"),
        "market": "en-gb",
        "currency": "MAD"
    }

    r = requests.get(url, params=params, headers=HEADERS, timeout=20)
    fares = r.json().get("fares", [])

    for f in fares:
        price = f["outbound"]["price"]["value"]
        date = f["outbound"]["departureDate"][:10]
        key = f"{origin}-{dest}-{date}"

        if price <= PRICE_LIMIT and key not in sent_alerts:
            sent_alerts.add(key)

            link = (
                "https://www.ryanair.com/gb/en/trip/flights/select"
                f"?adults=1&originIata={origin}"
                f"&destinationIata={dest}&dateOut={date}"
            )

            send_telegram(
                f"🔥 RYANAIR DEAL\n\n"
                f"✈ {origin} → {dest}\n"
                f"📅 {date}\n"
                f"💰 {price} MAD\n\n"
                f"{link}"
            )

print("🤖 Ryanair bot running in the cloud...")

while True:
    try:
        for o, d in ROUTES:
            check_route(o, d)
        time.sleep(60 * 60 * CHECK_EVERY_HOURS)
    except Exception as e:
        print("Error:", e)
        time.sleep(600)
