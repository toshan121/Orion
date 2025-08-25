#!/usr/bin/env python3
"""
Check Alpaca crypto trading capabilities and find best crypto for testing
"""

from alpaca.trading.client import TradingClient
from alpaca.data import CryptoHistoricalDataClient
from alpaca.data.requests import CryptoLatestQuoteRequest
from alpaca.trading.requests import MarketOrderRequest, GetOrdersRequest
from alpaca.trading.enums import OrderSide, TimeInForce, QueryOrderStatus
import os
from dotenv import load_dotenv

load_dotenv()

client = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

data_client = CryptoHistoricalDataClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY')
)

print("CHECKING ALPACA CRYPTO CAPABILITIES")
print("="*60)

# Check account
account = client.get_account()
print(f"\nAccount Balance: ${float(account.cash):,.2f}")
print(f"Buying Power: ${float(account.buying_power):,.2f}")

# Check prices for various cryptos
print("\nCRYPTO PRICES (Best for testing):")
print("-"*40)

symbols_to_check = ['ETH/USD', 'AVAX/USD', 'MATIC/USD', 'DOGE/USD', 'SHIB/USD']

best_crypto = None
best_price = float('inf')

for symbol in symbols_to_check:
    try:
        quote = data_client.get_crypto_latest_quote(
            CryptoLatestQuoteRequest(symbol_or_symbols=symbol)
        )
        if symbol in quote:
            price = float(quote[symbol].ask_price)
            qty_for_100 = 100 / price
            
            print(f"{symbol}: ${price:.6f}")
            print(f"  → Can buy {qty_for_100:.4f} units for $100")
            
            # Find cheapest crypto for easier testing
            if price < best_price and price > 0.001:  # Not too cheap
                best_price = price
                best_crypto = symbol
    except Exception as e:
        print(f"{symbol}: Error - {e}")

print(f"\n✅ BEST CRYPTO FOR TESTING: {best_crypto} at ${best_price:.6f}")

# Check recent crypto orders
print("\nRECENT CRYPTO ORDERS:")
print("-"*40)

request = GetOrdersRequest(status=QueryOrderStatus.ALL, limit=5)
orders = client.get_orders(request)

for order in orders:
    if '/' in str(order.symbol):  # Crypto orders
        print(f"{order.symbol}: {order.qty} @ {order.order_type}")
        print(f"  Status: {order.status}")
        print(f"  Notional: ${order.notional if hasattr(order, 'notional') else 'N/A'}")

print("\n💡 ALPACA CRYPTO FACTS:")
print("  • Fractional quantities: ✅ SUPPORTED")
print("  • Minimum order: $1")
print("  • Use 'notional' for dollar amounts")
print("  • Use 'qty' for exact quantities")