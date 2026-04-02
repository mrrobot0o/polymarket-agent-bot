"""Unit tests for Polymarket Agent Bot"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from connectors.polymarket import PolymarketClient
from agents.prediction import PredictionAgent


class TestPolymarketClient:
    """Test Polymarket API client"""
    
    @pytest.mark.asyncio
    async def test_get_markets(self):
        """Test fetching markets"""
        client = PolymarketClient()
        
        with patch.object(client, 'session') as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=[
                {"question": "Test Market?", "volume": "$1,000,000"}
            ])
            mock_session.get = MagicMock(return_value=mock_response)
            mock_session.get().__aenter__ = AsyncMock(return_value=mock_response)
            
            markets = await client.get_markets(limit=1)
            
            assert isinstance(markets, list)
    
    def test_format_market(self):
        """Test market formatting"""
        client = PolymarketClient()
        
        market = {
            "question": "Will X happen?",
            "volume": "$1,000,000",
            "outcomes": [
                {"outcome": "Yes", "price": "0.65"},
                {"outcome": "No", "price": "0.35"}
            ]
        }
        
        formatted = client.format_market(market)
        
        assert "Will X happen?" in formatted
        assert "$1,000,000" in formatted
        assert "Yes" in formatted


class TestPredictionAgent:
    """Test prediction agent"""
    
    def test_format_analysis(self):
        """Test analysis formatting"""
        agent = PredictionAgent()
        
        analysis = {
            "market_question": "Test Market?",
            "probability": 65,
            "confidence": "high",
            "recommendation": "buy",
            "edge": 5.5,
            "reasoning": ["Point 1", "Point 2"]
        }
        
        formatted = agent.format_analysis(analysis)
        
        assert "65%" in formatted
        assert "HIGH" in formatted
        assert "BUY" in formatted
        assert "+5.5%" in formatted


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
