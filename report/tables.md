# EDA Tables — HDSC405 House Price Project

_Generated: 2026-11-21 03:30:02_
_Source: train.csv + val.csv + test.csv (n = 2,950)_

## Table 1 — Dataset overview

| Attribute                 | Value                   | Notes                                              |
|:--------------------------|:------------------------|:---------------------------------------------------|
| Total listings (clean)    | 2,950                   | After Step 7 cleaning                              |
| Train / Val / Test        | 2,360 / 295 / 295       | 80/10/10 split, random_state=42                    |
| Numeric features          | 40                      | Continuous + binary flags                          |
| Categorical/text features | 9                       | city, suburb, house_type, description, photo paths |
| Photos available          | 2950                    | Every listing has ≥1 photo                         |
| GPS coordinates present   | 1574                    | Zimbabwe bounding box filter applied               |
| Source                    | property.co.zw          | Sitemap + live pagination + city paths             |
| Collection period         | 2026-11-20 → 2026-11-21 | Recorded per listing                               |


## Table 2 — Numeric descriptives

| variable        |   count |      mean |       std |     min |       25% |       50% |       75% |       95% |          max |
|:----------------|--------:|----------:|----------:|--------:|----------:|----------:|----------:|----------:|-------------:|
| price_usd       |    2950 | 290778    | 342413    | 4000    | 100000    | 185000    | 350000    | 850000    |      3.4e+06 |
| log_price       |    2950 |     12.14 |      0.93 |    8.29 |     11.51 |     12.13 |     12.77 |     13.65 |     15.04    |
| bedrooms        |    2950 |      3.87 |      1.41 |    1    |      3    |      4    |      4    |      6    |     18       |
| bathrooms       |    2669 |      2.49 |      1.42 |    1    |      2    |      2    |      3    |      5    |     13       |
| floor_size_sqm  |    2476 |    453.52 |    620.95 |   15    |    178.75 |    280    |    492.5  |   1500.25 |   4833       |
| land_size_sqm   |    1266 |   2721.76 |   6994.53 |   59    |    425.5  |   1237    |   3007.5  |   8376.75 | 157828       |
| desc_word_count |    2950 |     25.68 |     11.01 |    6    |     23    |     25    |     27    |     29    |    155       |


## Table 3 — Categorical distribution

| variable   | category         |   count | share   |
|:-----------|:-----------------|--------:|:--------|
| city       | Harare           |    2227 | 75.5%   |
| city       | Bulawayo         |     300 | 10.2%   |
| city       | Ruwa             |      99 | 3.4%    |
| city       | Chitungwiza      |      66 | 2.2%    |
| city       | Norton           |      39 | 1.3%    |
| city       | Victoria Falls   |      31 | 1.1%    |
| city       | Mutare           |      25 | 0.8%    |
| city       | Gweru            |      22 | 0.7%    |
| city       | Kariba           |      21 | 0.7%    |
| city       | Chinhoyi         |      13 | 0.4%    |
| city       | Nyabira          |       9 | 0.3%    |
| city       | Christon Bank    |       9 | 0.3%    |
| city       | Beitbridge       |       8 | 0.3%    |
| city       | Damofalls        |       7 | 0.2%    |
| city       | Kadoma           |       7 | 0.2%    |
| city       | Marondera        |       7 | 0.2%    |
| city       | Masvingo         |       7 | 0.2%    |
| city       | Binga            |       5 | 0.2%    |
| city       | Lake Chivero     |       5 | 0.2%    |
| city       | Kwekwe           |       4 | 0.1%    |
| city       | Bindura          |       4 | 0.1%    |
| city       | Beatrice         |       4 | 0.1%    |
| city       | Seke             |       3 | 0.1%    |
| city       | Chegutu          |       2 | 0.1%    |
| city       | Redcliff         |       2 | 0.1%    |
| city       | Chiredzi         |       2 | 0.1%    |
| city       | Nyanga           |       2 | 0.1%    |
| city       | Chimanimani      |       2 | 0.1%    |
| city       | Centenary        |       2 | 0.1%    |
| city       | Chivhu           |       2 | 0.1%    |
| city       | Vumba            |       2 | 0.1%    |
| city       | Juliasdale       |       2 | 0.1%    |
| city       | Msuna            |       2 | 0.1%    |
| city       | Banket           |       1 | 0.0%    |
| city       | Rusape           |       1 | 0.0%    |
| city       | Mozambique       |       1 | 0.0%    |
| city       | Gwanda           |       1 | 0.0%    |
| city       | Shamva           |       1 | 0.0%    |
| city       | Deka             |       1 | 0.0%    |
| city       | Zvishavane       |       1 | 0.0%    |
| city       | Mazowe           |       1 | 0.0%    |
| house_type | houses           |    2171 | 73.6%   |
| house_type | flats-apartments |     332 | 11.3%   |
| house_type | townhouses       |     311 | 10.5%   |
| house_type | garden-flats     |     136 | 4.6%    |


## Table 4 — Correlations with log_price (train+val+test)

| feature               |   correlation_with_log_price |
|:----------------------|-----------------------------:|
| bathrooms             |                        0.523 |
| bedrooms              |                        0.387 |
| floor_size_sqm        |                        0.329 |
| land_size_sqm         |                        0.31  |
| is_harare             |                        0.241 |
| type_flats_apartments |                       -0.093 |
| type_townhouses       |                        0.083 |
| has_gps               |                        0.075 |
| swimming_pool         |                        0.07  |
| has_floor_size        |                       -0.059 |
| is_bulawayo           |                       -0.044 |
| electric_fence        |                       -0.032 |
| type_houses           |                        0.026 |
| solar_system          |                        0.012 |
| has_land_size         |                        0.008 |
| borehole              |                       -0.005 |
| desc_word_count       |                        0.004 |


## Table 5 — Missing data

| column         | missing_share   |
|:---------------|:----------------|
| land_size_sqm  | 57.1%           |
| latitude       | 46.6%           |
| longitude      | 46.6%           |
| floor_size_sqm | 16.1%           |
| price_per_sqm  | 16.1%           |
| bathrooms      | 9.5%            |


## Table 6 — Median price by city and house type

| group      | category         |   count |   median |   mean |    p25 |    p75 |
|:-----------|:-----------------|--------:|---------:|-------:|-------:|-------:|
| city       | Christon Bank    |       9 |   520000 | 691111 | 450000 | 650000 |
| city       | Lake Chivero     |       5 |   450000 | 377000 | 320000 | 450000 |
| city       | Victoria Falls   |      31 |   345000 | 374064 | 235000 | 550000 |
| city       | Vumba            |       2 |   315000 | 315000 | 282500 | 347500 |
| city       | Nyanga           |       2 |   275000 | 275000 | 262500 | 287500 |
| city       | Mutare           |      25 |   220000 | 251800 | 150000 | 390000 |
| city       | Harare           |    2227 |   210000 | 325080 | 120000 | 400000 |
| city       | Msuna            |       2 |   195000 | 195000 | 172500 | 217500 |
| city       | Kariba           |      21 |   195000 | 299000 | 150000 | 300000 |
| city       | Masvingo         |       7 |   185000 | 216142 |  42500 | 350000 |
| house_type | townhouses       |     311 |   240000 | 310196 | 150000 | 350000 |
| house_type | houses           |    2171 |   190000 | 308443 |  95000 | 400000 |
| house_type | garden-flats     |     136 |   160000 | 176856 | 115000 | 212500 |
| house_type | flats-apartments |     332 |   150000 | 203737 |  90000 | 225000 |
