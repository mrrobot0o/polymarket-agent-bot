"""
AI Trading Signal Agent
Analyzes markets and generates trading signals
"""
from typing import Dict, Any, Optional, List
from datetime import datetime
from loguru import logger
from openai import AsyncOpenAI

from config import OPENAI_API_KEY, OPENAI_MODEL, TRADING_ENABLED, MAX_TRADE_AMOUNT


class TradingAgent:
    """AI agent for generating trading signals"""
    
    SYSTEM_PROMPT = """You are an expert trading agent for Polymarket prediction markets.

Your job is to analyze markets and generate precise trading signals.

For each market, you must output:
1. SIGNAL: BUY_YES | BUY_NO | SELL_YES | SELL_NO | HOLD
2. CONFIDENCE: 0-100 (how confident in the signal)
3. POSITION_SIZE: percentage of portfolio (1-20%)
4. ENTRY_PRICE: suggested entry price (0.01-0.99)
5. STOP_LOSS: exit if price moves against us (0.01-0.99)
6. TAKE_PROFIT: exit at target (0.01-0.99)
7. REASONING: 2-3 key points

Risk Management Rules:
- Never recommend more than 20% of portfolio
- Consider current market liquidity
- Factor in your confidence level
- Account for spread and fees

Always be precise with numbers. Format your response as JSON."""

    def __init__(self):
        self.client = AsyncOpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
        self.model = OPENAI_MODEL
        self.max_trade = MAX_TRADE_AMOUNT
    
    async def generate_signal(
        self,
        market_data: Dict[str, Any],
        portfolio_value: float = 100.0,
        current_position: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Generate a trading signal for a market"""
        
        if not self.client:
            return {
                "signal": "HOLD",
                "error": "OpenAI API key not configured",
                "confidence": 0
            }
        
        # Build context
        question = market_data.get("question", "")
        outcomes = market_data.get("outcomes", [])
        volume = market_data.get("volume", "0")
        
        market_context = f"""
Market: {question}
Volume: {volume}
Portfolio Value: ${portfolio_value:.2f}
Current Position: {current_position or "None"}

Current Odds:
"""
        for o in outcomes:
            name = o.get("outcome", "?")
            price = o.get("price", "?")
            market_context += f"  {name}: {price}\n"
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": f"Analyze and generate trading signal:\n\n{market_context}"}
                ],
                temperature=0.2,
                response_format={"type": "json_object"}
            )
            
            result_text = response.choices[0].message.content
            result = self._parse_signal(result_text)
            
            # Validate and adjust position size
            if result.get("position_size", 0) > 20:
                result["position_size"] = 20
            
            # Calculate actual trade amount
            result["trade_amount"] = portfolio_value * (result.get("position_size", 5) / 100)
            
            if result["trade_amount"] > self.max_trade:
                result["trade_amount"] = self.max_trade
                result["position_size"] = (self.max_trade / portfolio_value) * 100
            
            result["timestamp"] = datetime.utcnow().isoformat()
            result["market_id"] = market_data.get("conditionId") or market_data.get("id")
            result["trading_enabled"] = TRADING_ENABLED
            
            return result
            
        except Exception as e:
            logger.error(f"Error generating signal: {e}")
            return {
                "signal": "HOLD",
                "error": str(e),
                "confidence": 0
            }
    
    def _parse_signal(self, text: str) -> Dict[str, Any]:
        """Parse AI response into structured signal"""
        import json
        
        try:
            data = json.loads(text)
            return {
                "signal": data.get("SIGNAL", "HOLD").upper(),
                "confidence": min(100, max(0, int(data.get("CONFIDENCE", 50)))),
                "position_size": min(20, max(1, float(data.get("POSITION_SIZE", 5)))),
                "entry_price": min(0.99, max(0.01, float(data.get("ENTRY_PRICE", 0.5)))),
                "stop_loss": min(0.99, max(0.01, float(data.get("STOP_LOSS", 0.3)))),
                "take_profit": min(0.99, max(0.01, float(data.get("TAKE_PROFIT", 0.8)))),
                "reasoning": data.get("REASONING", [])[:3]
            }
        except:
            # Fallback parsing
            text_upper = text.upper()
            
            signal = "HOLD"
            if "BUY_YES" in text_upper:
                signal = "BUY_YES"
            elif "BUY_NO" in text_upper:
                signal = "BUY_NO"
            elif "SELL" in text_upper:
                signal = "SELL"
            
            return {
                "signal": signal,
                "confidence": 50,
                "position_size": 5,
                "entry_price": 0.5,
                "stop_loss": 0.3,
                "take_profit": 0.8,
                "reasoning": ["Unable to parse detailed reasoning"]
            }
    
    def format_signal(self, signal: Dict[str, Any]) -> str:
        """Format signal for Telegram"""
        
        s = signal.get("signal", "HOLD")
        confidence = signal.get("confidence", 0)
        size = signal.get("position_size", 0)
        amount = signal.get("trade_amount", 0)
        entry = signal.get("entry_price", 0)
        stop = signal.get("stop_loss", 0)
        take = signal.get("take_profit", 0)
        reasoning = signal.get("reasoning", [])
        trading = signal.get("trading_enabled", False)
        
        # Signal emoji
        emoji = {"BUY_YES": "🟢", "BUY_NO": "🔴", "SELL": "🟡", "HOLD": "⚪"}.get(s, "⚪")
        
        text = f"{emoji} **Trading Signal: {s}**\n\n"
        text += f"📊 Confidence: **{confidence}%**\n"
        text += f"💰 Position Size: **{size}%** (${amount:.2f})\n"
        text += f"📍 Entry Price: **{entry:.2f}**\n"
        text += f"🛑 Stop Loss: **{stop:.2f}**\n"
        text += f"🎯 Take Profit: **{take:.2f}**\n\n"
        
        if reasoning:
            text += "📝 **Reasoning:**\n"
            for i, r in enumerate(reasoning[:3], 1):
                text += f"  {i}. {r[:100]}\n"
        
        text += f"\n⚠️ Trading: {'ENABLED ✅' if trading else 'DISABLED ❌'}"
        
        return text


class PortfolioTracker:
    """Track and manage portfolio"""
    
    def __init__(self):
        self.positions: Dict[str, Dict] = {}
        self.trade_history: List[Dict] = []
        self.total_pnl = 0.0
    
    def add_position(self, market_id: str, token_id: str, side: str, size: float, price: float):
        """Add or update a position"""
        if market_id not in self.positions:
            self.positions[market_id] = {
                "token_id": token_id,
                "side": side,
                "size": size,
                "avg_price": price,
                "current_price": price,
                "pnl": 0.0
            }
        else:
            # Update average price
            pos = self.positions[market_id]
            total_size = pos["size"] + size
            pos["avg_price"] = (pos["avg_price"] * pos["size"] + price * size) / total_size
            pos["size"] = total_size
    
    def update_price(self, market_id: str, current_price: float):
        """Update position with current price"""
        if market_id in self.positions:
            pos = self.positions[market_id]
            pos["current_price"] = current_price
            
            # Calculate PnL
            if pos["side"] == "YES":
                pos["pnl"] = (current_price - pos["avg_price"]) * pos["size"]
            else:
                pos["pnl"] = (pos["avg_price"] - current_price) * pos["size"]
    
    def get_portfolio_summary(self) -> Dict[str, Any]:
        """Get portfolio summary"""
        total_value = sum(p["size"] * p["current_price"] for p in self.positions.values())
        total_pnl = sum(p["pnl"] for p in self.positions.values())
        
        return {
            "positions": len(self.positions),
            "total_value": total_value,
            "total_pnl": total_pnl,
            "winning": sum(1 for p in self.positions.values() if p["pnl"] > 0),
            "losing": sum(1 for p in self.positions.values() if p["pnl"] < 0)
        }
    
    def format_portfolio(self) -> str:
        """Format portfolio for display"""
        summary = self.get_portfolio_summary()
        
        text = "📊 **Portfolio Summary**\n\n"
        text += f"📈 Open Positions: **{summary['positions']}**\n"
        text += f"💰 Total Value: **${summary['total_value']:.2f}**\n"
        text += f"📊 Total P&L: **${summary['total_pnl']:+.2f}**\n"
        text += f"✅ Winning: **{summary['winning']}** | ❌ Losing: **{summary['losing']}**\n"
        
        if self.positions:
            text += "\n**Positions:**\n"
            for mid, pos in list(self.positions.items())[:5]:
                pnl_sign = "+" if pos["pnl"] >= 0 else ""
                text += f"  • {pos['side']}: {pos['size']:.1f} @ {pos['avg_price']:.2f} ({pnl_sign}{pos['pnl']:.2f})\n"
        
        return text
