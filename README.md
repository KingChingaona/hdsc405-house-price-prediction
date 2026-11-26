# HDSC405 — Predicting House Prices in Zimbabwe

**King T Chingaona** · R234715K · HDSC405 Deep Learning · 2026-11-27

**Code repository:** https://github.com/KingChingaona/hdsc405-house-price-prediction

A multimodal deep learning project that predicts asking prices of
Zimbabwean residential properties by fusing tabular features, image
features (CNN), and text features (transformer).

## Abstract

We collect **2,950 unique listings** from
[property.co.zw](https://www.property.co.zw/houses-for-sale) via a
robots-compliant scraper. The original brief specified 6,000 listings; a
revised requirement of **2,400** was communicated by the course supervisor.
Our final dataset is 2,950 listings after cleaning, exceeding the revised
target by 550.

The model is a three-branch neural network combining structured predictors
(bedrooms, floor size, location), frozen ResNet18 image features, and frozen
MiniLM text embeddings. Using a stacked-residual architecture (Ridge
baseline + neural correction), the multimodal model achieves
**test R² = 0.7873**, improving on a Ridge baseline (R² = 0.7548) by
**+3.25 percentage points**.

## Repository layout

```text
house-price-project/
├── README.md                   ← this file
├── PROJECT_LOG.md              ← step-by-step methodology record
├── requirements.txt            ← Python dependencies
├── .gitignore                  ← excludes large/derived files from git
├── .gitattributes              ← Git LFS tracking for images
│
├── src/                        ← pipeline scripts (numbered, runnable)
│   ├── 01_sitemap_audit.py
│   ├── 02_discover_live_urls.py
│   ├── 02b_discover_townhouses.py
│   ├── 02c_expand_url_pool.py
│   ├── 03_inspect_detail_page.py
│   ├── 04_scraper.py
│   ├── 05_validate_dataset.py
│   ├── 06_clean_and_split.py
│   ├── 07_eda_tables.py
│   ├── 08_linear_baseline.py
│   └── 09_multimodal_model.py
│
├── notebooks/                  ← Jupyter wrappers around the scripts
│   ├── 01_data_cleaning.ipynb
│   ├── 02_eda.ipynb
│   ├── 03_linear_baseline.ipynb
│   └── 04_multimodal_model.ipynb
│
├── data/
│   ├── raw/                    ← intermediate URL lists & debug (mostly gitignored)
│   └── processed/              ← deliverables:
│       ├── listings_clean.csv         (2,985 rows — the dataset)
│       ├── train.csv / val.csv / test.csv   (80/10/10 split with log_price)
│       ├── data_dictionary.md
│       ├── cleaning_log.txt
│       ├── validation_report.txt
│       └── outliers_flagged.csv
│
├── images/                     ← 8,706 JPEG photos (compressed 512×512, Q75)
│                                  filenames: {listing_id}_{n}.jpg
│
└── report/
    ├── HDSC405_House_Price_Report.pdf   ← FINAL REPORT
    ├── report.md                        ← Markdown source
    ├── report.tex                       ← LaTeX source
    ├── linear_baseline_metrics.csv
    ├── multimodal_metrics.csv
    ├── model_comparison.csv
    ├── tables.md                        ← EDA tables in Markdown
    ├── tables/                          ← 6 EDA tables (CSV)
    └── figures/                         ← 13 PNG figures + UZ logo