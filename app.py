# =========================
# app.py – Carbon Smart Travel Dashboard 🌍 (Hybrid: ORS main + OSMnx alternatives)
# =========================

import os
import time
import math
import random
import sqlite3
import functools

import streamlit as st
from streamlit_option_menu import option_menu
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# routing libraries
import openrouteservice as ors   # cloud routing for main route (fast)
import osmnx as ox               # local graph + alt routes (cached)
import networkx as nx

# =========================
# CONFIG - API KEYS
# =========================
ORS_API_KEY = os.getenv("ORS_API_KEY") or "eyJvcmciOiI1YjNjZTM1OTc4NTExMTAwMDFjZjYyNDgiLCJpZCI6IjlhMTU5MGU1NWFhYzQ2ZTJhODM1YjliOTU5ZTExNmRhIiwiaCI6Im11cm11cjY0In0="
ORS_CLIENT = None
if ORS_API_KEY:
    try:
        ORS_CLIENT = ors.Client(key=ORS_API_KEY)
    except Exception:
        ORS_CLIENT = None

# =========================
# EMISSION + DISTANCE LOGIC
# =========================
EMISSION_FACTORS = {
    "car": {"petrol": 0.192, "diesel": 0.171, "electric": 0.05},
    "bus": {"diesel": 0.082, "petrol": 0.09, "electric": 0.03},
    "train": {"diesel": 0.041, "electric": 0.02},
    "bike": {"petrol": 0.103, "electric": 0.02}
}

def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2.0)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2.0)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def calculate_emissions(distance_km, mode, fuel, passengers):
    factor = EMISSION_FACTORS.get(mode, {}).get(fuel, 0.1)
    return distance_km * factor / max(1, passengers)

# =========================
# FILES & BASE DIR
# =========================
try:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    BASE_DIR = os.getcwd()

LOCATIONS_FILE = os.path.join(BASE_DIR, "data", "locations.csv")
if not os.path.exists(LOCATIONS_FILE):
    st.error(f"File not found: {LOCATIONS_FILE} — put locations.csv in a data/ folder next to app.py")
    st.stop()

locations = pd.read_csv(LOCATIONS_FILE)
locations.columns = locations.columns.str.strip()

# =========================
# OSMNX: caching graphs & routes
# =========================
@functools.lru_cache(maxsize=32)
def get_graph_cached(center_lat, center_lon, dist_meters):
    c_lat = round(float(center_lat), 6)
    c_lon = round(float(center_lon), 6)
    dist_m = int(dist_meters)
    G = ox.graph_from_point((c_lat, c_lon), dist=dist_m, network_type="drive")
    return G

@functools.lru_cache(maxsize=512)
def route_cached_osmnx(slat, slon, elat, elon):
    mid_lat = (float(slat) + float(elat)) / 2.0
    mid_lon = (float(slon) + float(elon)) / 2.0
    approx_km = haversine(float(slat), float(slon), float(elat), float(elon))
    dist_meters = max(3000, min(int(approx_km * 1000) + 5000, 30000))
    G = get_graph_cached(mid_lat, mid_lon, dist_meters)
    orig = ox.distance.nearest_nodes(G, float(slon), float(slat))
    dest = ox.distance.nearest_nodes(G, float(elon), float(elat))
    path_nodes = nx.shortest_path(G, orig, dest, weight="length")
    coords = [(G.nodes[n]['y'], G.nodes[n]['x']) for n in path_nodes]
    return tuple(coords)

def get_route_coords_osmnx(start_lat, start_lon, end_lat, end_lon):
    try:
        coords = route_cached_osmnx(float(start_lat), float(start_lon), float(end_lat), float(end_lon))
        return list(coords)
    except Exception:
        return [(start_lat, start_lon), (end_lat, end_lon)]

