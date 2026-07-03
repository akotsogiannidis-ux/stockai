"""
StockAI — Background Agent System
Three autonomous agents that run on a schedule and feed data to the frontend.

Agent 1: NewsMonitorAgent   — scans 15+ financial sources every hour
Agent 2: CommoditiesAgent   — tracks commodity prices + sector correlations
Agent 3: MarketScannerAgent — scans 599 stocks for momentum & breakout signals
"""

import threading
import time
import requests
import yfinance as yf
from datetime import datetime, timedelta, date
from collections import Counter, defaultdict
import re
import os

# ─────────────────────────────────────────────────────────────────────────────
# Base class
# ─────────────────────────────────────────────────────────────────────────────
class AgentBase:
    def __init__(self, name, interval_seconds):
        self.name = name
        self.interval = interval_seconds
        self.last_run = None
        self.next_run = None
        self.results = {}
        self.status = 'starting'
        self._thread = None

    def run_once(self):
        raise NotImplementedError

    def start(self, delay=0):
        def loop():
            time.sleep(delay)
            while True:
                try:
                    self.status = 'running'
                    print(f"[{self.name}] Running...")
                    self.results = self.run_once()
                    self.last_run = datetime.utcnow().strftime('%H:%M UTC')
                    self.next_run = (datetime.utcnow() + timedelta(seconds=self.interval)).strftime('%H:%M UTC')
                    self.status = 'idle'
                    print(f"[{self.name}] Done. Next run at {self.next_run}")
                except Exception as e:
                    self.status = f'error'
                    print(f"[{self.name}] ERROR: {e}")
                time.sleep(self.interval)

        self._thread = threading.Thread(target=loop, daemon=True, name=self.name)
        self._thread.start()
        print(f"✅ Agent '{self.name}' started (interval={self.interval}s)")

    def to_dict(self):
        return {
            'name': self.name,
            'status': self.status,
            'lastRun': self.last_run,
            'nextRun': self.next_run,
            'results': self.results,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Agent 1: News Monitor — scans 15 financial sources, tracks company mentions
# ─────────────────────────────────────────────────────────────────────────────
class NewsMonitorAgent(AgentBase):
    """
    Every hour:
    - Pulls headlines from NewsAPI across 15 financial sources
    - Counts how many times each company / ticker is mentioned
    - Ranks top mentioned companies
    - Flags companies with SUDDEN spike in coverage (potential catalyst)
    """

    FINANCIAL_SOURCES = [
        'reuters.com', 'bloomberg.com', 'wsj.com', 'ft.com',
        'cnbc.com', 'marketwatch.com', 'fool.com', 'seekingalpha.com',
        'barrons.com', 'forbes.com', 'businessinsider.com', 'thestreet.com',
        'benzinga.com', 'zacks.com', 'investopedia.com'
    ]

    # Top 100 company names + tickers to scan for
    COMPANY_MAP = {
        'Apple': 'AAPL', 'Microsoft': 'MSFT', 'NVIDIA': 'NVDA', 'Google': 'GOOGL',
        'Alphabet': 'GOOGL', 'Amazon': 'AMZN', 'Meta': 'META', 'Tesla': 'TSLA',
        'Berkshire': 'BRK-B', 'Visa': 'V', 'JPMorgan': 'JPM', 'Johnson': 'JNJ',
        'Exxon': 'XOM', 'UnitedHealth': 'UNH', 'Broadcom': 'AVGO', 'Eli Lilly': 'LLY',
        'Walmart': 'WMT', 'Mastercard': 'MA', 'Procter': 'PG', 'Chevron': 'CVX',
        'Home Depot': 'HD', 'AbbVie': 'ABBV', 'Merck': 'MRK', 'Costco': 'COST',
        'AMD': 'AMD', 'Salesforce': 'CRM', 'Netflix': 'NFLX', 'Adobe': 'ADBE',
        'Goldman': 'GS', 'Pfizer': 'PFE', 'BlackRock': 'BLK', 'Palantir': 'PLTR',
        'Starbucks': 'SBUX', 'Nike': 'NKE', 'Coca-Cola': 'KO', 'PepsiCo': 'PEP',
        'Boeing': 'BA', 'Caterpillar': 'CAT', 'Intel': 'INTC', 'Qualcomm': 'QCOM',
        'PayPal': 'PYPL', 'Uber': 'UBER', 'Airbnb': 'ABNB', 'DoorDash': 'DASH',
        'Snowflake': 'SNOW', 'CrowdStrike': 'CRWD', 'Palo Alto': 'PANW',
        'ServiceNow': 'NOW', 'Oracle': 'ORCL', 'IBM': 'IBM',
        'Ford': 'F', 'General Motors': 'GM', 'Rivian': 'RIVN',
        'ConocoPhillips': 'COP', 'Halliburton': 'HAL', 'Schlumberger': 'SLB',
        'Morgan Stanley': 'MS', 'Bank of America': 'BAC', 'Wells Fargo': 'WFC',
        'Citigroup': 'C', 'American Express': 'AXP', 'Charles Schwab': 'SCHW',
    }

    def __init__(self, news_api_key=''):
        super().__init__('NewsMonitor', 3600)  # every hour
        self.api_key = news_api_key
        self._prev_counts = {}

    def run_once(self):
        articles = self._fetch_articles()
        mention_counts = Counter()
        article_map = defaultdict(list)  # ticker → list of headline snippets

        text_corpus = ' '.join(
            f"{a.get('title', '')} {a.get('description', '')}" for a in articles
        )

        for company, ticker in self.COMPANY_MAP.items():
            count = len(re.findall(r'\b' + re.escape(company) + r'\b', text_corpus, re.IGNORECASE))
            # also count bare ticker
            count += len(re.findall(r'\b' + re.escape(ticker) + r'\b', text_corpus))
            if count > 0:
                mention_counts[ticker] = mention_counts.get(ticker, 0) + count

        # Find spikes (mentions jumped vs last run)
        spikes = []
        for ticker, count in mention_counts.items():
            prev = self._prev_counts.get(ticker, 0)
            if prev > 0 and count >= prev * 2 and count >= 3:
                spikes.append({'ticker': ticker, 'count': count, 'prev': prev,
                                'company': next((c for c, t in self.COMPANY_MAP.items() if t == ticker), ticker)})
        self._prev_counts = dict(mention_counts)

        top = sorted(mention_counts.items(), key=lambda x: x[1], reverse=True)[:20]
        top_list = [
            {'ticker': t, 'mentions': c,
             'company': next((co for co, tk in self.COMPANY_MAP.items() if tk == t), t)}
            for t, c in top
        ]

        # Collect relevant headlines per top ticker
        top_tickers = {t for t, _ in top[:10]}
        headlines_by_ticker = defaultdict(list)
        for a in articles:
            title = a.get('title', '')
            for company, ticker in self.COMPANY_MAP.items():
                if ticker in top_tickers:
                    if company.lower() in title.lower() or ticker in title:
                        headlines_by_ticker[ticker].append({
                            'headline': title,
                            'source': a.get('source', {}).get('name', ''),
                            'url': a.get('url', '')
                        })

        return {
            'topMentioned': top_list,
            'spikes': spikes[:5],
            'totalArticlesScanned': len(articles),
            'sourcesMonitored': len(self.FINANCIAL_SOURCES),
            'headlinesByTicker': {k: v[:3] for k, v in headlines_by_ticker.items()},
            'scannedAt': datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'),
        }

    def _fetch_articles(self):
        if not self.api_key:
            return []
        try:
            domains = ','.join(self.FINANCIAL_SOURCES)
            r = requests.get('https://newsapi.org/v2/everything', timeout=15, params={
                'q': 'stock earnings revenue profit forecast guidance',
                'domains': domains,
                'sortBy': 'publishedAt',
                'pageSize': 100,
                'language': 'en',
                'apiKey': self.api_key,
                'from': (date.today() - timedelta(days=1)).isoformat(),
            })
            return r.json().get('articles', [])
        except Exception as e:
            print(f"[NewsMonitor] Fetch error: {e}")
            return []


# ─────────────────────────────────────────────────────────────────────────────
# Agent 2: Commodities Agent — tracks commodity prices + sector impact
# ─────────────────────────────────────────────────────────────────────────────
class CommoditiesAgent(AgentBase):
    """
    Every 30 minutes:
    - Fetches live commodity prices (Gold, Oil, Silver, Copper, Gas, Wheat, Corn)
    - Calculates % change today and 5-day trend
    - Maps commodities → affected sectors (e.g. Oil↑ → Energy stocks ↑)
    - Generates plain-English insight for each commodity move
    """

    COMMODITIES = {
        'GC=F':  {'name': 'Gold',         'unit': '/oz',  'sector_impact': {'Finance': 'positive', 'Technology': 'negative'}},
        'SI=F':  {'name': 'Silver',        'unit': '/oz',  'sector_impact': {'Industrials': 'positive'}},
        'CL=F':  {'name': 'Crude Oil',     'unit': '/bbl', 'sector_impact': {'Energy': 'positive', 'Consumer': 'negative', 'Industrials': 'negative'}},
        'NG=F':  {'name': 'Natural Gas',   'unit': '/MMBtu','sector_impact': {'Energy': 'positive', 'Industrials': 'negative'}},
        'HG=F':  {'name': 'Copper',        'unit': '/lb',  'sector_impact': {'Industrials': 'positive', 'Technology': 'positive'}},
        'ZW=F':  {'name': 'Wheat',         'unit': '/bu',  'sector_impact': {'Consumer': 'negative'}},
        'ZC=F':  {'name': 'Corn',          'unit': '/bu',  'sector_impact': {'Consumer': 'negative', 'Energy': 'positive'}},
        'ZS=F':  {'name': 'Soybeans',      'unit': '/bu',  'sector_impact': {'Consumer': 'negative'}},
        'DX-Y.NYB': {'name': 'USD Index',  'unit': '',     'sector_impact': {'Technology': 'negative', 'Energy': 'negative'}},
        '^TNX':  {'name': '10Y Treasury',  'unit': '%',    'sector_impact': {'Finance': 'positive', 'Technology': 'negative'}},
    }

    def __init__(self):
        super().__init__('Commodities', 1800)  # every 30 min

    def run_once(self):
        results = []
        sector_signals = defaultdict(list)

        for sym, meta in self.COMMODITIES.items():
            try:
                tk = yf.Ticker(sym)
                hist = tk.history(period='5d', interval='1d')
                closes = hist['Close'].dropna()
                if closes.empty:
                    continue

                price = round(float(closes.iloc[-1]), 3)
                prev  = round(float(closes.iloc[-2]), 3) if len(closes) >= 2 else price
                week_ago = round(float(closes.iloc[0]), 3)
                pct_day  = round(((price - prev) / prev) * 100, 2) if prev else 0
                pct_week = round(((price - week_ago) / week_ago) * 100, 2) if week_ago else 0

                insight = self._gen_insight(meta['name'], pct_day, pct_week, meta['sector_impact'])

                entry = {
                    'symbol': sym, 'name': meta['name'], 'unit': meta['unit'],
                    'price': price, 'changePct': pct_day, 'weekChangePct': pct_week,
                    'up': pct_day >= 0, 'insight': insight,
                    'sectorImpact': meta['sector_impact'],
                }
                results.append(entry)

                # Aggregate sector signals
                if abs(pct_day) >= 0.5:
                    for sector, direction in meta['sector_impact'].items():
                        actual = direction if pct_day > 0 else ('positive' if direction == 'negative' else 'negative')
                        sector_signals[sector].append({
                            'commodity': meta['name'], 'move': pct_day, 'signal': actual
                        })
            except Exception as e:
                print(f"[Commodities] {sym} error: {e}")

        # Summarize sector outlook from commodities
        sector_outlook = {}
        for sector, signals in sector_signals.items():
            pos = sum(1 for s in signals if s['signal'] == 'positive')
            neg = sum(1 for s in signals if s['signal'] == 'negative')
            if pos > neg:
                outlook = 'positive'
            elif neg > pos:
                outlook = 'negative'
            else:
                outlook = 'neutral'
            sector_outlook[sector] = {
                'outlook': outlook, 'signals': signals,
                'summary': f"{pos} tailwind{'s' if pos!=1 else ''}, {neg} headwind{'s' if neg!=1 else ''} from commodities"
            }

        return {
            'commodities': results,
            'sectorOutlook': sector_outlook,
            'scannedAt': datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'),
        }

    def _gen_insight(self, name, pct_day, pct_week, impacts):
        direction = 'rising' if pct_day > 0 else 'falling'
        strength  = 'sharply ' if abs(pct_day) > 2 else ''
        affected  = [s for s, d in impacts.items() if (d == 'positive') == (pct_day > 0)]
        hurt      = [s for s, d in impacts.items() if (d == 'negative') == (pct_day < 0)]

        parts = [f"{name} is {strength}{direction} {abs(pct_day):.1f}% today"]
        if abs(pct_week) > 1:
            parts.append(f"{abs(pct_week):.1f}% {'up' if pct_week > 0 else 'down'} this week")
        if affected:
            parts.append(f"tailwind for {', '.join(affected)}")
        if hurt:
            parts.append(f"headwind for {', '.join(hurt)}")
        return '. '.join(parts) + '.'


# ─────────────────────────────────────────────────────────────────────────────
# Agent 3: Market Scanner — finds momentum, breakouts, unusual volume
# ─────────────────────────────────────────────────────────────────────────────
class MarketScannerAgent(AgentBase):
    """
    Every hour:
    - Scans top 100 most liquid stocks from the universe
    - Identifies: momentum leaders, oversold bounces, gap-ups, volume spikes
    - Generates a ranked watchlist with signal type
    """

    SCAN_SYMBOLS = [
        # Mega/Large caps — most liquid, most reliable signals
        'AAPL','MSFT','NVDA','GOOGL','AMZN','META','TSLA','AVGO','ORCL','AMD',
        'CRM','ADBE','NOW','NFLX','PYPL','UBER','PLTR','CRWD','PANW','NET',
        'SNOW','DDOG','ZS','MDB','TEAM','HUBS','BILL','AFRM','UPST','IONQ',
        'JPM','BAC','GS','MS','V','MA','AXP','SCHW','BLK','COF',
        'UNH','LLY','MRK','ABBV','PFE','JNJ','AMGN','GILD','VRTX','REGN',
        'XOM','CVX','COP','OXY','SLB','HAL','EOG','MPC','VLO','DVN',
        'CAT','GE','BA','HON','RTX','DE','LMT','NOC','ETN','PH',
        'WMT','AMZN','HD','COST','TGT','NKE','MCD','SBUX','CMG','BKNG',
        'AAPL','MSFT','NVDA','TSM','QCOM','TXN','INTC','MU','AMAT','LRCX',
        '^GSPC','^VIX',  # include indices for context
    ]

    def __init__(self):
        super().__init__('MarketScanner', 3600)  # every hour

    def run_once(self):
        symbols = list(dict.fromkeys(s for s in self.SCAN_SYMBOLS if not s.startswith('^')))

        # Fetch 20-day history for momentum calc
        signals = []
        vix_val = None

        # Fetch VIX for context
        try:
            vix = yf.Ticker('^VIX').history(period='2d')['Close'].dropna()
            vix_val = round(float(vix.iloc[-1]), 2) if not vix.empty else None
        except:
            pass

        # Scan stocks in parallel
        import concurrent.futures
        def scan_one(sym):
            try:
                hist = yf.Ticker(sym).history(period='20d', interval='1d')
                closes = hist['Close'].dropna()
                volumes = hist['Volume'].dropna()
                if len(closes) < 5:
                    return None

                price    = round(float(closes.iloc[-1]), 2)
                prev     = round(float(closes.iloc[-2]), 2)
                pct      = round(((price - prev) / prev) * 100, 2) if prev else 0
                avg_vol  = float(volumes.iloc[:-1].mean()) if len(volumes) > 1 else 0
                curr_vol = float(volumes.iloc[-1]) if len(volumes) > 0 else 0
                vol_ratio = round(curr_vol / avg_vol, 2) if avg_vol > 0 else 1.0

                # 5-day momentum
                mom5  = round(((price - float(closes.iloc[-6])) / float(closes.iloc[-6])) * 100, 2) if len(closes) >= 6 else 0
                # 20-day RSI-like: count up days
                changes = [closes.iloc[i] - closes.iloc[i-1] for i in range(1, len(closes))]
                ups   = [c for c in changes if c > 0]
                downs = [abs(c) for c in changes if c < 0]
                avg_up   = sum(ups)/len(ups) if ups else 0
                avg_down = sum(downs)/len(downs) if downs else 0.001
                rs   = avg_up / avg_down
                rsi  = round(100 - (100 / (1 + rs)), 1)

                # Detect signal type
                signal_type = None
                signal_strength = 0

                if pct >= 3 and vol_ratio >= 1.5:
                    signal_type = 'Breakout'
                    signal_strength = min(100, int(pct * 10 + vol_ratio * 10))
                elif pct >= 2 and mom5 >= 5:
                    signal_type = 'Momentum'
                    signal_strength = min(100, int(mom5 * 5 + pct * 5))
                elif rsi <= 30 and pct > 0:
                    signal_type = 'Oversold Bounce'
                    signal_strength = min(100, int((30 - rsi) * 3 + pct * 5))
                elif vol_ratio >= 2.5 and abs(pct) >= 1:
                    signal_type = 'Volume Spike'
                    signal_strength = min(100, int(vol_ratio * 15))
                elif pct >= 1.5 and rsi >= 50 and rsi <= 70:
                    signal_type = 'Trend Continuation'
                    signal_strength = min(100, int(pct * 8 + mom5 * 3))

                if signal_type:
                    return {
                        'symbol': sym, 'price': price, 'changePct': pct,
                        'mom5d': mom5, 'rsi': rsi, 'volRatio': vol_ratio,
                        'signalType': signal_type, 'strength': signal_strength,
                        'up': pct >= 0,
                    }
            except Exception as e:
                pass
            return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            futures = {ex.submit(scan_one, sym): sym for sym in symbols}
            for future in concurrent.futures.as_completed(futures, timeout=50):
                result = future.result()
                if result:
                    signals.append(result)

        # Sort by signal strength
        signals.sort(key=lambda x: x['strength'], reverse=True)

        # Group by signal type
        by_type = defaultdict(list)
        for s in signals:
            by_type[s['signalType']].append(s)

        # Market regime based on VIX
        regime = 'normal'
        if vix_val:
            if vix_val >= 30:   regime = 'high_fear'
            elif vix_val >= 20: regime = 'elevated'
            elif vix_val <= 12: regime = 'complacent'

        return {
            'signals': signals[:30],  # top 30
            'byType': {k: v[:5] for k, v in by_type.items()},
            'totalScanned': len(symbols),
            'signalsFound': len(signals),
            'vix': vix_val,
            'marketRegime': regime,
            'scannedAt': datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'),
        }


# ─────────────────────────────────────────────────────────────────────────────
# Agent registry — import this in server.py
# ─────────────────────────────────────────────────────────────────────────────
def create_and_start_agents(news_api_key=''):
    agents = {
        'news':        NewsMonitorAgent(news_api_key),
        'commodities': CommoditiesAgent(),
        'scanner':     MarketScannerAgent(),
    }
    # Stagger starts so they don't all hit APIs simultaneously
    agents['news'].start(delay=15)
    agents['commodities'].start(delay=30)
    agents['scanner'].start(delay=60)
    return agents
