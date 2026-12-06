# Automated Rental Market Analyser

A tool that estimates the market rent of a London property and tells a property manager whether their current rent is fairly priced, under-priced or over-priced. It uses a Gradient Boosting regression model trained on London rental listings, served through a Flask API and web app, and a scraper that collects live listings from OpenRent to track median rent by postcode area.

Module: CMP-X316-0 AI Implementation and Impact in Software Engineering
Author: Azlan Rashid

## Project structure

```
rental-analyser/
├── app/
│   ├── api.py               Flask API that serves the model (port 5001)
│   ├── webapp.py            Flask web app: login, input, results, trends (port 5000)
│   ├── model/               Saved Gradient Boosting pipeline (rent_model.joblib)
│   └── templates/           HTML pages
├── data/
│   ├── raw/                 Original Kaggle dataset
│   ├── processed/           Cleaned datasets used for modelling
│   └── scraped/             Listings collected by the scraper
├── figures/                 Charts and app screenshots used in the report
├── notebooks/
│   ├── 01_task1_data_preparation.ipynb
│   ├── 02_task2_task3_modelling_evaluation.ipynb
│   └── 03_task4_api_test.ipynb
├── scraper/
│   ├── scraper.py           OpenRent scraper
│   └── run_scraper.bat      Launcher used by Windows Task Scheduler
├── README.md
└── requirements.txt
```

## Setup

Requires Python 3. Install the packages with:

```
pip install -r requirements.txt
```

## How to run

**1. Notebooks.** Run them in order (01, 02, 03). Notebook 01 cleans the data, notebook 02 trains, tunes and evaluates the models and saves the best one to `app/model/`, and notebook 03 tests the API (the API must be running).

**2. API.** In a terminal:
```
cd app
python api.py
```
Runs on http://127.0.0.1:5001

**3. Web app.** In a second terminal:
```
cd app
python webapp.py
```
Open http://127.0.0.1:5000 and log in with:
- Username: `manager`
- Password: `rent2026`

**4. Scraper.**
```
cd scraper
python scraper.py
```
Collects current listings from OpenRent and saves them to `data/scraped/`. Run `python scraper.py test` to test the parser offline on a saved page.

## Data

- Original dataset: [London Property Rental Dataset (Kaggle)](https://www.kaggle.com/datasets/psgpyc/london-property-rental)
- Processed dataset: https://github.com/azlanr1/rental-analyser/blob/main/data/processed/rent_cleaned.csv
- Repository: (https://github.com/azlanr1/rental-analyser)