# =========================
# ORS main route function
# =========================
def get_route_coords_ors(start_lat, start_lon, end_lat, end_lon):
    if ORS_CLIENT is None:
        return get_route_coords_osmnx(start_lat, start_lon, end_lat, end_lon)
    coords = [[float(start_lon), float(start_lat)], [float(end_lon), float(end_lat)]]
    params = {
        "coordinates": coords,
        "profile": "driving-car",
        "format_out": "geojson",
        "instructions": False
    }
    try:
        res = ORS_CLIENT.directions(**params)
        feature = res.get("features", [None])[0]
        if feature and "geometry" in feature and "coordinates" in feature["geometry"]:
            lonlat = feature["geometry"]["coordinates"]
            latlon = [(pt[1], pt[0]) for pt in lonlat]
            return latlon
        else:
            return get_route_coords_osmnx(start_lat, start_lon, end_lat, end_lon)
    except Exception:
        return get_route_coords_osmnx(start_lat, start_lon, end_lat, end_lon)

# =========================
# ECO ROUTE GENERATION
# =========================
def generate_alternative_paths(start, end, locations, n_alts=2):
    locs = locations.set_index("place")
    s = locs.loc[start]
    e = locs.loc[end]

    s_lat, s_lon = float(s.latitude), float(s.longitude)
    e_lat, e_lon = float(e.latitude), float(e.longitude)

    main_path = get_route_coords_ors(s_lat, s_lon, e_lat, e_lon)
    main_dist = sum(haversine(main_path[i][0], main_path[i][1], main_path[i+1][0], main_path[i+1][1])
                    for i in range(len(main_path)-1)) if len(main_path) > 1 else 0.0
    routes = [{"label": "Main Route", "path": main_path, "distance_km": main_dist}]

    mid_lat = (s_lat + e_lat) / 2.0
    mid_lon = (s_lon + e_lon) / 2.0
    approx_km = haversine(s_lat, s_lon, e_lat, e_lon)
    dist_meters = max(3000, min(int(approx_km * 1000) + 5000, 30000))
    G = get_graph_cached(round(mid_lat,6), round(mid_lon,6), dist_meters)

    try:
        orig = ox.distance.nearest_nodes(G, s_lon, s_lat)
        dest = ox.distance.nearest_nodes(G, e_lon, e_lat)
    except Exception:
        orig = None
        dest = None

    candidate_nodes = []
    radius_km = max(1.0, min(approx_km * 0.6 + 2.0, 10.0))
    for n, data in G.nodes(data=True):
        ny = data.get("y")
        nx_lon = data.get("x")
        if ny is None or nx_lon is None:
            continue
        if haversine(ny, nx_lon, mid_lat, mid_lon) <= radius_km:
            candidate_nodes.append(n)

    if len(candidate_nodes) < max(6, n_alts*3):
        candidate_nodes = list(G.nodes)[:2000]

    random.shuffle(candidate_nodes)
    used = 0
    idx = 0
    tries = 0
    while used < n_alts and idx < len(candidate_nodes) and tries < len(candidate_nodes):
        via = candidate_nodes[idx]
        idx += 1
        tries += 1
        if via in (orig, dest):
            continue
        try:
            path1_nodes = nx.shortest_path(G, orig, via, weight="length")
            path2_nodes = nx.shortest_path(G, via, dest, weight="length")
            full_nodes = path1_nodes + path2_nodes[1:]
            coords = [(G.nodes[n]['y'], G.nodes[n]['x']) for n in full_nodes]
            dist = sum(haversine(coords[i][0], coords[i][1], coords[i+1][0], coords[i+1][1])
                       for i in range(len(coords)-1)) if len(coords) > 1 else 0.0
            if dist > 0 and (abs(dist - main_dist) / max(1.0, main_dist) > 0.005 or used < 1):
                routes.append({"label": f"Alt Route {used+1}", "path": coords, "distance_km": dist})
                used += 1
        except Exception:
            continue

    return routes

