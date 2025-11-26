import numpy as np
from collections import defaultdict
import time
from typing import Optional, Dict, List, Tuple
from .base import BaseStrategy, Signal, MarketSnapshot
import logging

logger = logging.getLogger("strategy.triangular")

class TriangularArbitrageStrategy(BaseStrategy):
    """
    Implements Bellman-Ford algorithm to find negative cycles in currency graph.
    
    Graph Construction:
    - Nodes: Currencies (e.g., USDT, BTC, ETH)
    - Edges: Exchange rates
    - Weights: -log(rate)
    
    A negative cycle in this graph corresponds to a sequence of trades where
    the product of exchange rates is > 1 (profitable).
    """
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        # Graph: {source_currency: {target_currency: -log(rate)}}
        self.graph: Dict[str, Dict[str, float]] = defaultdict(dict)
        self.min_profit_pct = config.get('min_profit_pct', 0.1)
        self.max_hops = config.get('max_hops', 3)
        self.last_detection_time = 0
        self.detection_interval = config.get('detection_interval', 1.0) # Seconds

    async def on_market_data(self, snapshot: MarketSnapshot) -> Optional[Signal]:
        """
        Updates the graph with the latest market snapshot and checks for arbitrage.
        """
        # 1. Parse Symbol (e.g. "BTC/USDT" or "ETH-BTC")
        try:
            if '/' in snapshot.symbol:
                base, quote = snapshot.symbol.split('/')
            elif '-' in snapshot.symbol:
                base, quote = snapshot.symbol.split('-')
            else:
                # Skip symbols we can't parse easily
                return None
        except ValueError:
            return None

        price = snapshot.last
        if price is None or price <= 0:
            return None

        # 2. Update Graph Weights
        # Direct: Base -> Quote (Sell Base, Buy Quote)
        # Rate = Price. Weight = -log(Price)
        # Note: Actually, if we have BTC/USDT = 50000
        # 1 BTC -> 50000 USDT. Rate = 50000.
        # 1 USDT -> 1/50000 BTC. Rate = 1/50000.
        
        # Weight(u, v) = -log(rate_u_v)
        self.graph[base][quote] = -np.log(price)
        self.graph[quote][base] = np.log(price) # -log(1/price) = log(price)

        # 3. Run Detection Periodically
        now = time.time()
        if now - self.last_detection_time > self.detection_interval:
            self.last_detection_time = now
            return self._find_arbitrage_opportunity()
            
        return None

    def _find_arbitrage_opportunity(self) -> Optional[Signal]:
        """
        Runs Bellman-Ford algorithm to detect negative cycles.
        """
        # We only care about cycles reachable from stablecoins usually, 
        # but Bellman-Ford can start anywhere. 
        # For efficiency, we might limit nodes, but let's iterate all sources 
        # or use a dummy source connected to all nodes.
        
        # Simplified BF for finding ANY negative cycle
        # Distance to source = 0
        # Relax edges |V|-1 times
        
        nodes = list(self.graph.keys())
        if not nodes:
            return None
            
        # Pick a source (e.g. USDT if available, else first node)
        source = next((n for n in nodes if 'USDT' in n), nodes[0])
        
        dist = {n: float('inf') for n in nodes}
        predecessor = {n: None for n in nodes}
        dist[source] = 0
        
        # Relaxation
        for _ in range(len(nodes) - 1):
            changed = False
            for u in self.graph:
                if dist[u] == float('inf'): 
                    continue
                for v, weight in self.graph[u].items():
                    if dist[u] + weight < dist[v] - 1e-9: # Tolerance
                        dist[v] = dist[u] + weight
                        predecessor[v] = u
                        changed = True
            if not changed:
                break
                
        # Check for negative cycle
        for u in self.graph:
            if dist[u] == float('inf'):
                continue
            for v, weight in self.graph[u].items():
                if dist[u] + weight < dist[v] - 1e-9:
                    # Negative cycle found!
                    return self._reconstruct_path(v, predecessor, u)
                    
        return None

    def _reconstruct_path(self, start_node: str, predecessor: Dict, last_u: str) -> Optional[Signal]:
        # Trace back to find the cycle
        path = []
        curr = last_u
        
        # Go back N steps to ensure we are in the cycle
        for _ in range(len(predecessor)):
            curr = predecessor[curr]
            if curr is None: return None # Should not happen if cycle exists
            
        # Now trace the cycle
        cycle_path = [curr]
        while True:
            curr = predecessor[curr]
            if curr == cycle_path[0]:
                break
            cycle_path.append(curr)
            if len(cycle_path) > len(predecessor): # Safety break
                return None
        
        cycle_path.reverse() # Correct order
        cycle_path.append(cycle_path[0]) # Close the loop
        
        # Calculate Profit
        log_profit = 0.0
        details = []
        for i in range(len(cycle_path) - 1):
            u, v = cycle_path[i], cycle_path[i+1]
            w = self.graph[u][v]
            log_profit += -w # Sum of log(rates)
            details.append(f"{u}->{v}")
            
        profit_pct = (np.exp(log_profit) - 1) * 100
        
        if profit_pct > self.min_profit_pct:
            path_str = " -> ".join(details)
            return Signal(
                strategy_name="TriangularArb",
                timestamp=time.time(),
                asset=cycle_path[0], # Start asset
                action="EXECUTE_CYCLE",
                roi_estimate=profit_pct,
                meta={
                    "path": path_str,
                    "currencies": cycle_path,
                    "log_profit": log_profit
                }
            )
            
        return None


