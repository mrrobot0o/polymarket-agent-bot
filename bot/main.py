"""
Polymarket Telegram Bot - Enhanced Version
With full trading integration and AI agents
"""
import asyncio
import sys
from pathlib import Path
from typing import Dict, Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from loguru import logger
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters
)

from config import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_ADMIN_ID,
    LOG_LEVEL,
    TRADING_ENABLED,
    MAX_TRADE_AMOUNT
)
from connectors.polymarket import PolymarketClient
from connectors.clob import CLOBClient
from agents.prediction import PredictionAgent
from agents.trading import TradingAgent, PortfolioTracker
from data.news import NewsAggregator

# Configure logging
logger.remove()
logger.add(sys.stdout, level=LOG_LEVEL, format="<green>{time:HH:mm:ss}</green> | <level>{level}</level> | <cyan>{message}</cyan>")
logger.add("logs/bot.log", rotation="10 MB", retention="7 days", level=LOG_LEVEL)

# Initialize components
polymarket = PolymarketClient()
clob_client = CLOBClient()
prediction_agent = PredictionAgent()
trading_agent = TradingAgent()
portfolio = PortfolioTracker()
news_aggregator = NewsAggregator()

# Conversation states
WAITING_MARKET, WAITING_AMOUNT, WAITING_CONFIRM = range(3)

# Temporary storage
pending_trades: Dict[int, Dict] = {}


def admin_only(func):
    """Decorator for admin-only commands"""
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        if TELEGRAM_ADMIN_ID and user_id != TELEGRAM_ADMIN_ID:
            await update.message.reply_text("⛔ This bot is private.")
            return
        return await func(update, context)
    return wrapper


# ============== COMMANDS ==============

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command"""
    user = update.effective_user
    
    keyboard = [
        [InlineKeyboardButton("📊 Top Markets", callback_data="markets"),
         InlineKeyboardButton("🔍 Search", callback_data="search_menu")],
        [InlineKeyboardButton("💰 My Portfolio", callback_data="portfolio"),
         InlineKeyboardButton("📈 AI Signals", callback_data="signals")],
        [InlineKeyboardButton("📰 News", callback_data="news"),
         InlineKeyboardButton("⚙️ Settings", callback_data="settings")]
    ]
    
    text = f"""
👋 Hello {user.first_name}!

🤖 **Polymarket Agent Bot**
AI-powered trading on prediction markets

**Quick Actions:**
/markets - View top markets
/predict <id> - AI prediction
/trade <id> - Place trade
/portfolio - Your positions
/news - Latest news
/help - All commands

