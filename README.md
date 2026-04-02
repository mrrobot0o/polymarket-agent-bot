# Polymarket Agent Bot 🤖📈

A Telegram bot with AI agents for autonomous trading on Polymarket.

Based on [Polymarket/agents](https://github.com/Polymarket/agents)

## ✨ Features

- 🤖 **Telegram Bot** - Interact with prediction markets via Telegram
- 📊 **AI Predictions** - GPT-4 powered market analysis
- 💹 **Trading Signals** - AI-generated buy/sell signals with confidence levels
- 💰 **Auto Trading** - Execute trades autonomously (optional)
- 📰 **News Integration** - Aggregate news from multiple RSS sources
- 🔍 **Market Search** - Find markets by keyword
- 📱 **Inline Buttons** - Easy navigation with keyboard buttons
- 📊 **Portfolio Tracking** - Monitor your positions

## 🏗️ Architecture

```
polymarket-agent-bot/
├── bot/
│   └── main.py           # Telegram bot handlers
├── agents/
│   ├── prediction.py     # AI prediction agent
│   └── trading.py        # Trading signal agent
├── connectors/
│   ├── polymarket.py     # Gamma API client
│   └── clob.py          # CLOB trading client
├── data/
│   └── news.py          # News aggregator
├── config/
│   └── settings.py      # Configuration
└── tests/
    └── test_bot.py      # Unit tests
```

## 🚀 Quick Start

### 1. Clone & Setup

```bash
git clone https://github.com/mrrobot0o/polymarket-agent-bot.git
cd polymarket-agent-bot
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
```

Edit `.env`:

```env
# Required
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_ADMIN_ID=your_telegram_id

# For AI Features
OPENAI_API_KEY=your_openai_key

# For Trading (optional)
POLYGON_WALLET_PRIVATE_KEY=your_key
POLYMARKET_API_KEY=your_key
TRADING_ENABLED=true
```

### 3. Run

```bash
python bot/main.py
```

## 📱 Bot Commands

| Command | Short | Description |
|---------|-------|-------------|
| `/start` | | Start bot with menu |
| `/markets` | | Top markets by volume |
| `/m <id>` | `/m` | Market details |
| `/p <id>` | `/p` | AI prediction |
| `/s <id>` | `/s` | Trading signal |
| `/trade <id> <yes/no> <amount>` | | Place trade |
| `/portfolio` | | Your positions |
| `/news [topic]` | | Latest news |
| `/search <query>` | | Search markets |
| `/help` | | All commands |

## 🤖 AI Features

### Prediction Agent

Analyzes markets and provides:
- Probability estimate (0-100%)
- Confidence level
- Key reasoning points
- Risk factors
- Recommendation (buy/sell/hold)

### Trading Agent

Generates trading signals with:
- Signal (BUY_YES/BUY_NO/SELL/HOLD)
- Confidence (0-100%)
- Position size recommendation
- Entry price
- Stop loss
- Take profit
- Detailed reasoning

## ⚙️ Configuration

### Required

| Variable | Description |
|----------|-------------|
| `TELEGRAM_BOT_TOKEN` | From @BotFather |
| `TELEGRAM_ADMIN_ID` | Your Telegram user ID |

### For AI Features

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | OpenAI API key |
| `OPENAI_MODEL` | Model to use (default: gpt-4-turbo-preview) |

### For Trading

| Variable | Description |
|----------|-------------|
| `POLYGON_WALLET_PRIVATE_KEY` | Polygon wallet private key |
| `POLYMARKET_API_KEY` | Polymarket API key |
| `TRADING_ENABLED` | Enable/disable trading |
| `MAX_TRADE_AMOUNT` | Maximum trade size (default: 100) |

## 🐳 Docker

```bash
# Build
docker build -t polymarket-bot .

# Run
docker run -d --env-file .env polymarket-bot

# Or with docker-compose
docker-compose up -d
```

## 📊 API Integration

### Gamma API (Read-only)
- Fetch markets and events
- Get market details
- Search markets

### CLOB API (Trading)
- Place orders
- Cancel orders
- Get positions
- Get order book

## 🔐 Security

- Never share your `.env` file
- Use environment variables for secrets
- Trading is disabled by default
- Max trade amount limits exposure
- Admin-only access for sensitive operations

## ⚠️ Disclaimer

**IMPORTANT**: This bot involves real money trading on prediction markets.

- Trading involves risk of loss
- Past performance does not guarantee future results
- Only trade with funds you can afford to lose
- Polymarket is not available in all jurisdictions
- Review [Polymarket Terms of Service](https://polymarket.com/tos)

## 📄 License

MIT License - See [LICENSE](LICENSE)

## 🙏 Credits

- [Polymarket Agents](https://github.com/Polymarket/agents)
- [py-clob-client](https://github.com/Polymarket/py-clob-client)
- [python-telegram-bot](https://github.com/python-telegram-bot/python-telegram-bot)

## 📞 Support

- Open an [Issue](https://github.com/mrrobot0o/polymarket-agent-bot/issues)
- Bot: [@polyymarMA_bot](https://t.me/polyymarMA_bot)
