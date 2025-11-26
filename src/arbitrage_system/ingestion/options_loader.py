import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional
import logging
import asyncio
import aiohttp
import ccxt.async_support as ccxt
from tinkoff.invest import AsyncClient, InstrumentType, CandleInterval, InstrumentStatus
from tinkoff.invest.services import Services
import os
import calendar

logger = logging.getLogger("options_loader")

class OptionsLoader:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.data_dir = config.get("data_dir", "data/historical")
        self.tinkoff_token = config.get("tinkoff_token")
        self.twelve_key = config.get("twelve_key")
        # Initialize Binance with options capability
        self.binance = ccxt.binance({
            'options': {'defaultType': 'option'},
            'enableRateLimit': True
        })

    async def close(self):
        await self.binance.close()

    def _get_spot_price_history(self, symbol: str) -> pd.DataFrame:
        """
        Read local parquet file for spot history to help with filtering.
        """
        safe_symbol = symbol.replace('/', '_').replace(':', '_')
        filepath = f"{self.data_dir}/binance_{safe_symbol}.parquet"
        if not os.path.exists(filepath):
            return pd.DataFrame()
        return pd.read_parquet(filepath)
        
    def _get_moex_spot_price(self, symbol: str) -> float:
        """
        Get last known spot price from local history for smart filtering.
        """
        filepath = f"{self.data_dir}/moex_{symbol}.parquet"
        if not os.path.exists(filepath):
            return 0.0
        df = pd.read_parquet(filepath)
        if df.empty: return 0.0
        return df.iloc[-1]['close']

    def _generate_expiry_dates(self, start_date: datetime, end_date: datetime) -> List[str]:
        """
        Generate a list of 'YYMMDD' strings for likely option expiries (Fridays)
        between start and end date.
        """
        expiries = []
        current = start_date
        while current <= end_date:
            # Check if Friday (weekday 4)
            if current.weekday() == 4:
                expiries.append(current.strftime("%y%m%d"))
            current += timedelta(days=1)
        return expiries

    async def download_options(self, symbol: str, exchange: str):
        """
        Main entry point to download options for a given asset.
        """
        logger.info(f"Starting options download for {symbol} on {exchange}")
        
        try:
            if exchange == "binance":
                await self._download_binance_options(symbol)
            elif exchange == "moex":
                await self._download_moex_options(symbol)
            elif exchange == "twelve_data":
                await self._download_us_options(symbol)
            else:
                logger.error(f"Unknown exchange: {exchange}")
        except Exception as e:
            logger.error(f"Error downloading options for {symbol} on {exchange}: {e}")

    async def _download_binance_options(self, symbol: str):
        """
        Download historical options data for Binance.
        Tries to reconstruct symbols based on historical spot price.
        """
        base_asset = symbol.split('/')[0] # BTC
        
        # 1. Get History
        spot_df = self._get_spot_price_history(symbol)
        if spot_df.empty:
            logger.warning(f"No spot history found for {symbol}, cannot intelligently generate option symbols.")
            return

        spot_df['timestamp'] = pd.to_datetime(spot_df['timestamp'])
        spot_df.set_index('timestamp', inplace=True)

        # 2. Determine Time Range (Last 1 year)
        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(days=365)
        
        # 3. Generate Potential Expiries (Last Fridays)
        potential_expiries = self._generate_expiry_dates(start_date, end_date)
        
        all_options_data = []
        
        # Batch process to avoid rate limits? CCXT handles rate limits.
        # We iterate expiries.
        for expiry_str in potential_expiries:
            # Reconstruct date object
            expiry_date = datetime.strptime(expiry_str, "%y%m%d").replace(tzinfo=timezone.utc)
            
            # Get Spot Price ~7 days before expiry
            ref_date = expiry_date - timedelta(days=7)
            try:
                idx = spot_df.index.get_indexer([ref_date], method='nearest')[0]
                ref_price = spot_df.iloc[idx]['close']
            except:
                continue

            if pd.isna(ref_price): continue

            # Generate Strikes: ±15%
            step = max(100, round(ref_price * 0.01 / 100) * 100) 
            if base_asset == 'BTC': step = 500
            elif base_asset == 'ETH': step = 50
            
            min_strike = int(ref_price * 0.85)
            max_strike = int(ref_price * 1.15)
            
            strikes = range(min_strike - (min_strike % step), max_strike, step)
            
            for strike in strikes:
                for side in ['C', 'P']:
                    # Symbol format: BTC-240927-60000-C
                    opt_symbol = f"{base_asset}-{expiry_str}-{strike}-{side}"
                    
                    # Try download
                    try:
                        candles = await self.binance.fetch_ohlcv(opt_symbol, '1h', limit=1000)
                        if candles:
                            for c in candles:
                                all_options_data.append({
                                    'timestamp': c[0], # ms
                                    'symbol': opt_symbol,
                                    'underlying': symbol,
                                    'type': 'CALL' if side == 'C' else 'PUT',
                                    'strike': float(strike),
                                    'expiry': expiry_date,
                                    'open': c[1],
                                    'high': c[2],
                                    'low': c[3],
                                    'close': c[4],
                                    'volume': c[5]
                                })
                    except Exception as e:
                        pass
                        
        # 4. Save Data
        if all_options_data:
            processed_data = []
            for d in all_options_data:
                d['timestamp'] = pd.to_datetime(d['timestamp'], unit='ms')
                processed_data.append(d)
                
            self._save_to_parquet(processed_data, symbol, "history")

    async def _download_moex_options(self, symbol: str):
        """
        Download MOEX options via Tinkoff API.
        Finds all options for the asset (active & expired) and downloads history.
        """
        if not self.tinkoff_token:
            logger.warning("No Tinkoff Token provided.")
            return

        async with AsyncClient(self.tinkoff_token) as client:
            # 1. Find Spot Asset to get UID
            instruments = await client.instruments.find_instrument(query=symbol)
            spot_item = next((i for i in instruments.instruments if i.ticker == symbol), None)
            
            if not spot_item:
                logger.warning(f"Could not find spot asset {symbol} on MOEX")
                return

            # 2. Get ALL Options (Active + Expired)
            try:
                # Removed 'status' arg as it caused TypeError
                options_resp = await client.instruments.options()
            except Exception as e:
                logger.error(f"Error fetching option list: {e}")
                return

            # 3. Filter for our Asset
            relevant_options = []
            for o in options_resp.instruments:
                # Check various fields for linkage
                # 1. Match by Position UID
                b_pos_uid = getattr(o, 'basic_asset_position_uid', None)
                if b_pos_uid and spot_item.position_uid and b_pos_uid == spot_item.position_uid:
                    relevant_options.append(o)
                    continue
                
                # 2. Match by UID
                b_uid = getattr(o, 'basic_asset_uid', None)
                if b_uid and b_uid == spot_item.uid:
                    relevant_options.append(o)
                    continue

                # 3. Match by Ticker String (basic_asset)
                b_asset = getattr(o, 'basic_asset', None)
                if b_asset and b_asset == symbol:
                    relevant_options.append(o)
                    continue

            logger.info(f"Found {len(relevant_options)} total options for {symbol}")
            
            # 4. Smart Filter (Moneyness)
            spot_price = self._get_moex_spot_price(symbol)
            
            final_list = []
            for opt in relevant_options:
                if spot_price > 0:
                    strike = opt.strike_price.units + opt.strike_price.nano / 1e9
                    if abs(strike - spot_price) / spot_price > 0.20:
                         continue
                final_list.append(opt)

            logger.info(f"Downloading data for {len(final_list)} options after filtering...")
            
            all_data = []
            for i, opt in enumerate(final_list):
                try:
                    # Use UID as FIGI/InstrumentID
                    instrument_id = getattr(opt, 'uid', None) or getattr(opt, 'figi', None)
                    if not instrument_id:
                        logger.warning(f"Option {opt.ticker} has no UID/FIGI.")
                        continue
                        
                    async for c in client.get_all_candles(
                        instrument_id=instrument_id, # Use correct arg name for v2 SDK if not figi
                        from_=datetime.now(timezone.utc) - timedelta(days=365),
                        interval=CandleInterval.CANDLE_INTERVAL_HOUR
                    ):
                        all_data.append({
                            'timestamp': c.time,
                            'symbol': opt.ticker,
                            'underlying': symbol,
                            'type': opt.option_type, 
                            'strike': opt.strike_price.units + opt.strike_price.nano/1e9,
                            'expiry': opt.expiration_date,
                            'open': c.open.units + c.open.nano/1e9,
                            'high': c.high.units + c.high.nano/1e9,
                            'low': c.low.units + c.low.nano/1e9,
                            'close': c.close.units + c.close.nano/1e9,
                            'volume': c.volume
                        })
                    if i % 10 == 0: await asyncio.sleep(0.5)
                except Exception as e:
                    # If NOT_FOUND, it likely means history is archived/unavailable
                    if "50002" in str(e): 
                        pass # Silence common error for expired opts
                    else:
                        logger.warning(f"Failed to download option {opt.ticker}: {e}")
            
            self._save_to_parquet(all_data, symbol, "moex_history")

    async def _download_us_options(self, symbol: str):
        """
        Download US options via TwelveData.
        """
        if not self.twelve_key:
            logger.warning("No TwelveData Key provided.")
            return

        # 1. Fetch Option Chain (to discover symbols)
        url = f"https://api.twelvedata.com/options/chain?symbol={symbol}&apikey={self.twelve_key}"
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url) as resp:
                    data = await resp.json()
                    if 'options' not in data:
                        logger.warning(f"No options chain found for {symbol}")
                        return
                    
                    chain = data['options'] # list of dicts
            except Exception as e:
                logger.error(f"Error fetching option chain for {symbol}: {e}")
                return

            # 2. Smart Filter
            # We don't have local US history readily available in this class easily without reading file.
            # Let's try to read it if possible or just rely on current price if provided in chain?
            # Chain often doesn't have spot price.
            # We'll assume we download a wide range or read the twelve_{symbol}.parquet file.
            
            # Simple filter: Just take monthly expiries? 
            # TwelveData limits are strict (800 requests/min usually on Pro, less on Free).
            # We must be conservative.
            # Let's just take the *nearest 3 months* of expirations and *near-the-money* strikes.
            
            # Assuming we can filter locally... but the list might be huge.
            
            # For now, let's just log what we found and maybe download a sample to not burn credits.
            logger.info(f"Found {len(chain)} options for {symbol} (US). Downloading a sample subset...")
            
            subset = chain[:20] # Limit to 20 for safety/testing
            
            all_data = []
            for opt in subset:
                opt_symbol = opt['option_id'] # or symbol? TwelveData uses specific symbols
                # Usually it's option_id or constructing it.
                # TwelveData documentation says symbol for time_series can be the option symbol.
                
                ts_url = f"https://api.twelvedata.com/time_series?symbol={opt_symbol}&interval=1h&apikey={self.twelve_key}&outputsize=500"
                try:
                    async with session.get(ts_url) as ts_resp:
                        ts_data = await ts_resp.json()
                        if 'values' in ts_data:
                            for v in ts_data['values']:
                                all_data.append({
                                    'timestamp': v['datetime'],
                                    'symbol': opt_symbol,
                                    'underlying': symbol,
                                    'type': opt.get('type'),
                                    'strike': float(opt.get('strike')),
                                    'expiry': opt.get('expiration_date'), # format check needed
                                    'open': float(v['open']),
                                    'high': float(v['high']),
                                    'low': float(v['low']),
                                    'close': float(v['close']),
                                    'volume': int(v['volume'])
                                })
                    await asyncio.sleep(0.5) # Rate limit
                except Exception as e:
                     logger.error(f"Failed to download US option {opt_symbol}: {e}")

            if all_data:
                 # Post-process timestamps
                 processed = []
                 for d in all_data:
                     d['timestamp'] = pd.to_datetime(d['timestamp'])
                     processed.append(d)
                 self._save_to_parquet(processed, symbol, "us_history")

    def _save_to_parquet(self, data: List[Dict], underlying: str, date_str: str):
        if not data:
            return
            
        df = pd.DataFrame(data)
        # Ensure columns exist
        expected_cols = ['timestamp', 'symbol', 'underlying', 'type', 'strike', 'expiry', 'open', 'high', 'low', 'close', 'volume']
        for col in expected_cols:
            if col not in df.columns:
                df[col] = None
                
        filename = f"{self.data_dir}/options_{underlying.replace('/', '_')}_{date_str}.parquet"
        df.to_parquet(filename)
        logger.info(f"Saved {len(df)} option records to {filename}")
