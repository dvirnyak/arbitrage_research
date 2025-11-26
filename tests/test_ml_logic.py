import pandas as pd
import numpy as np
import os
from sklearn.preprocessing import MinMaxScaler
import unittest

class TestMLPipeline(unittest.TestCase):
    def test_preprocessing_shapes(self):
        # Mock Spread Data (random walk)
        spread_data = np.cumsum(np.random.randn(1000))
        SEQ_LEN = 60
        
        # Preprocessing Logic
        raw_spread = spread_data.reshape(-1, 1)
        scaler = MinMaxScaler((0, 1))
        scaled = scaler.fit_transform(raw_spread)
        
        X, y = [], []
        for i in range(SEQ_LEN, len(scaled)):
            X.append(scaled[i-SEQ_LEN:i, 0])
            y.append(scaled[i, 0])
            
        X, y = np.array(X), np.array(y)
        X = X.reshape((X.shape[0], X.shape[1], 1))
        
        # Assertions
        expected_samples = 1000 - SEQ_LEN
        self.assertEqual(X.shape[0], expected_samples)
        self.assertEqual(y.shape[0], expected_samples)
        self.assertEqual(X.shape[1], SEQ_LEN) # Timesteps
        self.assertEqual(X.shape[2], 1) # Features
        
    def test_pnl_calculation_logic(self):
        # Mock Predictions and Actuals
        # Scenario: Pred says UP, Actual goes UP -> Profit
        preds = np.array([105, 110, 100])
        curr_spread = np.array([100, 105, 110]) # Previous actuals effectively
        actuals = np.array([105, 108, 105]) # The outcome
        
        # Logic from notebook
        # Signal: 1 if Pred > Curr
        signal = np.where(preds > curr_spread, 1, -1) 
        # Expected: [1, 1, -1]
        
        # Spread Change: Actual - Curr
        spread_change = actuals - curr_spread
        # Expected: [105-100=5, 108-105=3, 105-110=-5]
        
        pnl = signal * spread_change
        # Expected: [1*5=5, 1*3=3, -1*-5=5] -> Total 13
        
        np.testing.assert_array_equal(signal, [1, 1, -1])
        np.testing.assert_array_equal(pnl, [5, 3, 5])
        
if __name__ == '__main__':
    unittest.main()

