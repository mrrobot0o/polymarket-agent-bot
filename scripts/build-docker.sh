#!/bin/bash

# Build Docker image
docker build -t polymarket-agent-bot .

echo "✅ Docker image built successfully!"
echo "Run with: docker run -d --env-file .env polymarket-agent-bot"
