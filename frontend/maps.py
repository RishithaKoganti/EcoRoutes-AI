"""Animated Folium maps."""
from datetime import datetime, timedelta

import folium
from folium.plugins import AntPath, Fullscreen, TimestampedGeoJson

COLORS = ["#2563eb", "#16a34a", "#9333ea", "#ea580c", "#dc2626", "#0891b2", "#db2777",
          "#65a30d", "#4f46e5", "#b45309"]


def _path(route, customers, depot):
    return [list(depot)] + [[customers[c]["lat"], customers[c]["lng"]] for c in route["stops"]] + [list(depot)]


def _truck_frames(paths, frames=90):
    """One moving dot per vehicle. All vehicles drive at the same speed."""
    lengths = []
    for p in paths:
        steps = [((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in zip(p, p[1:])]
        lengths.append(steps)
    longest = max(sum(s) for s in lengths) or 1
    start, features = datetime(2024, 1, 1, 8), []
    for v, (path, steps) in enumerate(zip(paths, lengths)):
        color = COLORS[v % len(COLORS)]
        for f in range(frames + 1):
            target, done, pos = longest * f / frames, 0.0, path[-1]
            for a, b, d in zip(path, path[1:], steps):
                if d and done + d >= target:
                    t = (target - done) / d
                    pos = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]
                    break
                done += d
            features.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [pos[1], pos[0]]},
                "properties": {
                    "time": (start + timedelta(minutes=f)).isoformat(),
                    "icon": "circle",
                    "iconstyle": {"fillColor": color, "fillOpacity": 1, "color": "#111827",
                                  "weight": 2, "radius": 9},
                    "popup": f"Vehicle {v + 1}",
                },
            })
    return {"type": "FeatureCollection", "features": features}


def route_map(result, routes, dark=False, trucks=True):
    depot, customers = result["depot"], result["customers"]
    m = folium.Map(location=depot, tiles="OpenStreetMap")  # free, no API key
    if dark:
        m.get_root().header.add_child(folium.Element(
            "<style>.leaflet-tile-pane{filter:invert(1) hue-rotate(180deg) brightness(.9)}</style>"))
    paths = [_path(r, customers, depot) for r in routes]
    for v, (route, path) in enumerate(zip(routes, paths)):
        color = COLORS[v % len(COLORS)]
        group = folium.FeatureGroup(name=f"Vehicle {v + 1}")
        AntPath(path, color=color, weight=4, delay=900, dash_array=[12, 22], pulse_color="#ffffff",
                tooltip=f"Vehicle {v + 1}: {route['distance_km']:.1f} km, "
                        f"{route['load_kg']:.1f} kg, {route['co2_kg']:.1f} kg CO2").add_to(group)
        for order, c in enumerate(route["stops"], 1):
            cu = customers[c]
            folium.CircleMarker([cu["lat"], cu["lng"]], radius=5, color=color, fill=True,
                                fill_opacity=0.9,
                                tooltip=f"Vehicle {v + 1}, stop {order}: {cu['demand_kg']:.2f} kg").add_to(group)
        group.add_to(m)
    folium.Marker(depot, tooltip="Depot", icon=folium.Icon(color="black", icon="home")).add_to(m)
    if trucks:
        TimestampedGeoJson(_truck_frames(paths), period="PT1M", duration="PT1M", transition_time=120,
                           auto_play=True, loop=True, add_last_point=False,
                           date_options="HH:mm").add_to(m)
    folium.LayerControl(collapsed=True).add_to(m)
    Fullscreen().add_to(m)
    m.fit_bounds([point for p in paths for point in p])
    return m
