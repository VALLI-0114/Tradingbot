# Simplified Trading Bot — Binance Futures Testnet (USDT-M)

A small, structured Python CLI application that places **MARKET** and **LIMIT**
orders on the Binance Futures Testnet, with input validation, structured
logging, and clean separation between the API layer and the CLI layer.

## Project structure

```
trading_bot/
  bot/
    __init__.py
    client.py          # Binance REST API client (signing, requests, error mapping)
    orders.py           # Order placement logic (builds requests, prints summaries)
    validators.py        # CLI input validation
    logging_config.py    # Rotating file + console logging setup
    exceptions.py         # Custom exception hierarchy
  cli.py                  # CLI entry point (argparse)
  logs/
    examples/             # Sample log output (see "Example logs" below)
  requirements.txt
  .env.example
  README.md
```

The client is implemented with plain `requests` calls (HMAC-SHA256 request
signing per the Binance Futures API spec) rather than the `python-binance`
library, so there's no extra dependency and the signing/error-handling logic
is fully visible in `bot/client.py`.

## Setup

1. **Create a Binance Futures Testnet account** at
   https://testnet.binancefuture.com and generate an API key/secret from the
   testnet dashboard.

2. **Clone/unzip this project and install dependencies:**
   ```bash
   cd trading_bot
   python3 -m venv venv && source venv/bin/activate   # optional but recommended
   pip install -r requirements.txt
   ```

3. **Provide your credentials** (either works):
   - Copy `.env.example` to `.env`, fill in your keys, then:
     ```bash
     export $(cat .env | xargs)
     ```
   - Or pass them directly as CLI flags: `--api-key ... --api-secret ...`

## Usage

```bash
python cli.py --symbol <SYMBOL> --side <BUY|SELL> --type <MARKET|LIMIT> \
              --quantity <QTY> [--price <PRICE>] [--dry-run]
```

### Examples

**Market order:**
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

**Limit order:**
```bash
python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.5 --price 3500.5
```

**Dry-run (no API keys / no network required)** — simulates the request and
response locally so you can exercise validation, logging, and the CLI without
live credentials:
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --dry-run
```

### CLI arguments

| Flag            | Required          | Description                                   |
|-----------------|--------------------|-----------------------------------------------|
| `--symbol`      | Yes                | Trading pair, e.g. `BTCUSDT`                  |
| `--side`        | Yes                | `BUY` or `SELL`                               |
| `--type`        | Yes                | `MARKET` or `LIMIT`                           |
| `--quantity`    | Yes                | Order quantity (must be > 0)                  |
| `--price`       | Only for `LIMIT`   | Limit price (must be > 0)                     |
| `--api-key`     | No*                | Or set `BINANCE_API_KEY` env var              |
| `--api-secret`  | No*                | Or set `BINANCE_API_SECRET` env var           |
| `--base-url`    | No                 | Defaults to `https://testnet.binancefuture.com` |
| `--log-file`    | No                 | Defaults to `logs/trading_bot.log`            |
| `--dry-run`     | No                 | Simulate locally, no network call, no keys needed |

\* Required unless `--dry-run` is used.

### Output

Every run prints:
1. **Order request summary** — symbol, side, type, quantity, price
2. **Order response** — `orderId`, `status`, `executedQty`, `avgPrice`, `price`
3. A clear **success** or **failure** message

Example success output:
```
=== Order Request ===
    symbol: BTCUSDT
      side: BUY
      type: MARKET
  quantity: 0.01
     price: N/A (market order)

=== Order Response ===
     orderId: 1084477
      status: FILLED
 executedQty: 0.01
    avgPrice: 63500.10
       price: 0

Order placed successfully.
```

## Logging

All requests, responses, and errors are logged to `logs/trading_bot.log`
(rotating file handler, 3 backups, 2 MB each) via `bot/logging_config.py`.
The API signature is always redacted (`***`) before being written to the log.
Console output is kept to warnings/errors only, so normal runs aren't noisy —
full detail lives in the log file.

### Example logs

`logs/examples/market_order.log` and `logs/examples/limit_order.log` contain
real log output from this bot, generated with `--dry-run` (see **Assumptions**
below for why). Each shows the full request → response cycle:

```
2026-07-03 13:14:51 | INFO     | trading_bot.orders | Order request summary: {...}
2026-07-03 13:14:51 | INFO     | trading_bot.client | REQUEST POST /fapi/v1/order params={...}
2026-07-03 13:14:51 | INFO     | trading_bot.client | RESPONSE POST /fapi/v1/order -> {...}
```

## Error handling

- **Invalid input** (bad symbol format, invalid side/type, non-positive
  quantity/price, missing price for LIMIT orders) is caught by
  `bot/validators.py` and reported before any network call is made.
- **API errors** (HTTP 4xx/5xx from Binance — e.g. insufficient balance,
  invalid symbol, bad signature) raise `BinanceAPIError`, are logged with the
  full response body, and printed as a clear failure message.
- **Network failures** (timeouts, DNS errors, connection refused) raise
  `NetworkError` and are logged/reported distinctly from API errors.
- **Missing credentials** without `--dry-run` are caught before any request
  is attempted, with a message telling you how to fix it.

## Assumptions

- This deliverable was built and tested in a sandboxed environment without
  outbound internet access to `testnet.binancefuture.com`, so the example log
  files were generated using the built-in `--dry-run` mode, which exercises
  the full validation → request-building → logging → response-printing
  pipeline with a locally simulated response instead of a live network call.
  Running the same commands with `--dry-run` removed and valid testnet
  credentials will hit the real API and produce equivalent logs (the code
  path — `bot/client.py::new_order` → `_request` — is identical either way).
- Only `MARKET` and `LIMIT` order types are implemented per the core
  requirements; the client is structured so additional order types (e.g.
  `STOP`, `TAKE_PROFIT`) can be added as new methods on `BinanceFuturesClient`
  without touching the CLI or validation layers.
- Quantity/price precision (tick size / step size per symbol) is not
  validated against Binance's exchange-info rules — the bot assumes the user
  supplies values valid for the chosen symbol. Binance will reject
  out-of-precision values with a clear API error, which the bot surfaces to
  the user.
- `recvWindow` is fixed at 5000ms; the system clock is assumed to be
  reasonably synced (Binance rejects requests with excessive clock skew).

## Bonus: dry-run mode

In lieu of a third order type, this submission includes a `--dry-run` mode
(see above) as an enhanced-CLI-UX bonus: it lets a reviewer exercise every
code path (input validation, request construction, structured logging,
formatted output) with zero setup — no API keys, no network access — while
using the exact same order-building and logging code as a live run.
