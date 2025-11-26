# Arbitrage Research Project

## Overview
This project implements and analyzes various arbitrage strategies in financial markets, primarily focusing on **Crypto (Spot-Futures & Triangular)** due to the availability of high-fidelity Spot and Perpetual Futures data. It also explores **Statistical Arbitrage** using Machine Learning (LSTM) for Crypto, US Stocks, and MOEX assets.

## Project Structure

### 1. Notebooks (Analysis & Research)

#### Classic Arbitrage Strategies (Structural)
These strategies exploit hard mathematical relationships or market structure inefficiencies.
- **`Analysis_Strategy_CashAndCarry.ipynb`**: **(Crypto Only)** Analyzes "Basis Trading" (Long Spot, Short Future). Exploits positive funding rates and spread convergence (Contango).
- **`Analysis_Strategy_ReverseCashAndCarry.ipynb`**: **(Crypto Only)** The inverse strategy (Short Spot, Long Future). Exploits Backwardation periods.
- **`Analysis_Strategy_Triangular.ipynb`**: **(Crypto)** Analyzes cross-currency pricing loops (e.g., USDT -> BTC -> ETH -> USDT) using graph theory (Bellman-Ford logic).

#### Statistical Arbitrage & Machine Learning
These strategies rely on historical correlations and predictive modeling rather than risk-free structural convergence.
- **`Analysis_Model_ML_Prediction.ipynb`**: The main ML pipeline. Uses **LSTM (Long Short-Term Memory)** neural networks to predict spread movements.
  - **Crypto**: Spot vs Perpetual Futures (Mean Reversion).
  - **US Stocks & MOEX**: Pairs Trading based on high correlation (>0.6).

### 2. Source Code (`src/`)
- **`strategies/`**: Implementation of the trading logic.
- **`ingestion/`**: Connectors for data processing.
- **`analysis/ml/`**: Helper classes for the ML models.

### 3. Data (`data/historical/`)
- **Crypto**: Contains matched **Spot** and **Perpetual Futures** data (e.g., `BTC_USDT` and `BTC_USDT_USDT`) allowing for precise funding/spread analysis.
- **US Stocks & MOEX**: Contains daily close data. Used primarily for statistical arbitrage (correlation) as futures data is not available in this dataset.

## Key Findings
1. **Crypto Cash & Carry**: Proven to be the most consistent strategy. The "Funding Rate" mechanism forces price convergence, creating a structural edge in Bull markets.
2. **Triangular Arbitrage**: Theoretical opportunities exist (e.g., 1-3% ROI loops), but realized profit is heavily dependent on execution speed and fee tiers. Historical snapshots show opportunities vanish quickly.
3. **ML Statistical Arb**: 
   - **Crypto**: High accuracy due to the mean-reverting nature of Spot-Perp spreads.
   - **Stocks**: Higher risk. Requires strict filtering for pairs with correlation > 0.8 to be effective.

## Usage
1. Install dependencies: `pip install -r Project/requirements.txt`
2. Run the notebooks in `Project/notebooks/` to reproduce the analysis.
