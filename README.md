# HDSC405 — Predicting House Prices in Zimbabwe

**King T Chingaona** · R234715K · HDSC405 Deep Learning · 2026-11-27

A multimodal deep learning project that predicts asking prices of
Zimbabwean residential properties by fusing tabular features, image
features (CNN), and text features (transformer).> \*\*Repository:\*\* https://github.com/KingChingaona/hdsc405-house-price-prediction



## Abstract

We collect **2,950 unique listings** from
[property.co.zw](https://www.property.co.zw/houses-for-sale) via a
robots-compliant scraper, and build a three-branch neural network that
combines structured predictors (bedrooms, floor size, location), frozen
ResNet18 image features, and frozen MiniLM text embeddings. Using a
stacked-residual architecture (Ridge baseline + neural correction), the
multimodal model achieves **test R² = 0.7873**, improving on a Ridge
baseline (R² = 0.7548) by **+3.25 percentage points**.

## Repository layout



