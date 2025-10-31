# Water Pipe Leak Detection from Satellite Imagery

This project identifies sections of a water distribution network with a high probability of leaks by analyzing Synthetic Aperture Radar (SAR) and optical satellite imagery. It detects moisture anomalies near pipelines, filters out false positives from rain events, and prioritizes segments for on-site inspection.

## Table of Contents

- [Features](#features)
- [Methodology](#methodology)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Authentication](#authentication)
- [Configuration](#configuration)
- [Usage](#usage)
- [Limitations](#limitations)

## Features

- **Multi-sensor Approach**: Primarily uses Sentinel-1 SAR data, supplemented with Sentinel-2 optical imagery to confirm surface moisture.
- **Automated Data Acquisition**: Downloads and processes recent satellite data via Google Earth Engine (primary) or Copernicus Data Space Ecosystem (fallback).
- **Rainfall Filtering**: Integrates GPM IMERG or CHIRPS precipitation data to reduce false positives caused by weather events.
- **Anomaly Detection**: Identifies moisture anomalies by comparing a recent time window to a historical baseline.
- **Prioritization**: Ranks pipeline segments by a final score that incorporates anomaly intensity, persistence, and pipe age.
- **GIS Export**: Generates KML, GeoJSON, and CSV files for easy integration with GIS software and operational planning.

## Methodology

The pipeline follows these steps:
1.  **Ingest**: Reads a KML file containing the water pipe network geometry and attributes.
2.  **Data Acquisition**: Fetches Sentinel-1 (SAR), Sentinel-2 (Optical), and precipitation data for the area of interest over a baseline and a recent time window.
3.  **Preprocessing**: Calibrates SAR data, applies terrain correction, filters speckle, and creates analysis-ready composites.
4.  **Anomaly Calculation**: Calculates a robust z-score for each pixel, representing the deviation of recent soil moisture from the historical norm.
5.  **Masking**: Filters out permanent water bodies, steep slopes, and urban artifacts to reduce false positives.
6.  **Scoring**: Samples anomaly values along each pipe segment, weighting by distance to the pipe axis. A final score is computed based on anomaly intensity, persistence, and pipe age.
7.  **Export**: Classifies segments by risk level (Low, Medium, High, Very High) and generates geospatial files with prioritized hotspots.

## Project Structure

```
.
├── .vscode/              # VS Code launch and task configurations
├── configs/
│   └── config.yaml       # Main configuration file
├── outputs/              # Generated KML, GeoJSON, and CSV files
├── src/
│   ├── configs/          # Configuration loader
│   ├── detect/           # Anomaly detection and scoring logic
│   ├── export/           # KML, GeoJSON, and CSV export functions
│   ├── features/         # Feature engineering (anomaly, age factor)
│   ├── ingest/           # KML parsing and data preparation
│   ├── preprocess/       # Satellite data processing pipelines
│   ├── rain/             # Precipitation data handling
│   └── utils/            # Utility functions (logging, caching)
├── tests/                # Unit tests
├── main.py               # Main script entrypoint
├── pyproject.toml        # Project dependencies for Poetry
├── requirements.txt      # Project dependencies for pip
└── README.md             # This file
```

## Installation

This project uses Python 3.11 and [Poetry](https://python-poetry.org/) for dependency management.

1.  **Clone the repository:**
    ```bash
    git clone <repository-url>
    cd <repository-directory>
    ```

2.  **Install dependencies:**
    You can use either Poetry or pip.

    *   **With Poetry (recommended):**
        ```bash
        poetry install
        ```

    *   **With pip:**
        ```bash
        pip install -r requirements.txt
        ```

## Authentication

This project requires access to several APIs. Please follow these steps to set up the necessary credentials.

### 1. Google Earth Engine (GEE)

GEE is the primary backend for data acquisition.

1.  [Sign up for a Google Earth Engine account](https://signup.earthengine.google.com/).
2.  Install the Google Cloud SDK by following the [official instructions](https://cloud.google.com/sdk/docs/install).
3.  Authenticate via the command line:
    ```bash
    earthengine authenticate
    ```
    This will open a browser window to complete the authentication process.

### 2. Copernicus Data Space Ecosystem (Fallback)

This is used as a fallback if GEE is not enabled.

1.  [Register for a free account](https://dataspace.copernicus.eu/) on the Copernicus Data Space Ecosystem.
2.  Navigate to your user settings and create a new OAuth client (token).
3.  Set your credentials as environment variables:
    ```bash
    export COPERNICUS_CLIENT_ID='<your-client-id>'
    export COPERNICUS_CLIENT_SECRET='<your-client-secret>'
    ```

### 3. NASA Earthdata (for GPM IMERG data)

Required if using the GPM IMERG precipitation dataset.

1.  [Create a NASA Earthdata account](https://urs.earthdata.nasa.gov/users/new).
2.  Set your credentials as environment variables:
    ```bash
    export EARTHDATA_USERNAME='<your-username>'
    export EARTHDATA_PASSWORD='<your-password>'
    ```

## Configuration

The main configuration file is `configs/config.yaml`. Here you can adjust parameters for data acquisition, processing, and anomaly detection, such as:
-   Time windows (`base_window_days`, `recent_window_days`)
-   Rainfall thresholds (`daily_rain_mm_threshold`)
-   SAR and optical settings
-   Scoring weights (`w_zscore_mean`, `age_weight`, etc.)

## Usage

Run the pipeline from the command line.

**Example:**
```bash
python main.py --config configs/config.yaml --kml RDA_GRCTN.kml --use_gee true --debug
```

### Command-line Arguments

-   `--config`: Path to the configuration YAML file (required).
-   `--kml`: Path to the input KML file (required).
-   `--start_date`, `--end_date`: `YYYY-MM-DD` format. Defaults to `auto`.
-   `--use_gee`: `true` or `false`. Whether to use Google Earth Engine.
-   `--use_optical`: `true` or `false`. Whether to include optical data.
-   `--cache_dir`: Path to the cache directory.
-   `--debug`: Set to `true` for detailed logging.

### VS Code

The project includes a `.vscode/launch.json` file for easy execution and debugging directly from the editor. Open the "Run and Debug" panel (Ctrl+Shift+D) and select "Run Leak Detection".

## Limitations

-   **Surface-level Detection**: The method is primarily sensitive to surface and near-surface soil moisture. It will not detect deep leaks that have no surface expression.
-   **Urban Complexity**: Dense urban areas can cause SAR signal artifacts (e.g., layover, shadowing) that may be misinterpreted. The urban mask helps, but false positives are still possible.
-   **Data Availability**: The accuracy of the anomaly detection depends on the availability of cloud-free satellite imagery and consistent SAR acquisitions. The pipeline attempts to handle gaps but may produce "Insufficient Data" warnings for some segments.
