import asyncio
import pandas as pd
from tinkoff.invest import AsyncClient, InstrumentStatus
from arbitrage_system.config import load_config

async def fetch_tqbr_figis():
    config = load_config("config/config.yaml")
    token = config['exchanges']['moex']['token']
    
    async with AsyncClient(token) as client:
        print("Fetching all shares...")
        shares = await client.instruments.shares(instrument_status=InstrumentStatus.INSTRUMENT_STATUS_BASE)
        
        tqbr_shares = []
        for share in shares.instruments:
            if share.class_code == 'TQBR' and share.api_trade_available_flag:
                tqbr_shares.append({
                    'ticker': share.ticker,
                    'figi': share.figi,
                    'name': share.name
                })
        
        print(f"Found {len(tqbr_shares)} TQBR shares.")
        
        # Sort by something? We don't have volume here, but we can prioritize known liquid ones
        # Or just save them all to a CSV for reference
        df = pd.DataFrame(tqbr_shares)
        df.to_csv("data/moex_figi_map.csv", index=False)
        print("Saved to data/moex_figi_map.csv")
        
        # Print top liquid ones if present
        targets = ["SBER", "GAZP", "LKOH", "YNDX", "ROSN", "NVTK", "GMKN", "VTBR", "TATN", "SNGS", "MTSS", "ALRS", "CHMF", "NLMK", "MAGN", "MOEX", "PLZL", "POLY", "PHOR", "RUAL"]
        
        print("\n--- TARGET LIST FIGIS ---")
        for t in targets:
            match = next((x for x in tqbr_shares if x['ticker'] == t), None)
            if match:
                print(f'"{t}": "{match["figi"]}",')
            else:
                print(f'"{t}": "NOT_FOUND",')

if __name__ == "__main__":
    asyncio.run(fetch_tqbr_figis())

