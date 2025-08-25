Technical Specification: "Orion" Automated Trading System v1.0
Document Version: 1.4
Date: August 6, 2025
Author: Gemini AI

1.0 System Overview
1.1 Mission
To create a robust, scalable, and resilient automated trading platform for the execution of proprietary trading strategies. The system will be designed with a microservices architecture to ensure component isolation, fault tolerance, and ease of upgrades.

1.2 Architectural Philosophy
The Orion system is built on an event-driven architecture. All components are decoupled and communicate asynchronously via a central message bus (Apache Kafka). This design ensures that components can be developed, deployed, and scaled independently. The system will be containerized using Docker to guarantee consistency across development and production environments.

1.3 Core Components
The system is composed of several independent microservices, each with a single responsibility:

Alpha Engine: (External) The user's proprietary strategy engine that generates trade signals.

Order Management Service (OMS): The central nervous system for all orders.

Pre-Trade Risk Manager: An independent gateway for all pre-flight safety checks.

Smart Order Router (SOR): The "brain" that decides how to execute an order.

Broker Gateway: The "translator" that communicates directly with the broker's API.

Position Manager: The real-time source of truth for current positions, P&L, and buying power.

Monitoring Service: The system's "eyes and ears," logging all activity to a database for analysis and real-time dashboards.

2.0 Core Components & Responsibilities
2.1 Alpha Engine (User-Provided)
Responsibility: To analyze market data and generate high-level trading ideas.

Publishes to: trade-signals (via Kafka) or sends to OMS (via HTTP).

2.2 Order Management Service (OMS)
Responsibility: To ingest raw trade signals, apply position sizing logic, create formal "parent" orders with unique IDs, and track the lifecycle of these orders. It is the official gateway for any new order entering the system.

Ingestion Methods:

Kafka: Subscribes to the trade-signals topic for standard, event-driven signal flow.

HTTP Endpoint: Exposes a secure RESTful endpoint (e.g., POST /api/v1/signal) to accept trade-signals payloads directly. Rationale: This provides a simple, synchronous alternative for rapid testing, debugging, and integration with tools that may not be Kafka-native, accelerating development.

Publishes to: oms-order-intents, monitoring-logs

2.3 Pre-Trade Risk Manager
Responsibility: To act as a critical, independent safety check. It consumes order intents from the OMS and validates them against a set of configurable risk rules.

Subscribes to: oms-order-intents, portfolio-updates

Publishes to: risk-checked-orders, monitoring-logs

2.4 Smart Order Router (SOR)
Responsibility: To select the appropriate execution strategy for an approved order based on the order_type_hint provided by the OMS and other market conditions. It encapsulates the "how-to-trade" logic.

Subscribes to: risk-checked-orders

Publishes to: execution-orders, monitoring-logs

2.4.1 Execution Strategies (Initial & Future)
The SOR will be built using a Strategy Pattern, allowing different execution algorithms to be added over time.

Initial Strategy: MarketableLimitStrategy

Logic: Places a LIMIT order at a price slightly worse than the current opposite side of the market.

Use Case: The default, robust, "do-no-harm" strategy.

Future Strategy: PhasedEndOfDayStrategy

Logic: A multi-stage strategy designed for signals anticipating acceleration into the market close.

Rationale: Aligns execution with a specific market thesis (tightening spreads, increasing volume).

Phases:

T-30min to T-5min (Patient Phase): Uses an IBKR Adaptive algo with Patient urgency.

T-5min to T-1min (Normal Phase): Cancels and replaces with a Normal urgency Adaptive algo.

T-1min to Close (Urgent Phase): Cancels and replaces with an Urgent urgency Adaptive algo or MarketableLimitStrategy.

2.5 Broker Gateway (Interactive Brokers)
Responsibility: To manage the physical connection with the broker's API. It is the only component with direct broker knowledge.

Subscribes to: execution-orders

Publishes to: broker-events

2.5.1 IBKR-Specific Implementation Details
API Management: The gateway will contain a class that inherits from ibapi.EWrapper (to handle callbacks) and ibapi.EClient (to send requests). This class will manage the event loop.

ID Management: Upon connection, the gateway receives the nextValidId from TWS. It is solely responsible for incrementing and assigning a unique orderId for every child order sent to the broker. This prevents order ID collisions.

