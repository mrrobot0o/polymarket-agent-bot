"""
Polymarket API Connector
"""
import aiohttp
import json
from typing import Optional, List, Dict, Any
from loguru import logger
from config import GAMMA_API_URL, CLOB_API_URL


class PolymarketClient:
    """Client for interacting with Polymarket APIs"""
    
    def __init__(self):
        self.gamma_url = GAMMA_API_URL
        self.clob_url = CLOB_API_URL
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def get_markets(
        self, 
        limit: int = 10, 
        offset: int = 0,
        active: bool = True,
        sort_by: str = "volume"
    ) -> List[Dict[str, Any]]:
        """Get list of markets from Gamma API"""
        if not self.session:
            self.session = aiohttp.ClientSession()
        
        params = {
            "limit": limit,
            "offset": offset,
            "active": str(active).lower(),
            "closed": "false"
        }
        
        try:
            async with self.session.get(
                f"{self.gamma_url}/markets",
                params=params
            ) as response:
                if response.status == 200:
                    markets = await response.json()
                    
                    # Sort by volume if requested
                    if sort_by == "volume":
                        markets.sort(
                            key=lambda x: float(x.get("volume", "0").replace("$", "").replace(",", "") or 0),
                            reverse=True
                        )
                    
                    return markets
                else:
                    logger.error(f"Failed to get markets: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error fetching markets: {e}")
            return []
    
    async def get_market(self, condition_id: str) -> Optional[Dict[str, Any]]:
        """Get specific market by condition ID or slug"""
        if not self.session:
            self.session = aiohttp.ClientSession()
        
        try:
            # Try by condition ID first
            async with self.session.get(
                f"{self.gamma_url}/markets/{condition_id}"
            ) as response:
                if response.status == 200:
                    return await response.json()
            
            # Try searching if direct lookup fails
            async with self.session.get(
                f"{self.gamma_url}/markets",
                params={"slug": condition_id}
            ) as response:
                if response.status == 200:
                    markets = await response.json()
                    if markets:
                        return markets[0]
            
            # Try partial match
            markets = await self.get_markets(limit=50)
            for m in markets:
                mid = m.get("conditionId") or m.get("id", "")
                if condition_id.lower() in mid.lower():
                    return m
                if condition_id.lower() in m.get("question", "").lower():
                    return m
            
            logger.error(f"Market not found: {condition_id}")
            return None
        except Exception as e:
            logger.error(f"Error fetching market {condition_id}: {e}")
            return None
    
    async def get_events(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get list of events"""
        if not self.session:
            self.session = aiohttp.ClientSession()
        
        try:
            async with self.session.get(
                f"{self.gamma_url}/events",
                params={"limit": limit, "active": "true"}
            ) as response:
                if response.status == 200:
                    return await response.json()
                return []
        except Exception as e:
            logger.error(f"Error fetching events: {e}")
            return []
    
    async def search_markets(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search markets by query"""
        markets = await self.get_markets(limit=50)
        query_lower = query.lower()
        
        results = [
            m for m in markets
            if query_lower in m.get("question", "").lower()
            or query_lower in m.get("description", "").lower()
        ]
        
        return results[:limit]
    
    def format_market(self, market: Dict[str, Any]) -> str:
        """Format market data for display"""
        question = market.get("question", "N/A")
        volume = market.get("volume", "N/A")
        outcomes = market.get("outcomes", [])
        
        text = f"📊 **{question}**\n\n"
        text += f"💰 Volume: {volume}\n"
        
        if outcomes:
            text += "\n📈 Outcomes:\n"
            for i, outcome in enumerate(outcomes):
                name = outcome.get("outcome", f"Option {i+1}")
                price = outcome.get("price", "N/A")
                text += f"  • {name}: {price}\n"
        
        condition_id = market.get("conditionId", market.get("id", "N/A"))
        text += f"\n🆔 ID: `{condition_id}`"
        
        return text
