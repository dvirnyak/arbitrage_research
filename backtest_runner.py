import asyncio
import pandas as pd
import glob
import os
from arbitrage_system.strategies.cash_and_carry import CashAndCarryStrategy
from arbitrage_system.strategies.calendar_spread import CalendarSpreadStrategy
from arbitrage_system.strategies.inter_exchange import InterExchangeStrategy
from arbitrage_system.ingestion.base import MarketSnapshot

DATA_DIR = "data/historical"

async def run_backtest():
    # Load Data
    files = glob.glob(f"{DATA_DIR}/*.parquet")
    print(f"Found {len(files)} data files.")
    
    # Initialize Strategies
    strategies = [
        CashAndCarryStrategy({'min_spread_pct': 0.5}),
        CalendarSpreadStrategy({'min_spread_pct': 1.0}),
        # InterExchange requires multiple exchange data, currently we mostly have Binance
        # We can test it if we mock 'Binance' vs 'BinanceUS' or similar, or if we have diverse data
        InterExchangeStrategy({'min_spread_pct': 0.2})
    ]
    
    # Preload all data into memory (efficient for this scale)
    all_data = []
    for f in files:
        try:
            df = pd.read_parquet(f)
            # Extract metadata from filename
            # e.g. binance_BTC_USDT.parquet
            filename = os.path.basename(f).replace('.parquet', '')
            parts = filename.split('_')
            exchange = parts[0]
            # Reconstruct symbol (rough approx)
            if len(parts) > 2:
                symbol = f"{parts[1]}/{parts[2]}"
                if len(parts) > 3: # Future
                    symbol += f":{parts[3]}"
            else:
                symbol = parts[1]
                
            for _, row in df.iterrows():
                all_data.append(MarketSnapshot(
                    timestamp=row['timestamp'].timestamp(),
                    exchange=exchange,
                    symbol=symbol,
                    bid=row['close'], # Approx using Close as Bid/Ask
                    ask=row['close'],
                    bid_vol=row['volume'],
                    ask_vol=row['volume'],
                    last=row['close']
                ))
        except Exception as e:
            print(f"Error loading {f}: {e}")

    # Sort by time to replay correctly
    print("Sorting data...")
    all_data.sort(key=lambda x: x.timestamp)
    print(f"Starting replay of {len(all_data)} ticks...")
    
    signals = []
    for tick in all_data:
        for strategy in strategies:
            sig = await strategy.on_market_data(tick)
            if sig:
                signals.append(sig)
                
    print(f"Backtest Complete. Generated {len(signals)} signals.")
    
    # Save Results
    if signals:
        res = pd.DataFrame([s.__dict__ for s in signals])
        os.makedirs("results", exist_ok=True)
        res.to_csv("results/backtest_results.csv")
        print("Results saved to results/backtest_results.csv")
        print(res['strategy_name'].value_counts())

if __name__ == "__main__":
    asyncio.run(run_backtest())