Object Translation: The gateway is responsible for translating the generic execution-orders message into specific ibapi.Contract and ibapi.Order objects. For example, it will know how to construct an Adaptive algo order by setting the order.algoStrategy and order.algoParams attributes.

2.5.2 Pluggable Broker Architecture
To avoid vendor lock-in, the system will use a Strategy Pattern for gateways.

A base BrokerGateway abstract class will define a common interface (place_order, cancel_order, etc.).

The IBKRGateway will be the first concrete implementation of this class.

Future Enhancement: To add a new broker (e.g., Coinbase), a developer would simply create a CoinbaseGateway class that implements the base interface and handles the specifics of the Coinbase Pro API, leaving the rest of the system untouched.

2.6 Position Manager
Responsibility: To maintain the real-time state of the portfolio.

Subscribes to: broker-events (specifically fills)

Publishes to: portfolio-updates

2.7 Monitoring Service
Responsibility: To provide a comprehensive audit trail and observability.

Subscribes to: monitoring-logs, portfolio-updates

Publishes to: (None directly, writes to MongoDB)

3.0 Data Flow & Communication (Kafka Topic "API" Contracts)
3.1 trade-signals (Alpha -> OMS)
{
  "signal_id": "sig-uuid-123",
  "timestamp_utc": "2025-08-06T19:32:00.123Z",
  "strategy_id": "ML_Momentum_v2.1",
  "symbol": "AAPL",
  "side": "BUY",
  "signal_strength": 0.91
}

3.2 oms-order-intents (OMS -> Risk Manager)
{
  "parent_order_id": "ord-uuid-456",
  "timestamp_utc": "2025-08-06T19:32:00.555Z",
  "strategy_id": "ML_Momentum_v2.1",
  "symbol": "AAPL",
  "side": "BUY",
  "total_quantity": 100,
  "order_type_hint": "EOD_ACCELERATION",
  "status": "NEW_PENDING_RISK_CHECK"
}

3.3 risk-checked-orders (Risk Manager -> SOR)
{
  "parent_order_id": "ord-uuid-456",
  "timestamp_utc": "2025-08-06T19:32:00.700Z",
  "risk_check_status": "APPROVED",
  "rejection_reason": null,
  "strategy_id": "ML_Momentum_v2.1",
  "symbol": "AAPL",
  "side": "BUY",
  "total_quantity": 100,
  "order_type_hint": "EOD_ACCELERATION"
}

3.4 execution-orders (SOR -> Broker Gateway)
This payload is designed to be flexible.

Example 1: Simple Limit Order

{
  "parent_order_id": "ord-uuid-456",
  "child_order_id": "child-uuid-789",
  "timestamp_utc": "2025-08-06T19:32:00.950Z",
  "action": "BUY",
  "quantity": 100,
  "symbol": "AAPL",
  "sec_type": "STK",
  "exchange": "SMART",
  "currency": "USD",
  "order_params": {
    "type": "LIMIT",
    "limit_price": 175.25,
    "time_in_force": "DAY"
  }
}

Example 2: IBKR Adaptive Algo Order

{
  "parent_order_id": "ord-uuid-456",
  "child_order_id": "child-uuid-790",
  "timestamp_utc": "2025-08-06T19:32:01.000Z",
  "action": "BUY",
  "quantity": 100,
  "symbol": "AAPL",
  "sec_type": "STK",
  "exchange": "SMART",
  "currency": "USD",
  "order_params": {
    "type": "ALGO",
    "algo_strategy": "Adaptive",
    "algo_params": {
      "adaptivePriority": "Patient"
    }
  }
}

3.5 broker-events (Broker Gateway -> OMS, Position Manager)
{
  "event_id": "evt-uuid-abc",
  "timestamp_utc": "2025-08-06T19:32:01.500Z",
  "parent_order_id": "ord-uuid-456",
  "child_order_id": "child-uuid-789",
  "event_type": "FILL",
  "data": {
    "status": "Filled",
    "fill_quantity": 50,
    "fill_price": 175.24,
    "commission": 0.35,
    "arrival_mid_price": 175.235,
    "error_code": null,
    "error_message": null
  }
}

