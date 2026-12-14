# Spike

Spike watches new UK eBay listings for graphics cards (and RAM in Phase 2). When something is listed well below market value, it sends a Telegram alert with a scam-risk score.

```
🔥 RTX 5090 (used) — £1,500 + £15 postage
Median £1,980 | 23% below | Est. resale margin £196
Scam risk: MEDIUM (seller has 4 feedback)
https://www.ebay.co.uk/itm/...
```

**Phase 1 (this version):** eBay UK, RTX 5090, Buy It Now and auctions ending soon, with Telegram alerts and Discord as a fallback.

Spike only uses the official eBay Browse API. It does no logging in, scraping behind logins, captcha or anti-bot workarounds, or auto-buying.

---

## Step-by-step setup (Windows PC)

### 1. Install Python
1. Download Python 3.11 or newer from https://www.python.org/downloads/.
2. In the installer, tick **"Add python.exe to PATH"**, then click Install.
3. Open **PowerShell** and check it worked: `python --version`

### 2. Get the code
```powershell
cd $HOME
git clone https://github.com/alexanderethan379/Spike.git
cd Spike
git checkout claude/project-thread-1pxtpg   # until it is merged
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m pytest                            # should say "52 passed"
```
If PowerShell refuses to run `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.

### 3. Create your `.env` file
```powershell
copy .env.example .env
notepad .env
```
Fill it in as you complete steps 4 to 6. Never commit this file; `.gitignore` already excludes it.

### 4. eBay keys (about 10 minutes, plus eBay's approval time)
1. Sign up at https://developer.ebay.com/ and sign in.
2. Go to **Application Keys** and create a keyset for **Production**, not Sandbox.
3. eBay will ask about **Marketplace Account Deletion notifications**. Choose **"exempt"**, with the reason that you don't store eBay user data. Spike only stores listing IDs, titles and prices.
4. Copy **App ID (Client ID)** into `EBAY_CLIENT_ID` and **Cert ID (Client Secret)** into `EBAY_CLIENT_SECRET`.
5. Check your daily limit under **Application Keys → API call limits**. If it isn't 5,000 for the Browse API, change `daily_call_limit` in `config/watchlist.yaml` to match.

### 5. Telegram bot (about 3 minutes)
1. In Telegram, open **@BotFather** and send `/newbot`. Pick a name, then a username ending in `bot`.
2. BotFather replies with a token like `123456:ABC...`. Put it in `TELEGRAM_BOT_TOKEN`.
3. Open your new bot in Telegram, press **Start**, and send it "hi".
4. Run `python -m spike.tools.telegram_chat_id` and copy the `TELEGRAM_CHAT_ID=...` line into `.env`.

### 6. Discord fallback (optional, about 2 minutes)
In Discord, go to Server → channel **Edit Channel → Integrations → Webhooks → New Webhook → Copy Webhook URL**. Put the URL in `DISCORD_WEBHOOK_URL`.

### 7. Test alerts
```powershell
python -m spike --test-alert
```
A `[TEST]` alert should arrive on your phone.

### 8. Dry run against eBay
```powershell
python -m spike --once --dry-run -v
```
This makes one real eBay poll and logs any deals and rejected titles without sending alerts. Look for `poll 1 done, eBay calls today: 1`.

### 9. Set your reference prices
Open `config/watchlist.yaml` and set `seed_median` for the RTX 5090 (used, new and refurb) to what you believe they actually sell for. Until Spike has seen at least 8 UK listings for a model and condition, it uses these figures on their own. After that, it blends them 50/50 with the rolling 14-day median of UK asking prices it has seen.

### 10. Run it
```powershell
python -m spike
```
Leave the window open. Each poll uses one Buy It Now search, plus one auction search every second poll. That works out to about 1,700 eBay calls a day at a 75-second interval.

**Start it automatically when you log in (optional):** create `run_spike.bat` containing
```
cd /d %USERPROFILE%\Spike
call .venv\Scripts\activate.bat
python -m spike >> spike.log 2>&1
```
Then press Win+R, type `shell:startup`, and put a shortcut to `run_spike.bat` in that folder. Your PC has to be on and awake for alerts to arrive.

---

## How it works

| Step | File | What it does |
|---|---|---|
| Fetch | `spike/sources/ebay.py` | Browse API, `EBAY_GB`, item location GB, sorted `newlyListed` (Buy It Now) or `endingSoonest` (auctions). One search per *category*, so adding models costs no extra calls. |
| Match | `spike/matching/normalise.py` | Title → model + condition (new/used/refurb). Rejects excluded phrases, eBay "for parts", ambiguous titles (e.g. "4090 / 5090") and per-model rejects (5090D, water blocks). |
| Fair value | `spike/pricing/stats.py` | Median and 25th percentile, combining your seed price with observed UK asking prices. |
| Deal | `spike/deals.py` | Total = price + postage. A deal is ≥ 15% below the median. Margin = median − total − selling fees − resale postage. |
| Scam score | `spike/scoring/scam.py` | Points for: >35% below median, <10 feedback, 0 feedback (new account), collection only, WhatsApp/bank transfer wording. Low <2, Medium 2–3, High ≥4. The listing is flagged, never hidden. |
| Alert | `spike/alerts/` | Telegram, then Discord if Telegram fails. The `alerts` table is keyed by listing ID, so a listing never triggers two alerts. Undelivered alerts are retried for 30 minutes. |
| Store | `spike/db.py` | SQLite file `spike.db`. |

Auctions are only alerted when they end within 30 minutes and the current bid plus postage is a deal. Auction bids are not used for the median.

## Known limits
- **No sold prices.** eBay's Browse API only shows active listings. Sold history lives in the Marketplace Insights API, which is "Limited Release" and needs eBay's approval. Spike's fair value is therefore seed plus asking prices, and asking prices run slightly above real sold prices. You can apply for Insights later and plug it into `pricing/`.
- **Account age** isn't in the Browse API, so a feedback score of 0 is used as a proxy for a new account.
- **Category ID** `27386` is eBay's Graphics/Video Cards category. If a dry run returns no listings, check the ID in the URL of the eBay UK category page and update `category_ids`.

## Tests
`python -m pytest` runs the title matching, scam score, pricing, eBay parsing and end-to-end deal/alert tests.
