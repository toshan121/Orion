# Enable TWS API Settings

Since the API connection is failing, you need to manually enable it through the VNC interface:

## Steps to Enable API in TWS:

1. **Open VNC Interface**
   - Go to: http://localhost:6080
   - You should see the TWS interface

2. **Access API Settings**
   - In TWS, go to: File → Global Configuration
   - Or use keyboard shortcut: Ctrl+Alt+G

3. **Configure API Settings**
   - Navigate to: API → Settings
   - Check: "Enable ActiveX and Socket Clients"
   - Check: "Download open orders on connection"
   - Socket port: 7497
   - Master API client ID: Leave blank
   - Check: "Allow connections from localhost only"
   - Uncheck: "Read-Only API"

4. **Apply Settings**
   - Click "Apply"
   - Click "OK"
   - TWS may need to restart

## Alternative: Use Older TWS Version

If version compatibility persists, we can use an older Docker image:

```bash
docker stop orion-tws && docker rm orion-tws

# Use TWS version 981 (compatible with ibapi 9.81)
docker run -d \
  --name orion-tws \
  -p 7497:7497 \
  -p 6080:6080 \
  --ulimit nofile=10000 \
  -e USERNAME="toshan237" \
  -e PASSWORD="Yahoocomm12!" \
  -e GATEWAY_OR_TWS=tws \
  -e IBC_TradingMode=paper \
  -e IBC_AcceptIncomingConnectionAction=accept \
  -e IBC_EnableApiPort=yes \
  -e IBC_ApiPort=7497 \
  ghcr.io/extrange/ibkr:981
```

## Check API is Enabled

After enabling, test with:
```python
from ib_insync import IB
ib = IB()
ib.connect('127.0.0.1', 7497, clientId=1)
print(f"Connected: {ib.isConnected()}")
ib.disconnect()
```