3.6 portfolio-updates (Position Manager -> Risk Manager)
{
  "timestamp_utc": "2025-08-06T19:32:01.600Z",
  "account_id": "<PLACEHOLDER>",
  "buying_power": 150234.56,
  "net_liquidation_value": 250123.45,
  "positions": {
    "AAPL": {
      "quantity": 50,
      "average_cost": 175.24,
      "unrealized_pnl": 12.50
    }
  }
}

3.7 monitoring-logs (All Services -> Monitoring Service)
{
  "log_id": "log-uuid-def",
  "timestamp_utc": "2025-08-06T19:32:00.700Z",
  "service_name": "RiskManager",
  "log_level": "INFO",
  "message": "Order ord-uuid-456 approved.",
  "context": { "order_id": "ord-uuid-456", "check": "MAX_ORDER_SIZE" }
}

4.0 Technology Stack & Infrastructure
Programming Language: Python 3.9+

Containerization: Docker & Docker Compose

Message Bus: Apache Kafka (via confluent-kafka-python library)

Monitoring Database: MongoDB (via pymongo library)

Broker API: Interactive Brokers TWS API (via official ibapi library)

Development Environment: Each service will be a container defined in a master docker-compose.yml file.

5.0 Database Schemas (MongoDB) - Enhanced for Analytics
5.1 orders Collection
Stores the lifecycle of every parent order.

{
  "_id": "ord-uuid-456",
  "strategy_id": "ML_Momentum_v2.1",
  "created_at": "ISODate('2025-08-06T19:32:00.555Z')",
  "completed_at": "ISODate('2025-08-06T19:32:02.123Z')",
  "duration_ms": 1568,
  "symbol": "AAPL",
  "side": "BUY",
  "total_quantity": 100,
  "order_type_hint": "EOD_ACCELERATION",
  "status": "FILLED",
  "risk_rejection_reason": null,
  "filled_quantity": 100,
  "average_fill_price": 175.24,
  "children": ["child-uuid-789", "child-uuid-790"]
}

5.2 trades Collection
Stores every individual fill event with enriched data for Transaction Cost Analysis (TCA).

{
  "_id": "exec-uuid-xyz",
  "parent_order_id": "ord-uuid-456",
  "child_order_id": "child-uuid-789",
  "timestamp_utc": "ISODate('2025-08-06T19:32:01.500Z')",
  "symbol": "AAPL",
  "side": "BUY",
  "quantity": 50,
  "price": 175.24,
  "commission": 0.35,
  "tca_metrics": {
    "arrival_mid_price": 175.235,
    "slippage_vs_mid_bps": 2.85, // (175.24 / 175.235 - 1) * 10000
    "latency_sor_to_fill_ms": 550 // (fill_timestamp - sor_timestamp)
  }
}

5.3 system_logs Collection
A direct sink for the monitoring-logs topic for easy querying and alerting.

{
  "_id": "log-uuid-def",
  "timestamp_utc": "ISODate('2025-08-06T19:32:00.700Z')",
  "service_name": "RiskManager",
  "log_level": "INFO",
  "message": "Order ord-uuid-456 approved.",
  "context": { "order_id": "ord-uuid-456", "check": "MAX_ORDER_SIZE" }
}

6.0 Development & Deployment Plan (Phased Milestones)
Milestone 1: The Core Backbone

Goal: Setup the development environment.

Tasks:

Create the project structure with folders for each service.

Write the docker-compose.yml file to spin up Kafka and Zookeeper.

Create basic Dockerfile and app.py skeletons for all services.

Confirm that all containers can start and connect to the Kafka network.

Milestone 2: The First Live Order (Manual)

Goal: Prove end-to-end connectivity to the broker.

Tasks:

Build the BrokerGateway service to connect to the IBKR paper trading account.

Implement the MarketableLimitStrategy in the SOR.

Create a test script to publish a hard-coded execution-orders message to Kafka.

Verify the BrokerGateway consumes the message, places the order, and publishes fill events back to the broker-events topic.

Milestone 3: Full End-to-End Flow (Simple Strategy)

Goal: Connect all components for a single, simple order flow.

Tasks:

Implement the basic logic for OMS, Risk Manager, and SOR.

Create a test script to publish a trade-signal.

Trace the signal as it flows through OMS -> Risk -> SOR -> Gateway.

