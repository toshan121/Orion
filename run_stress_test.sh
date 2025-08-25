#!/bin/bash

# STRESS TEST YOUR ALGO WITH MARKET REPLAY
# Zero changes to your algo code required!

echo "=================================================="
echo "🚀 ORION ALGO STRESS TEST WITH MARKET REPLAY"
echo "=================================================="

# Configuration
export IB_REDIRECT=TRUE
export IB_SIM_PORT=4001
export SIM_FILL_PROB=0.95
export SIM_SLIPPAGE_BPS=2.0
export SIM_PARTIAL_FILL=0.3
export SIM_REPLAY_SPEED=10.0

echo ""
echo "📋 Configuration:"
echo "   Redirect Enabled: $IB_REDIRECT"
echo "   Simulator Port: $IB_SIM_PORT"
echo "   Fill Probability: $SIM_FILL_PROB"
echo "   Slippage: $SIM_SLIPPAGE_BPS bps"
echo "   Replay Speed: ${SIM_REPLAY_SPEED}x"

echo ""
echo "🔧 Starting simulated IB Gateway..."

# Start the simulator in background
python3 -c "
import sys
sys.path.append('/Users/toshan/PycharmProjects/Orion')
from simulated_ib_gateway import SimulatedIBGateway, MarketReplayInjector
import threading
import time

# Start gateway
gateway = SimulatedIBGateway(port=4001)
gateway.fill_probability = 0.95
gateway.slippage_bps = 2.0
gateway.start()

# Start market data
injector = MarketReplayInjector(gateway)
data_thread = threading.Thread(
    target=injector.generate_synthetic_data,
    args=(['SPY', 'AAPL', 'MSFT', 'TSLA', 'NVDA'], 7200),
    daemon=True
)
data_thread.start()

print('✅ Simulator running on port 4001')
print('   Your algo can now connect!')
print('')
print('🎯 To test your algo:')
print('   In another terminal, run:')
print('   $ export IB_REDIRECT=TRUE')
print('   $ python your_algo.py')
print('')
print('   Your algo will connect to the simulator')
print('   thinking it is the real IB Gateway!')

# Keep running
try:
    while True:
        time.sleep(30)
        stats = gateway.get_statistics()
        print(f'📊 Stats: Orders={stats[\"total_orders\"]} Filled={stats[\"filled\"]} Positions={stats[\"positions\"]}')
except KeyboardInterrupt:
    print('Stopping...')
    gateway.stop()
" &

SIMULATOR_PID=$!
echo "   Simulator PID: $SIMULATOR_PID"

# Wait a bit for simulator to start
sleep 2

echo ""
echo "✅ Simulator is running!"
echo ""
echo "=================================================="
echo "📝 INSTRUCTIONS TO TEST YOUR ALGO:"
echo "=================================================="
echo ""
echo "Option 1: Run your algo in another terminal"
echo "   $ export IB_REDIRECT=TRUE"
echo "   $ python your_algo.py"
echo ""
echo "Option 2: Add to top of your algo script:"
echo "   import os"
echo "   os.environ['IB_REDIRECT'] = 'TRUE'"
echo "   # ... rest of your code unchanged ..."
echo ""
echo "Your algo will connect to the simulator at port 4001"
echo "instead of real IB, but it won't know the difference!"
echo ""
echo "Press Ctrl+C to stop the simulator"
echo ""

# Wait for user to stop
wait $SIMULATOR_PID