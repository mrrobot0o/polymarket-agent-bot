# Polymarket Agent Bot 🤖📈

A Telegram bot with AI agents for autonomous trading on Polymarket.

## Features

- 🤖 **Telegram Bot** - Interact with prediction markets via Telegram
- 📊 **AI Agents** - AI-powered market analysis and predictions
- 💰 **Auto Trading** - Execute trades autonomously based on AI insights
- 📰 **News Integration** - Aggregate news from multiple sources
- 🔍 **Market Analysis** - Real-time market data and trends
- 📱 **Notifications** - Get alerts on market movements and trade executions

## Architecture

```
polymarket-agent-bot/
├── bot/              # Telegram bot handlers
├── agents/           # AI agents for predictions
├── connectors/       # Polymarket API connectors
├── data/            # Data sources and news feeds
├── config/          # Configuration files
├── scripts/         # Utility scripts
└── tests/           # Test files
```

## Prerequisites

- Python 3.9+
- Telegram Bot Token
- Polymarket API Keys
- Polygon Wallet with USDC
- OpenAI API Key (for AI agents)

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/mrrobot0o/polymarket-agent-bot.git
cd polymarket-agent-bot
```

### 2. Create virtual environment

```bash
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# or
.venv\Scripts\activate  # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` with your keys:

```env
# Telegram
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_ADMIN_ID=your_telegram_id

# Polymarket
POLYGON_WALLET_PRIVATE_KEY=your_private_key
POLYMARKET_API_KEY=your_api_key

# AI
OPENAI_API_KEY=your_openai_key

# Optional
NEWS_API_KEY=your_news_api_key
```

### 5. Run the bot

```bash
python bot/main.py
```

## Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Start the bot |
| `/markets` | List top markets |
| `/market <id>` | Get market details |
| `/predict <id>` | AI prediction for market |
| `/trade <id> <side> <amount>` | Execute a trade |
| `/portfolio` | View your positions |
| `/news [topic]` | Get latest news |
| `/settings` | Bot settings |
| `/help` | Show help |

## Docker

```bash
# Build
docker build -t polymarket-bot .

# Run
docker run -d --env-file .env polymarket-bot
```

## Disclaimer

**IMPORTANT**: This bot involves real money trading on prediction markets. 

- Trading involves risk of loss
- Past performance does not guarantee future results
- Only trade with funds you can afford to lose
- Polymarket is not available in all jurisdictions (notably US persons are prohibited)
- Review [Polymarket Terms of Service](https://polymarket.com/tos)

## License

MIT License - See [LICENSE](LICENSE) file.

## Credits

- Based on [Polymarket Agents](https://github.com/Polymarket/agents)
- Uses [py-clob-client](https://github.com/Polymarket/py-clob-client)
- Powered by [python-telegram-bot](https://github.com/python-telegram-bot/python-telegram-bot)

## Support

- Open an [Issue](https://github.com/mrrobot0o/polymarket-agent-bot/issues)
- Contact: [@polyymarMA_bot](https://t.me/polyymarMA_bot)
