# 🪙 Gold Alpha - Gold Price Prediction System

**A machine learning system that forecasts Indian gold prices (MCX) 30 days ahead — and proves, rigorously, that it actually works.**

Most "AI price prediction" projects show you a chart and ask you to trust it. This one shows its work: every claim below is backed by walk-forward validation, baseline comparisons, and an ablation study that isolates exactly where the predictive power comes from.

---

## 📊 The Result

> **2.66% forecast error** vs **4.52% for naively assuming the price won't change** — a 41% reduction in error, fully attributable to machine learning, with the confound of currency-conversion calibration explicitly controlled for.

| Approach | Forecast Error (MAPE) |
|---|---|
| 🎲 Naive "price stays the same" | 4.52% |
| 📐 Pure formula, no calibration | 7.46% *(worse than guessing)* |
| ⚖️ Formula + market calibration | 4.54% |
| 🤖 **Full ML system** | **2.66%** |

This isn't a backtested vanity metric — it's validated across **1,150+ independent 30-day forecasts** spanning 2022–2026, including a full Fed tightening cycle and multiple market regimes.

---

## 🧠 How It Thinks

Instead of asking one model to predict a rupee price directly — and forcing it to simultaneously learn US Fed policy, global gold dynamics, *and* Indian currency behavior — this system splits the problem the way real markets actually work:


Each model specializes. Each one is validated independently, against real baselines, before being trusted to contribute to the final number.

---

## 🔬 Built on Real Market Intelligence

The models don't just crunch numbers — they're fed the same signals professional gold traders watch:

- 📉 **Real interest rates** — the single biggest lever on gold's opportunity cost
- 💵 **Dollar strength (DXY)** — gold's classic inverse relationship, tracked dynamically
- 🏦 **Fed policy trajectory** — tightening vs. easing regimes
- 📈 **Institutional positioning (COT)** — what large speculators are actually doing
- 🌡️ **Market regime detection** — is this a calm market, an inflation scare, or a risk-off shock? The model adapts.
- 🛢️ **Oil-inflation spillover** — the indirect channel most simple models miss entirely

## ⚙️ Fully Automated

Every trading day, without human intervention: fresh market data is fetched, features are rebuilt, the regime is reassessed, and a new 30-day forecast — complete with a bull/base/bear range sized from real historical error — is generated and published automatically.

---

*Forecasting core: validated. Live automated pipeline: running.*