Implement the PositionManager and MonitoringService to log all steps to MongoDB.

Milestone 4: Sophistication & Observability

Goal: Enhance the system with advanced logic and monitoring tools.

Tasks:

Implement the PhasedEndOfDayStrategy in the SOR.

Enhance the SOR's select_strategy logic.

Set up a dashboarding tool (e.g., Grafana) to visualize the data in MongoDB.

7.0 Experimental Validation & Pre-Flight Checks
7.1 Guiding Principle
The goal of this phase is to systematically bridge the gap between backtest theory and live market reality. All experiments are designed to validate system mechanics and calibrate performance expectations before deploying significant capital.

7.2 Phase 1: Paper Trading (Logic & Plumbing Validation)
Objective: To verify the mechanical correctness of the system's logic, not to measure P&L. The fill simulation in paper trading is unrealistic and should be ignored.

Experiments:

Cancel/Replace Test: Trigger the PhasedEndOfDayStrategy. Verify that the SOR correctly logs the cancellation of the Patient order and the submission of the Normal order at the correct time threshold.

State Management Test: Send an order large enough to receive multiple partial fills. Verify that the OMS and Position Manager correctly track filled_quantity, average_fill_price, and the final FILLED status.

Resilience Test: While a strategy is running, manually disconnect the TWS or Broker Gateway. Verify that the gateway attempts to reconnect and that the system handles the connection error gracefully without crashing.

7.3 Phase 2: Tiny Live Volume (Fill & Slippage Calibration)
Objective: To gather real-world execution data with minimal financial risk, using order sizes of 1-10 shares. This is the only way to get a true measure of execution quality.

Experiments:

Passive Fill Rate Measurement: Deploy the Patient phase of the PhasedEndOfDayStrategy on a basket of target stocks. Log the fill rate over several days. Expected Outcome: A realistic fill rate (e.g., 35%) that can be used to tune backtest assumptions, which will be significantly lower than the paper trading fill rate.

Aggressive Slippage Measurement: Deploy the MarketableLimitStrategy and the Urgent phase of the phased strategy. For every fill, log the execution price vs. the NBBO at the moment the order was sent. Expected Outcome: A data-driven model of expected slippage (e.g., "On average, we pay 5bps in slippage for this strategy").

Latency Measurement: Log high-precision timestamps at every step of the pipeline (Signal -> OMS -> Risk -> SOR -> Gateway -> IBKR Acknowledgement). Expected Outcome: A clear understanding of the system's internal latency and identification of any bottlenecks.

7.4 Phase 3: Graduated Size Deployment
Objective: To methodically scale up capital deployment while closely monitoring system performance and stability.

Experiments:

Initial Deployment (10% Size): Deploy the full strategy using 10% of the target position size. Run for a set period (e.g., one week).

Performance Review: At the end of the period, analyze the execution data from MongoDB. Does the measured slippage and performance align with the tiny-volume experiments? Are there any unexpected errors or behaviors?

Incremental Scaling: If performance is stable and as expected, increase the size to 25%, then 50%, and finally 100%, performing a review at each stage. This methodical ramp-up minimizes risk and builds confidence in the system's live performance.

8.0 Operational Procedures & Manual Intervention
8.1 System Monitoring Rationale
Comprehensive monitoring is not an afterthought; it is a core feature. The rationale is threefold:

Performance Analysis: The data logged to MongoDB (trades, orders) is essential for post-trade analysis. It allows us to answer critical questions like: "What was our average slippage for Strategy X?" and "How does our fill rate vary by time of day?"

Operational Health: By logging system events and metrics (CPU, memory, error rates), we can create dashboards that provide a real-time view of the system's health, allowing us to proactively identify and address issues like a memory leak or a failing service.

Risk Oversight: The portfolio-updates log provides a live, auditable trail of the firm's P&L and market exposure, which is critical for real-time risk management.

8.2 Order Cancellation & Manual Override Rationale
While the system is designed to be fully automated, a robust framework for manual intervention is required for safety and operational control.

Automated Cancellation: This is a planned part of a strategy's logic.

Example: The PhasedEndOfDayStrategy must have the ability to send a cancel request for its Patient order before submitting the Normal order. This is handled internally by the strategy object itself.

System-Wide "Kill Switch" (Risk-Driven): This is the primary emergency stop.

