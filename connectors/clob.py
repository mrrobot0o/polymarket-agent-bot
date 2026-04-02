"""
Polymarket CLOB Trading Client
Handles order creation, signing, and execution
"""
import hashlib
import time
import json
from typing import Dict, Any, Optional, List
from decimal import Decimal
from eth_account import Account
from eth_account.messages import encode_defunct
import aiohttp
from loguru import logger

from config import (
    POLYGON_WALLET_PRIVATE_KEY,
    POLYMARKET_API_KEY,
    POLYMARKET_API_SECRET,
    POLYMARKET_CHAIN_ID,
    TRADING_ENABLED,
    MAX_TRADE_AMOUNT
)


class CLOBClient:
    """Client for Polymarket CLOB (Central Limit Order Book) trading"""
    
    API_URL = "https://clob.polymarket.com"
    
    def __init__(self):
        self.private_key = POLYGON_WALLET_PRIVATE_KEY
        self.api_key = POLYMARKET_API_KEY
        self.api_secret = POLYMARKET_API_SECRET
        self.chain_id = POLYMARKET_CHAIN_ID
        self.trading_enabled = TRADING_ENABLED
        self.max_trade = MAX_TRADE_AMOUNT
        
        if self.private_key:
            self.account = Account.from_key(self.private_key)
            self.address = self.account.address
        else:
            self.account = None
            self.address = None
    
    def is_configured(self) -> bool:
        """Check if trading is properly configured"""
        return all([
            self.private_key,
            self.api_key,
            self.trading_enabled
        ])
    
    async def get_api_headers(self) -> Dict[str, str]:
        """Generate API headers with authentication"""
        timestamp = str(int(time.time()))
        
        headers = {
            "Content-Type": "application/json",
            "POLY-ADDRESS": self.address or "",
            "POLY-TIMESTAMP": timestamp,
            "POLY-NONCE": timestamp,
        }
        
        if self.api_key:
            headers["POLY-API-KEY"] = self.api_key
        
        return headers
    
    async def get_order_book(self, token_id: str) -> Optional[Dict[str, Any]]:
        """Get order book for a specific token"""
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(
                    f"{self.API_URL}/book",
                    params={"token_id": token_id}
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    return None
            except Exception as e:
                logger.error(f"Error fetching order book: {e}")
                return None
    
    async def get_price(self, token_id: str) -> Optional[float]:
        """Get current price for a token"""
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(
                    f"{self.API_URL}/price",
                    params={"token_id": token_id}
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        return float(data.get("price", 0))
                    return None
            except Exception as e:
                logger.error(f"Error fetching price: {e}")
                return None
    
    def create_order(
        self,
        token_id: str,
        side: str,  # "BUY" or "SELL"
        price: float,
        size: float,
        expiration: int = 0
    ) -> Dict[str, Any]:
        """Create an order object"""
        
        if not self.is_configured():
            raise ValueError("Trading not configured. Check your API keys and settings.")
        
        # Validate trade size
        if size > self.max_trade:
            raise ValueError(f"Trade size {size} exceeds maximum {self.max_trade}")
        
        # Convert price to integer (Polymarket uses 1e18 scaling)
        price_int = int(price * 1e6)
        size_int = int(size * 1e6)
        
        order = {
            "token_id": token_id,
            "side": side.upper(),
            "price": price_int,
            "size": size_int,
            "fee_rate_bps": 0,
            "nonce": int(time.time() * 1000),
            "maker": self.address,
            "taker": None,
            "expiration": expiration or int(time.time()) + 86400,  # 24 hours
            "signature_type": 0,
        }
        
        return order
    
    def sign_order(self, order: Dict[str, Any]) -> str:
        """Sign an order with the wallet private key"""
        
        if not self.account:
            raise ValueError("Wallet not configured")
        
        # Create message hash
        message = json.dumps(order, separators=(',', ':'))
        message_hash = hashlib.keccak_256(message.encode()).hexdigest()
        
        # Sign with Ethereum account
        signed = self.account.sign_message(
            encode_defunct(hexstr=message_hash)
        )
        
        return signed.signature.hex()
    
    async def place_order(
        self,
        token_id: str,
        side: str,
        price: float,
        size: float
    ) -> Dict[str, Any]:
        """Place an order on Polymarket"""
        
        if not self.trading_enabled:
            return {
                "success": False,
                "error": "Trading is disabled. Enable in settings."
            }
        
        try:
            # Create order
            order = self.create_order(token_id, side, price, size)
            
            # Sign order
            signature = self.sign_order(order)
            order["signature"] = signature
            
            # Submit to API
            headers = await self.get_api_headers()
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.API_URL}/order",
                    json=order,
                    headers=headers
                ) as response:
                    if response.status == 201:
                        data = await response.json()
                        logger.info(f"Order placed: {data}")
                        return {
                            "success": True,
                            "order_id": data.get("orderID"),
                            "order": order
                        }
                    else:
                        error = await response.text()
                        logger.error(f"Order failed: {error}")
                        return {
                            "success": False,
                            "error": error
                        }
        
        except Exception as e:
            logger.error(f"Error placing order: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def cancel_order(self, order_id: str) -> Dict[str, Any]:
        """Cancel an existing order"""
        
        if not self.trading_enabled:
            return {"success": False, "error": "Trading is disabled"}
        
        headers = await self.get_api_headers()
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.delete(
                    f"{self.API_URL}/order/{order_id}",
                    headers=headers
                ) as response:
                    if response.status == 200:
                        return {"success": True}
                    return {"success": False, "error": await response.text()}
            except Exception as e:
                return {"success": False, "error": str(e)}
    
    async def get_orders(self) -> List[Dict[str, Any]]:
        """Get all open orders"""
        headers = await self.get_api_headers()
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(
                    f"{self.API_URL}/orders",
                    headers=headers
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    return []
            except Exception as e:
                logger.error(f"Error fetching orders: {e}")
                return []
    
    async def get_positions(self) -> List[Dict[str, Any]]:
        """Get current positions/balance"""
        headers = await self.get_api_headers()
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(
                    f"{self.API_URL}/balances",
                    headers=headers
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    return []
            except Exception as e:
                logger.error(f"Error fetching positions: {e}")
                return []
    
    def format_position(self, position: Dict[str, Any]) -> str:
        """Format position for display"""
        token = position.get("asset", "Unknown")
        balance = float(position.get("balance", 0)) / 1e6
        
        text = f"📊 **Position: {token[:20]}...**\n"
        text += f"   Balance: {balance:.2f}\n"
        
        return text
