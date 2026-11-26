# HDSC405 — Predicting House Prices in Zimbabwe

**King T Chingaona** · R234715K · HDSC405 Deep Learning · University Of Zimbabwe · 2026-11-27 

**Code repository:** https://github.com/KingChingaona/hdsc405-house-price-prediction

This project explores how accurately we can predict the asking prices of residential properties in Zimbabwe by combining standard house features (like bedrooms and location) with the actual photos and text descriptions from the listings.

We collected 2,950 unique listings from property.co.zw using a custom web scraper. Note that the original brief asked for 6,000 listings, but a revised requirement of 2,400 was communicated by the course supervisor. Our cleaned dataset of 2,950 listings comfortably exceeds this revised target by 550.

The model is a three-branch neural network. It uses structured tabular data (bedrooms, floor size, location), frozen ResNet18 image features extracted from the photos, and frozen MiniLM text embeddings from the descriptions. By using a stacked-residual approach (a Ridge baseline plus a neural correction), the multimodal model achieves a test R² of 0.7873. This is an improvement of +3.25 percentage points over the Ridge baseline alone (R² = 0.7548).

The repository is organized to keep the data, code, and results separate. The final cleaned dataset (listings_clean.csv, the 80/10/10 train/val/test splits, and the data dictionary) lives in data/processed/. The house photos are saved in images/, named using the pattern {listing_id}_{n}.jpg so they can be matched back to the CSV. All the collection, cleaning, and modeling scripts are in src/, numbered from 01 to 09 so they can be run in order. The interactive Jupyter versions of those scripts are in notebooks/. Finally, the report/ folder contains the final 6-page PDF, the LaTeX source, and all the generated figures and tables. (There are also intermediate files in data/raw/, but those are excluded from Git to keep things clean).

To run the code, you will need Python installed. Install the dependencies with:

    python -m pip install -r requirements.txt

If you are running this in an Anaconda environment, you also need to set this environment variable once per terminal session to avoid an OpenMP DLL clash with PyTorch:

    set KMP_DUPLICATE_LIB_OK=TRUE

The scripts in src/ should be run in numerical order. They are designed to be resumable, so if the connection drops or the script is stopped, you can just run it again. To collect the data and build the models from scratch, run these commands:

    python src\01_sitemap_audit.py
    python src\02_discover_live_urls.py
    python src\02b_discover_townhouses.py
    python src\02c_expand_url_pool.py
    python src\03_inspect_detail_page.py
    python src\04_scraper.py
    python src\05_validate_dataset.py
    python src\06_clean_and_split.py
    python src\07_eda_tables.py
    python src\08_linear_baseline.py
    python src\09_multimodal_model.py

The full scrape (04_scraper.py) and the multimodal feature extraction (09_multimodal_model.py) take the longest on their first run (roughly 90 and 20 minutes respectively). Subsequent runs use local caches. If you prefer to look at the analysis interactively, the notebooks/ folder mirrors these scripts—just run jupyter notebook in the project root.

On the methodology side, the scraper identifies itself in the User-Agent header and pauses for 1.5 seconds between every request. It only crawls public, robots-allowed paths, and the collection date is saved for every listing. After cleaning, the 2,950 listings are split 80/10/10 into train (2,360), validation (295), and test (295) sets. The linear baseline is a Ridge regression using 40 features (8 numeric, 3 categorical encoded via TargetEncoder, and 29 binary flags) predicting the log-price. The multimodal model uses that baseline's predictions and trains a neural network to predict the residual (the error) using the image and text features.

If you want to look at the results quickly, check the report/report.pdf for the findings, PROJECT_LOG.md for the step-by-step audit trail of how the project was built, data/processed/data_dictionary.md for the column definitions, or report/model_comparison.csv for the raw metrics.

King T Chingaona — king.chingaona@students.uz.ac.zw