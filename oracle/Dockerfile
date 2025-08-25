FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy Oracle code
COPY . .

# Environment variables
ENV PYTHONUNBUFFERED=1
ENV ORACLE_ENVIRONMENT=production
ENV ORACLE_LOOKAHEAD_MINUTES=10
ENV ORACLE_UPDATE_INTERVAL=60

# Run Oracle
CMD ["python", "oracle_service.py"]