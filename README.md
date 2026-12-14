# Romanian Electricity Consumption Forecast

A beginner-friendly machine-learning project that forecasts Romania’s electricity consumption one hour ahead. The notebook compares four regression models on a chronological validation period, evaluates the selected model on later unseen data, and creates a simple status page with an optional recommendation code.

> **Project scope:** This is an educational forecasting prototype. Its recommendation thresholds are configurable examples; they are not official grid alerts, and the project does not measure energy savings or make grid-control decisions.

## The problem

Electricity demand changes throughout the day and across seasons. A short-term estimate can help people and organizations plan flexible electricity use and can provide a simple view of expected demand for the next hour.

The model predicts the dataset’s **`Consumption` value for the next hour, in MW**. This is a time-series forecasting task implemented as supervised regression: each training row combines past measurements and known calendar information to estimate a numeric target. Production is included as historical input data; the model does **not** predict `Consumption - Production`.

```mermaid
flowchart LR
    A[Hourly public dataset] --> B[Build time-aware features]
    B --> C[Train and compare models]
    C --> D[Forecast consumption]
    D --> E[Status page and JSON API]
```

## Dataset

The notebook reads the demo CSV directly from GitHub repository, so a separate local dataset download is not required.

- **Original dataset:** [Hourly Electricity Consumption and Production on Kaggle](https://www.kaggle.com/datasets/stefancomanita/hourly-electricity-consumption-and-production)
- **CSV used by the notebook:** [electricityConsumptionAndProductioction.csv](https://raw.githubusercontent.com/rxr20/Simple-Machine-Learning-Public-Datasets/refs/heads/main/Electricity%20Consumption/electricityConsumptionAndProductioction.csv)

The saved notebook run inspected **62,810 hourly records** from **2019-01-01 through 2026-03-14**, with ten columns. Values are reported in MW; each row represents an hour.

| Column | Meaning |
|---|---|
| `DateTime` | Timestamp for the observation |
| `Consumption` | Electricity consumed during that hour; this is the prediction target |
| `Production` | Total electricity production |
| `Nuclear` | Production from nuclear energy |
| `Wind` | Production from wind |
| `Hydroelectric` | Production from hydroelectric sources |
| `Oil and Gas` | Production from oil and gas |
| `Coal` | Production from coal |
| `Solar` | Production from solar energy |
| `Biomass` | Production from biomass |

### Data observations

The inspected CSV had no missing values in its recorded fields. It contained 11 duplicate timestamps, which the notebook combines by averaging the measurements for each timestamp. The hourly timeline also has gaps; missing hours are left missing rather than interpolated, and rows without the history needed for features are excluded from model training. The timestamps do not include timezone offsets, so repeated local hours cannot be distinguished reliably.

## Explore the data

The notebook checks the first rows, data types, descriptive statistics, missing values, duplicate timestamps, date range, and gaps in the hourly timeline. Its EDA includes more than five charts: consumption and production over time, long-term monthly averages, average consumption by calendar month, a consumption histogram, hour-by-weekday patterns, generation mix, consumption versus production, and a correlation overview.

A few patterns visible in the charts:

- Most hourly consumption readings are between roughly 5,000 and 7,000 MW.
- Weekday demand is generally higher than weekend demand, with strong evening peaks.
- Consumption and total production tend to move in similar patterns; monthly demand also varies seasonally.

<details>
<summary>View selected EDA charts</summary>

**Consumption and production over time**

![Consumption and production over time](public/resources/img/consum-vs-productie.jpg)

**Distribution of hourly consumption**

![Distribution of hourly consumption](public/resources/img/distributia-consumului.jpg)

**Average consumption by hour and weekday**

![Average consumption by hour and weekday](public/resources/img/consum-ora-zi-saptamana.jpg)

**Long-term consumption changes**

![Monthly average consumption over time](public/resources/img/fluctuatia-consumului.jpg)

**Average consumption by calendar month**

![Average consumption for each calendar month](public/resources/img/nivel-consum-lunar.jpg)

</details>

## Preprocessing and features

The notebook parses timestamps and numeric columns, groups duplicate timestamps, and reindexes the data to an hourly timeline. It does not fill missing hours with synthetic measurements. Numeric tree-model inputs do not need feature scaling, and the project has no categorical columns that need one-hot encoding.

The target at hour *t* is `Consumption` at *t*. The model receives **38 features**, built so measured inputs come from before the target hour; calendar values for the target hour are known in advance:

- **Recent consumption (6):** lags of 1, 2, 3, 24, 48, and 168 hours.
- **Rolling demand statistics (6):** mean and standard deviation over the previous 6, 24, and 168 hours.
- **Production history (16):** total production and each of the seven production sources, lagged by 1 and 24 hours.
- **Calendar and seasonality (10):** hour, weekday, month, weekend flag, and cyclical sine/cosine encodings for hour, weekday, and year.

This setup prevents future consumption or production measurements from being used to predict the target. It also lets the models use daily, weekly, and seasonal patterns.

## Training and evaluation

Rows stay in chronological order and are divided into **70% train, 15% validation, and 15% test**. The validation period is used to compare parameter variants and select a model. The latest test period is held back for the final comparison. After that evaluation, the chosen model is refit on train plus validation for the test result; the final next-hour forecast is produced by fitting on all currently available labeled history.

Three simple seasonal baselines are compared with four tree-based regressors:

| Model | Why it is included |
|---|---|
| XGBoost | Gradient-boosted trees can learn nonlinear patterns in tabular lag and calendar features. Its training and validation RMSE are plotted during boosting. |
| Extra Trees | A randomized tree ensemble provides a strong nonlinear model for comparison. |
| HistGradientBoosting | Scikit-learn’s histogram-based gradient boosting provides another efficient tree model. |
| LightGBM | A gradient-boosted tree implementation designed for efficient learning on tabular data. |

Two tuned parameter variants per model family are compared with its original settings on validation. The validation leaderboard and final test table are sorted by MAE. **MAE chooses the validation winner; RMSE and R² are additional comparison metrics.** No random shuffling is used because it would mix past and future observations.

### Reported results

These are the values shown in the project’s saved evaluation and presentation; they may change if the CSV is updated and the notebook is rerun.

| Test-set model | MAE (MW) | RMSE (MW) | R² |
|---|---:|---:|---:|
| **Selected: Tuned LightGBM** | **113.963** | **194.272** | **0.969** |
| Previous-hour baseline | 248.024 | 329.567 | 0.911 |
| Same-hour-last-week baseline | 464.880 | 749.662 | 0.538 |
| Same-hour-yesterday baseline | 491.606 | 772.925 | 0.508 |

**How to read the metrics:** MAE is the average absolute prediction error, in MW. RMSE is also in MW and penalizes larger errors more strongly. R² compares the model with a simple mean prediction; it has no unit and **is not an accuracy percentage**. In the recorded test run, the selected model’s MAE was about 134 MW lower than the previous-hour baseline’s MAE. This is an evaluation comparison, not a measured financial or energy-saving result.

![Final model and baseline results on the test set](public/resources/img/rezultate-finale-test.jpg)

## Forecast output and status app

The final notebook section makes a next-hour forecast and saves `predictionHour` and `estimatedConsumption` to [`public/resources/result.json`](public/resources/result.json). The notebook also creates a forecast chart with an empirical error range based on the 90th percentile of absolute test errors. That range is a historical reference, **not a guaranteed confidence interval**.

The local status page reads the forecast and [`public/resources/config.json`](public/resources/config.json). Its example thresholds are:

| Code | Forecasted consumption |
|---|---:|
| Green | below 5,500 MW |
| Yellow | 5,500 to below 6,500 MW |
| Orange | 6,500 to below 8,000 MW |
| Red | 8,000 MW or above |

The thresholds and Romanian recommendations are configurable in `config.json`. These codes are a simple presentation layer over the forecast, not an assessment of grid reliability.

The local server also exposes two GET endpoints:

| Endpoint | Purpose |
|---|---|
| `/api/v1/status` | Returns whether the local service is operational and the response time. |
| `/api/v1/latest` | Returns the latest forecast, time interval, status code, and recommendation. |

Example `/api/v1/latest` response:

```json
{
  "predictionHour": "2026-03-15T00:00:00",
  "estimatedConsumption": 5378.0,
  "day": "Duminică",
  "startTime": "2026-03-15T00:00:00",
  "endTime": "2026-03-15T01:00:00",
  "codeType": "green",
  "status": "Cod Verde",
  "subtitle": "Consum scăzut de energie electrică",
  "recommendation": "Consumul estimat se încadrează în parametrii normali. Poți folosi energia electrică în mod obișnuit.",
  "unit": "MW"
}
```

## Run the project

### Google Colab

1. Open `forecast.ipynb` in Google Colab.
2. Run the notebook from top to bottom.
3. The CSV is loaded directly from its public raw GitHub URL. A local copy of the dataset is not needed for training.

### Windows local app

Run `run.bat` from the project folder. It prepares the project virtual environment and dependencies, starts the local server, and runs the notebook to generate the latest forecast.

- Status page: <http://127.0.0.1:8099/>
- Presentation: <http://127.0.0.1:8099/prezentare.html>
- API reference: <http://127.0.0.1:8099/api.html>
- API status: <http://127.0.0.1:8099/api/v1/status>
- Latest forecast: <http://127.0.0.1:8099/api/v1/latest>

To refresh the forecast without restarting the server, run:

```powershell
.\.venv\Scripts\python.exe cron.py
```

The notebook can also be run directly in a Python environment with the packages listed in [`requirements.txt`](requirements.txt). The local HTML app and API require the included Python server; a static GitHub file preview does not run these API routes.

## Project files

```text
forecast.ipynb                 Data exploration, feature engineering, training, evaluation, and forecast
server.py                      Serves the local website and API routes
cron.py                        Executes the notebook to refresh forecast outputs
run.bat                        Prepares and starts the local Windows app
requirements.txt               Python dependencies
public/
  index.html                   Forecast status page
  api.html                     API documentation
  prezentare.html              Romanian project presentation
  resources/
    config.json                Status thresholds and recommendation text
    result.json                Latest forecast written by the notebook
    img/                       Presentation and model-result graphics
```

## Limitations

- This is a one-hour-ahead forecast based on the fields and history in this dataset. Weather, holidays, electricity prices, planned outages, and other operational information are not included.
- The dataset timestamps have no timezone offset. Duplicate local timestamps are averaged, so daylight-saving repeated hours cannot be told apart.
- Grid demand and generation patterns change over time; performance should be reevaluated as new data becomes available.
- The evaluation metrics describe this held-out test period. They do not guarantee future performance or prove a particular cost saving.

## How this project addresses the course brief

| Course requirement | Project evidence |
|---|---|
| Define a problem and practical context | One-hour Romanian electricity consumption forecast and status-page use case |
| Public dataset, source, fields | Kaggle source, linked CSV, column descriptions, and inspected row count above |
| EDA and observations | Dataset inspection plus multiple charts and written observations in the notebook |
| Preprocessing | Timestamp handling, duplicate aggregation, missing-hour handling, and leakage-safe features |
| Train and compare models | Four regressor families, tuned variants, and seasonal baselines |
| Monitor training | XGBoost train/validation RMSE chart across boosting rounds |
| Evaluate regression | MAE, RMSE, R², actual-versus-predicted and residual diagnostics |
| Compare and choose a final model | Validation leaderboard selected by MAE, followed by held-out test evaluation |
| README and runnable project | This guide, Colab notebook, and local Windows app/API |