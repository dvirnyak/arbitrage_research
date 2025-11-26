import unittest
import pandas as pd
import numpy as np
import glob
import os
from datetime import datetime, timedelta

# Mock Data Directory for Testing
TEST_DATA_DIR = "tests/mock_data/historical"

class TestPairFinding(unittest.TestCase):
    def setUp(self):
        # Create mock data directory structure
        os.makedirs(TEST_DATA_DIR, exist_ok=True)
        
        # Create mock Crypto files
        self.create_mock_parquet("binance_BTC_USDT.parquet", 100)
        self.create_mock_parquet("binance_BTC_USDT_USDT.parquet", 100)
        self.create_mock_parquet("binance_ETH_USDT.parquet", 100) # No Perp match
        
        # Create mock Stock files (Correlated)
        self.create_mock_parquet("twelve_AAPL.parquet", 100, trend=1)
        self.create_mock_parquet("twelve_MSFT.parquet", 100, trend=1) # Correlated
        self.create_mock_parquet("twelve_TSLA.parquet", 100, trend=-1) # Inverse
        
        # Create mock MOEX files
        self.create_mock_parquet("moex_GAZP.parquet", 100, trend=1)
        self.create_mock_parquet("moex_LKOH.parquet", 100, trend=1) # Correlated

    def create_mock_parquet(self, filename, rows, trend=0):
        dates = pd.date_range(start="2024-01-01", periods=rows, freq="D")
        if trend == 1:
            prices = np.linspace(100, 200, rows) + np.random.normal(0, 1, rows)
        elif trend == -1:
            prices = np.linspace(200, 100, rows) + np.random.normal(0, 1, rows)
        else:
            prices = np.random.normal(100, 10, rows)
            
        df = pd.DataFrame({'timestamp': dates, 'close': prices})
        df.to_parquet(os.path.join(TEST_DATA_DIR, filename))

    def test_crypto_pair_discovery(self):
        # Logic extracted from notebook
        spot_files = glob.glob(f"{TEST_DATA_DIR}/binance_*_USDT.parquet")
        pairs = []
        for sf in spot_files:
            symbol = os.path.basename(sf).replace("binance_", "").replace("_USDT.parquet", "")
            pf = f"{TEST_DATA_DIR}/binance_{symbol}_USDT_USDT.parquet"
            if os.path.exists(pf):
                pairs.append(symbol)
        
        self.assertIn("BTC", pairs)
        self.assertNotIn("ETH", pairs)
        
    def test_stat_arb_discovery(self):
        # Logic extracted from notebook
        prefix = "twelve_"
        files = glob.glob(f"{TEST_DATA_DIR}/{prefix}*.parquet")
        data_map = {}
        for f in files:
            sym = os.path.basename(f).replace(prefix, "").replace(".parquet", "")
            df = pd.read_parquet(f)
            data_map[sym] = df.set_index('timestamp')['close']
            
        combined = pd.DataFrame(data_map)
        corr = combined.corr()
        
        # Check AAPL-MSFT correlation
        score = corr.loc['AAPL', 'MSFT']
        self.assertGreater(score, 0.8, "AAPL and MSFT should be correlated in mock data")
        
        # Check finding pairs logic
        pairs = []
        cols = corr.columns
        for i in range(len(cols)):
            for j in range(i+1, len(cols)):
                if corr.iloc[i, j] > 0.6:
                    pairs.append((cols[i], cols[j]))
                    
        self.assertTrue(any(('AAPL' in p and 'MSFT' in p) for p in pairs))

    def tearDown(self):
        # Cleanup
        import shutil
        if os.path.exists("tests/mock_data"):
            shutil.rmtree("tests/mock_data")

if __name__ == '__main__':
    unittest.main()

