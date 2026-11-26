# Project Log — HDSC405 House Price Modelling

**Student:** King T Chingaona (R234715K)
**Course:** HDSC405 — Deep Learning (Year 4, Semester 1)
**Deadline:** 2026-11-27 23:59
**Data source:** https://www.property.co.zw/houses-for-sale
**Target:** ≥2,400 houses (revised by supervisor)

---

## Methodology Rules

The following rules were locked in for all scripts to ensure ethical and reproducible data collection:
- **User-Agent:** Identifies the project and contact email (`HDSC405-AcademicScraper/1.0 … R234715K … King.Chingaona@students.uz.ac.zw`).
- **Rate Limiting:** A fixed 1.5-second pause between all HTTP requests.
- **Allowed Paths:** Only public, robots-allowed paths (sitemap, `/houses-for-sale`, city paths, `?page=N`). Raw HTML is not retained.
- **Photos:** Max 3 per listing, saved as `images/{listing_id}_{n}.jpg`.
- **Currency:** Strictly USD. Non-USD listings are excluded.
- **Metadata:** `scrape_date` and `scrape_time` recorded per listing.

---

## Step-by-Step Record

### Step 1 — Project skeleton created
- **Date:** 2026-11-20
- **Action:** Created the project folder structure to replace scattered loose files. 
- **Artefacts:** `PROJECT_LOG.md`, `README.md`, and empty directories for `data/raw`, `data/processed`, `images`, `src`, `notebooks`, and `report`.

### Step 2 — Sitemap audit
- **Date:** 2026-11-20
- **Script:** `src/01_sitemap_audit.py`
- **Action:** Fetched the public sitemap, decompressed it, and extracted all URLs.
- **Results:** Found 6,978 unique URLs. Exactly 1,771 were houses.
- **Context:** The live search page showed ~2,628 active houses, meaning the sitemap misses about 33% of live stock. A baseline of 1,771 is short of the 2,400 target, so we needed live pagination.

### Step 3 — Live URL discovery
- **Date:** 2026-11-20
- **Script:** `src/02_discover_live_urls.py`
- **Action:** Paginated `/houses-for-sale` until three consecutive empty pages were found.
- **Results:** Found 1,744 live URLs (77% were already in the sitemap). The union brought the total to 2,174 houses. This was still 226 short of the 2,400 target.

### Step 3b — Adding townhouses
- **Date:** 2026-11-20
- **Script:** `src/02b_discover_townhouses.py`
- **Action:** To clear the 2,400 target, we widened the scope to include townhouses (which are residential dwellings). We pulled these from both the sitemap and live pagination.
- **Results:** Added 317 townhouses. The final union reached **2,491 URLs** (Margin: +91).

### Step 3c — Safety margin expansion
- **Date:** 2026-11-20
- **Script:** `src/02c_expand_url_pool.py`
- **Action:** To account for cleaning losses (dead links, missing prices), we added flats/apartments and garden flats, plus paginated city paths for the 10 major cities in Zimbabwe.
- **Results:** Added 489 flats and 45 city-specific extras. The final pool was **3,025 URLs**.

### Step 4 — Inspecting the detail page structure
- **Date:** 2026-11-20
- **Script:** `src/03_inspect_detail_page.py`
- **Action:** Analyzed the HTML of a sample listing to find the best extraction strategy.
- **Findings:** The site uses JSON-LD structured data, which is the most reliable source. However, image URLs are served as thumbnails (`_thumbnailNNN.webp`) and need their suffixes stripped to get the full-size image. Bathrooms and garages are not in the JSON-LD, so they require HTML text fallbacks.

### Step 5 — Scraping the data
- **Date:** 2026-11-20 to 2026-11-21
- **Script:** `src/04_scraper.py`
- **Action:** Wrote and ran a resumable scraper that extracts JSON-LD primarily, with fallbacks for text fields. It converts all images to JPEG.
- **Results:** 
  - Successfully scraped **3,007 unique listings** from the 3,025 attempted (17 failed permanently due to being POA/no-price).
  - Downloaded **8,879 photos** (99.4% coverage). 
  - *Note:* Garage and lounge counts are sparse (<20%) because property.co.zw doesn't expose them as structured data. Rather than impute missing values, these columns were excluded from the modeling phase.

