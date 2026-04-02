"""
Polymarket Telegram Bot - Main Entry Point
"""
import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from loguru import logger
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

from config import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_ADMIN_ID,
    LOG_LEVEL,
    TRADING_ENABLED
)
from connectors.polymarket import PolymarketClient
from agents.prediction import PredictionAgent

# Configure logging
logger.remove()
logger.add(
    sys.stdout,
    level=LOG_LEVEL,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>"
)
logger.add(
    "logs/bot.log",
    rotation="10 MB",
    retention="7 days",
    level=LOG_LEVEL
)

# Initialize components
polymarket_client = PolymarketClient()
prediction_agent = PredictionAgent()


def admin_only(func):
    """Decorator to restrict commands to admin only"""
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        if TELEGRAM_ADMIN_ID and user_id != TELEGRAM_ADMIN_ID:
            await update.message.reply_text(
                "⛔ This bot is private. Contact the owner for access."
            )
            return
        return await func(update, context)
    return wrapper


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command"""
    user = update.effective_user
    
    welcome_text = f"""
👋 Hello {user.first_name}!

🤖 **Welcome to Polymarket Agent Bot**

I'm an AI-powered bot for analyzing and trading on Polymarket prediction markets.

**Available Commands:**
/markets - View top markets
/market <id> - Get market details
/predict <id> - AI prediction
/search <query> - Search markets
/news [topic] - Latest news
/portfolio - Your positions
/settings - Bot settings
/help - Show this help

⚠️ **Disclaimer:**
Trading involves risk. Only trade with funds you can afford to lose.

_Ready to predict the future?_ 🎯
"""
    
    await update.message.reply_text(welcome_text, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command"""
    help_text = """
📚 **Polymarket Bot Help**

**Market Commands:**
• `/markets` - List top 5 markets by volume
• `/markets 10` - List top 10 markets
• `/market <id>` - Get details for specific market
• `/search <query>` - Search markets by keyword

**AI & Predictions:**
• `/predict <id>` - Get AI analysis and prediction
• `/analyze <id>` - Detailed market analysis

**Trading** (if enabled):
• `/trade <id> <yes/no> <amount>` - Place a trade
• `/portfolio` - View your positions
• `/cancel <order_id>` - Cancel pending order

**Information:**
• `/news [topic]` - Get latest news
• `/price <token>` - Check token price

**Settings:**
• `/settings` - View/change settings
• `/alerts on/off` - Toggle price alerts

⚠️ _Trading is currently: " + ("ENABLED ✅" if TRADING_ENABLED else "DISABLED ❌") + "_"
"""
    
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def markets_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /markets command"""
    await update.message.chat.send_action("typing")
    
    # Parse limit from args
    limit = 5
    if context.args and context.args[0].isdigit():
        limit = min(int(context.args[0]), 20)
    
    async with polymarket_client as client:
        markets = await client.get_markets(limit=limit, sort_by="volume")
    
    if not markets:
        await update.message.reply_text("❌ Could not fetch markets. Try again later.")
        return
    
    text = f"📊 **Top {len(markets)} Markets by Volume**\n\n"
    
    for i, market in enumerate(markets, 1):
        question = market.get("question", "N/A")[:60]
        volume = market.get("volume", "N/A")
        market_id = market.get("conditionId") or market.get("id", "N/A")
        
        text += f"{i}. **{question}**...\n"
        text += f"   💰 {volume} | `/market {market_id[:8]}...`\n\n"
    
    text += "\n_💡 Use /market <id> for details, /predict <id> for AI analysis_"
    
    await update.message.reply_text(text, parse_mode="Markdown")


async def market_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /market command"""
    await update.message.chat.send_action("typing")
    
    if not context.args:
        await update.message.reply_text(
            "Usage: `/market <market_id>`\n\nExample: `/market 0x1234...`",
            parse_mode="Markdown"
        )
        return
    
    market_id = context.args[0]
    
    async with polymarket_client as client:
        market = await client.get_market(market_id)
    
    if not market:
        await update.message.reply_text(f"❌ Market not found: `{market_id}`", parse_mode="Markdown")
        return
    
    text = client.format_market(market)
    text += "\n\n🔮 Use /predict for AI analysis"
    
    await update.message.reply_text(text, parse_mode="Markdown")


async def predict_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /predict command - AI prediction"""
    await update.message.chat.send_action("typing")
    
    if not context.args:
        await update.message.reply_text(
            "Usage: `/predict <market_id>`\n\nExample: `/predict 0x1234...`",
            parse_mode="Markdown"
        )
        return
    
    market_id = context.args[0]
    
    async with polymarket_client as client:
        market = await client.get_market(market_id)
    
    if not market:
        await update.message.reply_text(f"❌ Market not found: `{market_id}`", parse_mode="Markdown")
        return
    
    # Get AI prediction
    analysis = await prediction_agent.analyze_market(market)
    
    if analysis.get("error"):
        text = f"⚠️ AI analysis unavailable: {analysis['error']}\n\n"
        text += polymarket_client.format_market(market)
    else:
        text = prediction_agent.format_analysis(analysis)
    
    await update.message.reply_text(text, parse_mode="Markdown")


async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /search command"""
    await update.message.chat.send_action("typing")
    
    if not context.args:
        await update.message.reply_text(
            "Usage: `/search <query>`\n\nExample: `/search trump election`",
            parse_mode="Markdown"
        )
        return
    
    query = " ".join(context.args)
    
    async with polymarket_client as client:
        markets = await client.search_markets(query, limit=5)
    
    if not markets:
        await update.message.reply_text(f"🔍 No markets found for: `{query}`", parse_mode="Markdown")
        return
    
    text = f"🔍 **Results for: {query}**\n\n"
    
    for i, market in enumerate(markets, 1):
        question = market.get("question", "N/A")[:50]
        volume = market.get("volume", "N/A")
        market_id = market.get("conditionId") or market.get("id", "N/A")
        
        text += f"{i}. {question}...\n"
        text += f"   💰 {volume}\n"
        text += f"   `/market {market_id[:12]}...`\n\n"
    
    await update.message.reply_text(text, parse_mode="Markdown")


@admin_only
async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /settings command (admin only)"""
    settings_text = f"""
⚙️ **Bot Settings**

**Configuration:**
• Trading: {"✅ ENABLED" if TRADING_ENABLED else "❌ DISABLED"}
• Admin ID: `{TELEGRAM_ADMIN_ID}`
• Log Level: `{LOG_LEVEL}`

**To change settings, edit the .env file and restart the bot.**
"""
    await update.message.reply_text(settings_text, parse_mode="Markdown")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    """Handle errors"""
    logger.error(f"Exception while handling update: {context.error}")
    
    if update and isinstance(update, Update) and update.message:
        await update.message.reply_text(
            "❌ An error occurred. Please try again later."
        )


def main():
    """Start the bot"""
    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set!")
        sys.exit(1)
    
    # Create application
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("markets", markets_command))
    application.add_handler(CommandHandler("market", market_command))
    application.add_handler(CommandHandler("predict", predict_command))
    application.add_handler(CommandHandler("search", search_command))
    application.add_handler(CommandHandler("settings", settings_command))
    
    # Add error handler
    application.add_error_handler(error_handler)
    
    # Start bot
    logger.info("🤖 Starting Polymarket Agent Bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
