FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY complete_trading_server.py .
COPY trading_webapp.py .
COPY position_manager.py .
COPY slippage_analyzer.py .
COPY static/ static/
COPY .env .

# Environment variables
ENV PYTHONUNBUFFERED=1
ENV ORION_PAPER_MODE=true
ENV REDIS_HOST=host.docker.internal
ENV MONGO_HOST=host.docker.internal
ENV ALPACA_BASE_URL=https://paper-api.alpaca.markets

# Expose ports
EXPOSE 8000 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD curl -f http://localhost:8000/api/health || exit 1

# Default command (can be overridden)
CMD ["python3", "complete_trading_server.py"]