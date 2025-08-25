#!/bin/bash

echo "Starting IB Gateway with minimal config..."

docker run -d \
  --name ib-gateway \
  -p 7497:4002 \
  -p 5900:5900 \
  -p 6080:6080 \
  -e USERNAME=toshan237 \
  -e PASSWORD=Yahoocomm12! \
  -e IBC_TradingMode=paper \
  ghcr.io/extrange/ibkr:stable

echo "Waiting 30 seconds for Gateway to start..."
sleep 30

echo "Testing connection..."
nc -zv localhost 7497

echo "Done! Access VNC at http://localhost:6080"