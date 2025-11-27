# Functional Electoral Map Generator

## Description
The **Functional Electoral Map Generator** project is designed to create high-quality functional maps for elections for Ghana. It takes polling station / electoral area data, matches it to geographic boundaries, builds Voronoi polygons around stations, and exports both **GeoJSON** and **publication-ready PDF maps**.

The central script:
- Reads polling station data from a **database** and/or **CSV** files  
- Matches it to **country boundaries** (Ghana, Nigeria, Kenya)  
- Jitters overlapping coordinates so stations at the same point are visually separable  
- Computes **Voronoi-based catchment areas**
- Colours areas by **EA, region or winning party**
- Exports maps with **legends, labels and a logo stamp**

---

## Features

- **Database + CSV Integration**  
  - Loads station records from a database via `StationMasterItem` (SQLAlchemy).  
  - Merges in EA codes and other attributes from CSV files in `files/inputs/{country}/`.

- **Voronoi Functional Maps**  
  - Generates Voronoi polygons around polling stations constrained by an administrative boundary.  
  - Handles overlapping or coincident coordinates by jittering points while preserving the mean.

- **Multi-Level Mapping**  
  - Country-level maps (all stations / EAs).  
  - Region / State / County maps (`div_one`).  
  - Constituency / LGA maps (`div_two`).  

- **Election Result Visualisation**  
  - For polling-station results maps (`pc_div_two_map`), determines the **winning party per station** and colours each area using a party colour map.

- **High-Resolution PDF Output**  
  - Exports large figure PDFs with legends, labels, and counts.  
  - Automatically rotates pages and stamps a logo (`styling/logo/ow_logo.png`) on each page.

- **GeoJSON Export**  
  - Saves generated Voronoi polygons as GeoJSON (e.g. `greater_accra.geojson`) for use in GIS tools.

---

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/functional-electoral-map-generator.git
cd functional-electoral-map-generator
```

### 2. Create a Virtual Environment (optional but recommended)

```bash
python3 -m venv venv
source venv/bin/activate          # macOS / Linux
# venv\Scripts\activate          # Windows
```

### 3. Install Required Packages

If there is a `requirements.txt` file in the project root:

```bash
pip install -r requirements.txt
```

Key dependencies used by the central script include:

- `pandas`, `numpy`
- `geopandas`, `shapely`
- `matplotlib`, `seaborn`, `cartopy`
- `sqlalchemy`
- `pypdf`
- `reportlab`
- `Pillow`
- `chardet`

---

## Basic Usage

The central script you shared (referenced in the comment `#python -m utils.2024elections`) is the main entry point for generating maps.

### 1. Make sure your data is in place

- **Boundary GeoJSON**  
  - Path pattern:  
    `files/boundaries/{country}/Akawatia_extended boundary.geojson`

- **Input CSV**  
  - Path pattern:  
    `files/inputs/{country}/{data_file_name}.csv`

  where `data_file_name` is set near the top of the script, for example:
  ```python
  data_file_name = "Akwatia 2024 Stations loc"
  ```

- **Database**  
  - Configure the database connection in `database/connection.py`.  
  - Ensure `StationMasterItem` in `versions/v1/models/station_master_item.py` matches your schema.

### 2. Run the main script

From the project root (where `utils/` lives), you can run:

```bash
python -m utils.2024elections
```

At the bottom of the script, you’ll see:

```python
if __name__ == "__main__":
    _country = "GHANA"
    _div_one = "EASTERN"
    _div_two = "AKWATIA"

    #pc_div_one_map(_country, _div_one)
    # ea_div_one_map(...)
    # ea_country_map(...)
    # pc_country_map(...)
    # ea_div_two_map(_country, _div_two)
    pc_div_two_map(_country, _div_two)
```

Uncomment or adjust the function calls depending on the map you want to generate:

- **Polling station results by constituency (with party colours):**
  ```python
  pc_div_two_map("GHANA", "AKWATIA")
  ```

