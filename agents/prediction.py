"""
AI Prediction Agent for Polymarket
"""
import json
from typing import Optional, Dict, Any, List
from datetime import datetime
from loguru import logger
from openai import AsyncOpenAI

from config import OPENAI_API_KEY, OPENAI_MODEL


class PredictionAgent:
    """AI Agent for analyzing and predicting Polymarket outcomes"""
    
    SYSTEM_PROMPT = """You are an expert prediction market analyst AI agent for Polymarket.

Your role is to:
1. Analyze prediction markets and provide probability estimates
2. Consider news, trends, and historical data
3. Identify value bets and mispriced markets
4. Provide clear reasoning for your predictions

When analyzing a market, consider:
- Current market odds vs your estimated true probability
- Recent news and events related to the market topic
- Historical accuracy of similar predictions
- Volume and liquidity indicators
- Potential manipulation or bias in the market

Always respond in a structured format with:
- Your probability estimate (0-100%)
- Confidence level (low/medium/high)
- Key reasoning points
- Risk factors
- Recommendation (buy/sell/hold)

Be objective and data-driven. Acknowledge uncertainty.
"""
    
    def __init__(self):
        self.client = AsyncOpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
        self.model = OPENAI_MODEL
    
    async def analyze_market(
        self, 
        market_data: Dict[str, Any],
        news_context: str = ""
    ) -> Dict[str, Any]:
        """Analyze a market and provide prediction"""
        
        if not self.client:
            return {
                "error": "OpenAI API key not configured",
                "probability": None,
                "confidence": "none",
                "reasoning": [],
                "recommendation": "hold"
            }
        
        question = market_data.get("question", "Unknown market")
        description = market_data.get("description", "")
        outcomes = market_data.get("outcomes", [])
        volume = market_data.get("volume", "0")
        
        # Build market context
        market_context = f"""
Market Question: {question}

Description: {description}

Current Outcomes:
{json.dumps(outcomes, indent=2)}

Volume: {volume}
"""
        
        if news_context:
            market_context += f"\n\nRecent News:\n{news_context}"
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": f"Analyze this prediction market and provide your assessment:\n\n{market_context}"}
                ],
                temperature=0.3,
                max_tokens=1000
            )
            
            analysis_text = response.choices[0].message.content
            
            # Parse the response
            return self._parse_analysis(analysis_text, market_data)
            
        except Exception as e:
            logger.error(f"Error analyzing market: {e}")
            return {
                "error": str(e),
                "probability": None,
                "confidence": "none",
                "reasoning": [],
                "recommendation": "hold"
            }
    
    def _parse_analysis(
        self, 
        analysis_text: str, 
        market_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Parse AI analysis into structured format"""
        
        result = {
            "raw_analysis": analysis_text,
            "market_id": market_data.get("conditionId") or market_data.get("id"),
            "market_question": market_data.get("question"),
            "probability": None,
            "confidence": "medium",
            "reasoning": [],
            "recommendation": "hold",
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Extract probability (look for percentage)
        lines = analysis_text.split("\n")
        for line in lines:
            line = line.lower()
            if "%" in line and ("probability" in line or "estimate" in line or "chance" in line):
                try:
                    # Extract first number with %
                    import re
                    match = re.search(r'(\d+(?:\.\d+)?)\s*%', line)
                    if match:
                        result["probability"] = float(match.group(1))
                except:
                    pass
            
            if "confidence" in line:
                if "high" in line:
                    result["confidence"] = "high"
                elif "low" in line:
                    result["confidence"] = "low"
            
            if "recommendation" in line:
                if "buy" in line:
                    result["recommendation"] = "buy"
                elif "sell" in line:
                    result["recommendation"] = "sell"
        
        # Extract reasoning points
        reasoning = []
        for line in lines:
            line = line.strip()
            if line.startswith(("•", "-", "*", "1.", "2.", "3.", "4.", "5.")):
                reasoning.append(line.lstrip("•-*123456789. "))
        
        result["reasoning"] = reasoning[:5]  # Top 5 points
        
        return result
    
    async def get_trading_signal(
        self,
        market_data: Dict[str, Any],
        current_position: float = 0
    ) -> Dict[str, Any]:
        """Get trading signal for a market"""
        
        analysis = await self.analyze_market(market_data)
        
        if analysis.get("error"):
            return {
                "signal": "hold",
                "confidence": 0,
                "analysis": analysis
            }
        
        ai_prob = analysis.get("probability", 50)
        outcomes = market_data.get("outcomes", [])
        
        # Compare AI probability with market odds
        if outcomes and len(outcomes) >= 2:
            try:
                market_prob = float(outcomes[0].get("price", 0.5)) * 100
                edge = ai_prob - market_prob
                
                if abs(edge) > 5:  # 5% edge threshold
                    if edge > 0:
                        signal = "buy_yes"
                    else:
                        signal = "buy_no"
                else:
                    signal = "hold"
                
                analysis["edge"] = edge
                analysis["market_probability"] = market_prob
                
            except:
                signal = "hold"
        else:
            signal = "hold"
        
        return {
            "signal": signal,
            "confidence": analysis.get("confidence", "low"),
            "analysis": analysis
        }
    
    def format_analysis(self, analysis: Dict[str, Any]) -> str:
        """Format analysis for Telegram display"""
        
        question = analysis.get("market_question", "Unknown Market")
        probability = analysis.get("probability", "N/A")
        confidence = analysis.get("confidence", "N/A")
        recommendation = analysis.get("recommendation", "hold").upper()
        edge = analysis.get("edge")
        
        text = f"🔮 **AI Analysis**\n\n"
        text += f"📊 Market: {question[:100]}...\n\n"
        text += f"🎯 AI Probability: **{probability}%**\n"
        
        if edge is not None:
            text += f"📈 Edge vs Market: **{edge:+.1f}%**\n"
        
        text += f"🎚 Confidence: **{confidence.upper()}**\n"
        text += f"💡 Recommendation: **{recommendation}**\n"
        
        reasoning = analysis.get("reasoning", [])
        if reasoning:
            text += "\n📝 Key Points:\n"
            for i, point in enumerate(reasoning[:3], 1):
                text += f"  {i}. {point[:100]}\n"
        
        return text
