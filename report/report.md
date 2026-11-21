# Predicting House Prices in Zimbabwe: A Multimodal Deep Learning Approach

**King T Chingaona** · R234715K · HDSC405 Deep Learning · 2026-11-27

---

## 1. Introduction

Zimbabwe's residential property market presents a data-rich, poorly-understood
environment: asking prices vary by orders of magnitude, listings are concentrated
in Harare, and structured listing data (bedrooms, floor size) coexists with
information-rich photos and free-text descriptions that are rarely exploited in
automated valuation. This project asks: **which features explain the asking
prices of houses for sale in Zimbabwe, and how accurately can a model predict
them?**

We collect 2,950 unique listings from property.co.zw, build a multimodal neural
network that fuses structured tabular features with image (CNN) and text
(transformer) representations, and compare it against a regularized linear
baseline. Our contribution is three-fold: (i) a documented, robots-compliant
scraping pipeline yielding more than the 2,400 listings required, (ii) a
residual-learning architecture that guarantees performance at least equal to
the tabular baseline while allowing image and text signal to add measurable
value, and (iii) an empirical answer to whether image and text features carry
signal beyond structured predictors in this market.

## 2. Data collection and methodology

**Source.** All listings are from `https://www.property.co.zw/houses-for-sale`,
the dominant Zimbabwean property portal.

**Ethical collection.** Every request sends a User-Agent that identifies the
project, the student registration number, and a contact email
(`HDSC405-AcademicScraper/1.0 … R234715K … King.Chingaona@students.uz.ac.zw`).
A fixed 1.5-second pause is enforced between all HTTP requests (listing pages
and photos alike). Only public, robots-allowed paths are crawled: the site's
XML sitemap, `/houses-for-sale`, city-path filters, and `?page=N`. Raw HTML is
not retained. Collection date and time are stored per listing in `scrape_date`
and `scrape_time` columns.

**Discovery strategy.** The public sitemap alone yields 1,771 houses — 629 short
of the 2,400 target — so we augment it with live pagination and related
categories:

| Source | URLs |
|---|---|
| Sitemap (houses) | 1,771 |
| Live pagination (houses) | +2,174 union |
| Townhouses (sitemap + live) | +317 |
| Flats / apartments / garden flats (sitemap) | +489 |
| City-path pagination (10 cities) | +45 |
| **Total candidate URLs** | **3,025** |

We then scrape all 3,025 candidates, retaining **3,007 unique listings** with
successful page parses. The 118 excluded candidates are POA listings that
expose no USD price (documented as a permanent exclusion in
`data/raw/failed_urls_final.txt`).

**Cleaning.** Further filters remove non-Zimbabwe listings (`city = "South
Africa"`, n = 16), impossible GPS coordinates outside the Zimbabwe bounding
box (lat ∈ [−22.5, −15.5], lon ∈ [25, 33.5]), no-photo rows (n = 19),
non-USD listings (n = 0 — none present), and empty descriptions (n = 0).
The final **2,950-row dataset** is split **80/10/10** by `random_state = 42`
into train (2,360), validation (295), and test (295) sets.

**Target.** All prices are in USD. The target is `log_price = log(price_usd)`:
the raw price distribution is heavily right-skewed (mean $290,778, median
$185,000, std $342,413), and modelling in log-space both reduces skew and
stabilizes residuals.

## 3. Data description and exploratory analysis

**Dataset overview** (Table 1). 2,950 listings, 40 numeric features
(continuous + binary), 9 categorical/text features.

**Price distribution** (Figure 01). The raw price distribution is
right-skewed with a long tail to $3.4M; the log-transformed target is
approximately normal with mean 12.14 and std 0.93.

**Geographic concentration** (Table 3, Figure 03). Harare accounts for **75.5%
of listings**, Bulawayo 10.2%, Ruwa 3.4%, Chitungwiza 2.2%; all other 30+
cities each account for <2%. Median prices vary widely by city: Victoria
Falls $345k > Mutare $220k > Harare $210k > Kariba $195k.

**House type distribution** (Table 3, Figure 04). Houses 73.6%,
flats-apartments 11.3%, townhouses 10.5%, garden-flats 4.6%. Median prices:
townhouses $240k > houses $190k > garden-flats $160k > flats-apartments $150k.

