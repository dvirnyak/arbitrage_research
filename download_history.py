import asyncio
import os
import pandas as pd
import ccxt.async_support as ccxt
import aiohttp
from datetime import datetime, timedelta, timezone
from tinkoff.invest import AsyncClient, CandleInterval, InstrumentType
from arbitrage_system.config import load_config
from arbitrage_system.utils.logger import setup_logger
from arbitrage_system.ingestion.options_loader import OptionsLoader

logger = setup_logger("downloader", "INFO")

DATA_DIR = "data/historical"
os.makedirs(DATA_DIR, exist_ok=True)

class DownloadStats:
    def __init__(self):
        self.success = 0
        self.failed = 0
        self.skipped = 0

# --- 1. CRYPTO (Binance) ---
async def download_crypto_all_liquid(exchange_id, options_loader: OptionsLoader = None, min_volume=1_000_000, days=365, stats=None):
    exchange = getattr(ccxt, exchange_id)()
    await exchange.load_markets()
    
    tickers = await exchange.fetch_tickers()
    
    # 1. USDT Pairs (Existing Logic)
    usdt_symbols = []
    for s, t in tickers.items():
        if "/USDT" in s and t['quoteVolume'] > min_volume:
            usdt_symbols.append(s)
    
    usdt_symbols.sort(key=lambda x: tickers[x]['quoteVolume'], reverse=True)
    top_usdt = usdt_symbols[:50]
    
    # 2. Cross Pairs (New Logic: BTC, ETH, BNB markets)
    cross_symbols = []
    target_quotes = ['/BTC', '/ETH', '/BNB']
    
    # Estimated prices for normalization (doesn't need to be perfect, just for ranking)
    price_map = {
        '/BTC': 95000,
        '/ETH': 3500,
        '/BNB': 600
    }
    
    candidates = []
    for s, t in tickers.items():
        for q in target_quotes:
            if s.endswith(q):
                # Approximate USD Volume
                usd_vol = t['quoteVolume'] * price_map.get(q, 0)
                if usd_vol > 500_000: # 500k USD volume
                    candidates.append((s, usd_vol))
                    
    # Sort by USD Volume
    candidates.sort(key=lambda x: x[1], reverse=True)
    
    top_cross = [x[0] for x in candidates[:30]]
    
    print(f"DEBUG: Selected Top Crosses: {top_cross}")
    
    # Combine targets: USDT Spot + USDT Futures + Cross Pairs
    all_targets = top_usdt + [f"{s}:USDT" for s in top_usdt] + top_cross
    
    logger.info(f"Starting Crypto Download: {len(all_targets)} pairs (Top 50 Spot + Futures + {len(top_cross)} Crosses)")
    
    limit = 1000
    since = exchange.milliseconds() - (days * 24 * 60 * 60 * 1000)
    
    for i, symbol in enumerate(all_targets):
        safe_symbol = symbol.replace('/', '_').replace(':', '_')
        filepath = f"{DATA_DIR}/{exchange_id}_{safe_symbol}.parquet"
        
        if not os.path.exists(filepath):
            logger.info(f"[{i+1}/{len(all_targets)}] Downloading {symbol}...")
            try:
                all_candles = []
                current_since = since
                while True:
                    candles = await exchange.fetch_ohlcv(symbol, '1h', since=current_since, limit=limit)
                    if not candles: break
                    all_candles.extend(candles)
                    current_since = candles[-1][0] + 3600000
                    if current_since > exchange.milliseconds(): break
                    await asyncio.sleep(0.05)

                if all_candles:
                    df = pd.DataFrame(all_candles, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                    df.to_parquet(filepath)
                    if stats: stats.success += 1
                else:
                    if stats: stats.failed += 1 # Empty is technically a failure to get data
            except Exception as e:
                logger.error(f"Failed {symbol}: {e}")
                if stats: stats.failed += 1
        else:
            if stats: stats.skipped += 1
        
        # Download Options for Top Assets
        if options_loader and symbol in ["BTC/USDT", "ETH/USDT", "SOL/USDT"]:
             await options_loader.download_options(symbol, "binance")
            
    await exchange.close()

# --- 2. MOEX (T-Bank) ---
async def download_moex_all_liquid(token, options_loader: OptionsLoader = None, days=365, stats=None):
    if not token: return

    # Verified FIGIs from TQBR (Main Board)
    liquid_tickers = {
        "SBER": "BBG004730N88", "GAZP": "BBG004730RP0", "LKOH": "BBG004731032",
        "ROSN": "BBG004731354", "NVTK": "BBG00475KKY8", "GMKN": "BBG004731489",
        "VTBR": "BBG004730ZJ9", "TATN": "BBG004RVFFC0", "SNGS": "BBG0047315D0",
        "MTSS": "BBG004S681W1", "ALRS": "BBG004S68B31", "CHMF": "BBG00475K6C3",
        "NLMK": "BBG004S681B4", "MAGN": "BBG004S68507", "MOEX": "BBG004730JJ5",
        "PLZL": "BBG000R607Y3", "PHOR": "BBG004S689R0", "RUAL": "BBG008F2T3T2",
        "YDEX": "TCS00A100K72" 
    }

    async with AsyncClient(token) as client:
        logger.info(f"Starting MOEX Download: {len(liquid_tickers)} tickers")
        
        for ticker, figi in liquid_tickers.items():
            filepath = f"{DATA_DIR}/moex_{ticker}.parquet"
            
            # Spot Download
            if not os.path.exists(filepath):
                logger.info(f"Downloading {ticker} (FIGI: {figi})...")
                try:
                    candles = []
                    async for c in client.get_all_candles(
                        figi=figi,
                        from_=datetime.now(timezone.utc) - timedelta(days=days),
                        interval=CandleInterval.CANDLE_INTERVAL_HOUR
                    ):
                        candles.append({
                            'timestamp': c.time,
                            'open': c.open.units + c.open.nano/1e9,
                            'close': c.close.units + c.close.nano/1e9,
                            'volume': c.volume
                        })
                    
                    if candles:
                        df = pd.DataFrame(candles)
                        df.to_parquet(filepath)
                        logger.info(f"Saved {len(df)} candles for {ticker}")
                        if stats: stats.success += 1
                    else:
                        logger.warning(f"No data for {ticker}")
                        if stats: stats.failed += 1
                except Exception as e:
                    logger.error(f"Failed {ticker}: {e}")
                    if stats: stats.failed += 1
            else:
                if stats: stats.skipped += 1
            
            # Options Download (Top Assets)
            if options_loader and ticker in ["SBER", "GAZP", "LKOH"]:
                 await options_loader.download_options(ticker, "moex")

# --- 3. US STOCKS (TwelveData) ---
async def download_us_all_liquid(api_key, options_loader: OptionsLoader = None, days=365, stats=None):
    if not api_key: return
    
    us_tickers = [
        "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "TSLA", "META", "BRK.B", "V", "JNJ",
        "WMT", "PG", "JPM", "MA", "UNH", "XOM", "HD", "AVGO", "CVX", "MRK",
        "KO", "LLY", "PEP", "ABBV", "BAC", "COST", "PFE", "TMO", "MCD", "CSCO",
        "CRM", "ACN", "ABT", "LIN", "DHR", "DIS", "ADBE", "TXN", "VZ", "PM",
        "NEE", "NKE", "NFLX", "BMY", "RTX", "UPS", "HON", "QCOM", "AMD", "INTC"
    ]
    
    logger.info(f"Starting US Download: {len(us_tickers)} tickers")
    
    async with aiohttp.ClientSession() as session:
        for i, ticker in enumerate(us_tickers):
            filepath = f"{DATA_DIR}/twelve_{ticker}.parquet"
            if not os.path.exists(filepath):
                logger.info(f"[{i+1}/{len(us_tickers)}] Downloading {ticker}...")
                # TwelveData API logic for pagination is complex for free tier.
                # Standard time_series gives 5000 points. 365 days * 24 ~ 8760 points.
                # We might need outputsize=5000 (max) and pagination if we want full year.
                # For simplicity, let's request max 5000 points which covers ~7 months of hourly.
                # To get full year, we'd need paginated calls.
                
                url = f"https://api.twelvedata.com/time_series?symbol={ticker}&interval=1h&apikey={api_key}&outputsize=5000&format=json"
                
                try:
                    async with session.get(url) as resp:
                        data = await resp.json()
                        if 'values' in data:
                            df = pd.DataFrame(data['values'])
                            df['timestamp'] = pd.to_datetime(df['datetime'])
                            df.to_parquet(filepath)
                            if stats: stats.success += 1
                        else:
                            if stats: stats.failed += 1
                except Exception as e:
                    logger.error(f"Failed {ticker}: {e}")
                    if stats: stats.failed += 1
                
                await asyncio.sleep(8.5) # Rate limit
            else:
                if stats: stats.skipped += 1
            
            # Options Download (Top Assets)
            if options_loader and ticker in ["AAPL", "TSLA", "NVDA"]:
                await options_loader.download_options(ticker, "twelve_data")

async def main():
    config = load_config("config/config.yaml")
    
    stats = DownloadStats()
    
    # Initialize Options Loader
    opt_config = {
        "data_dir": DATA_DIR,
        "tinkoff_token": config['exchanges']['moex'].get('token'),
        "twelve_key": config['exchanges']['us_stock'].get('key')
    }
    loader = OptionsLoader(opt_config)
    
    print("Starting Download Process (Last 365 Days)...")
    
    try:
        # Prioritize MOEX since it failed last time
        await download_moex_all_liquid(config['exchanges']['moex']['token'], options_loader=loader, days=365, stats=stats)
        await download_crypto_all_liquid('binance', options_loader=loader, days=365, stats=stats)
        await download_us_all_liquid(config['exchanges']['us_stock']['key'], options_loader=loader, days=365, stats=stats)
    finally:
        await loader.close()
        
    print("-" * 30)
    print("Download Summary:")
    print(f"Success: {stats.success}")
    print(f"Failed:  {stats.failed}")
    print(f"Skipped: {stats.skipped} (Already Existed)")
    print("-" * 30)

if __name__ == "__main__":
    asyncio.run(main())
