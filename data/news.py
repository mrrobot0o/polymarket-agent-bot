"""
News Feed Aggregator for Polymarket Analysis
"""
import asyncio
import aiohttp
import feedparser
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from loguru import logger
from bs4 import BeautifulSoup

from config import NEWS_API_KEY


class NewsAggregator:
    """Aggregate news from multiple sources for market analysis"""
    
    # RSS feeds for crypto/polymarket news
    RSS_FEEDS = [
        "https://cointelegraph.com/rss",
        "https://coindesk.com/arc/outboundfeeds/rss/",
        "https://www.theblockcrypto.com/rss.xml",
        "https://cryptopotato.com/feed/",
        "https://www.reddit.com/r/Polymarket/.rss",
    ]
    
    def __init__(self):
        self.news_api_key = NEWS_API_KEY
        self.cache: Dict[str, Any] = {}
        self.cache_ttl = 300  # 5 minutes
    
    async def fetch_rss(self, url: str) -> List[Dict[str, str]]:
        """Fetch and parse RSS feed"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=10) as response:
                    if response.status == 200:
                        content = await response.text()
                        feed = feedparser.parse(content)
                        
                        articles = []
                        for entry in feed.entries[:10]:
                            article = {
                                "title": entry.get("title", ""),
                                "link": entry.get("link", ""),
                                "summary": self._clean_html(entry.get("summary", "")),
                                "published": entry.get("published", ""),
                                "source": url
                            }
                            articles.append(article)
                        
                        return articles
        except Exception as e:
            logger.error(f"Error fetching RSS {url}: {e}")
            return []
    
    def _clean_html(self, text: str) -> str:
        """Remove HTML tags from text"""
        if not text:
            return ""
        soup = BeautifulSoup(text, "html.parser")
        return soup.get_text()[:500]
    
    async def get_crypto_news(self, limit: int = 20) -> List[Dict[str, str]]:
        """Get latest crypto news from RSS feeds"""
        all_articles = []
        
        # Fetch all feeds concurrently
        tasks = [self.fetch_rss(feed_url) for feed_url in self.RSS_FEEDS]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, list):
                all_articles.extend(result)
        
        # Sort by recency and limit
        all_articles.sort(
            key=lambda x: x.get("published", ""),
            reverse=True
        )
        
        return all_articles[:limit]
    
    async def search_news(self, query: str, limit: int = 10) -> List[Dict[str, str]]:
        """Search for news related to a query"""
        # First get all news
        all_news = await self.get_crypto_news(50)
        
        query_lower = query.lower()
        relevant = []
        
        for article in all_news:
            title = article.get("title", "").lower()
            summary = article.get("summary", "").lower()
            
            if query_lower in title or query_lower in summary:
                relevant.append(article)
        
        return relevant[:limit]
    
    async def get_news_for_market(
        self, 
        market_question: str,
        keywords: List[str] = None
    ) -> str:
        """Get relevant news context for a market"""
        
        # Extract keywords from market question
        if not keywords:
            # Simple keyword extraction
            words = market_question.lower().split()
            keywords = [w for w in words if len(w) > 4][:5]
        
        relevant_news = []
        
        for keyword in keywords[:3]:
            news = await self.search_news(keyword, limit=3)
            relevant_news.extend(news)
        
        # Format for AI context
        if not relevant_news:
            return "No recent relevant news found."
        
        context = "Recent relevant news:\n\n"
        seen_titles = set()
        
        for i, article in enumerate(relevant_news[:5], 1):
            title = article.get("title", "")
            if title not in seen_titles:
                summary = article.get("summary", "")[:200]
                context += f"{i}. {title}\n   {summary}...\n\n"
                seen_titles.add(title)
        
        return context
