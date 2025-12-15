import math

# Emission factors (kg CO2 per km)
EMISSION_FACTORS = {
    "car": {"petrol": 0.192, "diesel": 0.171, "electric": 0.05},
    "bus": {"diesel": 0.082, "petrol": 0.09, "electric": 0.03},
    "train": {"diesel": 0.041, "electric": 0.02},
    "bike": {"petrol": 0.103, "electric": 0.02}
}

def haversine(latitude1, longitude1, latitude2, longitude2):
    R = 6371
    dlatitude = math.radians(latitude2 - latitude1)
    dlongitude = math.radians(longitude2 - longitude1)
    a = math.sin(dlatitude/2)**2 + math.cos(math.radians(latitude1)) * math.cos(math.radians(latitude2)) * math.sin(dlongitude/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def calculate_distance(start, end, df_locations):
    try:
        import osmnx as ox, networkx as nx
        start_row = df_locations[df_locations["place"] == start].iloc[0]
        end_row = df_locations[df_locations["place"] == end].iloc[0]
        G = ox.graph_from_point((start_row.latitude, start_row.longitude), dist=50000, network_type="drive")
        orig = ox.distance.nearest_nodes(G, start_row.longitude, start_row.latitude)
        dest = ox.distance.nearest_nodes(G, end_row.longitude, end_row.latitude)
        length = nx.shortest_path_length(G, orig, dest, weight="length")
        return length / 1000  # km
    except Exception:
        start_row = df_locations[df_locations["place"] == start].iloc[0]
        end_row = df_locations[df_locations["place"] == end].iloc[0]
        return haversine(start_row.latitude, start_row.longitude, end_row.latitude, end_row.longitude)

def calculate_emissions(distance, mode, fuel, passengers):
    factor = EMISSION_FACTORS.get(mode, {}).get(fuel, 0.1)
    return distance * factor / passengers