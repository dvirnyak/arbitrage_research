import ccxt.async_support as ccxt
from typing import List, Dict, Any
import logging

logger = logging.getLogger("universe_scanner")

class UniverseScanner:
    def __init__(self, exchange_id: str = 'binance', min_volume_usdt: float = 1_000_000):
        self.exchange_id = exchange_id
        self.min_volume = min_volume_usdt
        self.exchange = getattr(ccxt, exchange_id)()

    async def get_liquid_pairs(self) -> List[str]:
        """
        Scan the exchange for pairs meeting the volume criteria.
        """
        try:
            await self.exchange.load_markets()
            tickers = await self.exchange.fetch_tickers()
            
            liquid_assets = []
            for symbol, ticker in tickers.items():
                # Filter 1: Must be Spot (no futures in this specific list, unless intended)
                if ":" in symbol: continue 
                
                # Filter 2: Quote Volume Check
                # Different exchanges use different keys, safe get
                quote_vol = ticker.get('quoteVolume')
                
                # Some markets might be None
                if quote_vol and quote_vol > self.min_volume:
                    liquid_assets.append(symbol)
            
            logger.info(f"Found {len(liquid_assets)} liquid pairs on {self.exchange_id}")
            return liquid_assets
            
        except Exception as e:
            logger.error(f"Error scanning universe: {e}")
            return []
        finally:
            await self.exchange.close()
