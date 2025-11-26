from typing import List, Dict, Any
import aiohttp
import time
from .base import DataSource, MarketSnapshot

class TwelveDataClient(DataSource):
    def __init__(self, credentials: Dict[str, Any]):
        super().__init__("twelve_data", credentials)
        self.api_key = credentials.get('key')
        self.base_url = "https://api.twelvedata.com"

    async def connect(self):
        pass # REST API, no connection state

    async def close(self):
        pass

    async def fetch_ticker(self, symbol: str) -> MarketSnapshot:
        url = f"{self.base_url}/quote?symbol={symbol}&apikey={self.api_key}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                data = await response.json()
                
                if "code" in data and data["code"] != 200:
                    raise ValueError(f"TwelveData Error: {data.get('message')}")

                # Data structure: { symbol, open, high, low, close, volume, ... }
                # Note: 'quote' endpoint might not have bid/ask in free tier, using close/open as proxies
                # or real-time price endpoint if available.
                
                price = float(data.get('close', 0)) # Using last close as proxy if realtime not avail
                
                return MarketSnapshot(
                    timestamp=time.time(),
                    exchange="us_stock",
                    symbol=symbol,
                    bid=price * 0.999, # Mock spread if bid not available
                    ask=price * 1.001,
                    last=price
                )

    async def get_available_symbols(self) -> List[str]:
        return ["AAPL", "TSLA", "MSFT", "GOOGL"]