- **EAs by constituency:**
  ```python
  ea_div_two_map("GHANA", "AKWATIA")
  ```

- **EAs by region:**
  ```python
  ea_div_one_map("GHANA", "EASTERN")
  ```

- **Country-wide maps:**
  ```python
  pc_country_map("GHANA")
  ea_country_map("GHANA")
  ```

Then run the module again to generate the selected map.

---

## Configuration

Most configuration lives directly in the central script and in the filesystem layout.

### Script-level configuration

- **Data file name**
  ```python
  data_file_name = "Akwatia 2024 Stations loc"
  ```
  Controls which CSV under `files/inputs/{country}/` is used.

- **Output directories**

  ```python
  BASE_DIR = Path(__file__).resolve().parent.parent

  # PDF maps:
  output_folder = BASE_DIR / "files" / "functional_maps"

  # Jittered CSV export:
  jittered_dir = BASE_DIR / "files" / "functional_maps" / "jittered"
  ```

- **Logo and fonts**

  ```python
  font_path = BASE_DIR / "styling" / "fonts" / "avenir_medium.otf"
  title_font_path = BASE_DIR / "styling" / "fonts" / "avenir_black.otf"
  logo_path = BASE_DIR / "styling" / "logo" / "ow_logo.png"
  ```

- **Party colours** (used in `pc_div_two_map`):

  ```python
  party_color_map = {
      "NPP": "#0000FF",
      "NDC": "#2E8B57",
      "GCPP": "#FF0000",
      "GFP": "#009739",
      "GUM": "#800080",
      "LPG": "#00CED1",
      "NDP": "#FF0000",
      "CPP": "#008000",
      "APC": "#F69835",
      "IND": "#808080",
      "IND2": "#C0C0C0",
      "NFC": "#E5322D",
      "MFC": "#008080",
  }
  ```

- **Country-specific labels**  
  The script automatically adjusts labels and legend titles based on the `country` argument (`"GHANA"`, `"NIGERIA"`, `"KENYA"`), for example:

  - Ghana: REGIONS, CONSTITUENCIES, ELECTORAL AREAS / POLLING STATIONS  
  - Nigeria: STATES, LGAs, WARDS  
  - Kenya: COUNTIES, CONSTITUENCIES, COUNTY ASSEMBLY WARDS

---

## Input Data Layout

The script expects a consistent layout:

- **Boundaries**

  ```text
  files/
    boundaries/
      ghana/
        Akawatia_extended boundary.geojson
      nigeria/
        Akawatia_extended boundary.geojson
      kenya/
        Akawatia_extended boundary.geojson
  ```

- **Inputs**

  ```text
  files/
    inputs/
      ghana/
        Akwatia 2024 Stations loc.csv
      nigeria/
        ...
      kenya/
        ...
  ```

The CSV is expected to include columns such as:

- `div_one`, `div_two`, `div_three`
- `latitude`, `longitude`
- `code`, `name`, `EA Code`
- Party vote columns for result maps (e.g. `NPP`, `NDC`, etc.)
- div_one corresponds to region
- div_two corresponds to constituency
- div_three corresponds to electoral area

The database table linked to `StationMasterItem` should have compatible columns when you use `get_div_one_data`.

---

## Output Files

Running the various map functions produces:

- **GeoJSON**
  - e.g. `greater_accra.geojson` – Voronoi polygons clipped to the boundary.

- **PDF maps**
  - Stored in `files/functional_maps/`, with filenames based on the map title, for example:  
    `functional_map_for_akwatia_constituency_-_ghana_based_on_polling_station_results_(wip_version-1_27.11.2025).pdf`

- **Jittered CSVs**
  - Saved under `files/functional_maps/jittered/`, e.g.  
    `akwatia_jittered.csv`  
    containing original station data plus `latitude_jittered` / `longitude_jittered`.

---
