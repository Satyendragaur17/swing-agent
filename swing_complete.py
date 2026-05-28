"""
================================================================
  AI SWING TRADE AGENT — COMPLETE VERSION
  Indian Stock Market (NSE/BSE)
  
  Features:
  1. FII/DII Daily Data
  2. Sector Heatmap  
  3. NIFTY Support/Resistance
  4. Results This Week (upcoming)
  5. Yesterday Results Reaction
  6. 7-Day Breakout Scanner (NIFTY 50)
  7. Volume Surge Alerts
  8. Stock-Specific News
  9. AI Swing Picks (OpenRouter)
  10. Open Trade Tracker
  11. Hourly Market Updates
  12. Evening Summary

  Schedule:
  9:00 AM  - Full Morning Report
  9:30 AM  - Opening Update
  10:30 AM - Hourly Update
  11:30 AM - Hourly Update
  12:30 PM - Hourly Update
  1:30 PM  - Hourly Update
  2:30 PM  - Hourly Update
  3:15 PM  - Pre-Close Alert
  3:30 PM  - Evening Summary

  Run modes:
  python swing_complete.py           -> Scheduled mode
  python swing_complete.py --now     -> Test immediately
  python swing_complete.py --trade INFY 1800 1770 1860  -> Add trade
  python swing_complete.py --status  -> Show open trades
================================================================
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import yfinance as yf
import pandas as pd
import requests
import schedule
import time
import json
import logging
import os
from datetime import datetime, timedelta
from xml.etree import ElementTree as ET

# ================================================================
# LOGGING SETUP
# ================================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    handlers=[
        logging.FileHandler("swing_complete.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

# ================================================================
# CONFIG — Yahan apni details bharo
# ================================================================
CONFIG = {
    # Groq AI (free) — console.groq.com se lo
    "GROQ_API_KEY": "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",

    # Telegram — @BotFather se token, @userinfobot se chat id
    "TELEGRAM_BOT_TOKEN": "8640161809:AAFntOePVxRS01-2uFz1uznobnKnrWRyCo0",
    "TELEGRAM_CHAT_ID":   "7994951998",

    # Trading profile
    "CAPITAL":   100000,
    "RISK_PCT":  2.0,
    "MIN_RR":    2.0,
    "RSI_MIN":   40,
    "RSI_MAX":   62,
    "VOL_MULT":  1.4,

    # Timings
    "MORNING_TIME":   "09:00",
    "OPENING_TIME":   "09:30",
    "HOURLY_TIMES":   ["10:30","11:30","12:30","13:30","14:30"],
    "PRECLOSE_TIME":  "15:15",
    "EVENING_TIME":   "15:30",

    # Files
    "TRADES_FILE":  "trades.json",
    "REPORTS_DIR":  "reports",
}

# ================================================================
# WATCHLIST
# ================================================================
WATCHLIST = [
    "INFY.NS","TCS.NS","WIPRO.NS","HCLTECH.NS","TECHM.NS","LTIM.NS",
    "HDFCBANK.NS","ICICIBANK.NS","AXISBANK.NS","SBIN.NS","KOTAKBANK.NS","INDUSINDBK.NS",
    "MARUTI.NS","HEROMOTOCO.NS","EICHERMOT.NS","BAJAJ-AUTO.NS",
    "SUNPHARMA.NS","DRREDDY.NS","CIPLA.NS","DIVISLAB.NS",
    "HINDUNILVR.NS","ITC.NS","NESTLEIND.NS","BRITANNIA.NS",
    "RELIANCE.NS","ONGC.NS","NTPC.NS","POWERGRID.NS",
    "TATASTEEL.NS","JSWSTEEL.NS","HINDALCO.NS",
    "BAJFINANCE.NS","LT.NS","ASIANPAINT.NS","ADANIENT.NS",
]

NIFTY50 = [
    "RELIANCE.NS","TCS.NS","HDFCBANK.NS","INFY.NS","ICICIBANK.NS",
    "HINDUNILVR.NS","ITC.NS","SBIN.NS","BHARTIARTL.NS","KOTAKBANK.NS",
    "LT.NS","AXISBANK.NS","ASIANPAINT.NS","MARUTI.NS","SUNPHARMA.NS",
    "TITAN.NS","BAJFINANCE.NS","WIPRO.NS","HCLTECH.NS","NTPC.NS",
    "POWERGRID.NS","ONGC.NS","TATAMOTORS.NS","TECHM.NS","INDUSINDBK.NS",
    "BAJAJFINSV.NS","DRREDDY.NS","CIPLA.NS","GRASIM.NS","JSWSTEEL.NS",
    "TATASTEEL.NS","HINDALCO.NS","ADANIENT.NS","ADANIPORTS.NS","COALINDIA.NS",
    "BPCL.NS","DIVISLAB.NS","HEROMOTOCO.NS","EICHERMOT.NS","NESTLEIND.NS",
    "BRITANNIA.NS","APOLLOHOSP.NS","TATACONSUM.NS","LTIM.NS","BAJAJ-AUTO.NS",
    "UPL.NS","SBILIFE.NS","HDFCLIFE.NS","SHRIRAMFIN.NS","MM.NS",
]

SECTOR_INDICES = {
    "IT":      "^CNXIT",
    "Bank":    "^NSEBANK",
    "Auto":    "^CNXAUTO",
    "Pharma":  "^CNXPHARMA",
    "FMCG":    "^CNXFMCG",
    "Metal":   "^CNXMETAL",
    "Realty":  "^CNXREALTY",
    "Energy":  "^CNXENERGY",
}

# ================================================================
# TECHNICAL INDICATORS
# ================================================================
def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()

def rsi(s, n=14):
    d = s.diff()
    g = d.clip(lower=0).rolling(n).mean()
    l = (-d.clip(upper=0)).rolling(n).mean()
    return 100 - (100 / (1 + g / l))

def atr(h, l, c, n=14):
    tr = pd.concat([h-l, (h-c.shift()).abs(), (l-c.shift()).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()

# ================================================================
# BLOCK 1 — MARKET DATA
# ================================================================
def fetch_indices():
    result = {}
    pairs = [("NIFTY 50","^NSEI"),("NIFTY Bank","^NSEBANK"),("India VIX","^INDIAVIX")]
    for name, sym in pairs:
        try:
            h = yf.Ticker(sym).history(period="5d")
            if len(h) >= 2:
                p, prev = h["Close"].iloc[-1], h["Close"].iloc[-2]
                result[name] = {"price": round(p,2), "change": round((p-prev)/prev*100,2)}
                log.info(f"  {name}: {p:.0f} ({result[name]['change']:+.2f}%)")
        except Exception as e:
            log.debug(f"Index {name}: {e}")
    return result

def fetch_global():
    signals = {}
    pairs = [("SGX Nifty","^NSEI"),("Dow","YM=F"),("Nasdaq","NQ=F"),
             ("Crude","CL=F"),("Gold","GC=F"),("USD/INR","USDINR=X")]
    for name, sym in pairs:
        try:
            h = yf.Ticker(sym).history(period="2d")
            if len(h) >= 2:
                p, prev = h["Close"].iloc[-1], h["Close"].iloc[-2]
                signals[name] = {"price": round(p,2), "chg": round((p-prev)/prev*100,2)}
        except Exception as e:
            log.debug(f"Global {name}: {e}")
    return signals

# ================================================================
# BLOCK 2 — FII/DII DATA
# ================================================================
def fetch_fii_dii():
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
            "Referer": "https://www.nseindia.com/market-data/fii-dii-activity",
        }
        session = requests.Session()
        session.get("https://www.nseindia.com", headers=headers, timeout=10)
        r = session.get("https://www.nseindia.com/api/fiidiiTradeReact", headers=headers, timeout=10)
        data = r.json()
        result = {}
        for item in data:
            cat = item.get("category","")
            if "FII" in cat or "Foreign" in cat:
                result["FII"] = {
                    "buy": item.get("buyValue", 0),
                    "sell": item.get("sellValue", 0),
                    "net": item.get("netValue", 0),
                }
            elif "DII" in cat or "Domestic" in cat:
                result["DII"] = {
                    "buy": item.get("buyValue", 0),
                    "sell": item.get("sellValue", 0),
                    "net": item.get("netValue", 0),
                }
        return result
    except Exception as e:
        log.debug(f"FII/DII fetch failed: {e}")
        return {}

# ================================================================
# BLOCK 3 — SECTOR HEATMAP
# ================================================================
def fetch_sectors():
    sectors = {}
    for name, sym in SECTOR_INDICES.items():
        try:
            h = yf.Ticker(sym).history(period="5d")
            if len(h) >= 2:
                p, prev = h["Close"].iloc[-1], h["Close"].iloc[-2]
                chg = round((p-prev)/prev*100, 2)
                sectors[name] = chg
        except Exception as e:
            log.debug(f"Sector {name}: {e}")
    return sectors

# ================================================================
# BLOCK 4 — NIFTY SUPPORT/RESISTANCE
# ================================================================
# ================================================================
# SIDEWAYS MARKET DETECTION
# ================================================================
def detect_market_condition():
    """Detect if market is Bullish, Bearish or Sideways."""
    try:
        h = yf.Ticker("^NSEI").history(period="10d")
        if len(h) < 5:
            return {"condition": "UNKNOWN", "message": ""}

        # Last 5 days high/low range
        last5 = h.tail(5)
        high5 = last5["High"].max()
        low5  = last5["Low"].min()
        range_pct = round((high5 - low5) / low5 * 100, 2)

        # Current vs 20 EMA
        ema20    = ema(h["Close"], 20).iloc[-1]
        current  = h["Close"].iloc[-1]
        chg_5d   = round((current - h["Close"].iloc[-5]) / h["Close"].iloc[-5] * 100, 2)

        if range_pct < 1.5 and abs(chg_5d) < 1.0:
            condition = "SIDEWAYS"
            message   = f"NIFTY pichle 5 din se {low5:.0f}—{high5:.0f} range mein hai ({range_pct:.1f}% range)"
            safe      = False
        elif current > ema20 and chg_5d > 0.5:
            condition = "BULLISH"
            message   = f"NIFTY uptrend mein — {chg_5d:+.1f}% last 5 days"
            safe      = True
        elif current < ema20 and chg_5d < -0.5:
            condition = "BEARISH"
            message   = f"NIFTY downtrend mein — {chg_5d:+.1f}% last 5 days"
            safe      = False
        else:
            condition = "NEUTRAL"
            message   = f"NIFTY mixed — {chg_5d:+.1f}% last 5 days"
            safe      = True

        return {
            "condition": condition,
            "message":   message,
            "range_pct": range_pct,
            "chg_5d":    chg_5d,
            "safe":      safe,
        }
    except Exception as e:
        log.debug(f"Market condition: {e}")
        return {"condition": "UNKNOWN", "message": "", "safe": True}


def fetch_nifty_levels():
    try:
        h = yf.Ticker("^NSEI").history(period="30d")
        if len(h) < 10:
            return {}
        recent = h.tail(20)
        current = h["Close"].iloc[-1]
        support    = round(recent["Low"].min(), 0)
        resistance = round(recent["High"].max(), 0)
        pivot      = round((recent["High"].iloc[-1] + recent["Low"].iloc[-1] + recent["Close"].iloc[-1]) / 3, 0)
        s1 = round(2 * pivot - recent["High"].iloc[-1], 0)
        r1 = round(2 * pivot - recent["Low"].iloc[-1], 0)

        if current < pivot:
            status = "Below pivot — cautious"
        elif current < r1:
            status = "Between pivot and R1 — moderate"
        else:
            status = "Above R1 — strong bullish"

        return {
            "current":    round(current, 0),
            "support":    support,
            "resistance": resistance,
            "pivot":      pivot,
            "s1":         s1,
            "r1":         r1,
            "status":     status,
        }
    except Exception as e:
        log.debug(f"NIFTY levels: {e}")
        return {}

# ================================================================
# BLOCK 5 — RESULTS CALENDAR
# ================================================================
def fetch_results_calendar():
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
            "Referer": "https://www.nseindia.com/market-data/upcoming-result",
        }
        session = requests.Session()
        session.get("https://www.nseindia.com", headers=headers, timeout=10)
        r = session.get("https://www.nseindia.com/api/event-calendar", headers=headers, timeout=10)
        data = r.json()

        today = datetime.now().date()
        week_end = today + timedelta(days=7)
        yesterday = today - timedelta(days=1)

        upcoming = []
        yesterday_results = []

        for item in data:
            try:
                purpose = item.get("purpose","").lower()
                if "result" not in purpose and "financial" not in purpose:
                    continue
                date_str = item.get("date","")
                if not date_str:
                    continue
                event_date = datetime.strptime(date_str[:10], "%d-%b-%Y").date()
                symbol = item.get("symbol","")

                if today <= event_date <= week_end:
                    upcoming.append({
                        "symbol": symbol,
                        "date": event_date.strftime("%d %b (%a)"),
                        "purpose": item.get("purpose","Results")
                    })
                elif event_date == yesterday:
                    yesterday_results.append({"symbol": symbol})
            except:
                continue

        return {"upcoming": upcoming[:10], "yesterday": yesterday_results[:10]}
    except Exception as e:
        log.debug(f"Results calendar: {e}")
        return {"upcoming": [], "yesterday": []}

# ================================================================
# BLOCK 6 — YESTERDAY RESULTS REACTION
# ================================================================
def fetch_results_reaction(yesterday_results):
    reactions = []
    for item in yesterday_results:
        sym = item["symbol"] + ".NS"
        try:
            h = yf.Ticker(sym).history(period="5d")
            if len(h) >= 2:
                today_p = h["Close"].iloc[-1]
                prev_p  = h["Close"].iloc[-2]
                chg     = round((today_p - prev_p) / prev_p * 100, 2)
                if chg >= 2:
                    signal = "Momentum Buy"
                    action = "BUY"
                elif chg <= -2:
                    signal = "Avoid — weakness"
                    action = "AVOID"
                else:
                    signal = "Neutral"
                    action = "WATCH"
                reactions.append({
                    "symbol": item["symbol"],
                    "change": chg,
                    "signal": signal,
                    "action": action,
                })
        except:
            continue
    return reactions

# ================================================================
# BLOCK 7 — 7-DAY BREAKOUT SCANNER (NIFTY 50)
# ================================================================
def fetch_7day_breakouts():
    breakouts = []
    log.info("Scanning 7-day breakouts in NIFTY 50...")
    for sym in NIFTY50:
        try:
            h = yf.Ticker(sym).history(period="20d")
            if len(h) < 10:
                continue
            current_close  = h["Close"].iloc[-1]
            last_7_high    = h["High"].iloc[-8:-1].max()
            avg_volume     = h["Volume"].rolling(20).mean().iloc[-1]
            today_volume   = h["Volume"].iloc[-1]
            vol_ratio      = round(today_volume / avg_volume, 2) if avg_volume > 0 else 0
            rsi_val        = round(rsi(h["Close"]).iloc[-1], 1)

            if (current_close > last_7_high and
                vol_ratio >= 1.5 and
                45 <= rsi_val <= 68):
                breakouts.append({
                    "symbol":    sym.replace(".NS",""),
                    "price":     round(current_close, 2),
                    "vol_ratio": vol_ratio,
                    "rsi":       rsi_val,
                    "7d_high":   round(last_7_high, 2),
                })
        except:
            continue
    breakouts.sort(key=lambda x: x["vol_ratio"], reverse=True)
    log.info(f"7-day breakouts found: {len(breakouts)}")
    return breakouts[:5]

# ================================================================
# BLOCK 8 — VOLUME SURGE ALERTS
# ================================================================
def fetch_volume_surges():
    surges = []
    for sym in WATCHLIST:
        try:
            h = yf.Ticker(sym).history(period="25d")
            if len(h) < 21:
                continue
            avg_vol   = h["Volume"].iloc[-21:-1].mean()
            today_vol = h["Volume"].iloc[-1]
            ratio     = round(today_vol / avg_vol, 2) if avg_vol > 0 else 0
            if ratio >= 2.5:
                price = round(h["Close"].iloc[-1], 2)
                chg   = round((h["Close"].iloc[-1] - h["Close"].iloc[-2]) / h["Close"].iloc[-2] * 100, 2)
                surges.append({
                    "symbol":    sym.replace(".NS",""),
                    "ratio":     ratio,
                    "price":     price,
                    "change":    chg,
                    "direction": "UP" if chg > 0 else "DOWN",
                })
        except:
            continue
    surges.sort(key=lambda x: x["ratio"], reverse=True)
    return surges[:5]

# ================================================================
# BLOCK 9 — STOCK NEWS (Google RSS)
# ================================================================
def fetch_stock_news(symbols):
    news_map = {}
    for sym in symbols[:4]:
        try:
            query = sym.replace(".NS","") + " NSE stock India"
            url   = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
            r     = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
            root  = ET.fromstring(r.content)
            items = root.findall(".//item")
            if items:
                title = items[0].find("title").text or ""
                title = title[:80]
                pub   = items[0].find("pubDate")
                pub   = pub.text[:16] if pub is not None else ""
                title_lower = title.lower()
                if any(w in title_lower for w in ["win","gain","profit","surge","beat","buy","upgrade","high","deal","launch"]):
                    sentiment = "Bullish"
                elif any(w in title_lower for w in ["loss","fall","decline","miss","sell","downgrade","weak","cut","low","fraud"]):
                    sentiment = "Bearish"
                else:
                    sentiment = "Neutral"
                news_map[sym.replace(".NS","")] = {
                    "title":     title,
                    "sentiment": sentiment,
                    "pub":       pub,
                }
        except Exception as e:
            log.debug(f"News {sym}: {e}")
    return news_map

# ================================================================
# BLOCK 9B — F&O OPTIONS DATA
# ================================================================
def fetch_options_data():
    """Fetch NIFTY Option Chain — tries multiple sources."""
    
    # Try Source 1: NSE with full browser simulation
    result = _fetch_nse_options()
    if result:
        return result
    
    # Try Source 2: NSE alternate endpoint
    result = _fetch_nse_options_v2()
    if result:
        return result

    log.warning("All option chain sources failed")
    return None


def _fetch_nse_options():
    """NSE option chain with full browser cookie simulation."""
    try:
        import time as _time
        session = requests.Session()
        
        headers_base = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }
        
        # Step 1: Get cookies from homepage
        session.get("https://www.nseindia.com", 
                   headers={**headers_base, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"},
                   timeout=15)
        _time.sleep(2)
        
        # Step 2: Hit option chain page
        session.get("https://www.nseindia.com/option-chain",
                   headers={**headers_base, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                            "Referer": "https://www.nseindia.com"},
                   timeout=15)
        _time.sleep(1)
        
        # Step 3: Fetch data
        r = session.get(
            "https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY",
            headers={**headers_base,
                    "Accept": "application/json, text/plain, */*",
                    "Referer": "https://www.nseindia.com/option-chain",
                    "X-Requested-With": "XMLHttpRequest"},
            timeout=20
        )
        
        if r.status_code != 200:
            log.warning(f"NSE v1 status: {r.status_code}")
            return None
            
        data = r.json()
        return _parse_option_chain(data)
        
    except Exception as e:
        log.warning(f"NSE options v1 failed: {e}")
        return None


def _fetch_nse_options_v2():
    """NSE option chain alternate approach."""
    try:
        import time as _time
        session = requests.Session()
        
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0"
        
        # Firefox headers
        headers = {
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }
        
        session.get("https://www.nseindia.com", headers=headers, timeout=15)
        _time.sleep(3)
        
        data_headers = {**headers,
                       "Accept": "application/json, text/plain, */*",
                       "Referer": "https://www.nseindia.com/option-chain",
                       "X-Requested-With": "XMLHttpRequest"}
        
        r = session.get(
            "https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY",
            headers=data_headers, timeout=25
        )
        
        if r.status_code != 200:
            log.warning(f"NSE v2 status: {r.status_code}")
            return None
            
        data = r.json()
        return _parse_option_chain(data)
        
    except Exception as e:
        log.warning(f"NSE options v2 failed: {e}")
        return None


def _parse_option_chain(data):
    """Parse NSE option chain JSON into structured data."""
    try:
        records    = data["records"]["data"]
        curr_price = data["records"]["underlyingValue"]
        expiry     = data["records"]["expiryDates"][0]

        calls = []
        puts  = []

        for rec in records:
            strike = rec.get("strikePrice", 0)
            if abs(strike - curr_price) > 2000:
                continue

            ce = rec.get("CE", {})
            if ce:
                oi = ce.get("openInterest", 0)
                if oi > 0:
                    calls.append({
                        "strike": strike,
                        "oi":     oi,
                        "oi_chg": ce.get("changeinOpenInterest", 0),
                        "ltp":    ce.get("lastPrice", 0),
                        "iv":     ce.get("impliedVolatility", 0),
                    })

            pe = rec.get("PE", {})
            if pe:
                oi = pe.get("openInterest", 0)
                if oi > 0:
                    puts.append({
                        "strike": strike,
                        "oi":     oi,
                        "oi_chg": pe.get("changeinOpenInterest", 0),
                        "ltp":    pe.get("lastPrice", 0),
                        "iv":     pe.get("impliedVolatility", 0),
                    })

        calls.sort(key=lambda x: x["oi_chg"], reverse=True)
        puts.sort(key=lambda x:  x["oi_chg"], reverse=True)

        total_call_oi = sum(c["oi"] for c in calls)
        total_put_oi  = sum(p["oi"] for p in puts)
        pcr = round(total_put_oi / total_call_oi, 2) if total_call_oi > 0 else 1.0

        # Max Pain
        all_strikes = sorted(set([c["strike"] for c in calls] + [p["strike"] for p in puts]))
        max_pain_strike = curr_price
        min_pain = float('inf')
        for test_strike in all_strikes:
            pain = sum((test_strike - c["strike"]) * c["oi"] for c in calls if test_strike > c["strike"])
            pain += sum((p["strike"] - test_strike) * p["oi"] for p in puts if test_strike < p["strike"])
            if pain < min_pain:
                min_pain = pain
                max_pain_strike = test_strike

        # Bias
        if pcr > 1.3:
            bias, reason = "BULLISH", "Put OI heavy — strong support"
        elif pcr < 0.7:
            bias, reason = "BEARISH", "Call OI heavy — strong resistance"
        else:
            bias, reason = "NEUTRAL", "Balanced OI — range-bound"

        call_resistance = max(calls, key=lambda x: x["oi"])["strike"] if calls else curr_price
        put_support     = max(puts,  key=lambda x: x["oi"])["strike"] if puts  else curr_price

        nifty_vs_maxpain = curr_price - max_pain_strike
        if pcr > 1.2 and nifty_vs_maxpain < 0:
            signal_15m = "BUY BIAS (CE)"
        elif pcr < 0.8 and nifty_vs_maxpain > 0:
            signal_15m = "SELL BIAS (PE)"
        elif abs(nifty_vs_maxpain) < 50:
            signal_15m = "RANGE BOUND"
        else:
            signal_15m = "WAIT & WATCH"

        log.info(f"Options data fetched! NIFTY:{curr_price} PCR:{pcr} MaxPain:{max_pain_strike}")

        return {
            "current_price":   round(curr_price, 2),
            "expiry":          expiry,
            "pcr":             pcr,
            "max_pain":        max_pain_strike,
            "call_resistance": call_resistance,
            "put_support":     put_support,
            "top_calls":       calls[:5],
            "top_puts":        puts[:5],
            "market_bias":     bias,
            "bias_reason":     reason,
            "signal_15m":      signal_15m,
            "total_call_oi":   round(total_call_oi/100000, 1),
            "total_put_oi":    round(total_put_oi/100000, 1),
        }

    except Exception as e:
        log.error(f"Option chain parse error: {e}")
        return None




def format_options_section(fo_data):
    """Format F&O section for Telegram report."""
    if not fo_data:
        return "OPTIONS DATA: Unavailable (NSE API timeout)"

    lines = []
    lines.append("OPTIONS CHAIN ANALYSIS (NIFTY)")
    lines.append("----------------------------")
    lines.append(f"Expiry: {fo_data['expiry']}")
    lines.append(f"NIFTY: {fo_data['current_price']}")
    lines.append(f"PCR: {fo_data['pcr']} | Max Pain: {fo_data['max_pain']}")
    lines.append(f"Call OI: {fo_data['total_call_oi']}L | Put OI: {fo_data['total_put_oi']}L")
    lines.append(f"Support: {fo_data['put_support']} | Resistance: {fo_data['call_resistance']}")
    lines.append(f"Market Bias: *{fo_data['market_bias']}*")
    lines.append(f"_{fo_data['bias_reason']}_")
    lines.append("")

    lines.append("TOP 5 CALL OI BUILDUP (Resistance)")
    for c in fo_data["top_calls"]:
        oi_l  = round(c["oi"]/100000, 1)
        chg_l = round(c["oi_chg"]/100000, 1)
        sign  = "+" if chg_l >= 0 else ""
        lines.append(f"• {c['strike']} CE | OI:{oi_l}L | Chg:{sign}{chg_l}L | LTP:Rs.{c['ltp']}")

    lines.append("")
    lines.append("TOP 5 PUT OI BUILDUP (Support)")
    for p in fo_data["top_puts"]:
        oi_l  = round(p["oi"]/100000, 1)
        chg_l = round(p["oi_chg"]/100000, 1)
        sign  = "+" if chg_l >= 0 else ""
        lines.append(f"• {p['strike']} PE | OI:{oi_l}L | Chg:{sign}{chg_l}L | LTP:Rs.{p['ltp']}")

    lines.append("")
    lines.append(f"15-MIN SIGNAL: *{fo_data['signal_15m']}*")
    lines.append(f"_Based on PCR + Max Pain analysis_")
    lines.append(f"_Note: Signal is probability-based, not guaranteed_")

    return "\n".join(lines)


# ================================================================
# BACKTESTING SCORE
# ================================================================
def compute_backtest_score(symbol, pattern):
    """Check how well this pattern worked on this stock historically."""
    try:
        df = yf.Ticker(symbol).history(period="6mo")
        if len(df) < 60:
            return None

        df["e20"]  = ema(df["Close"], 20)
        df["e50"]  = ema(df["Close"], 50)
        df["e200"] = ema(df["Close"], 200)
        df["rsi"]  = rsi(df["Close"])
        df["atr"]  = atr(df["High"], df["Low"], df["Close"])
        df["vol_20avg"] = df["Volume"].rolling(20).mean()
        # Fix zero volume: use last non-zero volume
        vol_series = df["Volume"].copy()
        vol_series = vol_series.replace(0, float("nan"))
        vol_series = vol_series.ffill()
        df["vr"] = vol_series / df["vol_20avg"]

        trades_taken  = 0
        trades_won    = 0
        total_return  = 0

        for i in range(30, len(df) - 10):
            row  = df.iloc[i]
            prev = df.iloc[i-1]
            price = row["Close"]

            if any(pd.isna(row[x]) for x in ["e20","e50","e200","rsi","atr","vr"]):
                continue
            if price < row["e200"] * 0.95:
                continue
            if not (38 <= row["rsi"] <= 64):
                continue

            signal = False

            if pattern == "EMA Pullback":
                near_ema = abs(price - row["e20"]) / row["e20"] < 0.02
                if near_ema and price > row["e50"] and row["Close"] > row["Open"]:
                    signal = True

            elif pattern == "Breakout":
                recent_high = df["High"].iloc[i-20:i].max()
                if price > recent_high * 0.998 and row["vr"] >= 1.5:
                    signal = True

            elif pattern == "Inside Bar":
                inside = row["High"] < prev["High"] and row["Low"] > prev["Low"]
                if inside and price > row["e20"]:
                    signal = True

            if not signal:
                continue

            # Simulate trade
            entry  = price
            sl     = entry - row["atr"] * 1.5
            target = entry + (entry - sl) * 2.0
            risk   = entry - sl

            trades_taken += 1
            won = False

            for j in range(i+1, min(i+11, len(df))):
                future = df.iloc[j]
                if future["Low"] <= sl:
                    total_return -= risk
                    break
                if future["High"] >= target:
                    total_return += risk * 2
                    won = True
                    trades_won += 1
                    break

        if trades_taken < 3:
            return {
                "trades":     0,
                "wins":       0,
                "win_rate":   50,
                "score":      7,
                "verdict":    "Insufficient data",
            }

        win_rate = round(trades_won / trades_taken * 100, 1)

        if win_rate >= 70:
            score   = 15
            verdict = "Excellent history"
        elif win_rate >= 60:
            score   = 12
            verdict = "Good history"
        elif win_rate >= 50:
            score   = 8
            verdict = "Average history"
        else:
            score   = 4
            verdict = "Poor history — be careful"

        return {
            "trades":   trades_taken,
            "wins":     trades_won,
            "win_rate": win_rate,
            "score":    score,
            "verdict":  verdict,
        }

    except Exception as e:
        log.debug(f"Backtest {symbol}: {e}")
        return None


# ================================================================
# NEWS SENTIMENT AI SCORING
# ================================================================
def fetch_news_with_sentiment(symbols):
    """Fetch news and score sentiment using Groq AI."""
    news_map = {}

    for sym in symbols[:4]:
        try:
            name = sym.replace(".NS", "")
            query = f"{name} NSE stock India"
            url   = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
            r     = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
            root  = ET.fromstring(r.content)
            items = root.findall(".//item")

            headlines = []
            for item in items[:5]:
                title = item.find("title")
                if title is not None and title.text:
                    headlines.append(title.text[:100])

            if not headlines:
                continue

            # Simple rule-based sentiment (fast, no API needed)
            bull_words = ["win","gain","profit","surge","beat","buy","upgrade",
                         "high","deal","launch","record","growth","positive",
                         "strong","rally","jump","rise","acquire","expand"]
            bear_words = ["loss","fall","decline","miss","sell","downgrade",
                         "weak","cut","low","fraud","probe","penalty","drop",
                         "concern","risk","crash","slow","debt","exit"]

            bull_count = 0
            bear_count = 0
            all_text   = " ".join(headlines).lower()

            for w in bull_words:
                bull_count += all_text.count(w)
            for w in bear_words:
                bear_count += all_text.count(w)

            if bull_count > bear_count + 1:
                sentiment = "BULLISH"
                score     = min(15, 8 + bull_count * 2)
            elif bear_count > bull_count + 1:
                sentiment = "BEARISH"
                score     = max(0, 5 - bear_count)
            else:
                sentiment = "NEUTRAL"
                score     = 7

            news_map[name] = {
                "headlines":  headlines[:3],
                "sentiment":  sentiment,
                "score":      score,
                "bull_count": bull_count,
                "bear_count": bear_count,
            }
            log.info(f"  News {name}: {sentiment} (B:{bull_count} vs B:{bear_count})")

        except Exception as e:
            log.debug(f"News sentiment {sym}: {e}")

    return news_map


# ================================================================
# BETTER SCORING SYSTEM (MACD + BB + RS + 52W)
# ================================================================
def compute_advanced_score(df, symbol):
    """Score stock on multiple parameters out of 100."""
    try:
        score_breakdown = {
            "ema_trend":    0,   # max 20
            "rsi":          0,   # max 15
            "volume":       0,   # max 15
            "macd":         0,   # max 15
            "bb_squeeze":   0,   # max 10
            "rs_nifty":     0,   # max 15
            "near_52w_high": 0,  # max 10
        }

        close  = df["Close"]
        high   = df["High"]
        low    = df["Low"]
        volume = df["Volume"]
        latest = df.iloc[-1]

        # 1. EMA Trend (20 pts)
        e20  = ema(close, 20).iloc[-1]
        e50  = ema(close, 50).iloc[-1]
        e200 = ema(close, 200).iloc[-1]
        price = latest["Close"]
        if price > e20 > e50 > e200:
            score_breakdown["ema_trend"] = 20   # perfect alignment
        elif price > e20 and price > e50:
            score_breakdown["ema_trend"] = 14
        elif price > e20:
            score_breakdown["ema_trend"] = 8

        # 2. RSI Score (15 pts)
        rsi_val = rsi(close).iloc[-1]
        if 45 <= rsi_val <= 58:
            score_breakdown["rsi"] = 15   # sweet spot
        elif 40 <= rsi_val <= 62:
            score_breakdown["rsi"] = 10
        elif 35 <= rsi_val <= 65:
            score_breakdown["rsi"] = 5

        # 3. Volume Score (15 pts)
        avg_vol = volume.rolling(20).mean()
        # Use previous day volume (today may be 0 after market close)
        vol_yesterday = volume.iloc[-2] if len(volume) >= 2 else volume.iloc[-1]
        vol_today     = volume.iloc[-1]
        # Pick best non-zero volume
        if vol_today > 0:
            use_vol = vol_today
        elif vol_yesterday > 0:
            use_vol = vol_yesterday
        else:
            use_vol = volume.iloc[-3:].max()
        avg_v     = avg_vol.iloc[-2] if not pd.isna(avg_vol.iloc[-2]) else avg_vol.iloc[-1]
        vol_ratio = round(use_vol / avg_v, 2) if avg_v > 0 else 1.0
        if vol_ratio >= 2.0:
            score_breakdown["volume"] = 15
        elif vol_ratio >= 1.5:
            score_breakdown["volume"] = 10
        elif vol_ratio >= 1.2:
            score_breakdown["volume"] = 7
        elif vol_ratio >= 0.8:
            score_breakdown["volume"] = 5
        else:
            score_breakdown["volume"] = 3

        # 4. MACD Score (15 pts)
        try:
            exp1   = close.ewm(span=12, adjust=False).mean()
            exp2   = close.ewm(span=26, adjust=False).mean()
            macd   = exp1 - exp2
            signal = macd.ewm(span=9, adjust=False).mean()
            hist   = macd - signal
            if macd.iloc[-1] > signal.iloc[-1] and hist.iloc[-1] > hist.iloc[-2]:
                score_breakdown["macd"] = 15   # bullish crossover + increasing
            elif macd.iloc[-1] > signal.iloc[-1]:
                score_breakdown["macd"] = 10   # above signal
            elif hist.iloc[-1] > hist.iloc[-2]:
                score_breakdown["macd"] = 5    # histogram improving
        except:
            score_breakdown["macd"] = 7

        # 5. Bollinger Band Squeeze (10 pts)
        try:
            bb_mid   = close.rolling(20).mean()
            bb_std   = close.rolling(20).std()
            bb_up    = bb_mid + 2 * bb_std
            bb_lo    = bb_mid - 2 * bb_std
            bb_width = (bb_up - bb_lo) / bb_mid
            avg_width = bb_width.rolling(min(50, len(bb_width))).mean().iloc[-1]
            cur_width = bb_width.iloc[-1]

            if pd.isna(avg_width) or pd.isna(cur_width):
                score_breakdown["bb_squeeze"] = 5
            elif cur_width < avg_width * 0.75:
                score_breakdown["bb_squeeze"] = 10
            elif cur_width < avg_width * 0.9:
                score_breakdown["bb_squeeze"] = 7
            elif cur_width < avg_width:
                score_breakdown["bb_squeeze"] = 5
            else:
                score_breakdown["bb_squeeze"] = 3

            # Bonus: price near lower band = good entry point
            if not pd.isna(bb_lo.iloc[-1]) and not pd.isna(bb_mid.iloc[-1]):
                if bb_lo.iloc[-1] < price < bb_mid.iloc[-1]:
                    score_breakdown["bb_squeeze"] = min(score_breakdown["bb_squeeze"] + 3, 10)
        except:
            score_breakdown["bb_squeeze"] = 4

        # 6. Relative Strength vs NIFTY (15 pts)
        try:
            nifty_h = yf.Ticker("^NSEI").history(period="30d")
            if len(nifty_h) >= 20:
                nifty_ret  = (nifty_h["Close"].iloc[-1] / nifty_h["Close"].iloc[-20] - 1) * 100
                stock_ret  = (close.iloc[-1] / close.iloc[-20] - 1) * 100
                rs         = stock_ret - nifty_ret
                if rs >= 3:
                    score_breakdown["rs_nifty"] = 15   # outperforming
                elif rs >= 0:
                    score_breakdown["rs_nifty"] = 10
                elif rs >= -2:
                    score_breakdown["rs_nifty"] = 5
        except:
            score_breakdown["rs_nifty"] = 7

        # 7. Near 52-week high (10 pts)
        try:
            yearly_h = yf.Ticker(symbol).history(period="1y")
            if len(yearly_h) > 50:
                high_52w = yearly_h["High"].max()
                dist     = (high_52w - price) / high_52w * 100
                if dist <= 5:
                    score_breakdown["near_52w_high"] = 10   # within 5% of 52w high
                elif dist <= 10:
                    score_breakdown["near_52w_high"] = 7
                elif dist <= 20:
                    score_breakdown["near_52w_high"] = 4
        except:
            score_breakdown["near_52w_high"] = 5

        total_score = sum(score_breakdown.values())

        return {
            "total":      total_score,
            "breakdown":  score_breakdown,
            "rsi_val":    round(rsi_val, 1),
            "vol_ratio":  round(vol_ratio, 2),
        }

    except Exception as e:
        log.debug(f"Advanced scoring {symbol}: {e}")
        return None


# ================================================================
# MARKET BREADTH FILTER
# ================================================================
def fetch_market_breadth():
    """Check how many NIFTY 50 stocks are rising vs falling."""
    try:
        advancing = 0
        declining = 0
        unchanged = 0
        above_ema20 = 0
        total = 0

        for sym in NIFTY50[:30]:  # Check 30 stocks for speed
            try:
                h = yf.Ticker(sym).history(period="5d")
                if len(h) < 2:
                    continue
                total += 1
                today  = h["Close"].iloc[-1]
                prev   = h["Close"].iloc[-2]
                chg    = (today - prev) / prev * 100

                if chg > 0.3:
                    advancing += 1
                elif chg < -0.3:
                    declining += 1
                else:
                    unchanged += 1

                # Check if above 20 EMA
                e20 = ema(h["Close"], min(20, len(h))).iloc[-1]
                if today > e20:
                    above_ema20 += 1
            except:
                continue

        if total == 0:
            return None

        adv_pct     = round(advancing / total * 100, 1)
        dec_pct     = round(declining / total * 100, 1)
        ema_pct     = round(above_ema20 / total * 100, 1)
        adr         = round(advancing / declining, 2) if declining > 0 else 5.0

        # Market breadth signal
        if adv_pct >= 65:
            breadth_signal = "STRONG BULL"
            safe_to_trade  = True
            color          = "Bullish"
        elif adv_pct >= 50:
            breadth_signal = "MODERATE BULL"
            safe_to_trade  = True
            color          = "Neutral"
        elif adv_pct >= 35:
            breadth_signal = "WEAK — BE CAREFUL"
            safe_to_trade  = False
            color          = "Cautious"
        else:
            breadth_signal = "BEARISH — AVOID LONGS"
            safe_to_trade  = False
            color          = "Bearish"

        return {
            "advancing":      advancing,
            "declining":      declining,
            "unchanged":      unchanged,
            "total":          total,
            "adv_pct":        adv_pct,
            "dec_pct":        dec_pct,
            "ema_pct":        ema_pct,
            "adr":            adr,
            "signal":         breadth_signal,
            "safe_to_trade":  safe_to_trade,
            "color":          color,
        }

    except Exception as e:
        log.debug(f"Market breadth error: {e}")
        return None


# ================================================================
# MULTI-TIMEFRAME CONFIRMATION
# ================================================================
def check_multi_timeframe(symbol):
    """Check Weekly + Daily + 1H trend alignment."""
    try:
        ticker = yf.Ticker(symbol)

        # Weekly trend
        weekly = ticker.history(period="6mo", interval="1wk")
        if len(weekly) < 10:
            return None
        w_ema20 = ema(weekly["Close"], 10).iloc[-1]
        w_price = weekly["Close"].iloc[-1]
        w_trend = "UP" if w_price > w_ema20 else "DOWN"

        # Daily trend
        daily = ticker.history(period="60d", interval="1d")
        if len(daily) < 20:
            return None
        d_ema20  = ema(daily["Close"], 20).iloc[-1]
        d_ema50  = ema(daily["Close"], 50).iloc[-1]
        d_price  = daily["Close"].iloc[-1]
        d_rsi    = rsi(daily["Close"]).iloc[-1]
        d_trend  = "UP" if d_price > d_ema20 and d_price > d_ema50 else "DOWN"

        # 1H trend
        hourly = ticker.history(period="5d", interval="1h")
        if len(hourly) < 10:
            h_trend = "UNKNOWN"
        else:
            h_ema20 = ema(hourly["Close"], 20).iloc[-1]
            h_price = hourly["Close"].iloc[-1]
            h_trend = "UP" if h_price > h_ema20 else "DOWN"

        # Alignment score (max 95 - nothing is 100% certain)
        alignment = 0
        if w_trend == "UP": alignment += 38
        if d_trend == "UP": alignment += 37
        if h_trend == "UP": alignment += 15
        elif h_trend == "UNKNOWN": alignment += 5

        # Overall signal
        if alignment >= 80:
            signal = "STRONG BUY"
            confirmed = True
        elif alignment >= 60:
            signal = "MODERATE BUY"
            confirmed = True
        elif alignment >= 40:
            signal = "WEAK — WAIT"
            confirmed = False
        else:
            signal = "AVOID"
            confirmed = False

        return {
            "weekly":    w_trend,
            "daily":     d_trend,
            "hourly":    h_trend,
            "alignment": alignment,
            "signal":    signal,
            "confirmed": confirmed,
            "d_rsi":     round(d_rsi, 1),
        }

    except Exception as e:
        log.debug(f"MTF check {symbol}: {e}")
        return None


# ================================================================
# BLOCK 10 — STOCK SCANNER (same as v2)
# ================================================================
def scan_stock(symbol):
    try:
        df = yf.Ticker(symbol).history(period="60d")
        if df is None or len(df) < 25:
            return None
        df["e20"]  = ema(df["Close"], 20)
        df["e50"]  = ema(df["Close"], 50)
        df["e200"] = ema(df["Close"], 200)
        df["rsi"]  = rsi(df["Close"])
        df["atr"]  = atr(df["High"], df["Low"], df["Close"])
        df["vol_20avg"] = df["Volume"].rolling(20).mean()
        # Fix zero volume: use last non-zero volume
        vol_series = df["Volume"].copy()
        vol_series = vol_series.replace(0, float("nan"))
        vol_series = vol_series.ffill()
        df["vr"] = vol_series / df["vol_20avg"]
        r = df.iloc[-1]; p = df.iloc[-2]; price = r["Close"]

        if any(pd.isna(r[x]) for x in ["e200","rsi","atr","vr"]):
            return None
        if price < r["e200"] * 0.95:
            return None
        if not (CONFIG["RSI_MIN"] <= r["rsi"] <= CONFIG["RSI_MAX"]):
            return None
        if not (50 <= price <= 5000):
            return None

        pattern, score = None, 0

        # Pattern 1: EMA Pullback
        if abs(price - r["e20"]) / r["e20"] < 0.018 and price > r["e50"] and r["Close"] > r["Open"]:
            pattern, score = "EMA Pullback", 74 + min(r["vr"]*5, 16)

        # Pattern 2: Breakout with volume
        if not pattern:
            rh = df["High"].iloc[-21:-1].max()
            if price > rh * 0.998 and r["vr"] >= CONFIG["VOL_MULT"] and price > r["e20"]:
                pattern, score = "Breakout", 70 + min(r["vr"]*4, 18)

        # Pattern 3: Flag Breakout
        if not pattern:
            try:
                last10_high = df["High"].iloc[-10:-1].max()
                last10_low  = df["Low"].iloc[-10:-1].min()
                flag_range  = (last10_high - last10_low) / last10_low * 100
                prev20_chg  = (df["Close"].iloc[-10] - df["Close"].iloc[-20]) / df["Close"].iloc[-20] * 100
                if (prev20_chg > 3.0 and flag_range < 3.0 and
                    price > last10_high * 0.998 and r["vr"] >= 1.3):
                    pattern, score = "Flag Breakout", 76 + min(r["vr"]*4, 16)
            except:
                pass

        # Pattern 4: Cup & Handle
        if not pattern:
            try:
                if len(df) >= 25:
                    cup_data  = df["Close"].iloc[-25:-5]
                    cup_low   = cup_data.min()
                    cup_start = cup_data.iloc[0]
                    cup_end   = cup_data.iloc[-1]
                    cup_high  = df["High"].iloc[-25:].max()
                    cup_formed = (cup_start > cup_low * 1.03 and
                                  cup_end > cup_low * 1.03 and
                                  abs(cup_start - cup_end) / cup_start < 0.05)
                    handle_low = df["Low"].iloc[-5:].min()
                    handle_ok  = handle_low > cup_low and handle_low > cup_high * 0.92
                    breakout_ok = price >= cup_high * 0.998
                    if cup_formed and handle_ok and breakout_ok and r["vr"] >= 1.2:
                        pattern, score = "Cup & Handle", 78 + min(r["vr"]*4, 14)
            except:
                pass

        # Pattern 5: Triangle Breakout
        if not pattern:
            try:
                if len(df) >= 15:
                    highs      = df["High"].iloc[-15:-1]
                    lows       = df["Low"].iloc[-15:-1]
                    high_slope = (highs.iloc[-1] - highs.iloc[0]) / len(highs)
                    low_slope  = (lows.iloc[-1]  - lows.iloc[0])  / len(lows)
                    tri_high   = highs.max()
                    if (high_slope < -0.1 and low_slope > 0.1 and
                        price > tri_high * 0.998 and r["vr"] >= 1.4):
                        pattern, score = "Triangle Breakout", 72 + min(r["vr"]*4, 16)
            except:
                pass

        # Pattern 6: Support Bounce
        if not pattern:
            try:
                if len(df) >= 20:
                    swing_lows = [df["Low"].iloc[i] for i in range(5, len(df)-5)
                                  if df["Low"].iloc[i] == df["Low"].iloc[i-5:i+5].min()]
                    if swing_lows:
                        nearest = min(swing_lows, key=lambda x: abs(x - price))
                        if (abs(price - nearest) / price < 0.015 and
                            r["Close"] > r["Open"] and
                            price > r["e200"] and r["vr"] >= 1.2):
                            pattern, score = "Support Bounce", 70 + min(r["vr"]*4, 16)
            except:
                pass

        # Pattern 7: Inside Bar
        if not pattern:
            if r["High"] < p["High"] and r["Low"] > p["Low"] and price > r["e20"] and price > r["e50"]:
                pattern, score = "Inside Bar", 60 + min(r["vr"]*3, 12)

        if not pattern:
            return None

        entry = round(price, 2)
        sl    = round(entry - r["atr"] * 1.5, 2)
        risk  = entry - sl
        if risk <= 0:
            return None
        target = round(entry + risk * CONFIG["MIN_RR"], 2)
        qty    = int(CONFIG["CAPITAL"] * CONFIG["RISK_PCT"] / 100 / risk)

        # Advanced scoring
        adv = compute_advanced_score(df, symbol)
        if adv:
            final_score = min(int((score * 0.4) + (adv["total"] * 0.6)), 96)
            breakdown   = adv["breakdown"]
        else:
            final_score = min(int(score), 96)
            breakdown   = {}

        # Backtest score
        bt = compute_backtest_score(symbol, pattern)
        if bt:
            bt_score  = bt["score"]
            bt_rate   = bt["win_rate"]
            bt_trades = bt["trades"]
            bt_verdict = bt["verdict"]
            # Blend backtest into final score
            final_score = min(int(final_score * 0.85 + bt_score * 1.0), 96)
        else:
            bt_score   = 7
            bt_rate    = 50
            bt_trades  = 0
            bt_verdict = "No data"

        return {
            "symbol":        symbol.replace(".NS",""),
            "pattern":       pattern,
            "entry":         entry,
            "sl":            sl,
            "target":        target,
            "rr":            round((target-entry)/risk, 2),
            "qty":           qty,
            "capital_req":   round(qty*entry, 2),
            "rsi":           round(r["rsi"], 1),
            "vol_ratio":     round(r["vr"], 2),
            "score":         final_score,
            "score_ema":     breakdown.get("ema_trend", 0),
            "score_rsi":     breakdown.get("rsi", 0),
            "score_volume":  breakdown.get("volume", 0),
            "score_macd":    breakdown.get("macd", 0),
            "score_bb":      breakdown.get("bb_squeeze", 0),
            "score_rs":      breakdown.get("rs_nifty", 0),
            "score_52w":     breakdown.get("near_52w_high", 0),
            "bt_score":      bt_score,
            "bt_win_rate":   bt_rate,
            "bt_trades":     bt_trades,
            "bt_verdict":    bt_verdict,
        }
    except Exception as e:
        log.debug(f"{symbol}: {e}")
        return None

def scan_all():
    log.info(f"Scanning {len(WATCHLIST)} stocks...")
    found = []
    for sym in WATCHLIST:
        r = scan_stock(sym)
        if r:
            # ── Strict Quality Filter ──────────────────────
            # Skip if volume score too low
            if r.get("score_volume", 0) < 5:
                log.info(f"  SKIP {r['symbol']}: Vol too low ({r.get('score_volume',0)}/15)")
                continue
            # Skip if backtest win rate poor
            if r.get("bt_win_rate", 100) < 45 and r.get("bt_trades", 0) >= 5:
                log.info(f"  SKIP {r['symbol']}: Poor backtest ({r.get('bt_win_rate',0)}%)")
                continue
            # Skip if overall score too low
            if r.get("score", 0) < 65:
                log.info(f"  SKIP {r['symbol']}: Low score ({r.get('score',0)})")
                continue
            # Multi-timeframe confirmation
            log.info(f"  Checking MTF for {r['symbol']}...")
            mtf = check_multi_timeframe(sym)
            if mtf:
                r["mtf_weekly"]    = mtf["weekly"]
                r["mtf_daily"]     = mtf["daily"]
                r["mtf_hourly"]    = mtf["hourly"]
                r["mtf_alignment"] = mtf["alignment"]
                r["mtf_signal"]    = mtf["signal"]
                r["mtf_confirmed"] = mtf["confirmed"]
                # Boost score if all timeframes aligned
                if mtf["alignment"] >= 80:
                    r["score"] = min(r["score"] + 12, 96)
                    log.info(f"  STRONG: {r['symbol']} | MTF:{mtf['alignment']}% | Score:{r['score']}")
                elif mtf["alignment"] >= 60:
                    r["score"] = min(r["score"] + 5, 96)
                    log.info(f"  FOUND: {r['symbol']} | MTF:{mtf['alignment']}% | Score:{r['score']}")
                else:
                    # Weak MTF — reduce score
                    r["score"] = max(r["score"] - 10, 40)
                    log.info(f"  WEAK MTF: {r['symbol']} | MTF:{mtf['alignment']}% | Score:{r['score']}")
            else:
                r["mtf_alignment"] = 50
                r["mtf_signal"]    = "Unknown"
                r["mtf_confirmed"] = False
                log.info(f"  FOUND: {r['symbol']} | Pattern:{r['pattern']} | Score:{r['score']}")
            found.append(r)

    found.sort(key=lambda x: x["score"], reverse=True)
    log.info(f"Scan done. {len(found)} candidates.")
    return found[:5]

# ================================================================
# BLOCK 11 — AI ANALYSIS (same as v2)
# ================================================================
def _call_groq(prompt, model="llama-3.1-8b-instant", max_tokens=1200):
    """Call Groq API with retry on different models."""
    models = ["llama-3.1-8b-instant", "llama3-8b-8192", "gemma2-9b-it"]
    headers = {
        "Authorization": f"Bearer {CONFIG['GROQ_API_KEY']}",
        "Content-Type":  "application/json",
    }
    for m in models:
        try:
            payload = {
                "model":       m,
                "messages":    [{"role": "user", "content": prompt}],
                "max_tokens":  max_tokens,
                "temperature": 0.2,
            }
            r = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers=headers, json=payload, timeout=30
            )
            log.info(f"Groq [{m}] status: {r.status_code}")
            data = r.json()

            if "error" in data:
                err_msg = data["error"].get("message","") if isinstance(data["error"], dict) else str(data["error"])
                log.warning(f"Groq [{m}] error: {err_msg[:100]}")
                continue

            raw = data["choices"][0]["message"]["content"].strip()
            log.info(f"Groq response: {raw[:100]}")

            # Extract JSON
            if "```" in raw:
                parts = raw.split("```")
                for part in parts:
                    part = part.strip()
                    if part.startswith("json"): part = part[4:].strip()
                    if part.startswith("{"): raw = part; break

            start = raw.find("{")
            end   = raw.rfind("}") + 1
            if start >= 0 and end > start:
                raw = raw[start:end]

            result = json.loads(raw)
            log.info(f"Groq AI success with model: {m}")
            return result

        except json.JSONDecodeError as e:
            log.warning(f"JSON error [{m}]: {e}")
            continue
        except Exception as e:
            log.warning(f"Groq error [{m}]: {e}")
            continue

    log.error("All Groq models failed!")
    return None


def ai_analyze(candidates, indices, results_upcoming):
    if not candidates:
        return None
    log.info("Sending to Groq AI...")

    nifty = indices.get("NIFTY 50", {})
    vix   = indices.get("India VIX", {})
    result_symbols = [r["symbol"] for r in results_upcoming]

    # Keep prompt SHORT — only essential data
    cands_short = []
    for c in candidates[:4]:
        cands_short.append({
            "s":   c["symbol"],
            "pat": c["pattern"],
            "e":   c["entry"],
            "sl":  c["sl"],
            "t":   c["target"],
            "rr":  c["rr"],
            "qty": c["qty"],
            "cap": c["capital_req"],
            "rsi": c["rsi"],
            "sc":  c["score"],
            "mtf": c.get("mtf_alignment", 50),
            "mts": c.get("mtf_signal", "N/A"),
            "w":   c.get("mtf_weekly","N/A"),
            "d":   c.get("mtf_daily","N/A"),
            "h":   c.get("mtf_hourly","N/A"),
        })

    prompt = (
        f"You are an Indian stock market expert. Analyze these swing trade candidates for {datetime.now().strftime('%d %b %Y')}. "
        f"NIFTY:{nifty.get('price','N/A')}({nifty.get('change',0):+.1f}%) VIX:{vix.get('price','N/A')}. "
        f"Stocks with results this week - AVOID: {result_symbols}. "
        f"Candidates: {json.dumps(cands_short)}. "
        f"Select best 2-3 swing trades. For ai_reason write 1 real sentence why this stock is good TODAY. "
        f"For risk_note write 1 real sentence about the main risk. "
        f"For hold_days write actual days like 3-5 trading days. "
        f"IMPORTANT: Replace all placeholder values with real analysis. "
        f"Reply ONLY valid JSON: "
        + '{"market_mood":"BULLISH or NEUTRAL or BEARISH","trade_action":"AGGRESSIVE or SELECTIVE or AVOID",'
        + '"market_summary":"one real line about todays market",'
        + '"top_trades":[{"rank":1,"symbol":"ACTUAL_SYMBOL","pattern":"actual pattern",'
        + '"entry":0,"sl":0,"target":0,"rr":2.0,"qty":5,"capital_req":0,"confidence":75,'
        + '"mtf_weekly":"UP or DOWN","mtf_daily":"UP or DOWN","mtf_hourly":"UP or DOWN",'
        + '"mtf_alignment":75,"mtf_signal":"STRONG BUY or MODERATE BUY or WEAK",'
        + '"ai_reason":"Write real reason here not placeholder",'
        + '"risk_note":"Write real risk here not placeholder","hold_days":"3-5 trading days"}],'
        + '"stocks_to_avoid":["symbol1"],"avoid_reason":"real reason","daily_tip":"real actionable tip"}'
    )

    return _call_groq(prompt)



# ================================================================
# BLOCK 12 — TRADE TRACKER
# ================================================================
def load_trades():
    if os.path.exists(CONFIG["TRADES_FILE"]):
        with open(CONFIG["TRADES_FILE"], "r") as f:
            return json.load(f)
    return []

def save_trades(trades):
    with open(CONFIG["TRADES_FILE"], "w") as f:
        json.dump(trades, f, indent=2)

def add_trade(symbol, entry, sl, target):
    trades = load_trades()
    trades.append({
        "symbol": symbol.upper(),
        "entry":  float(entry),
        "sl":     float(sl),
        "target": float(target),
        "date":   datetime.now().strftime("%d %b %Y"),
        "status": "OPEN",
    })
    save_trades(trades)
    log.info(f"Trade added: {symbol} Entry:{entry} SL:{sl} Target:{target}")
    send_telegram(f"Trade added: *{symbol}*\nEntry: Rs.{entry} | SL: Rs.{sl} | Target: Rs.{target}")

def check_trades():
    trades = load_trades()
    if not trades:
        return ""
    open_trades = [t for t in trades if t["status"] == "OPEN"]
    if not open_trades:
        return ""

    alerts = []
    updated = False

    for t in trades:
        if t["status"] != "OPEN":
            continue
        sym = t["symbol"] + ".NS"
        try:
            h = yf.Ticker(sym).history(period="2d")
            if len(h) < 1:
                continue
            current = round(h["Close"].iloc[-1], 2)
            entry   = t["entry"]
            sl      = t["sl"]
            target  = t["target"]
            risk    = entry - sl
            pnl     = round((current - entry) * t.get("qty", 1), 2)
            pct     = round((current - entry) / entry * 100, 2)
            half_target = round(entry + risk, 2)

            status_line = f"*{t['symbol']}*: Rs.{current} ({pct:+.1f}%)"

            if current <= sl:
                t["status"] = "SL_HIT"
                updated = True
                alerts.append(f"STOP LOSS HIT: *{t['symbol']}* at Rs.{current} | Loss: {pct:.1f}%\nEXIT NOW!")
            elif current >= target:
                t["status"] = "TARGET_HIT"
                updated = True
                alerts.append(f"TARGET HIT: *{t['symbol']}* at Rs.{current} | Profit: {pct:.1f}%\nBOOK PROFIT!")
            elif current >= half_target:
                alerts.append(f"{status_line} | 50% target hit — Trail SL to breakeven")
            else:
                alerts.append(status_line)
        except:
            alerts.append(f"*{t['symbol']}*: Could not fetch price")

    if updated:
        save_trades(trades)

    return "\n".join(alerts)

# ================================================================
# BLOCK 13 — TELEGRAM SENDER
# ================================================================
def send_telegram(msg):
    url = f"https://api.telegram.org/bot{CONFIG['TELEGRAM_BOT_TOKEN']}/sendMessage"
    # Split long messages (Telegram 4096 char limit)
    chunks = [msg[i:i+4000] for i in range(0, len(msg), 4000)]
    for chunk in chunks:
        for attempt in range(3):
            try:
                r = requests.post(url, json={
                    "chat_id":    CONFIG["TELEGRAM_CHAT_ID"],
                    "text":       chunk,
                    "parse_mode": "Markdown",
                }, timeout=15)
                if r.status_code == 200:
                    log.info("Telegram sent [OK]")
                    break
                else:
                    log.warning(f"Telegram attempt {attempt+1}: {r.text[:100]}")
                    time.sleep(2)
            except Exception as e:
                log.warning(f"Telegram attempt {attempt+1}: {e}")
                time.sleep(2)
        time.sleep(0.5)

# ================================================================
# BLOCK 14 — REPORT FORMATTERS
# ================================================================

def get_confidence_label(score):
    """Convert numeric score to label with action."""
    if score >= 85:
        return "HIGH", "Full position OK (85+)"
    elif score >= 72:
        return "MEDIUM", "Half position recommended (72-84)"
    else:
        return "LOW", "Skip this trade! (below 72)"


def format_morning_report(indices, global_sig, fii_dii, sectors,
                           nifty_levels, results_data, reactions,
                           breakouts, surges, news, analysis, candidates, fo_data=None, breadth_data=None, market_cond=None):
    now   = datetime.now().strftime("%d %b %Y | %I:%M %p")
    nifty = indices.get("NIFTY 50", {})
    bank  = indices.get("NIFTY Bank", {})
    vix   = indices.get("India VIX", {})

    lines = [
        "*AI SWING TRADE REPORT*",
        f"Date: {now}",
        "",
        "MARKET SNAPSHOT",
        "----------------------------",
        f"NIFTY 50:   {nifty.get('price','N/A')} ({nifty.get('change',0):+.2f}%)",
        f"NIFTY Bank: {bank.get('price','N/A')} ({bank.get('change',0):+.2f}%)",
        f"India VIX:  {vix.get('price','N/A')}",
    ]

    # Global signals
    if global_sig:
        g_parts = []
        for name, d in global_sig.items():
            g_parts.append(f"{name}: {d['price']} ({d['chg']:+.1f}%)")
        lines.append("Global: " + " | ".join(g_parts[:3]))

    # Market Condition Warning
    if market_cond:
        cond = market_cond.get("condition", "UNKNOWN")
        if cond == "SIDEWAYS":
            lines += [
                "",
                "MARKET CONDITION: SIDEWAYS",
                "----------------------------",
                f"{market_cond.get('message','')}",
                "",
                "TODAY KA SUGGESTION: NO NEW TRADES",
                "Breakout ka wait karo — cash mein baitho!",
                "Sideways market mein trading = loss!",
                "",
            ]
        elif cond == "BEARISH":
            lines += [
                "",
                "MARKET CONDITION: BEARISH",
                "----------------------------",
                f"{market_cond.get('message','')}",
                "Caution: Avoid new long trades today!",
                "",
            ]
        else:
            lines += [
                "",
                f"Market Condition: {cond}",
                f"{market_cond.get('message','')}",
                "",
            ]

    # FII/DII
    lines.append("")
    lines.append("FII/DII ACTIVITY")
    lines.append("----------------------------")
    if fii_dii:
        fii = fii_dii.get("FII", {})
        dii = fii_dii.get("DII", {})
        if fii:
            fii_net = fii.get("net", 0)
            try:
                fii_net_val = float(str(fii_net).replace(',',''))
            except:
                fii_net_val = 0
            fii_direction = 'Buyer' if fii_net_val > 0 else 'Seller'
            lines.append(f"FII: Rs.{fii_net_val:,.0f} Cr ({fii_direction})")
        if dii:
            dii_net = dii.get("net", 0)
            try:
                dii_net_val = float(str(dii_net).replace(',',''))
            except:
                dii_net_val = 0
            dii_direction = 'Buyer' if dii_net_val > 0 else 'Seller'
            lines.append(f"DII: Rs.{dii_net_val:,.0f} Cr ({dii_direction})")
    else:
        lines.append("FII/DII: Data unavailable today")

    # Market Breadth
    lines.append("")
    lines.append("MARKET BREADTH (NIFTY 50)")
    lines.append("----------------------------")
    if breadth_data:
        lines.append(f"Advancing: {breadth_data['advancing']}/{breadth_data['total']} stocks ({breadth_data['adv_pct']}%)")
        lines.append(f"Declining: {breadth_data['declining']}/{breadth_data['total']} stocks ({breadth_data['dec_pct']}%)")
        lines.append(f"Above EMA20: {breadth_data['ema_pct']}% stocks")
        lines.append(f"A/D Ratio: {breadth_data['adr']}")
        lines.append(f"Breadth: *{breadth_data['signal']}*")
        if not breadth_data['safe_to_trade']:
            lines.append("_WARNING: Market breadth weak — Reduce position size!_")
    else:
        lines.append("Breadth data unavailable")

    # Sectors
    lines.append("")
    lines.append("SECTOR HEATMAP")
    lines.append("----------------------------")
    if sectors:
        for name, chg in sectors.items():
            arrow = "+" if chg >= 0 else ""
            lines.append(f"{name}: {arrow}{chg}%")
    else:
        lines.append("Sector data unavailable")

    # NIFTY Levels
    lines.append("")
    lines.append("NIFTY KEY LEVELS")
    lines.append("----------------------------")
    if nifty_levels:
        lines.append(f"Current:    {nifty_levels.get('current','N/A')}")
        lines.append(f"Support:    {nifty_levels.get('support','N/A')}")
        lines.append(f"Pivot:      {nifty_levels.get('pivot','N/A')}")
        lines.append(f"Resistance: {nifty_levels.get('resistance','N/A')}")
        lines.append(f"Status: {nifty_levels.get('status','')}")

    # Results This Week
    upcoming = results_data.get("upcoming", [])
    lines.append("")
    lines.append("RESULTS THIS WEEK — EXIT BEFORE!")
    lines.append("----------------------------")
    if upcoming:
        for r in upcoming[:6]:
            lines.append(f"• {r['symbol']} — {r['date']}")
    else:
        lines.append("No major results this week")

    # Yesterday Results Reaction
    if reactions:
        lines.append("")
        lines.append("YESTERDAY RESULTS REACTION")
        lines.append("----------------------------")
        for r in reactions[:5]:
            sign = "+" if r["change"] >= 0 else ""
            lines.append(f"• {r['symbol']}: {sign}{r['change']}% — {r['signal']}")

    # 7-Day Breakouts
    lines.append("")
    lines.append("7-DAY BREAKOUTS (NIFTY 50)")
    lines.append("----------------------------")
    if breakouts:
        for b in breakouts:
            lines.append(f"• {b['symbol']} | Rs.{b['price']} | Vol:{b['vol_ratio']}x | RSI:{b['rsi']}")
    else:
        lines.append("No breakouts today")

    # Volume Surges
    lines.append("")
    lines.append("VOLUME SURGE ALERTS")
    lines.append("----------------------------")
    if surges:
        for s in surges:
            sign = "+" if s["change"] >= 0 else ""
            lines.append(f"• {s['symbol']} — {s['ratio']}x volume | {sign}{s['change']}%")
    else:
        lines.append("No volume surges today")

    # Stock News with Sentiment
    if news:
        lines.append("")
        lines.append("STOCK NEWS & SENTIMENT")
        lines.append("----------------------------")
        for sym, n in news.items():
            sentiment = n.get("sentiment", "NEUTRAL")
            score     = n.get("score", 7)
            headlines = n.get("headlines", [])
            lines.append(f"*{sym}* — {sentiment} (Score:{score}/15)")
            for h in headlines[:2]:
                lines.append(f"  • {h[:80]}")

    # Open Trades
    trade_status = check_trades()
    if trade_status:
        lines.append("")
        lines.append("YOUR OPEN TRADES")
        lines.append("----------------------------")
        lines.append(trade_status)

    # F&O Options Section
    lines.append("")
    fo_section = format_options_section(fo_data)
    lines.append(fo_section)

    # AI Swing Picks
    lines.append("")
    lines.append("TOP SWING PICKS (AI)")

    # Market condition warnings
    nifty_chg_val = indices.get("NIFTY 50", {}).get("change", 0)
    vix_val = float(indices.get("India VIX", {}).get("price", 15))
    breadth_ok = breadth_data.get("safe_to_trade", True) if breadth_data else True
    adv_pct = breadth_data.get("adv_pct", 50) if breadth_data else 50

    warnings = []
    if nifty_chg_val < -0.5:
        warnings.append(f"NIFTY down {nifty_chg_val:.1f}% today — market weak!")
    if vix_val > 20:
        warnings.append(f"VIX at {vix_val} — high volatility, reduce position size!")
    if adv_pct < 45:
        warnings.append(f"Only {adv_pct}% stocks rising — avoid new trades today!")
    if not breadth_ok:
        warnings.append("Market breadth bearish — sit in cash!")

    if warnings:
        lines.append("")
        lines.append("MARKET WARNING")
        lines.append("----------------------------")
        for w in warnings:
            lines.append(f"WARNING: {w}")
        if adv_pct < 40 or (nifty_chg_val < -1.0 and vix_val > 20):
            lines.append("")
            lines.append("TODAY KA SUGGESTION: NO TRADE")
            lines.append("_Market conditions not suitable._")
            lines.append("_Cash mein baitho — kal better opportunity milegi!_")
            lines.append("")
    lines.append("----------------------------")
    if analysis and analysis.get("top_trades"):
        mood   = analysis.get("market_mood", "N/A")
        action = analysis.get("trade_action", "N/A")
        lines.append(f"Mood: {mood} | Action: {action}")
        lines.append(f"_{analysis.get('market_summary','')}_")
        lines.append("")
        for t in analysis["top_trades"]:
            # Validate AI response — skip if entry/sl/target are 0 or missing
            entry_val  = t.get("entry", 0)
            sl_val     = t.get("sl", 0)
            target_val = t.get("target", 0)

            # If AI gave 0 values, use candidate data instead
            if entry_val == 0 or sl_val == 0 or target_val == 0:
                cand_match = next((c for c in candidates if c["symbol"] == t.get("symbol","")), None)
                if cand_match:
                    t["entry"]       = cand_match["entry"]
                    t["sl"]          = cand_match["sl"]
                    t["target"]      = cand_match["target"]
                    t["rr"]          = cand_match["rr"]
                    t["qty"]         = cand_match["qty"]
                    t["capital_req"] = cand_match["capital_req"]
                    if not t.get("pattern") or t.get("pattern") == "None":
                        t["pattern"] = cand_match["pattern"]
                else:
                    continue  # Skip if no candidate data either

            # Skip if still 0
            if t.get("entry", 0) == 0:
                continue

            conf       = t.get("confidence", 75)
            hold       = t.get("hold_days", "3-5 trading days")
            if not hold or hold == "None":
                hold = "3-5 trading days"
            mtf_w      = t.get("mtf_weekly", "N/A")
            mtf_d      = t.get("mtf_daily", "N/A")
            mtf_h      = t.get("mtf_hourly", "N/A")
            mtf_align  = t.get("mtf_alignment", 0)
            mtf_signal = t.get("mtf_signal", "N/A")
            if not mtf_signal or mtf_signal == "None":
                mtf_signal = "N/A"
            conf_label, conf_action = get_confidence_label(conf)

            # Find candidate data
            cand     = next((c for c in candidates if c["symbol"] == t.get("symbol","")), None)
            bt_rate  = cand.get("bt_win_rate", 0) if cand else 0
            vol_sc   = cand.get("score_volume", 0) if cand else 0

            # Quality badge — based on multiple factors
            if conf >= 80 and bt_rate >= 55 and vol_sc >= 7:
                quality = "STRONG SETUP"
                q_note  = "High confidence — full position OK"
            elif conf >= 72 and bt_rate >= 45:
                quality = "GOOD SETUP"
                q_note  = "Good confidence — standard position"
            elif conf >= 65:
                quality = "AVERAGE SETUP"
                q_note  = "Average — consider half position"
            else:
                quality = "WEAK SETUP"
                q_note  = "Low confidence — skip!"

            lines += [
                f"",
                f"*#{t['rank']} {t['symbol']}* — {t['pattern']}",
                f"Quality: {quality}",
                f"Entry:      Rs.{t['entry']}",
                f"Stop Loss:  Rs.{t['sl']}",
                f"Target:     Rs.{t['target']}",
                f"R:R Ratio:  1:{t['rr']}",
                f"Qty:        {t['qty']} shares | Capital: Rs.{t['capital_req']:,.0f}",
                f"Hold Time:  {hold}",
                f"Surity:     {conf}/100 — {conf_label}",
                f"MTF Signal: {mtf_signal} ({mtf_align}%)",
                f"Trend:      W:{mtf_w} | D:{mtf_d} | 1H:{mtf_h}",
                f"Reason: _{t.get('ai_reason','') or 'Strong technical setup based on EMA and volume'}_",
                f"Risk: _{t.get('risk_note','') or 'Always use strict stop loss'}_",
                f"Note: _{q_note}_",
                f"Action: _{conf_action}_",
            ]
            # Add score breakdown if available
            cand = next((c for c in candidates if c["symbol"] == t["symbol"]), None)
            if cand and cand.get("score_ema") is not None:
                # Get news score
                news_score = 0
                news_sent  = "N/A"
                if news and cand.get("symbol") in news:
                    news_score = news[cand["symbol"]].get("score", 7)
                    news_sent  = news[cand["symbol"]].get("sentiment", "NEUTRAL")
                bt_rate    = cand.get("bt_win_rate", 0)
                bt_trades  = cand.get("bt_trades", 0)
                bt_verdict = cand.get("bt_verdict", "N/A")
                bt_score   = cand.get("bt_score", 0)
                lines += [
                    f"Score Breakdown:",
                    f"  EMA:{cand.get('score_ema',0)}/20 | RSI:{cand.get('score_rsi',0)}/15 | Vol:{cand.get('score_volume',0)}/15",
                    f"  MACD:{cand.get('score_macd',0)}/15 | BB:{cand.get('score_bb',0)}/10 | RS:{cand.get('score_rs',0)}/15 | 52W:{cand.get('score_52w',0)}/10",
                    f"  News:{news_score}/15 ({news_sent})",
                    f"  Backtest:{bt_score}/15 | Win Rate:{bt_rate}% ({bt_trades} trades) — {bt_verdict}",
                ]
            lines.append("")
        avoid = analysis.get("stocks_to_avoid", [])
        if avoid:
            lines.append(f"AVOID: {', '.join(avoid)}")
        lines.append(f"Tip: _{analysis.get('daily_tip','')}_")
    elif candidates:
        lines.append("AI unavailable — Basic scan results:")
        for i, c in enumerate(candidates[:3], 1):
            # Calculate hold days based on pattern
            if c["pattern"] == "EMA Pullback":
                hold = "3-5 trading days"
                score = min(c["score"], 78)
            elif c["pattern"] == "Breakout":
                hold = "2-4 trading days"
                score = min(c["score"], 75)
            else:
                hold = "4-7 trading days"
                score = min(c["score"], 70)

            mtf_signal = c.get("mtf_signal", "N/A")
            mtf_align  = c.get("mtf_alignment", 0)
            weekly     = c.get("mtf_weekly", "N/A")
            daily      = c.get("mtf_daily", "N/A")
            hourly     = c.get("mtf_hourly", "N/A")

            lines += [
                f"*#{i} {c['symbol']}* — {c['pattern']}",
                f"Entry:      Rs.{c['entry']}",
                f"Stop Loss:  Rs.{c['sl']}",
                f"Target:     Rs.{c['target']}",
                f"R:R:        1:{c['rr']} | RSI: {c['rsi']}",
                f"Hold:       {hold}",
                f"Surity:     {score}/100",
                f"MTF Signal: {mtf_signal} ({mtf_align}%)",
                f"Trend:      W:{weekly} | D:{daily} | 1H:{hourly}",
                "",
            ]
    else:
        lines.append("No swing setups found today. Stay in cash.")

    lines.append("")
    lines.append("----------------------------")
    lines.append("_Max 2% risk per trade. Always use SL._")

    return "\n".join(lines)


def format_hourly_update(label="Hourly Update"):
    now    = datetime.now().strftime("%I:%M %p")
    lines  = [
        f"HOURLY UPDATE — {now}",
        "----------------------------",
        "",
    ]

    # ── 1. NIFTY Snapshot + Levels ──────────────────────────
    try:
        indices   = fetch_indices()
        nifty     = indices.get("NIFTY 50", {})
        bank      = indices.get("NIFTY Bank", {})
        vix       = indices.get("India VIX", {})
        nifty_p   = nifty.get("price", 0)
        nifty_chg = nifty.get("change", 0)
        vix_p     = float(vix.get("price", 15))

        trend = "Bullish" if nifty_chg > 0.2 else "Bearish" if nifty_chg < -0.2 else "Flat"

        # VIX signal
        if vix_p < 14:
            vix_signal = "Very Low — safe to trade"
        elif vix_p < 18:
            vix_signal = "Normal — OK"
        elif vix_p < 22:
            vix_signal = "High — be careful"
        else:
            vix_signal = "Very High — avoid new trades!"

        lines += [
            "MARKET STATUS",
            "----------------------------",
            f"NIFTY 50:   {nifty_p} ({nifty_chg:+.2f}%) — {trend}",
            f"NIFTY Bank: {bank.get('price','N/A')} ({bank.get('change',0):+.2f}%)",
            f"India VIX:  {vix_p} — {vix_signal}",
            "",
        ]

        # NIFTY levels
        try:
            levels = fetch_nifty_levels()
            if levels:
                lines += [
                    "NIFTY KEY LEVELS",
                    "----------------------------",
                    f"Support:    {levels.get('support','N/A')}",
                    f"Pivot:      {levels.get('pivot','N/A')}",
                    f"Resistance: {levels.get('resistance','N/A')}",
                    f"Status: {levels.get('status','')}",
                    "",
                ]
        except:
            pass

    except:
        lines.append("Index data unavailable")
        lines.append("")

    # ── 2. Prediction (Next 1-2 Hours) ──────────────────────
    try:
        nifty_chg = indices.get("NIFTY 50", {}).get("change", 0)
        vix_p     = float(indices.get("India VIX", {}).get("price", 15))
        sectors   = fetch_sectors()

        bull_sectors = sum(1 for v in sectors.values() if v > 0.3) if sectors else 0
        bear_sectors = sum(1 for v in sectors.values() if v < -0.3) if sectors else 0
        total_s      = bull_sectors + bear_sectors if (bull_sectors + bear_sectors) > 0 else 1

        # Score
        pred_score = 50
        if nifty_chg > 0.5:   pred_score += 15
        elif nifty_chg > 0:   pred_score += 8
        elif nifty_chg < -0.5: pred_score -= 15
        elif nifty_chg < 0:   pred_score -= 8

        if vix_p < 14:        pred_score += 10
        elif vix_p > 20:      pred_score -= 15

        pred_score += int((bull_sectors - bear_sectors) / total_s * 10)
        pred_score  = max(20, min(80, pred_score))

        if pred_score >= 65:
            prediction  = "BULLISH BIAS"
            pred_detail = "Market likely to continue upward"
            up_prob     = pred_score
        elif pred_score <= 35:
            prediction  = "BEARISH BIAS"
            pred_detail = "Market may see selling pressure"
            up_prob     = pred_score
        else:
            prediction  = "RANGE BOUND"
            pred_detail = "Market may stay flat — wait for breakout"
            up_prob     = pred_score

        lines += [
            "NEXT 1-2 HOUR PREDICTION",
            "----------------------------",
            f"Signal: {prediction}",
            f"Up probability:   {up_prob}%",
            f"Down probability: {100-up_prob}%",
            f"Reason: {pred_detail}",
            "",
        ]
    except:
        pass

    # ── 3. Sector Heatmap ───────────────────────────────────
    try:
        if sectors:
            lines.append("SECTOR PERFORMANCE")
            lines.append("----------------------------")
            for name, chg in sorted(sectors.items(), key=lambda x: x[1], reverse=True):
                arrow = "+" if chg >= 0 else ""
                bar   = "█" * min(int(abs(chg) * 2), 8)
                lines.append(f"{name:<10} {arrow}{chg:+.2f}%  {bar}")
            lines.append("")
    except:
        pass

    # ── 4. Top Gainers & Losers ─────────────────────────────
    try:
        movers = []
        for sym in NIFTY50[:25]:
            try:
                h = yf.Ticker(sym).history(period="2d")
                if len(h) >= 2:
                    p    = h["Close"].iloc[-1]
                    prev = h["Close"].iloc[-2]
                    chg  = round((p - prev) / prev * 100, 2)
                    movers.append((sym.replace(".NS",""), p, chg))
            except:
                continue

        if movers:
            movers.sort(key=lambda x: x[2], reverse=True)
            gainers = movers[:3]
            losers  = movers[-3:]

            lines.append("TOP GAINERS (NIFTY 50)")
            lines.append("----------------------------")
            for name, price, chg in gainers:
                lines.append(f"• {name:<12} Rs.{price:.0f}  +{chg:.2f}%")
            lines.append("")

            lines.append("TOP LOSERS (NIFTY 50)")
            lines.append("----------------------------")
            for name, price, chg in reversed(losers):
                lines.append(f"• {name:<12} Rs.{price:.0f}  {chg:.2f}%")
            lines.append("")
    except:
        pass

    # ── 5. Volume Surges ────────────────────────────────────
    try:
        surges = fetch_volume_surges()
        if surges:
            lines.append("VOLUME SURGE ALERTS")
            lines.append("----------------------------")
            for s in surges[:3]:
                sign = "+" if s["change"] >= 0 else ""
                lines.append(f"• {s['symbol']:<12} {s['ratio']}x volume  {sign}{s['change']:.1f}%")
            lines.append("")
    except:
        pass

    # ── 6. Open Trades Status ───────────────────────────────
    try:
        trades = load_trades()
        open_t = [t for t in trades if t.get("status") == "OPEN"]
        if open_t:
            lines.append("YOUR OPEN TRADES")
            lines.append("----------------------------")
            for t in open_t:
                sym = t["symbol"] + ".NS"
                try:
                    h       = yf.Ticker(sym).history(period="2d")
                    current = round(h["Close"].iloc[-1], 2)
                    entry   = t["entry"]
                    sl      = t["sl"]
                    target  = t["target"]
                    pnl_pts = round(current - entry, 2)
                    pnl_pct = round((current - entry) / entry * 100, 2)
                    qty     = t.get("qty", 1)
                    pnl_rs  = round(pnl_pts * qty, 0)
                    sign    = "+" if pnl_pts >= 0 else ""

                    # Status
                    if current <= sl:
                        action = "SL HIT — EXIT NOW!"
                    elif current >= target:
                        action = "TARGET HIT — BOOK PROFIT!"
                    elif current >= entry + (target - entry) * 0.5:
                        action = "50% target — trail SL to breakeven"
                    elif pnl_pct > 0:
                        action = "In profit — hold"
                    else:
                        action = "In loss — watch SL"

                    lines += [
                        f"*{t['symbol']}*: Rs.{current} ({sign}{pnl_pct:.1f}%)",
                        f"  P&L: {sign}Rs.{abs(pnl_rs):.0f} | Action: {action}",
                    ]
                except:
                    lines.append(f"*{t['symbol']}*: Price unavailable")
            lines.append("")
    except:
        pass

    # ── 7. Intraday Pick (Only before 11 AM) ───────────────
    hour = datetime.now().hour
    if hour < 11:
        try:
            lines.append("INTRADAY OPPORTUNITY")
            lines.append("----------------------------")
            indices_fresh = fetch_indices()
            breadth_fresh = fetch_market_breadth()
            pick          = scan_intraday()
            if pick:
                ai_conf = ai_analyze_intraday(pick, indices_fresh)
                conf    = ai_conf.get("confidence", pick["score"]) if ai_conf else pick["score"]
                reason  = ai_conf.get("ai_reason", "Strong setup") if ai_conf else "Strong setup"
                lines += [
                    f"*{pick['symbol']}* — {pick['setup']}",
                    f"Entry:    Rs.{pick['entry_low']} — Rs.{pick['entry_high']}",
                    f"SL:       Rs.{pick['sl']}",
                    f"Target 1: Rs.{pick['target1']} (50%)",
                    f"Target 2: Rs.{pick['target2']} (trail)",
                    f"Qty:      {pick['qty']} shares | Margin: Rs.{pick['margin_req']:,.0f}",
                    f"Surity:   {conf}/100",
                    f"VWAP:     Rs.{pick['vwap']} | Vol: {pick['vol_ratio']}x",
                    f"_{reason}_",
                    f"Exit by: 3:00 PM max!",
                    "",
                ]
            else:
                lines += [
                    "No strong intraday setup right now.",
                    "Wait for clear VWAP bounce or ORB breakout.",
                    "",
                ]
        except Exception as e:
            log.debug(f"Hourly intraday pick error: {e}")
            lines.append("")

    # ── 8. Quick Tip ────────────────────────────────────────
    if hour < 11:
        tip = "Best entry window open — act fast if setup confirms!"
    elif hour < 13:
        tip = "Mid session — hold swing trades, avoid new intraday"
    elif hour < 15:
        tip = "Afternoon — review open trades, tighten SLs"
    else:
        tip = "Last hour — exit all intraday before 3:15 PM!"

    lines += [
        f"TIP: {tip}",
        "",
        "_Next update in 1 hour_",
    ]

    return "\n".join(lines)


def format_preclose_alert():
    now    = datetime.now().strftime("%I:%M %p")
    lines  = [f"*PRE-CLOSE ALERT — {now}*", "Market closes in 15 mins!", ""]
    indices = fetch_indices()
    nifty   = indices.get("NIFTY 50", {})
    lines.append(f"NIFTY: {nifty.get('price','N/A')} ({nifty.get('change',0):+.2f}%)")

    trade_status = check_trades()
    if trade_status:
        lines.append("")
        lines.append("*YOUR TRADES — DECIDE NOW*")
        lines.append(trade_status)
    else:
        lines.append("No open trades.")

    lines.append("")
    lines.append("_Review before market closes!_")
    return "\n".join(lines)


def format_evening_summary():
    now    = datetime.now().strftime("%d %b %Y")
    now_t  = datetime.now().strftime("%I:%M %p")
    lines  = [
        f"EVENING SUMMARY — {now} | {now_t}",
        "----------------------------",
        "",
    ]
    # Fetch only indices (quick)
    try:
        indices = fetch_indices()
        nifty   = indices.get("NIFTY 50", {})
        bank    = indices.get("NIFTY Bank", {})
        vix     = indices.get("India VIX", {})
        nifty_chg = nifty.get("change", 0)
        mood = "Bullish" if nifty_chg > 0 else "Bearish"
        lines += [
            f"MARKET CLOSE",
            f"NIFTY 50:   {nifty.get('price','N/A')} ({nifty_chg:+.2f}%) — {mood}",
            f"NIFTY Bank: {bank.get('price','N/A')} ({bank.get('change',0):+.2f}%)",
            f"India VIX:  {vix.get('price','N/A')}",
            "",
        ]
    except:
        lines.append("Market data unavailable")

    # Open trades status
    trade_status = check_trades()
    if trade_status:
        lines.append("YOUR OPEN TRADES")
        lines.append("----------------------------")
        lines.append(trade_status)
        lines.append("")

    # Tomorrow prep
    lines += [
        "TOMORROW PREP",
        "----------------------------",
        "• Update your trade journal",
        "• Check NSE announcements tonight",
        "• Check F&O expiry dates",
        f"• Next full report: Tomorrow 9:00 AM",
        "",
        "_Discipline + Patience = Profits_",
        "_Good night! Rest well._",
    ]
    return "\n".join(lines)


# ================================================================
# INTRADAY FEATURE — 9:30 AM PICK
# ================================================================

INTRADAY_WATCHLIST = [
    # Low price — more qty
    "TATASTEEL.NS","SBIN.NS","ONGC.NS","NTPC.NS","POWERGRID.NS",
    "COALINDIA.NS","HINDALCO.NS","JSWSTEEL.NS","INDUSINDBK.NS",
    # Mid price
    "AXISBANK.NS","ICICIBANK.NS","HDFCBANK.NS","WIPRO.NS",
    "HCLTECH.NS","TECHM.NS","INFY.NS","BAJFINANCE.NS",
    # Good movers
    "RELIANCE.NS","LT.NS","MARUTI.NS","TATAMOTORS.NS",
]

INTRADAY_CAPITAL   = 50816   # Tumhara balance
INTRADAY_RISK_PCT  = 1.5     # 1.5% risk
INTRADAY_MARGIN    = 5       # 5x margin on Groww


def fetch_intraday_data(symbol):
    """Fetch 5-min and 15-min candle data."""
    try:
        ticker = yf.Ticker(symbol)
        # 5-min data — last 2 days
        df5  = ticker.history(period="2d", interval="5m")
        # 15-min data — last 5 days
        df15 = ticker.history(period="5d", interval="15m")
        # Daily data
        dfd  = ticker.history(period="30d", interval="1d")

        if len(df5) < 10 or len(df15) < 10 or len(dfd) < 10:
            return None

        return {"5m": df5, "15m": df15, "daily": dfd}
    except Exception as e:
        log.debug(f"Intraday data {symbol}: {e}")
        return None


def compute_vwap(df):
    """Calculate VWAP from OHLCV data."""
    try:
        typical_price = (df["High"] + df["Low"] + df["Close"]) / 3
        vwap = (typical_price * df["Volume"]).cumsum() / df["Volume"].cumsum()
        return vwap
    except:
        return None


def detect_intraday_setup(symbol, data):
    """
    Detect intraday setup using strict filters + scoring system.
    Based on document rules — Hard filters first, then scoring.
    
    Verdict:
    SKIP  → Score < 60 or any hard filter fails
    WAIT  → Score 60-74 (enter with reduced qty)
    TRADE → Score 75+ (confirmed setup)
    """
    try:
        df15  = data["15m"]
        df5   = data["5m"]
        dfd   = data["daily"]

        today     = datetime.now().date()
        now_time  = datetime.now()
        now_hour  = now_time.hour
        now_min   = now_time.minute

        df15_today = df15[df15.index.date == today] if len(df15) > 0 else df15.tail(10)
        df5_today  = df5[df5.index.date == today]   if len(df5)  > 0 else df5.tail(20)

        if len(df15_today) < 2 or len(df5_today) < 3:
            return None

        current_price = df5_today["Close"].iloc[-1]
        today_open    = df5_today["Open"].iloc[0]

        # ── HARD FILTERS ────────────────────────────────────
        filters = {}
        filter_results = []

        # Filter 1: Time check (9:30 AM - 3:00 PM only)
        time_ok = (now_hour > 9 or (now_hour == 9 and now_min >= 30)) and now_hour < 15
        filters["Time 9:30-3:00"] = time_ok
        filter_results.append(f"Time: {'PASS' if time_ok else 'FAIL'}")
        if not time_ok:
            return None

        # Filter 2: Volume >= 0.5x average
        avg_vol_15  = df15["Volume"].rolling(20).mean().iloc[-1]
        recent_vol  = df15_today["Volume"].iloc[-1]
        vol_ratio   = round(recent_vol / avg_vol_15, 2) if avg_vol_15 > 0 else 0
        vol_ok      = vol_ratio >= 0.5
        filters["Volume >= 0.5x"] = vol_ok
        filter_results.append(f"Volume {vol_ratio}x: {'PASS' if vol_ok else 'FAIL'}")
        if not vol_ok:
            return None

        # Filter 3: RSI between 40-62 (keeping original range)
        rsi_15  = rsi(df15["Close"]).iloc[-1]
        rsi_ok  = 40 <= rsi_15 <= 62
        filters["RSI 40-62"] = rsi_ok
        filter_results.append(f"RSI {rsi_15:.1f}: {'PASS' if rsi_ok else 'FAIL'}")
        if not rsi_ok:
            return None

        # Filter 4: Price not moved > 1.5% from open (avoid chasing)
        price_move_pct = abs(current_price - today_open) / today_open * 100
        move_ok        = price_move_pct <= 1.5
        filters["Price move <= 1.5%"] = move_ok
        filter_results.append(f"Price move {price_move_pct:.1f}%: {'PASS' if move_ok else 'FAIL'}")
        if not move_ok:
            return None

        # Filter 5: No spike in last 3 candles (2x normal range = trap)
        if len(df5_today) >= 4:
            avg_range   = (df5_today["High"] - df5_today["Low"]).iloc[:-3].mean()
            last3_range = (df5_today["High"] - df5_today["Low"]).iloc[-3:].max()
            spike_ok    = last3_range <= avg_range * 2.0 if avg_range > 0 else True
        else:
            spike_ok = True
        filters["No spike/trap"] = spike_ok
        filter_results.append(f"Spike check: {'PASS' if spike_ok else 'FAIL'}")
        if not spike_ok:
            return None

        # Filter 6: Price range filter for Rs.20K budget
        if current_price < 100 or current_price > 3000:
            return None

        # ── ALL HARD FILTERS PASSED — Now Score ─────────────
        score = 0
        score_breakdown = []

        # Score 1: Volume >= 0.5x avg → +30 pts
        if vol_ratio >= 2.0:
            score += 30
            score_breakdown.append("Volume 2x+: +30")
        elif vol_ratio >= 1.5:
            score += 25
            score_breakdown.append("Volume 1.5x+: +25")
        elif vol_ratio >= 1.0:
            score += 20
            score_breakdown.append("Volume 1x+: +20")
        else:
            score += 10
            score_breakdown.append("Volume 0.5x+: +10")

        # Score 2: Price above VWAP → +20 pts
        vwap_series  = compute_vwap(df5_today)
        current_vwap = vwap_series.iloc[-1] if vwap_series is not None else current_price
        above_vwap   = current_price > current_vwap
        if above_vwap:
            score += 20
            score_breakdown.append("Above VWAP: +20")
        else:
            score_breakdown.append("Below VWAP: +0")

        # Score 3: RSI between 45-65 → +15 pts
        if 45 <= rsi_15 <= 62:
            score += 15
            score_breakdown.append(f"RSI {rsi_15:.0f} (sweet spot): +15")
        elif 40 <= rsi_15 < 45:
            score += 8
            score_breakdown.append(f"RSI {rsi_15:.0f} (low end): +8")
        else:
            score += 5
            score_breakdown.append(f"RSI {rsi_15:.0f}: +5")

        # Score 4: NIFTY trending same direction → +15 pts
        try:
            nifty_h    = yf.Ticker("^NSEI").history(period="2d", interval="15m")
            nifty_now  = nifty_h["Close"].iloc[-1]
            nifty_prev = nifty_h["Close"].iloc[-4]
            nifty_up   = nifty_now > nifty_prev
            stock_up   = current_price > today_open
            if nifty_up == stock_up:
                score += 15
                score_breakdown.append("NIFTY aligned: +15")
            else:
                score_breakdown.append("NIFTY not aligned: +0")
        except:
            score += 7
            score_breakdown.append("NIFTY unknown: +7")

        # Score 5: Bullish candle close → +10 pts
        last_candle = df5_today.iloc[-1]
        bullish_candle = last_candle["Close"] > last_candle["Open"]
        if bullish_candle:
            score += 10
            score_breakdown.append("Bullish candle: +10")
        else:
            score_breakdown.append("Bearish candle: +0")

        # Score 6: No spike/trap (already filtered) → +10 pts
        score += 10
        score_breakdown.append("No spike/trap: +10")

        # ── SELF CHECK — Contradiction Detection ────────────
        contradiction = False
        if above_vwap and not bullish_candle and vol_ratio < 1.0:
            contradiction = True
            score = max(score - 10, 0)

        # ── VERDICT ─────────────────────────────────────────
        if score < 60:
            verdict = "SKIP"
            verdict_note = "Conditions not met — do not trade"
        elif score < 75:
            verdict = "WAIT"
            verdict_note = "Enter with 50% qty only"
        else:
            verdict = "TRADE"
            verdict_note = "Setup confirmed — full position OK"

        if contradiction:
            if verdict == "TRADE":
                verdict = "WAIT"
                verdict_note = "Contradiction found — reduced to WAIT"
            elif verdict == "WAIT":
                verdict = "SKIP"
                verdict_note = "Contradiction found — downgraded to SKIP"

        # Skip if verdict is SKIP
        if verdict == "SKIP":
            log.info(f"  SKIP {symbol.replace('.NS','')}: Score {score}/100 — {verdict_note}")
            return None

        # ── SL and Target ────────────────────────────────────
        orb_high   = df15_today["High"].iloc[0]
        orb_low    = df15_today["Low"].iloc[0]
        atr_val    = atr(df15["High"], df15["Low"], df15["Close"]).iloc[-1]
        ema9       = ema(df15["Close"], 9).iloc[-1]
        ema21      = ema(df15["Close"], 21).iloc[-1]

        sl          = round(min(orb_low, current_price - atr_val * 0.8), 2)
        risk_per_sh = abs(current_price - sl)
        if risk_per_sh < 0.5:
            return None

        target1 = round(current_price + risk_per_sh * 1.5, 2)
        target2 = round(current_price + risk_per_sh * 2.5, 2)
        rr      = round(abs(target1 - current_price) / risk_per_sh, 2)

        # Position sizing
        risk_amount = INTRADAY_CAPITAL * (INTRADAY_RISK_PCT / 100)

        # Reduce qty if WAIT verdict
        if verdict == "WAIT":
            risk_amount = risk_amount * 0.5

        qty         = int(risk_amount / risk_per_sh)
        capital_req = round(qty * current_price, 2)
        margin_req  = round(capital_req / INTRADAY_MARGIN, 2)

        max_margin = INTRADAY_CAPITAL * 0.4
        if margin_req > max_margin:
            qty        = int(max_margin * INTRADAY_MARGIN / current_price)
            capital_req = round(qty * current_price, 2)
            margin_req  = round(capital_req / INTRADAY_MARGIN, 2)

        if qty < 1:
            return None

        name = symbol.replace(".NS","")
        log.info(f"  {verdict} {name}: Score {score}/100 | Vol:{vol_ratio}x | RSI:{rsi_15:.1f}")

        return {
            "symbol":          str(name),
            "verdict":         str(verdict),
            "verdict_note":    str(verdict_note),
            "score":           int(score),
            "score_breakdown": [str(s) for s in score_breakdown],
            "filters":         [str(f) for f in filter_results],
            "contradiction":   bool(contradiction),
            "setup":           "ORB Breakout" if float(current_price) > float(orb_high) else "VWAP Bounce",
            "direction":       "BUY",
            "price":           round(float(current_price), 2),
            "entry_low":       round(float(current_price) * 0.999, 2),
            "entry_high":      round(float(current_price) * 1.001, 2),
            "sl":              round(float(sl), 2),
            "target1":         round(float(target1), 2),
            "target2":         round(float(target2), 2),
            "rr":              round(float(rr), 2),
            "qty":             int(qty),
            "capital_req":     round(float(capital_req), 2),
            "margin_req":      round(float(margin_req), 2),
            "risk_amount":     round(float(risk_per_sh) * int(qty), 2),
            "vwap":            round(float(current_vwap), 2),
            "above_vwap":      bool(above_vwap),
            "vol_ratio":       round(float(vol_ratio), 2),
            "rsi":             round(float(rsi_15), 1),
            "orb_high":        round(float(orb_high), 2),
            "orb_low":         round(float(orb_low), 2),
            "ema9":            round(float(ema9), 2),
            "ema21":           round(float(ema21), 2),
        }

    except Exception as e:
        log.debug(f"Intraday setup {symbol}: {e}")
        return None


def scan_intraday():
    """Scan all intraday stocks and find best setup."""
    log.info("Scanning intraday setups...")
    candidates = []

    for sym in INTRADAY_WATCHLIST:
        data = fetch_intraday_data(sym)
        if not data:
            continue
        result = detect_intraday_setup(sym, data)
        if result:
            candidates.append(result)
            log.info(f"  INTRADAY: {result['symbol']} | {result['setup']} | Score:{result['score']}")

    if not candidates:
        return None

    candidates.sort(key=lambda x: x["score"], reverse=True)
    return candidates[0]  # Best pick only


def ai_analyze_intraday(pick, indices):
    """Get AI confirmation for intraday pick."""
    if not pick:
        return None

    nifty = indices.get("NIFTY 50", {})
    vix   = indices.get("India VIX", {})

    prompt = (
        f"Indian stock market intraday trade analyst. "
        f"Date: {datetime.now().strftime('%d %b %Y')}. "
        f"NIFTY: {nifty.get('price','N/A')} ({nifty.get('change',0):+.1f}%). "
        f"VIX: {vix.get('price','N/A')}. "
        f"Intraday pick: {json.dumps(pick)}. "
        f"Capital: Rs.{INTRADAY_CAPITAL}. Margin: {INTRADAY_MARGIN}x. "
        f"Confirm if this is a good intraday trade. "
        f"Reply ONLY valid JSON: "
        + '{"confirmed":true,"confidence":75,"ai_reason":"reason in 1 line",'
        + '"risk_note":"one risk to watch","exit_strategy":"how to manage this trade"}'
    )

    headers = {
        "Authorization": f"Bearer {CONFIG['GROQ_API_KEY']}",
        "Content-Type":  "application/json",
    }
    payload = {
        "model":       "llama-3.1-8b-instant",
        "messages":    [{"role": "user", "content": prompt}],
        "max_tokens":  400,
        "temperature": 0.2,
    }

    try:
        r    = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers=headers, json=payload, timeout=20
        )
        data = r.json()
        raw  = data["choices"][0]["message"]["content"].strip()

        start = raw.find("{"); end = raw.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(raw[start:end])
    except Exception as e:
        log.debug(f"Intraday AI: {e}")
    return None


def format_intraday_report(pick, ai_confirm, indices, breadth):
    """Format intraday report with new verdict system."""
    now   = datetime.now().strftime("%d %b %Y | %I:%M %p")
    nifty = indices.get("NIFTY 50", {})
    vix   = indices.get("India VIX", {})

    if not pick:
        return (
            f"INTRADAY PICK — {now}\n"
            f"----------------------------\n"
            f"No setup passed filters today.\n"
            f"Market conditions not ideal for intraday.\n"
            f"_Cash mein baitho — swing trades pe focus karo._"
        )

    nifty_chg   = nifty.get("change", 0)
    market_mood = "Bullish" if nifty_chg > 0.3 else "Bearish" if nifty_chg < -0.3 else "Neutral"
    verdict     = pick.get("verdict", "WAIT")
    score       = pick.get("score", 0)

    conf      = ai_confirm.get("confidence", score) if ai_confirm else score
    reason    = ai_confirm.get("ai_reason", "Strong technical setup") if ai_confirm else "Strong technical setup"
    risk_note = ai_confirm.get("risk_note", "Use strict SL") if ai_confirm else "Use strict SL"

    # Verdict emoji
    v_emoji = {"TRADE": "TRADE — Full position OK",
                "WAIT":  "WAIT — 50% qty only",
                "SKIP":  "SKIP — Do not trade"}.get(verdict, verdict)

    lines = [
        f"INTRADAY PICK — {now}",
        f"----------------------------",
        f"NIFTY: {nifty.get('price','N/A')} ({nifty_chg:+.2f}%) — {market_mood}",
        f"VIX: {vix.get('price','N/A')}",
        f"",
        f"STOCK: *{pick['symbol']}*",
        f"Setup: {pick['setup']}",
        f"",
        f"HARD FILTERS",
        f"----------------------------",
    ]

    # Show all filters
    for f in pick.get("filters", []):
        lines.append(f"• {f}")

    lines += [
        f"",
        f"SCORE: {score}/100",
    ]

    # Score breakdown
    for s in pick.get("score_breakdown", []):
        lines.append(f"  {s}")

    if pick.get("contradiction"):
        lines.append(f"  Contradiction detected — verdict downgraded!")

    lines += [
        f"",
        f"VERDICT: *{v_emoji}*",
        f"",
        f"TRADE DETAILS",
        f"----------------------------",
        f"Entry:    Rs.{pick['entry_low']} — Rs.{pick['entry_high']}",
        f"SL:       Rs.{pick['sl']}",
        f"Target 1: Rs.{pick['target1']} (book 50%)",
        f"Target 2: Rs.{pick['target2']} (trail rest)",
        f"R:R:      1:{pick['rr']}",
        f"Exit by:  3:00 PM max",
        f"",
        f"POSITION (5x Margin — Groww)",
        f"Qty:      {pick['qty']} shares",
        f"Capital:  Rs.{pick['capital_req']:,.0f}",
        f"Margin:   Rs.{pick['margin_req']:,.0f}",
        f"Max Loss: Rs.{pick['risk_amount']:,.0f}",
        f"",
        f"VWAP:  Rs.{pick['vwap']} ({'Above' if pick.get('above_vwap') else 'Below'})",
        f"Vol:   {pick['vol_ratio']}x average",
        f"RSI:   {pick['rsi']}",
        f"",
        f"AI: _{reason}_",
        f"Risk: _{risk_note}_",
        f"",
        f"RULES",
        f"• Entry: 9:30 — 10:30 AM only",
        f"• SL hit = exit immediately",
        f"• Target 1 = book 50%",
        f"• Exit ALL by 3:00 PM",
        f"• No averaging down",
        f"",
        f"_Max Loss: Rs.{pick['risk_amount']:,.0f} — Discipline rakho!_",
    ]

    if verdict == "WAIT":
        lines.insert(lines.index(f"VERDICT: *{v_emoji}*") + 1,
                     "_Qty 50% rakho — setup fully confirm nahi hua_")

    return "\n".join(lines)


def run_intraday():
    """Run intraday analysis at 9:30 AM."""
    log.info("="*55)
    log.info(f"INTRADAY SCAN — {datetime.now().strftime('%d %b %Y %I:%M %p')}")
    log.info("="*55)

    indices     = fetch_indices()
    breadth     = fetch_market_breadth()
    pick        = scan_intraday()
    ai_confirm  = ai_analyze_intraday(pick, indices) if pick else None
    report      = format_intraday_report(pick, ai_confirm, indices, breadth)

    # Fix newlines
    report = report.replace("\\n", "\n")
    send_telegram(report)
    log.info("Intraday report sent!")


def run_intraday_update(label="Intraday Update"):
    """11 AM, 1 PM update for intraday trade."""
    now    = datetime.now().strftime("%I:%M %p")
    lines  = [f"*{label} — {now}*", ""]
    indices = fetch_indices()
    nifty   = indices.get("NIFTY 50", {})
    lines.append(f"NIFTY: {nifty.get('price','N/A')} ({nifty.get('change',0):+.2f}%)")
    lines.append("")
    lines.append("_Check your intraday position!_")
    lines.append("_If in profit: trail SL to breakeven_")
    lines.append("_If at loss: check if SL hit_")
    send_telegram("\n".join(lines))


def run_intraday_exit():
    """3:00 PM exit alert."""
    send_telegram(
        f"*INTRADAY EXIT ALERT — 3:00 PM*\n\n"
        f"Market closes in 15 minutes!\n"
        f"EXIT ALL INTRADAY POSITIONS NOW!\n\n"
        f"_Do not hold intraday trades overnight!_\n"
        f"_Square off everything before 3:20 PM!_"
    )

# ================================================================
# BLOCK 15 — MAIN RUN FUNCTIONS
# ================================================================


# ================================================================
# 30-MIN INTRADAY REPORT (9:30 to 11:00 AM)
# ================================================================
def run_intraday_30min():
    """Run every 30 min from 9:30 to 11:00 AM — intraday pick + quick market update."""
    now  = datetime.now()
    hour = now.hour
    mins = now.minute

    # Only run between 9:15 and 11:05
    if not ((9 <= hour < 11) or (hour == 11 and mins <= 5)):
        return

    log.info(f"Running 30-min intraday update at {now.strftime('%H:%M')}...")

    indices = fetch_indices()
    breadth = fetch_market_breadth()
    nifty   = indices.get("NIFTY 50", {})
    bank    = indices.get("NIFTY Bank", {})
    vix     = indices.get("India VIX", {})
    now_str = now.strftime("%I:%M %p")

    nifty_chg = nifty.get("change", 0)
    vix_p     = float(vix.get("price", 15))
    trend     = "Bullish" if nifty_chg > 0.2 else "Bearish" if nifty_chg < -0.2 else "Flat"

    lines = [
        f"INTRADAY UPDATE — {now_str}",
        "----------------------------",
        "",
        "MARKET",
        f"NIFTY:  {nifty.get('price','N/A')} ({nifty_chg:+.2f}%) — {trend}",
        f"Bank:   {bank.get('price','N/A')} ({bank.get('change',0):+.2f}%)",
        f"VIX:    {vix_p} ({'Safe' if vix_p < 18 else 'High — careful!'})",
    ]

    # Breadth
    if breadth:
        adv = breadth.get("adv_pct", 50)
        lines.append(f"Breadth: {adv}% advancing — {breadth.get('signal','N/A')}")
    lines.append("")

    # Open trade status
    try:
        trades = load_trades()
        open_t = [t for t in trades if t.get("status") == "OPEN"]
        if open_t:
            lines.append("OPEN TRADES")
            lines.append("----------------------------")
            for t in open_t:
                sym = t["symbol"] + ".NS"
                try:
                    h       = yf.Ticker(sym).history(period="2d")
                    current = round(h["Close"].iloc[-1], 2)
                    entry   = t["entry"]
                    sl      = t["sl"]
                    target  = t["target"]
                    pnl_pts = round(current - entry, 2)
                    pnl_pct = round((current - entry) / entry * 100, 2)
                    qty     = t.get("qty", 1)
                    pnl_rs  = round(pnl_pts * qty, 0)
                    sign    = "+" if pnl_pts >= 0 else ""

                    if current <= sl:
                        action = "SL HIT — EXIT NOW!"
                    elif current >= target:
                        action = "TARGET HIT — BOOK PROFIT!"
                    elif current >= entry + (target - entry) * 0.5:
                        action = "Trail SL to breakeven"
                    elif pnl_pct > 0:
                        action = "In profit — hold"
                    else:
                        action = "In loss — watch SL"

                    lines += [
                        f"{t['symbol']}: Rs.{current} ({sign}{pnl_pct:.1f}%)",
                        f"P&L: {sign}Rs.{abs(pnl_rs):.0f} | {action}",
                    ]
                except:
                    lines.append(f"{t['symbol']}: Price unavailable")
            lines.append("")
    except:
        pass

    # Intraday Pick
    lines.append("INTRADAY PICK")
    lines.append("----------------------------")
    try:
        pick    = scan_intraday()
        ai_conf = ai_analyze_intraday(pick, indices) if pick else None

        if pick:
            conf   = ai_conf.get("confidence", pick["score"]) if ai_conf else pick["score"]
            reason = ai_conf.get("ai_reason", "Strong technical setup") if ai_conf else "Strong technical setup"
            risk_n = ai_conf.get("risk_note", "Use strict SL") if ai_conf else "Use strict SL"

            # Time-based entry warning
            if hour == 9 and mins <= 45:
                entry_note = "Fresh entry — good timing!"
            elif hour == 10 and mins <= 15:
                entry_note = "Still good entry window"
            elif hour == 10 and mins <= 45:
                entry_note = "Entry possible but keep tight SL"
            else:
                entry_note = "Last chance — enter only if strong setup!"

            lines += [
                f"*{pick['symbol']}* — {pick['direction']} | {pick['setup']}",
                f"Entry:    Rs.{pick['entry_low']} — Rs.{pick['entry_high']}",
                f"SL:       Rs.{pick['sl']}",
                f"Target 1: Rs.{pick['target1']} (book 50%)",
                f"Target 2: Rs.{pick['target2']} (trail rest)",
                f"Qty:      {pick['qty']} shares",
                f"Margin:   Rs.{pick['margin_req']:,.0f} (5x Groww)",
                f"Max Loss: Rs.{pick['risk_amount']:,.0f}",
                f"Surity:   {conf}/100",
                f"VWAP:     Rs.{pick['vwap']} | Vol: {pick['vol_ratio']}x | RSI: {pick['rsi']}",
                f"Note: {entry_note}",
                f"_{reason}_",
                f"Risk: _{risk_n}_",
                "",
                "RULES",
                "SL hit = exit immediately",
                "Target 1 hit = book 50%",
                "Exit ALL by 3:00 PM",
            ]
        else:
            lines += [
                "No strong intraday setup right now.",
                "Conditions to wait for:",
                "• Clear VWAP bounce with volume",
                "• ORB breakout above first candle high",
                "• Volume > 2x average",
                "",
                "Patience — do not force a trade!",
            ]
    except Exception as e:
        log.error(f"Intraday 30min pick error: {e}")
        lines.append("Setup scan failed — check manually")

    lines += [
        "",
        f"_Next intraday update in 30 min_",
    ]

    send_telegram("\n".join(lines))
    log.info(f"30-min intraday report sent at {now_str}")

def run_morning():
    log.info("="*55)
    log.info(f"MORNING SCAN — {datetime.now().strftime('%d %b %Y %I:%M %p')}")
    log.info("="*55)

    # Fetch all data
    indices      = fetch_indices()
    global_sig   = fetch_global()
    fii_dii      = fetch_fii_dii()
    sectors      = fetch_sectors()
    nifty_levels = fetch_nifty_levels()
    market_cond  = detect_market_condition()
    log.info(f"Market condition: {market_cond.get('condition','?')} — {market_cond.get('message','')}")
    results_data = fetch_results_calendar()
    reactions    = fetch_results_reaction(results_data.get("yesterday", []))
    breakouts    = fetch_7day_breakouts()
    surges       = fetch_volume_surges()
    candidates   = scan_all()
    log.info("Fetching news with sentiment...")
    news         = fetch_news_with_sentiment([c["symbol"]+".NS" for c in candidates[:4]])
    analysis     = ai_analyze(candidates, indices, results_data.get("upcoming", []))
    log.info("Fetching Market Breadth...")
    breadth_data = fetch_market_breadth()
    log.info("Fetching F&O Options data...")
    fo_data      = fetch_options_data()

    # Format and send
    report = format_morning_report(
        indices, global_sig, fii_dii, sectors,
        nifty_levels, results_data, reactions,
        breakouts, surges, news, analysis, candidates, fo_data, breadth_data,
        market_cond
    )
    send_telegram(report)

    # Save report
    os.makedirs(CONFIG["REPORTS_DIR"], exist_ok=True)
    fname = f"{CONFIG['REPORTS_DIR']}/report_{datetime.now().strftime('%Y%m%d')}.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump({
            "date": datetime.now().isoformat(),
            "candidates": candidates,
            "analysis":   analysis,
            "breakouts":  breakouts,
            "surges":     surges,
        }, f, indent=2)
    log.info("Morning report done!")


def run_opening_update():
    log.info("Running opening update (9:30 AM)...")
    msg = format_hourly_update("Opening Update")
    send_telegram(msg)


def run_hourly_update():
    log.info(f"Running hourly update {datetime.now().strftime('%H:%M')}...")
    msg = format_hourly_update("Hourly Update")
    send_telegram(msg)


def run_preclose():
    log.info("Running pre-close alert (3:15 PM)...")
    send_telegram(format_preclose_alert())


def run_evening():
    log.info("Running evening summary (3:30 PM)...")
    send_telegram(format_evening_summary())

# ================================================================
# BLOCK 16 — SCHEDULER & ENTRY POINT
# ================================================================

def setup_schedule():
    days = ["monday","tuesday","wednesday","thursday","friday"]
    for day in days:
        d = getattr(schedule.every(), day)
        d.at(CONFIG["MORNING_TIME"]).do(run_morning)
        d.at("09:30").do(run_intraday)           # Intraday pick
        d.at(CONFIG["OPENING_TIME"]).do(run_opening_update)
        for t in CONFIG["HOURLY_TIMES"]:
            d.at(t).do(run_hourly_update)
        d.at("11:00").do(lambda: run_intraday_update("11 AM Update"))
        d.at("13:00").do(lambda: run_intraday_update("1 PM Update"))
        d.at("15:00").do(run_intraday_exit)      # Exit alert
        d.at(CONFIG["PRECLOSE_TIME"]).do(run_preclose)
        d.at(CONFIG["EVENING_TIME"]).do(run_evening)

    log.info(f"Schedule set! Morning: {CONFIG['MORNING_TIME']} | Intraday: 9:30 AM | Evening: {CONFIG['EVENING_TIME']}")
    log.info(f"Hourly updates: {CONFIG['HOURLY_TIMES']}")



# ================================================================
# ALERTS SYSTEM — All Important Alerts
# ================================================================

ALERT_STATE_FILE = "alert_state.json"

def load_alert_state():
    """Load sent alerts to avoid duplicates."""
    try:
        if os.path.exists(ALERT_STATE_FILE):
            with open(ALERT_STATE_FILE, "r") as f:
                data = json.load(f)
            # Reset if different day
            if data.get("date") != datetime.now().strftime("%Y-%m-%d"):
                return {}
            return data.get("alerts", {})
    except:
        pass
    return {}

def save_alert_state(state):
    """Save alert state."""
    try:
        with open(ALERT_STATE_FILE, "w") as f:
            json.dump({
                "date":   datetime.now().strftime("%Y-%m-%d"),
                "alerts": state
            }, f)
    except:
        pass

def run_all_alerts():
    """Master function — check all alerts every 15 min during market hours."""
    now  = datetime.now()
    hour = now.hour
    mins = now.minute

    # Only run during market hours
    if not (9 <= hour <= 15):
        return
    if hour == 15 and mins > 35:
        return

    log.info(f"Running alerts check at {now.strftime('%H:%M')}...")
    state = load_alert_state()
    alerts_sent = []

    # ── 1. SL & Target Hit Alerts ───────────────────────────
    try:
        trades  = load_trades()
        open_t  = [t for t in trades if t.get("status") == "OPEN"]
        updated = False

        for t in open_t:
            sym     = t["symbol"] + ".NS"
            key_sl  = f"sl_{t['symbol']}"
            key_t1  = f"t1_{t['symbol']}"
            key_t50 = f"t50_{t['symbol']}"

            try:
                h       = yf.Ticker(sym).history(period="1d", interval="5m")
                if len(h) < 1:
                    continue
                current = round(h["Close"].iloc[-1], 2)
                entry   = t["entry"]
                sl      = t["sl"]
                target  = t["target"]
                qty     = t.get("qty", 1)
                pnl     = round((current - entry) * qty, 0)
                half_t  = round(entry + (target - entry) * 0.5, 2)

                # SL Hit
                if current <= sl and key_sl not in state:
                    msg = (
                        f"SL HIT — {t['symbol']}!\n"
                        f"----------------------------\n"
                        f"Entry:   Rs.{entry}\n"
                        f"SL:      Rs.{sl}\n"
                        f"Current: Rs.{current}\n"
                        f"Loss:    Rs.{abs(pnl):,.0f}\n\n"
                        f"EXIT NOW! Accept the loss.\n"
                        f"_SL follow karna sabse zaroori hai!_"
                    )
                    send_telegram(msg)
                    state[key_sl] = current
                    t["status"]   = "SL_HIT"
                    updated       = True
                    alerts_sent.append(f"SL Hit: {t['symbol']}")

                # Target Hit
                elif current >= target and key_t1 not in state:
                    msg = (
                        f"TARGET HIT — {t['symbol']}!\n"
                        f"----------------------------\n"
                        f"Entry:   Rs.{entry}\n"
                        f"Target:  Rs.{target}\n"
                        f"Current: Rs.{current}\n"
                        f"Profit:  Rs.{pnl:,.0f}\n\n"
                        f"BOOK PROFIT NOW!\n"
                        f"_Badhaai ho! Discipline ne kaam kiya!_"
                    )
                    send_telegram(msg)
                    state[key_t1] = current
                    t["status"]   = "TARGET_HIT"
                    updated       = True
                    alerts_sent.append(f"Target Hit: {t['symbol']}")

                # 50% Target — Trail SL
                elif current >= half_t and key_t50 not in state:
                    msg = (
                        f"50% TARGET HIT — {t['symbol']}!\n"
                        f"----------------------------\n"
                        f"Current: Rs.{current}\n"
                        f"Profit so far: Rs.{pnl:,.0f}\n\n"
                        f"Trail SL to breakeven: Rs.{entry}\n"
                        f"_Ab free trade hai — koi loss nahi!_"
                    )
                    send_telegram(msg)
                    state[key_t50] = current
                    alerts_sent.append(f"50% Target: {t['symbol']}")

            except Exception as e:
                log.debug(f"Trade alert {t['symbol']}: {e}")

        if updated:
            save_trades(trades)

    except Exception as e:
        log.error(f"SL/Target alerts error: {e}")

    # ── 2. NIFTY Crash Alert (> 1.5% fall in session) ───────
    try:
        key_crash = "nifty_crash"
        h = yf.Ticker("^NSEI").history(period="1d", interval="5m")
        if len(h) >= 10:
            session_open = h["Open"].iloc[0]
            current_n    = h["Close"].iloc[-1]
            session_chg  = (current_n - session_open) / session_open * 100

            if session_chg <= -1.5 and key_crash not in state:
                msg = (
                    f"NIFTY CRASH ALERT!\n"
                    f"----------------------------\n"
                    f"NIFTY: {current_n:.0f} ({session_chg:.1f}% today)\n\n"
                    f"Saare open trades review karo!\n"
                    f"SL near ho toh exit karo!\n"
                    f"Naya trade bilkul mat lo!\n"
                    f"_Capital protection first!_"
                )
                send_telegram(msg)
                state[key_crash] = session_chg
                alerts_sent.append("NIFTY Crash")
    except Exception as e:
        log.debug(f"NIFTY crash alert: {e}")

    # ── 3. VIX Spike Alert (> 15% rise) ─────────────────────
    try:
        key_vix = "vix_spike"
        if key_vix not in state:
            h_vix = yf.Ticker("^INDIAVIX").history(period="5d")
            if len(h_vix) >= 2:
                vix_now  = h_vix["Close"].iloc[-1]
                vix_prev = h_vix["Close"].iloc[-2]
                vix_chg  = (vix_now - vix_prev) / vix_prev * 100

                if vix_chg >= 15 or vix_now >= 22:
                    msg = (
                        f"VIX SPIKE ALERT!\n"
                        f"----------------------------\n"
                        f"India VIX: {vix_now:.1f} (+{vix_chg:.1f}%)\n"
                        f"Market fearful — high volatility!\n\n"
                        f"Naya trade avoid karo!\n"
                        f"Position size reduce karo!\n"
                        f"Tight SL rakho!\n"
                        f"_High VIX = High risk!_"
                    )
                    send_telegram(msg)
                    state[key_vix] = vix_now
                    alerts_sent.append("VIX Spike")
    except Exception as e:
        log.debug(f"VIX alert: {e}")

    # ── 4. Volume Surge Alert (> 4x) ─────────────────────────
    try:
        for sym in WATCHLIST[:20]:
            name    = sym.replace(".NS","")
            key_vol = f"vol_{name}"
            if key_vol in state:
                continue
            try:
                h      = yf.Ticker(sym).history(period="5d", interval="15m")
                if len(h) < 10:
                    continue
                avg_v  = h["Volume"].iloc[:-4].mean()
                cur_v  = h["Volume"].iloc[-4:].sum()
                ratio  = cur_v / avg_v if avg_v > 0 else 0
                cur_p  = h["Close"].iloc[-1]
                chg    = (cur_p - h["Close"].iloc[-5]) / h["Close"].iloc[-5] * 100

                if ratio >= 4.0:
                    direction = "UP" if chg > 0 else "DOWN"
                    msg = (
                        f"VOLUME SURGE — {name}!\n"
                        f"----------------------------\n"
                        f"Volume: {ratio:.1f}x average\n"
                        f"Price: Rs.{cur_p:.0f} ({chg:+.1f}%)\n"
                        f"Direction: {direction}\n\n"
                        f"Possible big move coming!\n"
                        f"_Entry setup check karo!_"
                    )
                    send_telegram(msg)
                    state[key_vol] = ratio
                    alerts_sent.append(f"Volume Surge: {name}")
            except:
                continue
    except Exception as e:
        log.debug(f"Volume surge alert: {e}")

    # ── 5. Sector Momentum Alert (> 2%) ──────────────────────
    try:
        sectors = fetch_sectors()
        if sectors:
            for sec_name, chg in sectors.items():
                key_sec = f"sec_{sec_name}"
                if abs(chg) >= 2.0 and key_sec not in state:
                    direction = "SURGE" if chg > 0 else "FALL"
                    msg = (
                        f"SECTOR {direction} — {sec_name}!\n"
                        f"----------------------------\n"
                        f"{sec_name}: {chg:+.1f}% today\n\n"
                        f"{'Strong buying — look for entries!' if chg > 0 else 'Heavy selling — avoid this sector!'}\n"
                        f"_Sector momentum trade opportunity!_"
                    )
                    send_telegram(msg)
                    state[key_sec] = chg
                    alerts_sent.append(f"Sector {direction}: {sec_name}")
    except Exception as e:
        log.debug(f"Sector alert: {e}")

    # ── 6. Gap Up/Down Alert (9:15-9:30 AM only) ────────────
    try:
        if hour == 9 and mins <= 30:
            for sym in NIFTY50[:15]:
                name    = sym.replace(".NS","")
                key_gap = f"gap_{name}"
                if key_gap in state:
                    continue
                try:
                    h     = yf.Ticker(sym).history(period="5d")
                    if len(h) < 2:
                        continue
                    prev_close = h["Close"].iloc[-2]
                    today_open = h["Open"].iloc[-1]
                    gap_pct    = (today_open - prev_close) / prev_close * 100

                    if abs(gap_pct) >= 2.0:
                        direction = "UP" if gap_pct > 0 else "DOWN"
                        msg = (
                            f"GAP {direction} ALERT — {name}!\n"
                            f"----------------------------\n"
                            f"Prev Close: Rs.{prev_close:.0f}\n"
                            f"Today Open: Rs.{today_open:.0f}\n"
                            f"Gap: {gap_pct:+.1f}%\n\n"
                            f"{'Watch for ORB breakout!' if gap_pct > 0 else 'Watch for gap fill!'}\n"
                            f"_High momentum stock today!_"
                        )
                        send_telegram(msg)
                        state[key_gap] = gap_pct
                        alerts_sent.append(f"Gap {direction}: {name}")
                except:
                    continue
    except Exception as e:
        log.debug(f"Gap alert: {e}")

    # ── 7. Results Reminder (Evening before) ────────────────
    try:
        if hour >= 15:
            results_data = fetch_results_calendar()
            tomorrow = (datetime.now() + timedelta(days=1)).strftime("%d %b")
            upcoming = results_data.get("upcoming", [])
            key_res  = "results_reminder"

            if key_res not in state:
                tomorrow_stocks = [r for r in upcoming if tomorrow in r.get("date","")]
                if tomorrow_stocks:
                    stocks_list = ", ".join([r["symbol"] for r in tomorrow_stocks])
                    msg = (
                        f"RESULTS REMINDER!\n"
                        f"----------------------------\n"
                        f"Kal results hain:\n"
                        f"{stocks_list}\n\n"
                        f"Aaj shaam tak in stocks se exit karo!\n"
                        f"Results ke din volatility bahut high hoti hai!\n"
                        f"_Risk nahi lena — exit karo!_"
                    )
                    send_telegram(msg)
                    state[key_res] = stocks_list
                    alerts_sent.append(f"Results Reminder: {stocks_list}")
    except Exception as e:
        log.debug(f"Results reminder: {e}")

    # ── 8. F&O Expiry Alert (Thursday) ──────────────────────
    try:
        key_expiry = "expiry_alert"
        if datetime.now().weekday() == 3 and key_expiry not in state:
            msg = (
                f"F&O EXPIRY TODAY!\n"
                f"----------------------------\n"
                f"Aaj NIFTY/BANKNIFTY expiry hai!\n\n"
                f"2:30-3:30 PM mein high volatility hogi\n"
                f"Intraday carefully karo\n"
                f"Swing positions hold kar sakte ho\n"
                f"_Expiry ke time fake moves aate hain!_"
            )
            send_telegram(msg)
            state[key_expiry] = True
            alerts_sent.append("F&O Expiry")
    except Exception as e:
        log.debug(f"Expiry alert: {e}")

    # ── 9. FII Heavy Selling Alert ───────────────────────────
    try:
        key_fii = "fii_selling"
        if key_fii not in state:
            fii_data = fetch_fii_dii()
            if fii_data:
                fii_net = float(str(fii_data.get("FII",{}).get("net",0)).replace(",",""))
                if fii_net <= -3000:
                    msg = (
                        f"FII HEAVY SELLING ALERT!\n"
                        f"----------------------------\n"
                        f"FII: Rs.{fii_net:,.0f} Cr (Heavy selling!)\n\n"
                        f"Market aaj ya kal gir sakta hai!\n"
                        f"Saare open SLs tight karo!\n"
                        f"Naya trade avoid karo!\n"
                        f"_Institutional selling = Danger!_"
                    )
                    send_telegram(msg)
                    state[key_fii] = fii_net
                    alerts_sent.append(f"FII Selling: {fii_net}")
    except Exception as e:
        log.debug(f"FII alert: {e}")

    # ── 10. Circuit Breaker Alert ────────────────────────────
    try:
        key_circuit = "circuit_breaker"
        if key_circuit not in state:
            h = yf.Ticker("^NSEI").history(period="1d", interval="1m")
            if len(h) >= 5:
                current_n = h["Close"].iloc[-1]
                open_n    = h["Open"].iloc[0]
                chg_pct   = (current_n - open_n) / open_n * 100
                # Circuit breaker at -10%
                if chg_pct <= -9.5:
                    msg = (
                        f"CIRCUIT BREAKER WARNING!\n"
                        f"----------------------------\n"
                        f"NIFTY: {chg_pct:.1f}% today!\n"
                        f"Market circuit breaker near!\n\n"
                        f"Sab positions review karo!\n"
                        f"Cash mein aao immediately!\n"
                        f"_Extreme market event!_"
                    )
                    send_telegram(msg)
                    state[key_circuit] = chg_pct
                    alerts_sent.append("Circuit Breaker")
    except Exception as e:
        log.debug(f"Circuit alert: {e}")

    # Save state
    save_alert_state(state)

    if alerts_sent:
        log.info(f"Alerts sent: {', '.join(alerts_sent)}")
    else:
        log.info("No new alerts to send.")


if __name__ == "__main__":
    args = sys.argv[1:]

    if not args:
        # Normal scheduled mode
        setup_schedule()
        log.info("Agent running... Press Ctrl+C to stop.")
        while True:
            schedule.run_pending()
            time.sleep(30)

    elif args[0] == "--now":
        log.info("TEST MODE — Running full morning report now...")
        run_morning()

    elif args[0] == "--intraday":
        log.info("TEST — Running intraday scan now...")
        run_intraday()

    elif args[0] == "--intraday30":
        log.info("Running 30-min intraday update...")
        run_intraday_30min()

    elif args[0] == "--intraday_exit":
        log.info("Running intraday exit alert...")
        run_intraday_exit()

    elif args[0] == "--alerts":
        log.info("Running all alerts check...")
        run_all_alerts()

    elif args[0] == "--hourly":
        log.info("TEST — Running hourly update now...")
        run_hourly_update()

    elif args[0] == "--evening":
        log.info("TEST — Running evening summary now...")
        run_evening()

    elif args[0] == "--trade" and len(args) == 5:
        # python swing_complete.py --trade INFY 1800 1770 1860
        add_trade(args[1], args[2], args[3], args[4])

    elif args[0] == "--status":
        trades = load_trades()
        open_t = [t for t in trades if t["status"] == "OPEN"]
        if open_t:
            print(f"\nOpen trades ({len(open_t)}):")
            for t in open_t:
                print(f"  {t['symbol']}: Entry {t['entry']} | SL {t['sl']} | Target {t['target']} | Date {t['date']}")
        else:
            print("No open trades.")

    else:
        print("Usage:")
        print("  python swing_complete.py              -> Start scheduled agent")
        print("  python swing_complete.py --now        -> Test run now")
        print("  python swing_complete.py --hourly     -> Test hourly update")
        print("  python swing_complete.py --evening    -> Test evening summary")
        print("  python swing_complete.py --trade INFY 1800 1770 1860  -> Add trade")
        print("  python swing_complete.py --status     -> Show open trades")