⚠️ Trading: {"✅ ENABLED" if TRADING_ENABLED else "❌ DISABLED"}
"""
    
    await update.message.reply_text(
        text, 
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def markets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """List top markets"""
    await update.message.chat.send_action("typing")
    
    limit = 5
    if context.args and context.args[0].isdigit():
        limit = min(int(context.args[0]), 15)
    
    async with polymarket as client:
        markets = await client.get_markets(limit=limit)
    
    if not markets:
        await update.message.reply_text("❌ Could not fetch markets.")
        return
    
    text = f"📊 **Top {len(markets)} Markets**\n\n"
    
    for i, m in enumerate(markets, 1):
        question = m.get("question", "N/A")[:50]
        volume = m.get("volume", "N/A")
        mid = m.get("conditionId") or m.get("id", "")
        
        # Get first outcome price
        outcomes = m.get("outcomes", [])
        yes_price = "?"
        if outcomes:
            try:
                yes_price = f"{float(outcomes[0].get('price', 0)) * 100:.0f}¢"
            except:
                pass
        
        text += f"{i}. **{question}**...\n"
        text += f"   💰 {volume} | Yes: {yes_price}\n"
        text += f"   `/m {mid[:10]}...`\n\n"
    
    text += "_💡 /m <id> for details, /p <id> for AI prediction_"
    
    await update.message.reply_text(text, parse_mode="Markdown")


async def market(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get market details"""
    if not context.args:
        await update.message.reply_text("Usage: `/m <market_id>`", parse_mode="Markdown")
        return
    
    await update.message.chat.send_action("typing")
    
    mid = context.args[0]
    async with polymarket as client:
        market = await client.get_market(mid)
    
    if not market:
        await update.message.reply_text(f"❌ Market not found: `{mid}`", parse_mode="Markdown")
        return
    
    question = market.get("question", "N/A")
    description = market.get("description", "")[:300]
    volume = market.get("volume", "N/A")
    outcomes = market.get("outcomes", [])
    
    text = f"📊 **{question}**\n\n"
    
    if description:
        text += f"📝 {description}...\n\n"
    
    text += f"💰 Volume: {volume}\n\n"
    
    if outcomes:
        text += "📈 **Outcomes:**\n"
        for o in outcomes:
            name = o.get("outcome", "?")
            try:
                price = float(o.get("price", 0)) * 100
                text += f"  • {name}: **{price:.1f}¢**\n"
            except:
                text += f"  • {name}: ?\n"
    
    mid = market.get("conditionId") or market.get("id", "")
    text += f"\n🆔 `{mid}`"
    
    keyboard = [
        [
            InlineKeyboardButton("🔮 AI Predict", callback_data=f"predict_{mid[:20]}"),
            InlineKeyboardButton("📊 Trade", callback_data=f"trade_{mid[:20]}")
        ]
    ]
    
    await update.message.reply_text(
        text, 
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def predict(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get AI prediction for market"""
    if not context.args:
        await update.message.reply_text("Usage: `/p <market_id>`", parse_mode="Markdown")
        return
    
    await update.message.chat.send_action("typing")
    
    mid = context.args[0]
    async with polymarket as client:
        market = await client.get_market(mid)
    
    if not market:
        await update.message.reply_text("❌ Market not found", parse_mode="Markdown")
        return
    
    # Get AI analysis
    analysis = await prediction_agent.analyze_market(market)
    
    if analysis.get("error"):
        text = f"⚠️ AI unavailable: {analysis['error']}\n\n"
        text += polymarket.format_market(market)
    else:
        text = prediction_agent.format_analysis(analysis)
        
        # Add trading button
        keyboard = [[InlineKeyboardButton("💹 Trade Signal", callback_data=f"signal_{mid[:20]}")]]
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard))
        return
    
    await update.message.reply_text(text, parse_mode="Markdown")


async def trade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start trading flow"""
    if not TRADING_ENABLED:
        await update.message.reply_text("❌ Trading is disabled. Enable in settings.")
        return
    
    if not clob_client.is_configured():
        await update.message.reply_text(
            "❌ Trading not configured.\n\n"
            "You need to set:\n"
            "• `POLYGON_WALLET_PRIVATE_KEY`\n"
            "• `POLYMARKET_API_KEY`\n\n"
            "Edit your `.env` file."
        )
        return
    
    if not context.args:
        await update.message.reply_text(
            "Usage: `/trade <market_id> <yes/no> <amount>`\n\n"
            "Example: `/trade 0x123... yes 10`",
            parse_mode="Markdown"
        )
        return
    
    await update.message.chat.send_action("typing")
    
    mid = context.args[0]
    
    # Get market
    async with polymarket as client:
        market = await client.get_market(mid)
    
    if not market:
        await update.message.reply_text("❌ Market not found")
        return
    
    # Parse order
    side = context.args[1].upper() if len(context.args) > 1 else "YES"
    amount = float(context.args[2]) if len(context.args) > 2 else 10
    
    if side not in ["YES", "NO"]:
        side = "YES"
    
    if amount > MAX_TRADE_AMOUNT:
        await update.message.reply_text(f"❌ Max trade amount: ${MAX_TRADE_AMOUNT}")
        return
    
    # Get current price
    outcomes = market.get("outcomes", [])
    token_id = None
    price = 0.5
    
    for o in outcomes:
        if o.get("outcome", "").upper() == side:
            token_id = o.get("clobTokenIds", [""])[0] if o.get("clobTokenIds") else None
            try:
                price = float(o.get("price", 0.5))
            except:
                pass
            break
    
    if not token_id:
        # Use first token as fallback
        token_id = outcomes[0].get("clobTokenIds", [""])[0] if outcomes else mid
    
    # Store pending trade
    user_id = update.effective_user.id
    pending_trades[user_id] = {
        "market_id": mid,
        "market_question": market.get("question", ""),
        "token_id": token_id,
        "side": side,
        "amount": amount,
        "price": price
    }
    
    # Confirm trade
    text = f"💹 **Confirm Trade**\n\n"
    text += f"📊 Market: {market.get('question', '')[:50]}...\n"
    text += f"📍 Side: **{side}**\n"
    text += f"💵 Amount: **${amount:.2f}**\n"
    text += f"📍 Price: **{price:.2f}**\n"
    text += f"🎯 Potential Return: **${amount / price:.2f}**\n\n"
    text += "_Confirm this trade?_"
    
    keyboard = [
        [
            InlineKeyboardButton("✅ Confirm", callback_data="confirm_trade"),
            InlineKeyboardButton("❌ Cancel", callback_data="cancel_trade")
        ]
    ]
    
    await update.message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def portfolio_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show portfolio"""
    await update.message.chat.send_action("typing")
    
    # Get positions from API if configured
    if clob_client.is_configured():
        positions = await clob_client.get_positions()
        
        if positions:
            text = "📊 **Your Positions**\n\n"
            total = 0
            for pos in positions[:10]:
                asset = pos.get("asset", "?")[:15]
                balance = float(pos.get("balance", 0)) / 1e6
                total += balance
                text += f"• {asset}...: **{balance:.2f}**\n"
            text += f"\n💰 **Total: ${total:.2f}**"
        else:
            text = "📊 **Portfolio Empty**\n\nNo open positions.\n\nUse /trade to make your first trade!"
    else:
        # Use local tracker
        text = portfolio.format_portfolio()
    
    await update.message.reply_text(text, parse_mode="Markdown")


async def news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get latest news"""
    await update.message.chat.send_action("typing")
    
    topic = " ".join(context.args) if context.args else "crypto"
    
    if topic:
        articles = await news_aggregator.search_news(topic, limit=5)
    else:
        articles = await news_aggregator.get_crypto_news(limit=5)
    
    if not articles:
        await update.message.reply_text(f"📰 No news found for: {topic}")
        return
    
    text = f"📰 **Latest News** {f'about {topic}' if topic else ''}\n\n"
    
    for i, a in enumerate(articles[:5], 1):
        title = a.get("title", "")[:60]
        link = a.get("link", "")
        text += f"{i}. [{title}]({link})\n\n"
    
    await update.message.reply_text(text, parse_mode="Markdown")


async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get trading signal for market"""
    if not context.args:
        await update.message.reply_text("Usage: `/s <market_id>`", parse_mode="Markdown")
        return
    
    await update.message.chat.send_action("typing")
    
    mid = context.args[0]
    async with polymarket as client:
        market = await client.get_market(mid)
    
    if not market:
        await update.message.reply_text("❌ Market not found")
        return
    
    # Generate signal
    signal = await trading_agent.generate_signal(market)
    text = trading_agent.format_signal(signal)
    
    await update.message.reply_text(text, parse_mode="Markdown")


# ============== CALLBACK HANDLERS ==============

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline keyboard callbacks"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == "markets":
        await query.message.reply_text("Use /markets to see top markets")
    
    elif data == "portfolio":
        await portfolio_cmd(update, context)
    
    elif data == "settings":
        text = f"""⚙️ **Settings**

• Trading: {"✅" if TRADING_ENABLED else "❌"}
• Max Trade: ${MAX_TRADE_AMOUNT}
• Admin: {TELEGRAM_ADMIN_ID}

Edit .env file to change settings."""
        await query.message.reply_text(text, parse_mode="Markdown")
    
    elif data == "signals":
        await query.message.reply_text("Use /s <market_id> for AI trading signal")
    
    elif data == "news":
        await news(update, context)
    
    elif data.startswith("predict_"):
        mid = data.split("_")[1]
        context.args = [mid]
        await predict(update, context)
    
    elif data.startswith("trade_"):
        mid = data.split("_")[1]
        context.args = [mid, "yes", "10"]
        await trade(update, context)
    
    elif data.startswith("signal_"):
        mid = data.split("_")[1]
        context.args = [mid]
        await signal(update, context)
    
    elif data == "confirm_trade":
        user_id = update.effective_user.id
        trade_info = pending_trades.get(user_id)
        
        if not trade_info:
            await query.message.reply_text("❌ Trade expired. Please try again.")
            return
        
        # Execute trade
        result = await clob_client.place_order(
            token_id=trade_info["token_id"],
            side=trade_info["side"],
            price=trade_info["price"],
            size=trade_info["amount"]
        )
        
        if result.get("success"):
            text = f"✅ **Trade Executed!**\n\n"
            text += f"📊 {trade_info['market_question'][:40]}...\n"
            text += f"📍 {trade_info['side']}: ${trade_info['amount']:.2f} @ {trade_info['price']:.2f}\n"
            text += f"🆔 Order: `{result.get('order_id', 'N/A')}`"
        else:
            text = f"❌ **Trade Failed**\n\n{result.get('error', 'Unknown error')}"
        
        # Clear pending
        pending_trades.pop(user_id, None)
        
        await query.message.reply_text(text, parse_mode="Markdown")
    
    elif data == "cancel_trade":
        user_id = update.effective_user.id
        pending_trades.pop(user_id, None)
        await query.message.reply_text("❌ Trade cancelled.")


# ============== ALIASES ==============

# Short command aliases
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = """📚 **Commands**

**Markets:**
`/markets` - Top markets
`/m <id>` - Market details
`/search <q>` - Search

**AI & Analysis:**
`/p <id>` - AI prediction
`/s <id>` - Trading signal

**Trading:**
`/trade <id> <yes/no> $`
`/portfolio` - Your positions

**Info:**
`/news [topic]` - News
`/settings` - Settings

_💡 Commands: /m /p /s /trade /portfolio_
"""
    await update.message.reply_text(text, parse_mode="Markdown")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Error: {context.error}")
    if update and hasattr(update, 'message') and update.message:
        await update.message.reply_text("❌ An error occurred.")


def main():
    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set!")
        sys.exit(1)
    
    # Create logs dir
    Path("logs").mkdir(exist_ok=True)
    
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("markets", markets))
    app.add_handler(CommandHandler("m", market))
    app.add_handler(CommandHandler("market", market))
    app.add_handler(CommandHandler("p", predict))
    app.add_handler(CommandHandler("predict", predict))
    app.add_handler(CommandHandler("s", signal))
    app.add_handler(CommandHandler("signal", signal))
    app.add_handler(CommandHandler("trade", trade))
    app.add_handler(CommandHandler("portfolio", portfolio_cmd))
    app.add_handler(CommandHandler("news", news))
    app.add_handler(CommandHandler("search", markets))
    
    # Callbacks
    app.add_handler(CallbackQueryHandler(callback_handler))
    
    # Errors
    app.add_error_handler(error_handler)
    
    logger.info("🤖 Starting Polymarket Agent Bot...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