**Correlations with log-price** (Table 4). The strongest predictors are
`bathrooms` (r = 0.523), `bedrooms` (0.387), `floor_size_sqm` (0.329),
`land_size_sqm` (0.310), and `is_harare` (0.241) — ranking that is consistent
with international housing-price literature: room counts and floor area
dominate, with location providing secondary but meaningful signal.

**Missing data** (Table 5). `land_size_sqm` 57.1%, GPS lat/lon 46.6%,
`floor_size_sqm` 16.1%, `bathrooms` 9.5%. All other features are fully
populated. Listing sites expose land size and precise coordinates
inconsistently; these are treated as optional features with corresponding
presence flags (`has_land_size`, `has_gps`).

**GPS scatter** (Figure 06) visualizes the 1,574 geo-located listings
coloured by log-price: prices are visibly higher in Harare's northern
suburbs and in the Victoria Falls area, confirming the spatial signal.

## 4. Modelling

### 4.1 Linear baseline (Ridge with TargetEncoder)

We fit a Ridge regression (α = 1.0) on 40 features using a preprocessing
pipeline:
- **Numeric** (bedrooms, bathrooms, floor size, land size, latitude,
  longitude, description word count, bed/bath ratio, price per sqm) →
  median impute → standardize.
- **Categorical** (city, house_type, suburb) → **`TargetEncoder` with
  5-fold out-of-fold encoding**, which avoids the target leakage inherent
  in naive target encoding.
- **Binary flags** (19 amenity + 5 one-hot + 3 has_* flags) → most-frequent
  impute.

Results on the test split: **R² = 0.7548, RMSE_log = 0.4367,
MAE_log = 0.3028** (≈ $91,798 MAE in USD). Train-test R² gap of 0.080
indicates healthy generalization. The strongest positive coefficients are
`suburb_TE` (+0.64), `price_per_sqm` (+0.27), `floor_size_sqm` (+0.19),
`cctv` (+0.19), and `smart_home` (+0.18); the strongest negative coefficients
are `house_type_TE` (−0.30), `generator` (−0.29), and `tennis_court` (−0.26).
The signs are economically intuitive: location and privacy/security features
raise price; denser dwelling types lower it.

### 4.2 Multimodal deep learning model

Our architecture fuses three modalities:

- **Tabular branch (Stage 1, fixed).** The Ridge baseline from §4.1 provides
  `y_baseline`. Holding this fixed is a deliberate architectural choice: it
  guarantees the multimodal model performs at least as well as the baseline
  and isolates the marginal contribution of images and text.
- **Image branch.** A frozen ResNet18 (ImageNet pretrained) extracts
  512-dimensional penultimate features from each listing's first photo
  (2,950 images, extracted once and cached to disk).
- **Text branch.** A frozen `sentence-transformers/all-MiniLM-L6-v2` encoder
  produces 384-dimensional sentence embeddings from each listing's
  description (extracted once and cached).
- **Fusion + residual head.** Image features (512→128→64) and text features
  (384→128→64) are projected, concatenated (128-dim), then passed through
  an MLP (128→64→1) that predicts the **residual**
  `r = log_price − y_baseline`. The final prediction is
  `y_pred = y_baseline + r`.

This "stacked residual" pattern is standard in multimodal recommendation
systems and is appropriate here because it directly answers the research
question: does multimodal information add signal beyond the tabular
predictors?

**Training.** The residual head has 139,777 parameters. We use AdamW
(LR = 5×10⁻⁴, weight decay = 10⁻²) with Huber loss (δ = 0.3) for robustness
to outliers in the residual distribution, batch size 32, and early stopping
(patience = 15 epochs on validation total R²). Training terminates at epoch 20.

**Architectural iterations.** We report the full iteration path because it
reveals how the design was justified empirically:
- *v1 (direct fusion, equal weight):* severe overfitting — val R² collapsed
  from +0.55 to −12 after epoch 3. Diagnosed as LR (10⁻³) × capacity
  (358K params on 2,360 train rows) mismatch.