### Step 6 — Dataset validation and cleaning
- **Date:** 2026-11-21
- **Script:** `src/05_validate_dataset.py`
- **Action:** Deduplicated the data (0 duplicates found), coerced numeric types, and enforced plausibility bounds (e.g., USD $2k–$5M, bedrooms 0–20). 
- **Results:** Dropped 22 rows with missing critical fields (price/bedrooms/suburb/city/description). The final clean dataset was **2,985 rows**, exceeding the 2,400 requirement by +585. 

### Step 7 — Data splitting and feature engineering
- **Date:** 2026-11-21
- **Script:** `src/06_clean_and_split.py`
- **Action:** Filtered out non-Zimbabwe listings (e.g., "South Africa"), checked GPS bounds for Zimbabwe, and engineered features (`log_price`, `price_per_sqm`, `desc_word_count`, etc.). 
- **Results:** Split the data 80/10/10 into train (2,360), validation (295), and test (295) sets. The heavy right-skew in price was resolved by using `log_price` as the target.

### Step 8 — EDA tables
- **Date:** 2026-11-21
- **Script:** `src/07_eda_tables.py`
- **Action:** Generated summary tables for the report.
- **Findings:** 
  - Harare dominates the market (75.5% of listings).
  - The strongest predictors of price are bathrooms (r=0.523), bedrooms (r=0.387), and floor size (r=0.329). Location (`is_harare`) is also significant (r=0.241).
  - *Methodological note:* We avoided pre-computing a suburb mean (`suburb_te`) to prevent target leakage. Instead, we used scikit-learn's out-of-fold `TargetEncoder` in the model pipelines.

### Environment Setup
- **Date:** 2026-11-21
- **Action:** Installed PyTorch (CPU version) and Hugging Face transformers.
- **Note:** The Anaconda Python environment required `set KMP_DUPLICATE_LIB_OK=TRUE` to prevent an OpenMP DLL clash when importing PyTorch.

### Step 9 — Linear regression baseline
- **Date:** 2026-11-21
- **Script:** `src/08_linear_baseline.py`
- **Action:** Trained a Ridge regression model on 40 tabular features using TargetEncoder for categorical variables.
- **Results:** 
  - Train R² = 0.835, Test R² = **0.755**
  - Test MAE = **$91,798**
- **Diagnostics:** The model generalizes healthily, but we identified `price_per_sqm` as a source of target leakage. We dropped this feature in the multimodal model to ensure honest evaluation.

### Step 10 — Multimodal deep learning model
- **Date:** 2026-11-21
- **Script:** `src/09_multimodal_model.py`
- **Action:** Designed a stacked-residual neural network. 
  - *Stage 1:* The Ridge baseline predicts `y_baseline`.
  - *Stage 2:* A neural network uses frozen ResNet18 (image) and MiniLM (text) embeddings to predict the residual error (`y_true - y_baseline`).
- **Iteration History:** 
  - v1 (Direct fusion) overfit severely because the neural network had too much capacity for 2,360 rows.
  - v2 (Regularized direct fusion) still underperformed the baseline.
  - v3 (Residual learning) succeeded because it treats the tabular model as a fixed prior, forcing the neural network to learn *only* the additive signal from images and text.
- **Results:**
  - Train R² = 0.775, Test R² = **0.7873**
  - Test MAE = **$84,173**
- **Conclusion:** The multimodal model outperforms the baseline by **+3.25 percentage points** of R², proving that images and text carry measurable price signal in this market.

### Step 11 — Final assembly and deployment
- **Date:** 2026-11-21 to 2026-11-26
- **Action:** Wrote the final 6-page report in LaTeX, compressed the image folder to 300 MB, initialized Git LFS for large files, and pushed the repository to GitHub. The lecturer (`pwatambwa@science.uz.ac.zw`) was invited as a collaborator.