Rationale: In the event of a catastrophic bug (e.g., an infinite order loop) or a severe market dislocation (a flash crash), a human operator must be able to halt all new trading activity instantly.

Implementation: A simple, robust mechanism will be implemented, such as a flag in a shared Redis cache or a simple file on a server (/etc/orion/kill_switch).

Action: The Pre-Trade Risk Manager will check the state of this kill switch before approving any order. If the switch is active, it will immediately reject all new orders with the reason "KILL_SWITCH_ACTIVE". This effectively stops the system from putting on new risk.

Manual Order Cancellation (Operator-Driven):

Rationale: An operator may need to cancel a specific, single "runaway" order that is behaving unexpectedly without halting the entire system.

Implementation: A secure API endpoint will be exposed on the OMS or SOR (e.g., POST /api/v1/orders/{order_id}/cancel).

Action: When called, this endpoint will publish a high-priority "CANCEL_ORDER" command to the appropriate Kafka topic, which the SOR and Broker Gateway will listen for and act upon immediately. All such manual actions will be logged with the operator's ID for a full audit trail.

9.0 Non-Functional Requirements
Configuration: All sensitive information (API keys, risk limits, IP addresses) must be loaded from environment variables or a configuration file, not hard-coded.

Logging: All services must log extensively to stdout (so Docker can capture it) and publish structured logs to the monitoring-logs Kafka topic.

Error Handling: All network calls and critical logic must be wrapped in try/except blocks. The system must be resilient to temporary network failures and API errors.

Security: The system should operate on a private, trusted network. Access to servers and databases must be restricted. API endpoints must be secured.

10.0 Professional Grade Enhancements (Future Roadmap)
This section outlines features beyond the initial implementation that are required to elevate the Orion platform to an institutional-grade system.

10.1 Advanced Risk Management
Description: Moving beyond static pre-trade checks to a dynamic, real-time risk framework.

Features:

Intraday Drawdown Limits: The Position Manager will track intraday P&L. If it breaches a configurable threshold (e.g., -2%), it can trigger the system-wide kill switch automatically.

Dynamic Sizing: The OMS's position sizing logic will become more sophisticated, adjusting size based on real-time volatility (e.g., ATR) or current portfolio risk (e.g., VaR).

Value at Risk (VaR) Monitoring: A separate process will calculate portfolio VaR and publish it, allowing the Risk Manager to check if a new trade would breach the VaR limit.

10.2 Transaction Cost Analysis (TCA)
Description: A dedicated analytical framework for rigorously measuring execution quality and identifying hidden costs.

Features:

Post-Trade Calculation Service: A batch or streaming service that consumes broker-events and enriches the trades collection in MongoDB with calculated TCA metrics (slippage vs. arrival, vs. VWAP, etc.).

TCA Dashboard: A dedicated dashboard to analyze execution costs by strategy, symbol, time of day, and execution algorithm. This is crucial for optimizing the SOR.

Rationale: This turns execution from a "cost center" into an "alpha center" by providing the data needed to systematically improve how orders are worked.

10.3 Dynamic Configuration Management
Description: A centralized service to manage system parameters without requiring a code deployment and restart of services.

Features:

Config Service: A simple service (e.g., using a UI or API) that stores parameters in a database like Redis or Consul.

Live Updates: Core services (Risk Manager, OMS, SOR) will periodically poll the Config Service for updated parameters (e.g., risk limits, strategy settings).

Rationale: Allows an operator to tighten risk limits or adjust strategy behavior in real-time in response to changing market conditions.

10.4 Formalized Backtesting & Simulation Integration
Description: Evolving the offline backtester to use the same production components for maximum realism.

Features:

"Simulation Mode": The core components (OMS, SOR, Risk Manager) will be designed with a "mode" flag. In "live mode," they talk to Kafka. In "sim mode," they can be imported and driven directly by the backtesting engine.

Shared Execution Logic: The backtester will instantiate the exact same SOR and ExecutionStrategy classes used in production.

Realistic Fill Simulation: The backtester's FillSimulator will be enhanced to use the TCA data gathered from live trading to create more accurate models of slippage and fill probability.

Rationale: This ensures that what is backtested is as close as possible to what will be executed, dramatically increasing confidence in backtest results.
