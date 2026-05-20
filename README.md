# Binance Futures Testnet Trading Bot

A clean, well-structured Python CLI application for placing orders on the **Binance Futures Testnet (USDT-M)**. Built with a clear separation between the API client layer and the command/CLI layer, structured logging, and robust error handling.

---

## Table of Contents
1. [Features](#features)
2. [Project Structure](#project-structure)
3. [Setup](#setup)
4. [Configuration](#configuration)
5. [How to Run](#how-to-run)
6. [Examples](#examples)
7. [Output Format](#output-format)
8. [Log Files](#log-files)
9. [Error Handling](#error-handling)
10. [Assumptions](#assumptions)

---

## Features

- ✅ **Market** and **Limit** orders (BUY / SELL)
- ✅ **Stop-Market** orders (bonus third type)
- ✅ Full **CLI interface** via `argparse` with validation messages
- ✅ **Credential management** via environment variables or `.env` file
- ✅ **Structured logging** to rotating log file + console
- ✅ **Input validation** with clear error messages
- ✅ **Exception handling** for API errors, network failures, and invalid input
- ✅ **Dry-run mode** — validate without submitting
- ✅ **Ping mode** — connectivity check
- ✅ Clean, reusable code architecture

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package exports
│   ├── client.py            # Binance REST API client (signing, HTTP, retries)
│   ├── orders.py            # Order placement logic + OrderResult dataclass
│   ├── validators.py        # Input validation functions
│   └── logging_config.py   # Logging setup (rotating file + console)
├── logs/
│   └── trading_bot.log      # Auto-created; rotates at 10 MB
├── cli.py                   # CLI entry point (argparse)
├── requirements.txt
└── README.md
```

---

## Setup

### Prerequisites

- Python **3.9+**
- A Binance Futures **Testnet** account and API credentials

### 1. Register on Binance Futures Testnet

1. Visit [testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Sign up / log in
3. Navigate to **API Management → Generate API Key**
4. Copy your **API Key** and **API Secret** — you will need these

### 2. Clone / download the project

```bash
git clone <repo-url>
cd trading_bot
```

### 3. Create and activate a virtual environment (recommended)

```bash
python -m venv .venv
source .venv/bin/activate      # Linux / macOS
.venv\Scripts\activate         # Windows
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

---

## Configuration

Credentials can be supplied in **either** of two ways (env vars take priority over CLI flags):

### Option A — `.env` file (recommended)

Create a `.env` file in the project root:

```dotenv
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
# Optional overrides:
# BINANCE_BASE_URL=https://testnet.binancefuture.com
# LOG_LEVEL=DEBUG
```

> **Never commit `.env` to version control.** Add it to `.gitignore`.

### Option B — CLI flags

Pass credentials directly:

```bash
python cli.py --api-key YOUR_KEY --api-secret YOUR_SECRET --symbol BTCUSDT ...
```

---

## How to Run

```
python cli.py [OPTIONS]
```

### All Options

| Flag | Required | Description |
|------|----------|-------------|
| `--symbol` | ✅ | Trading pair, e.g. `BTCUSDT` |
| `--side` | ✅ | `BUY` or `SELL` |
| `--type` | ✅ | `MARKET`, `LIMIT`, or `STOP_MARKET` |
| `--quantity` | ✅ | Order quantity |
| `--price` | LIMIT only | Limit price |
| `--stop-price` | STOP_MARKET only | Stop trigger price |
| `--time-in-force` | Optional | `GTC` (default), `IOC`, or `FOK` |
| `--api-key` | If not in env | Testnet API key |
| `--api-secret` | If not in env | Testnet API secret |
| `--base-url` | Optional | Override API base URL |
| `--log-level` | Optional | `DEBUG`, `INFO` (default), `WARNING`, `ERROR` |
| `--log-file` | Optional | Custom log file path |
| `--dry-run` | Optional | Validate only, do not submit |
| `--ping` | Optional | Ping testnet and exit |

---

## Examples

### Check connectivity

```bash
python cli.py --ping
```

### Market BUY order

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Market SELL order

```bash
python cli.py --symbol BTCUSDT --side SELL --type MARKET --quantity 0.001
```

### Limit BUY order (GTC)

```bash
python cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 40000
```

### Limit SELL order with custom time-in-force

```bash
python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.05 --price 3500 --time-in-force IOC
```

### Stop-Market BUY order (bonus)

```bash
python cli.py --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 44000
```

### Dry run (validate without submitting)

```bash
python cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 40000 --dry-run
```

### Debug logging

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --log-level DEBUG
```

---

## Output Format

### Console — request summary

```
════════════════════════════════════════════
  ORDER REQUEST SUMMARY
────────────────────────────────────────────
  Symbol       : BTCUSDT
  Side         : BUY
  Type         : MARKET
  Quantity     : 0.001
════════════════════════════════════════════
```

### Console — successful order response

```
╔══════════════════════════════════════╗
║       ORDER PLACED SUCCESSFULLY      ║
╚══════════════════════════════════════╝
  Order ID     : 3998194892
  Client OID   : web_abc123
  Symbol       : BTCUSDT
  Side         : BUY
  Type         : MARKET
  Status       : FILLED
  Orig Qty     : 0.001
  Executed Qty : 0.001
  Avg Price    : 43217.50

✅  Order submitted successfully.
```

### Console — failed order

```
╔══════════════════════════════════════╗
║         ORDER FAILED                 ║
╚══════════════════════════════════════╝
  Error Code   : -2019
  Message      : Margin is insufficient.

❌  Order failed. Check the log file for details.
```

---

## Log Files

Logs are written to `logs/trading_bot.log` (auto-created).

- **File format:** `YYYY-MM-DD HH:MM:SS | LEVEL    | module | message`
- **Rotation:** 10 MB per file, 5 backups retained
- **Console:** INFO and above only; file captures DEBUG and above

### Sample log entries

```
2025-01-15 10:22:01 | INFO     | root | Logging initialised — file: logs/trading_bot.log | level: INFO
2025-01-15 10:22:01 | INFO     | bot.validators | Validating order parameters…
2025-01-15 10:22:01 | INFO     | bot.validators | All order parameters passed validation.
2025-01-15 10:22:01 | INFO     | bot.orders | Submitting order — BUY MARKET BTCUSDT @ MARKET (qty=0.001)
2025-01-15 10:22:02 | INFO     | bot.client | Order placed successfully — orderId=3998194892 status=FILLED
```

Pre-generated sample logs covering market orders, limit orders, stop-market orders, validation errors, and API errors are included in `logs/trading_bot.log`.

---

## Error Handling

| Error Type | How It's Handled |
|------------|-----------------|
| Missing credentials | Exits with message before making any API call |
| Invalid symbol/side/type | `ValueError` caught; human-readable message printed |
| Missing required price | `ValueError` caught; clear message |
| Binance API error (`-2019`, etc.) | `BinanceAPIError` caught; code + message displayed |
| Network timeout / connection refused | `requests.RequestException` caught; logged and displayed |
| Non-JSON API response | Logged and surfaced as an error result |
| Unexpected exceptions | Caught by broad `except Exception`; full traceback in log file |

---

## Assumptions

1. **Testnet only** — the default base URL is `https://testnet.binancefuture.com`. Set `BINANCE_BASE_URL` to switch to production (do so at your own risk).
2. **Hedge mode is off** (one-way mode). If your testnet account uses Hedge Mode, add `positionSide=LONG/SHORT` to your orders.
3. **Quantity precision** — the bot sends the quantity as supplied. Binance may reject orders that violate symbol-specific `LOT_SIZE` rules. Use the correct precision for your symbol (e.g. BTC: 3 decimal places).
4. **No position management** — this bot places orders only; it does not track positions or P&L.
5. **Python-dotenv** is optional. If not installed, credentials must come from real environment variables or CLI flags.
6. **Credentials are never logged** — API key is sent only via HTTP header; API secret is used only for signing and never appears in logs.
