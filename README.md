# 🌱 Carbon Smart Travel Dashboard

A **Streamlit-based dashboard** that helps users calculate carbon emissions for trips, compare alternative routes, and receive AI-driven eco-friendly travel suggestions. It leverages OpenRouteService (ORS) and OSMnx for main routing and local alternative route calculations.

---

## Features

- **Carbon Footprint Calculator** – Enter trip details (start/end locations, transport mode, fuel type, passengers) and compute estimated CO₂ emissions.
- **Route Optimization** – Compare main vs alternative routes to find the most eco-friendly path.
- **Dashboard** – Track total emissions, average emissions per trip, and visualize distance vs emissions.
- **Saved Trips Database** – Store trips and emissions in SQLite for future analysis.
- **AI Insights & Recommendations** – Personalized tips to reduce emissions based on trip history.

---

## Technologies Used

- **Python 3.12+**
- **Streamlit** – Web app framework
- **OSMnx** – OpenStreetMap routing & graph analysis
- **OpenRouteService (ORS)** – Main route directions API
- **Pandas** – Data handling
- **NetworkX** – Graph and network analysis
- **Plotly** – Interactive charts and maps
- **SQLite** – Lightweight database for saved trips


---

## Installation & Setup

1. Clone the repository:
    ```bash
    git clone <your-repo-url>
    cd carbon_dashboard_fixed
    ```

2. Create and activate a virtual environment:
    ```bash
    python -m venv .venv
    .\.venv\Scripts\activate      # Windows
    source .venv/bin/activate     # macOS/Linux
    ```

3. Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```

4. Make sure your `data/` folder contains `locations.csv`.

5. Run the app:
    ```bash
    streamlit run app.py
    ```

---

## Usage

- Use the sidebar to enter your profile details and select a section:  
  - **Dashboard** – View trip summaries and charts.  
  - **Carbon Calculator** – Enter trips and optimize routes.  
  - **Saved Trips** – Access your saved trips database.  
  - **AI Insights** – Get personalized eco-travel recommendations.

- Select start/end locations, transport mode, fuel, and number of passengers to calculate emissions.

- The map visualizes **main, best, and alternative routes** with distance and emissions info.


