# Maxfolio

Build an investment application one person can explain, stop and recover—spanning the full spectrum from a simple three-fund passive portfolio to sophisticated multi-strategy systematic portfolio management on modest self-hosted hardware.

## Core philosophy

Independently configure strategy complexity, portfolio construction complexity, analytical sophistication, risk management, research/signal/execution cadence, automation level, capital allocation, instrument eligibility, leverage permissions and compute budgets. An owner must be able to run institutional-grade analytics on a portfolio that trades only a handful of times per year, and **doing nothing** must always be a first-class, explainable, reproducible decision. Simple users operate a default single-sleeve passive portfolio without ever encountering quantitative complexity.

Maxfolio prioritizes correctness, reliability and reproducibility over raw latency. It is not a latency-sensitive high-frequency trading system, though it supports configurable intraday systematic investing where broker, market data, compliance and infrastructure capabilities permit.

## First useful release

An isolated local or paper account running the default hidden single-sleeve three-fund passive reference strategy receives an irregular deposit. Confirm eligibility, subtract existing holds, preserve outstanding orders and allocate toward a chosen target. A later request for cash generates alternatives and a persistent reservation. Simulate a crash between acceptance and confirmation. Recover the plan once, including a partial fill. Run a second portfolio with identical external flows for comparison and explain the difference. A manual external withdrawal releases only the matched reserve.

## Long horizon

Evolve seamlessly—without architectural rewrite—into multi-strategy portfolios where multiple independently configured sleeves (such as passive core, risk parity, systematic momentum, volatility research and cash reserves) share physical brokerage accounts under virtual accounting, centralized portfolio construction, deterministic conflict resolution, and risk-engine veto authority. Evaluate competing strategies simultaneously across independent execution environments (backtest, replay, research, local simulation, paper, shadow and explicitly gated live) against the permanent passive baseline. Add complexity only for documented correctness, operational or measured performance benefits. Research, risk, tax, planning and multi-strategy workspaces mature through progressive vertical slices.
