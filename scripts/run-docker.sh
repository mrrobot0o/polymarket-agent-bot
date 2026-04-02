#!/bin/bash

# Run bot in Docker
docker run -d \
    --name polymarket-bot \
    --env-file .env \
    --restart unless-stopped \
    polymarket-agent-bot

echo "✅ Bot started in background!"
echo "Logs: docker logs -f polymarket-bot"
