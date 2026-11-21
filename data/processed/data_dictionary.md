# Data Dictionary — listings_clean.csv

| Column | Type | Description |
|---|---|---|
| listing_id | str | Unique ID (from URL slug, uppercased) |
| url | str | Source listing URL on property.co.zw |
| scrape_date | date | Date scraped (YYYY-MM-DD) |
| scrape_time | time | Time scraped (HH:MM:SS) |
| date_posted | date | Listing posted date (JSON-LD `datePosted`) |
| price_usd | float | Asking price in USD (JSON-LD `offers.price`) |
| price_currency_raw | str | Raw currency code from listing (retained for audit) |
| title | str | Listing headline (`<h1>`) |
| house_type | str | houses / townhouses / flats-apartments / garden-flats |
| bedrooms | int | Number of bedrooms (JSON-LD `numberOfBedrooms`) |
| bathrooms | int | Number of bathrooms (JSON-LD `numberOfBathroomsTotal`) |
| garages | int | Garage count, extracted from description (sparse ~10–15%) |
| lounges | int | Lounge count, extracted from description (sparse ~10–15%) |
| floor_size_sqm | float | Floor size (JSON-LD `floorSize`) |
| land_size_sqm | float | Land size, extracted from description (sparse ~10%) |
| city | str | Main city (from JSON-LD `addressRegion` mapped to canonical name) |
| suburb | str | Suburb (from JSON-LD `addressLocality`) |
| area | str | Wider area (from JSON-LD `addressRegion`) |
| latitude | float | GPS latitude (JSON-LD `geo`, ~50% coverage) |
| longitude | float | GPS longitude (JSON-LD `geo`, ~50% coverage) |
| description | str | Full description text (JSON-LD `description`) |
| agency_name | str | Listing agency name |
| agency_slug | str | Agency slug (for URL join) |
| n_photos_found | int | Number of photos in JSON-LD (may be > saved) |
| photo_files | str | Pipe-separated saved filenames in `images/` |
| borehole | 0/1 | Amenity flag from description text |
| swimming_pool | 0/1 | Amenity flag |
| solar_system | 0/1 | Amenity flag |
| generator | 0/1 | Amenity flag |
| electric_fence | 0/1 | Amenity flag |
| cctv | 0/1 | Amenity flag |
| alarm_system | 0/1 | Amenity flag |
| automated_gate | 0/1 | Amenity flag |
| cottage | 0/1 | Amenity flag |
| gazebo | 0/1 | Amenity flag |
| tennis_court | 0/1 | Amenity flag |
| study_room | 0/1 | Amenity flag |
| dining_room | 0/1 | Amenity flag |
| family_room | 0/1 | Amenity flag |
| walk_in_closet | 0/1 | Amenity flag |
| corner_stand | 0/1 | Amenity flag |
| gym | 0/1 | Amenity flag |
| solar_geyser | 0/1 | Amenity flag |
| smart_home | 0/1 | Amenity flag |

## Notes

- **Sparse columns** (`garages`, `lounges`, `land_size_sqm`) are retained in
  the raw dataset for completeness but should be **excluded from model
  features** because of high missingness (see limitations in the report).
- **Images** live in `images/`; filenames match `listing_id` + `_N.jpg`,
  matching the `photo_files` column.
- **Currency** was already filtered to USD during scraping; `price_currency_raw`
  is retained for audit only.
- **Outliers** flagged in `outliers_flagged.csv` are **not** removed from the
  cleaned dataset — the modelling notebook decides whether to trim them.
