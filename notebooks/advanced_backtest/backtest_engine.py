import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Optional
import logging

logger = logging.getLogger("RealisticBacktest")

@dataclass
class Position:
    symbol: str
    side: str  # "LONG" or "SHORT" (For C&C: "HEDGED" usually implies Long Spot + Short Perp)
    quantity: float
    entry_price: float
    timestamp: float
    leverage: float = 1.0
    
    @property
    def value(self):
        return self.quantity * self.entry_price

@dataclass
class Trade:
    timestamp: float
    symbol: str
    side: str
    price: float
    quantity: float
    fee: float
    type: str # ENTRY or EXIT

class PortfolioManager:
    def __init__(self, initial_capital: float = 10000.0, maker_fee: float = 0.0002, taker_fee: float = 0.0004):
        self.initial_capital = initial_capital
        self.usdt_balance = initial_capital
        self.positions: Dict[str, Position] = {}
        self.trades: List[Trade] = []
        self.equity_curve = []
        self.maker_fee = maker_fee
        self.taker_fee = taker_fee
        
        # Risk Parameters
        self.max_position_size_pct = 0.2  # Max 20% of equity per trade
        self.margin_buffer = 0.1 # Keep 10% free for funding/margin calls

    def get_equity(self, current_prices: Dict[str, float]) -> float:
        """Calculate Total Equity = Cash + Unrealized PnL of Positions"""
        equity = self.usdt_balance
        for symbol, pos in self.positions.items():
            current_price = current_prices.get(symbol, pos.entry_price)
            
            # Simplified C&C Logic:
            # Position is "HEDGED_C&C": Long Spot + Short Future
            # PnL comes from the SPREAD narrowing.
            # But here we track legs individually or as a synthetic pair?
            # Let's track the synthetic spread position.
            # Entry Spread % = (EntryFut - EntrySpot)/EntrySpot
            # Current Spread % = (CurrFut - CurrSpot)/CurrSpot
            # Profit = Entry Spread - Current Spread (approx)
            
            # To be more precise for the engine, we should probably simulate the legs.
            # But to keep it simple for C&C specific backtest:
            # We assume we hold a synthetic "Spread Asset".
            pass
            
        return equity

    def check_capital(self, cost: float) -> bool:
        return self.usdt_balance >= cost * (1 + self.margin_buffer)

    def execute_trade(self, timestamp: float, symbol: str, side: str, price: float, quantity: float, is_maker: bool = False):
        fee_rate = self.maker_fee if is_maker else self.taker_fee
        cost = price * quantity
        fee = cost * fee_rate
        
        if side == "BUY":
            if self.usdt_balance < cost + fee:
                return False # NSF
            self.usdt_balance -= (cost + fee)
        elif side == "SELL":
            self.usdt_balance += (cost - fee)
            
        self.trades.append(Trade(timestamp, symbol, side, price, quantity, fee, "EXECUTION"))
        return True

class BacktestEngine:
    def __init__(self, initial_capital=10000.0):
        self.portfolio = PortfolioManager(initial_capital)
        self.history = []
        
    def run_event_loop(self, market_data_feed, strategy):
        """
        market_data_feed: Iterator yielding (timestamp, {symbol: MarketSnapshot})
        strategy: Object with on_bar(timestamp, snapshots, portfolio)
        """
        print("Starting realistic backtest loop...")
        
        for timestamp, snapshots in market_data_feed:
            # 1. Update Portfolio Equity (Mark to Market)
            # This would check for liquidations etc.
            
            # 2. Get Strategy Signals
            signal = strategy.on_bar(timestamp, snapshots, self.portfolio)
            
            # 3. Execution Logic (Latency simulation)
            # In a real engine, we'd queue the order and execute it on the NEXT tick.
            # Here, we can simulate slippage by penalizing the price.
            
            if signal:
                self._execute_signal(signal, snapshots)
                
            # Record State
            self.history.append({
                'timestamp': timestamp,
                'equity': self.portfolio.usdt_balance, # Simplified
                'positions_count': len(self.portfolio.positions)
            })
            
    def _execute_signal(self, signal, snapshots):
        # Implement realistic execution
        # Check liquidity constraints
        pass

    def get_metrics(self):
        df = pd.DataFrame(self.history)
        if df.empty: return {}
        
        df['returns'] = df['equity'].pct_change().fillna(0)
        
        total_return = (df['equity'].iloc[-1] - df['equity'].iloc[0]) / df['equity'].iloc[0]
        sharpe = df['returns'].mean() / df['returns'].std() * np.sqrt(365*24*60) if df['returns'].std() != 0 else 0
        max_drawdown = (df['equity'] / df['equity'].cummax() - 1).min()
        
        return {
            "Total Return": total_return,
            "Sharpe Ratio": sharpe,
            "Max Drawdown": max_drawdown,
            "Final Equity": df['equity'].iloc[-1]
        }



