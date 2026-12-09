# Ryanair cheap fare alerts

Every 6 hours GitHub Actions checks Ryanair one-way fares from the airports in `config.json`
and opens a GitHub issue (which emails you) when it finds new fares under `max_price`.

## Settings (`config.json`)
- `origins`: departure airports, e.g. `["AGA"]`
- `destinations`: `["FEZ"]` checks every day on that route; `[]` checks any destination (cheapest per week)
- `date_from` / `date_to`: travel window
- `max_price` + `currency`: alert threshold (20 EUR ≈ 21–22 USD)

## Optional Telegram alerts
Add repo secrets `TELEGRAM_TOKEN` and `CHAT_ID` (Settings → Secrets and variables → Actions). `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` also work.

`main.py` is the older always-on version; GitHub Actions uses `check_fares.py`.

## Run now
Actions tab → "Check Ryanair fares" → Run workflow.