# =========================
# STREAMLIT APP SETUP
# =========================
st.set_page_config(page_title="🌱 Carbon Smart Travel", layout="wide")
page_bg = """
<style>
[data-testid="stAppViewContainer"] {
    background: linear-gradient(180deg, #e0f2f1 0%, #a7ffeb 100%);
}
</style>
"""
st.markdown(page_bg, unsafe_allow_html=True)

with st.sidebar:
    st.header("User Profile 🌍")
    user_id = st.text_input("Your ID", "guest")
    area_type = st.selectbox("Area Type", ["Urban", "Rural"])
    budget = st.slider("Budget Level", 1, 3, 2)
    flexibility = st.slider("Time Flexibility", 0.0, 1.0, 0.5)
    passengers_global = st.number_input("Passengers (global default)", 1, 10, 1)

    selected = option_menu(
        "Navigation",
        ["Dashboard", "Carbon Calculator", "Saved Trips", "AI Insights"],
        icons=["speedometer", "leaf", "save", "brain"],
        menu_icon="earth",
        default_index=0,
    )

os.makedirs(os.path.join(BASE_DIR, "database"), exist_ok=True)
DB_PATH = os.path.join(BASE_DIR, "database", "trips.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS trips
      (id INTEGER PRIMARY KEY AUTOINCREMENT,
       start TEXT, end TEXT, distance REAL,
       mode TEXT, fuel TEXT, passengers INTEGER,
       emissions REAL)
    """)
    conn.commit()
    conn.close()

init_db()

# -------------------------
# DASHBOARD
# -------------------------
if selected == "Dashboard":
    st.title("📊 Carbon Footprint Dashboard")
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM trips", conn)
    conn.close()

    if df.empty:
        st.info("No trips recorded yet. Use Carbon Calculator to add trips.")
    else:
        total_emission = df["emissions"].sum()
        avg_emission = df["emissions"].mean()
        st.metric("🌎 Total CO₂ Emissions (kg)", f"{total_emission:.2f}")
        st.metric("♻ Average per Trip (kg)", f"{avg_emission:.2f}")

        st.subheader("Emissions by Transport Mode")
        st.plotly_chart(px.bar(df, x="mode", y="emissions", color="mode", template="plotly_dark"), use_container_width=True)

        st.subheader("Distance vs Emissions")
        st.plotly_chart(px.scatter(df, x="distance", y="emissions", color="fuel", size="distance", template="plotly_white"), use_container_width=True)

        merged = locations.merge(df, left_on="place", right_on="start", how="inner")
        if not merged.empty:
            merged = merged.rename(columns={"latitude": "lat", "longitude": "lon"})
            st.subheader("Trip start locations")
            st.map(merged[["lat", "lon"]])

# -------------------------
# CARBON CALCULATOR + ROUTE OPTIMIZER
# -------------------------
elif selected == "Carbon Calculator":
    st.title("🌿 Carbon Footprint Calculator + Route Optimizer")
    st.write("Enter trip details, get emissions, and compare eco routes.")

    col1, col2 = st.columns(2)
    with col1:
        start = st.selectbox("Start Location", locations["place"].tolist())
    with col2:
        end = st.selectbox("End Location", locations["place"].tolist())

    mode = st.selectbox("Transport Mode", ["car", "bus", "train", "bike"])
    fuel = st.selectbox("Fuel Type", ["petrol", "diesel", "electric"])
    passengers = st.number_input("Number of Passengers (this trip)", 1, 10, passengers_global)

    if mode == "bike" and passengers > 2:
        st.error("❌ Maximum passengers allowed for a bike is 2.")
        st.stop()
    if mode == "car" and passengers > 7:
        st.error("❌ Maximum passengers allowed for a car is 7.")
        st.stop()

    if st.button("🚗 Calculate & Optimize"):
        t0 = time.time()
        candidate_routes = generate_alternative_paths(start, end, locations, n_alts=2)

        for r in candidate_routes:
            r["emissions"] = calculate_emissions(r["distance_km"], mode, fuel, passengers)
            r["emission_per_person"] = r["emissions"] / max(1, passengers)

        best_route = min(candidate_routes, key=lambda x: x["emissions"])
        main = candidate_routes[0]

        st.success(f"Trip: *{start} → {end}*")
        st.write(f"🛣 Main Route Distance: *{main['distance_km']:.2f} km* — Emissions: *{main['emissions']:.2f} kg CO₂*")
        st.write(f"🟢 Best (Lowest CO₂): *{best_route['label']}* — Distance: *{best_route['distance_km']:.2f} km, Emissions: **{best_route['emissions']:.2f} kg CO₂*")
        savings = main['emissions'] - best_route['emissions']
        percent = (savings / main['emissions'] * 100) if main['emissions'] > 0 else 0.0
        st.info(f"Estimated emission savings by choosing best route: *{savings:.2f} kg CO₂ ({percent:.1f}%)*")

        # Save main route to DB
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("INSERT INTO trips (start,end,distance,mode,fuel,passengers,emissions) VALUES (?,?,?,?,?,?,?)",
                  (start, end, main['distance_km'], mode, fuel, passengers, main['emissions']))
        conn.commit()
        conn.close()

        # Comparison charts
        comp_df = pd.DataFrame([{"Route": r["label"], "Distance (km)": r["distance_km"], "Emissions (kg CO₂)": r["emissions"]} for r in candidate_routes])
        st.subheader("🚦 Route Comparison")
        st.plotly_chart(px.bar(comp_df, x="Route", y="Emissions (kg CO₂)", color="Route", text_auto=True, height=350), use_container_width=True)
        st.plotly_chart(px.bar(comp_df, x="Route", y="Distance (km)", color="Route", text_auto=True, height=250), use_container_width=True)

        # Per-person breakdown
        st.subheader("👤 Per-Person Emissions (Best Route)")
        per_person = [{"Traveler": f"Person {i+1}", "Emission (kg CO₂)": best_route["emission_per_person"]} for i in range(passengers)]
        per_df = pd.DataFrame(per_person)
        st.plotly_chart(px.bar(per_df, x="Traveler", y="Emission (kg CO₂)", color="Traveler", text_auto=True, height=300), use_container_width=True)

        # Map visualization
        st.subheader("🗺 Map: Main vs Alternative Routes")
        fig_map = go.Figure()

        # Main route in green
        main_lats = [pt[0] for pt in main["path"]]
        main_lons = [pt[1] for pt in main["path"]]
        fig_map.add_trace(go.Scattermapbox(
            lat=main_lats,
            lon=main_lons,
            mode="lines+markers",
            marker=dict(size=6, color="green"),
            line=dict(width=4, color="green"),
            name=f"Main Route ({main['distance_km']:.1f} km, {main['emissions']:.1f} kg CO₂)"
        ))

        # Best route in blue
        best_lats = [pt[0] for pt in best_route["path"]]
        best_lons = [pt[1] for pt in best_route["path"]]
        fig_map.add_trace(go.Scattermapbox(
            lat=best_lats,
            lon=best_lons,
            mode="lines+markers",
            marker=dict(size=6, color="blue"),
            line=dict(width=5, color="blue"),
            name=f"Best Route (Recommended) ({best_route['distance_km']:.1f} km, {best_route['emissions']:.1f} kg CO₂)"
        ))

        # Alternative routes in red
        for alt_route in candidate_routes:
            if alt_route is main or alt_route is best_route:
                continue
            alt_lats = [pt[0] for pt in alt_route["path"]]
            alt_lons = [pt[1] for pt in alt_route["path"]]
            fig_map.add_trace(go.Scattermapbox(
                lat=alt_lats,
                lon=alt_lons,
                mode="lines+markers",
                marker=dict(size=6, color="red"),
                line=dict(width=3, color="red"),
                name=f"{alt_route['label']} ({alt_route['distance_km']:.1f} km, {alt_route['emissions']:.1f} kg CO₂)"
            ))

        center_lat = (main_lats[0] + main_lats[-1]) / 2
        center_lon = (main_lons[0] + main_lons[-1]) / 2
        fig_map.update_layout(mapbox_style="open-street-map",
                              mapbox=dict(center=dict(lat=center_lat, lon=center_lon), zoom=10),
                              margin={"l":0,"r":0,"t":0,"b":0}, height=500)
        st.plotly_chart(fig_map, use_container_width=True)

# -------------------------
# SAVED TRIPS
# -------------------------
elif selected == "Saved Trips":
    st.title("💾 Saved Trips")
    conn = sqlite3.connect(DB_PATH)
    df_trips = pd.read_sql_query("SELECT * FROM trips ORDER BY id DESC", conn)
    conn.close()

    if df_trips.empty:
        st.info("No trips saved yet.")
    else:
        st.dataframe(df_trips, use_container_width=True)
        st.subheader("Summary Metrics")
        st.metric("Total Trips", len(df_trips))
        st.metric("Total CO₂ Emitted (kg)", f"{df_trips['emissions'].sum():.2f}")
        st.metric("Average per Trip (kg)", f"{df_trips['emissions'].mean():.2f}")

# -------------------------
# AI INSIGHTS
# -------------------------
elif selected == "AI Insights":
    st.title("🤖 AI-Based Eco Travel Recommendations")
    conn = sqlite3.connect(DB_PATH)
    df_trips = pd.read_sql_query("SELECT * FROM trips", conn)
    conn.close()

    if df_trips.empty:
        st.info("No trips data available. Use Carbon Calculator to add trips first.")
    else:
        st.subheader("🚦 General Recommendations")
        total_emissions = df_trips['emissions'].sum()
        avg_emissions = df_trips['emissions'].mean()
        st.write(f"Your total recorded emissions: *{total_emissions:.2f} kg CO₂*")
        st.write(f"Average per trip: *{avg_emissions:.2f} kg CO₂*")

        mode_counts = df_trips['mode'].value_counts()
        st.write("*Mode Usage Summary:*")
        st.bar_chart(mode_counts)

        st.subheader("🌱 Tips to Reduce Carbon Emissions")
        tips = []
        if 'car' in mode_counts.index and mode_counts['car']>0:
            tips.append("- Consider carpooling or reducing car trips.")
            tips.append("- Switch to electric or hybrid vehicles if possible.")
        if 'bike' in mode_counts.index and mode_counts['bike']>0:
            tips.append("- Prefer bikes for short urban trips.")
        if 'bus' in mode_counts.index and mode_counts['bus']>0:
            tips.append("- Use public transport where available.")
        if 'train' in mode_counts.index and mode_counts['train']>0:
            tips.append("- Prefer trains for medium to long distances.")

        for tip in tips:
            st.markdown(tip)

        st.subheader("💡 Personalized Suggestions per Trip")
        for idx, row in df_trips.iterrows():
            suggestion = []
            if row['mode'] == "car":
                if row['fuel'] != "electric":
                    suggestion.append("Switching to electric car can reduce emissions significantly.")
                if row['passengers'] == 1:
                    suggestion.append("Carpooling can lower per-person emissions.")
            elif row['mode'] == "bike":
                suggestion.append("Using an electric bike can further reduce emissions.")
            elif row['mode'] == "bus":
                suggestion.append("Consider off-peak travel to reduce congestion emissions.")
            elif row['mode'] == "train":
                suggestion.append("Use high-efficiency or electric trains if available.")
            if suggestion:
                st.write(f"Trip {row['start']} → {row['end']}:")
                for s in suggestion:
                    st.markdown(f"- {s}")
                st.write("")

st.markdown("<br><br>", unsafe_allow_html=True)