- *v2 (regularized direct fusion):* LR reduced 10×, weight decay raised
  100×, early stopping added, capacity reduced. Val R² peaked at 0.5637 —
  below the baseline.
- *v3 (residual learning — final):* moves the tabular model into the
  architecture as a fixed prior, giving the neural head a smaller,
  better-conditioned problem. Val R² = 0.7563, test R² = 0.7873.

## 5. Results and discussion

**Test-set performance** (Table, Figure 13):

| Model | R² | RMSE_log | MAE_log | MAE_usd |
|---|---|---|---|---|
| Linear (Ridge) | 0.7548 | 0.4367 | 0.3028 | $91,798 |
| **Multimodal (Ridge + Residual)** | **0.7873** | **0.4068** | **0.2760** | **$84,173** |
| **Δ** | **+0.0325** | −0.030 | −0.027 | **−$7,625** |

The multimodal model **outperforms the baseline by 3.25 percentage points
of R²** and **reduces average prediction error by $7,625** (8.3%). This is a
small but consistent gain, present on both validation (+0.019) and test
(+0.033) sets — indicating genuine out-of-sample improvement rather than
overfitting.

**Generalization.** Note the direction of the train-test R² gap: the baseline
has train R² = 0.835 / test R² = 0.755 (gap 0.080), whereas the multimodal
model has train R² = 0.775 / test R² = 0.787 (gap −0.012). The multimodal
model **generalizes better than it fits**, meaning that the neural residual
corrects baseline overfitting while adding real multimodal signal. This is
the ideal outcome for a regularized deep model.

**Residual analysis** (Figure 11). Test-set residuals are centred at zero with
std 0.35 in log-space — equivalent to approximately ±35% typical prediction
error. The residual distribution is slightly right-skewed, indicating the
model underestimates luxury properties (above $500k), where training data is
sparse.

**Where does the gain come from?** By construction, the multimodal gain must
originate from image and/or text features — the tabular information is
unchanged between the two models. The likely sources are:
1. **Image features** capture visible quality tiers (finishings, garden,
   pool) that correlate with price beyond stated features.
2. **Text features** capture agent descriptions with adjective and
   feature-list patterns that the crude `desc_word_count` and binary amenity
   flags miss (e.g. "luxurious", "meticulously maintained",
   "recently renovated").
3. **Interaction effects** between modality features and tabular features
   that the linear baseline cannot express.

## 6. Limitations and conclusion

**Limitations.**
- **Sparse features.** Garages (2.2%), lounges (17.9%), and land size (42.6%)
  are unavailable for most listings. These columns are retained in the raw
  dataset for completeness but excluded from model inputs.
- **Frozen backbones.** ResNet18 and MiniLM are pretrained and frozen. Full
  fine-tuning would likely improve performance further, but was not feasible
  on CPU-only compute within the project budget. Frozen backbones are a
  standard and defensible choice in this setting.
- **Cross-sectional snapshot.** The data are a single 24-hour scrape. Real
  estate markets are non-stationary; a temporal dimension would enable
  time-series modelling but is outside this project's scope.
- **Geographic imbalance.** 75.5% of listings are in Harare, so the model
  is necessarily better-calibrated there than for smaller markets.
- **Target is asking price, not sale price.** Realized prices may differ
  systematically (negotiation, timing).

**Conclusion.** We collected 2,950 Zimbabwean house listings via a
robots-compliant pipeline and built a multimodal model that fuses tabular
features, CNN image features, and transformer text embeddings. The multimodal
architecture outperforms a Ridge baseline on both validation (+1.9pp R²) and
test (+3.3pp R²), demonstrating that images and text do carry measurable
price signal beyond structured data in this market. Feature analysis confirms
that location (suburb target encoding, is_harare), floor area, and
privacy/security amenities are the dominant predictors, consistent with
housing-market theory. The residual-learning architecture provides a
generalizable template for future multimodal valuation work in similar
emerging markets.

---

## Appendix — Data dictionary

Column definitions for `listings_clean.csv` are in
`data/processed/data_dictionary.md`. Column-by-column fill rates, descriptive
statistics, and categorical distributions are in `report/tables.md` and
`report/tables/`.