#!/usr/bin/env python3
"""Convert Cities: Skylines II Carto GeoJSON into Arnis-compatible OSM JSON."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Iterable


Coordinate = tuple[float, float]
BBox = tuple[float, float, float, float]


class OsmBuilder:
    def __init__(self, precision: int = 9) -> None:
        self.precision = precision
        self.nodes: dict[tuple[float, float], int] = {}
        self.node_elements: list[dict[str, Any]] = []
        self.way_elements: list[dict[str, Any]] = []
        self.next_node_id = 1
        self.next_way_id = 1_000_000

    def node_id(self, lat: float, lon: float) -> int:
        key = (round(lat, self.precision), round(lon, self.precision))
        existing = self.nodes.get(key)
        if existing is not None:
            return existing

        node_id = self.next_node_id
        self.next_node_id += 1
        self.nodes[key] = node_id
        self.node_elements.append(
            {
                "type": "node",
                "id": node_id,
                "lat": key[0],
                "lon": key[1],
            }
        )
        return node_id

    def add_way(self, coords: list[Coordinate], tags: dict[str, str]) -> None:
        node_ids = [self.node_id(lat, lon) for lat, lon in coords]
        if len(set(node_ids)) < 2:
            return

        way_id = self.next_way_id
        self.next_way_id += 1
        self.way_elements.append(
            {
                "type": "way",
                "id": way_id,
                "nodes": node_ids,
                "tags": tags,
            }
        )

    def build(self) -> dict[str, Any]:
        return {
            "version": 0.6,
            "generator": "carto_to_arnis.py",
            "elements": self.node_elements + self.way_elements,
        }


class CoordinateMapper:
    def __init__(
        self,
        source_extent: BBox | None,
        target_bbox: BBox | None,
        origin_lat: float,
        origin_lon: float,
        coord_scale: float,
    ) -> None:
        self.source_extent = source_extent
        self.target_bbox = target_bbox
        self.origin_lat = origin_lat
        self.origin_lon = origin_lon
        self.coord_scale = coord_scale

    def map(self, x: float, y: float) -> Coordinate:
        if self.source_extent and self.target_bbox:
            min_x, min_y, max_x, max_y = self.source_extent
            min_lat, min_lon, max_lat, max_lon = self.target_bbox
            x_ratio = 0.0 if max_x == min_x else (x - min_x) / (max_x - min_x)
            y_ratio = 0.0 if max_y == min_y else (y - min_y) / (max_y - min_y)
            lon = min_lon + x_ratio * (max_lon - min_lon)
            lat = min_lat + y_ratio * (max_lat - min_lat)
            return lat, lon

        return (
            self.origin_lat + y * self.coord_scale,
            self.origin_lon + x * self.coord_scale,
        )


def load_geojson(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as fh:
        data = json.load(fh)
    if data.get("type") != "FeatureCollection":
        raise ValueError(f"{path} is not a GeoJSON FeatureCollection")
    return data


def parse_bbox(value: str) -> BBox:
    parts = [float(part.strip()) for part in value.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("bbox must be min_lat,min_lon,max_lat,max_lon")
    min_lat, min_lon, max_lat, max_lon = parts
    if min_lat >= max_lat or min_lon >= max_lon:
        raise argparse.ArgumentTypeError("bbox min values must be smaller than max values")
    return min_lat, min_lon, max_lat, max_lon


def string_value(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text


def prop(properties: dict[str, Any], name: str) -> str | None:
    return string_value(properties.get(name))


def add_common_carto_tags(tags: dict[str, str], properties: dict[str, Any]) -> None:
    for key, value in properties.items():
        text = string_value(value)
        if text is not None:
            tags[f"carto:{key.lower()}"] = text


def road_highway_value(properties: dict[str, Any]) -> str:
    category = (prop(properties, "Category") or "").lower()
    limit = float(properties.get("Limit") or 0)
    lanes = int(float(properties.get("Lane") or 0))

    if category == "highway" or limit >= 90:
        return "primary"
    if category == "medium" or lanes >= 4 or limit >= 60:
        return "secondary"
    return "residential"


def transport_tags(properties: dict[str, Any]) -> dict[str, str]:
    object_type = (prop(properties, "Object") or "").lower()
    category = (prop(properties, "Category") or "").lower()
    tags: dict[str, str] = {}

    if object_type == "track" or category == "train":
        tags["railway"] = "rail"
    elif object_type == "waterway" or category == "waterway":
        tags["waterway"] = "river"
    else:
        tags["highway"] = road_highway_value(properties)

    name = prop(properties, "Name")
    if name:
        tags["name"] = name

    lanes = prop(properties, "Lane")
    if lanes and lanes != "0":
        tags["lanes"] = lanes

    maxspeed = prop(properties, "Limit")
    if maxspeed and maxspeed != "0":
        tags["maxspeed"] = maxspeed

    direction = (prop(properties, "Direction") or "").lower()
    if direction == "forward":
        tags["oneway"] = "yes"
    elif direction == "backward":
        tags["oneway"] = "-1"

    form = (prop(properties, "Form") or "").lower()
    if form == "elevated":
        tags["bridge"] = "yes"
        tags["layer"] = "1"
    elif form == "tunnel":
        tags["tunnel"] = "yes"
        tags["layer"] = "-1"

    add_common_carto_tags(tags, properties)
    return tags


def building_tags(properties: dict[str, Any]) -> dict[str, str]:
    zoning = (prop(properties, "Zoning") or "").lower()
    building = {
        "industrial": "industrial",
        "commercial": "commercial",
        "office": "commercial",
        "residential": "apartments",
    }.get(zoning, "yes")

    tags: dict[str, str] = {"building": building}

    name = prop(properties, "Name")
    if name:
        tags["name"] = name

    street = prop(properties, "Address_Street")
    if street:
        tags["addr:street"] = street

    number = prop(properties, "Address_Number")
    if number and number != "0":
        tags["addr:housenumber"] = number

    district = prop(properties, "Address_District")
    if district:
        tags["addr:district"] = district

    asset = prop(properties, "Asset") or ""
    match = re.search(r"(?:^|[\s_-])L(\d+)(?:$|[\s_-])", asset, re.IGNORECASE)
    if match:
        tags["building:levels"] = match.group(1)

    add_common_carto_tags(tags, properties)
    return tags


def iter_features(*collections: dict[str, Any]) -> Iterable[dict[str, Any]]:
    for collection in collections:
        yield from collection.get("features", [])


def iter_raw_positions(geometry: dict[str, Any]) -> Iterable[tuple[float, float]]:
    geom_type = geometry.get("type")
    coords = geometry.get("coordinates") or []

    if geom_type == "LineString":
        yield from ((float(x), float(y)) for x, y, *_ in coords)
    elif geom_type == "MultiLineString":
        for line in coords:
            yield from ((float(x), float(y)) for x, y, *_ in line)
    elif geom_type == "Polygon":
        for ring in coords:
            yield from ((float(x), float(y)) for x, y, *_ in ring)
    elif geom_type == "MultiPolygon":
        for polygon in coords:
            for ring in polygon:
                yield from ((float(x), float(y)) for x, y, *_ in ring)


def source_extent(collections: list[dict[str, Any]]) -> BBox:
    xs: list[float] = []
    ys: list[float] = []
    for feature in iter_features(*collections):
        geometry = feature.get("geometry") or {}
        for x, y in iter_raw_positions(geometry):
            xs.append(x)
            ys.append(y)

    if not xs or not ys:
        raise ValueError("input files do not contain any coordinates")
    return min(xs), min(ys), max(xs), max(ys)


def map_line(line: list[Any], mapper: CoordinateMapper) -> list[Coordinate]:
    coords: list[Coordinate] = []
    for item in line:
        if len(item) < 2:
            continue
        lat, lon = mapper.map(float(item[0]), float(item[1]))
        if not coords or coords[-1] != (lat, lon):
            coords.append((lat, lon))
    return coords


def close_ring(coords: list[Coordinate]) -> list[Coordinate]:
    if coords and coords[0] != coords[-1]:
        return coords + [coords[0]]
    return coords


def convert_roads(collection: dict[str, Any], mapper: CoordinateMapper, builder: OsmBuilder) -> int:
    count = 0
    for feature in collection.get("features", []):
        geometry = feature.get("geometry") or {}
        properties = feature.get("properties") or {}
        tags = transport_tags(properties)
        geom_type = geometry.get("type")

        if geom_type == "LineString":
            lines = [geometry.get("coordinates") or []]
        elif geom_type == "MultiLineString":
            lines = geometry.get("coordinates") or []
        else:
            continue

        for line in lines:
            coords = map_line(line, mapper)
            if len(coords) >= 2:
                builder.add_way(coords, tags.copy())
                count += 1
    return count


def convert_buildings(
    collection: dict[str, Any],
    mapper: CoordinateMapper,
    builder: OsmBuilder,
    skip_decoration: bool,
) -> int:
    count = 0
    for feature in collection.get("features", []):
        geometry = feature.get("geometry") or {}
        properties = feature.get("properties") or {}
        if skip_decoration and (prop(properties, "Category") or "").lower() == "decoration":
            continue

        tags = building_tags(properties)
        geom_type = geometry.get("type")
        if geom_type == "Polygon":
            polygons = [geometry.get("coordinates") or []]
        elif geom_type == "MultiPolygon":
            polygons = geometry.get("coordinates") or []
        else:
            continue

        for polygon in polygons:
            if not polygon:
                continue
            outer_ring = close_ring(map_line(polygon[0], mapper))
            if len(set(outer_ring)) >= 3 and len(outer_ring) >= 4:
                builder.add_way(outer_ring, tags.copy())
                count += 1
    return count


def compute_output_bbox(builder: OsmBuilder, padding: float) -> BBox:
    lats = [node["lat"] for node in builder.node_elements]
    lons = [node["lon"] for node in builder.node_elements]
    return min(lats) - padding, min(lons) - padding, max(lats) + padding, max(lons) + padding


def format_bbox(bbox: BBox) -> str:
    return ",".join(f"{value:.9f}".rstrip("0").rstrip(".") for value in bbox)


def write_json(path: Path, data: dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert Carto road/building GeoJSON to Arnis --file OSM JSON."
    )
    parser.add_argument("--roads", required=True, type=Path, help="Carto Network_Centerline GeoJSON")
    parser.add_argument("--buildings", required=True, type=Path, help="Carto Building_Boundary GeoJSON")
    parser.add_argument("--output", required=True, type=Path, help="Output OSM JSON for Arnis --file")
    parser.add_argument(
        "--bbox",
        type=parse_bbox,
        help="Optional target bbox: min_lat,min_lon,max_lat,max_lon. If set, source data is fitted into it.",
    )
    parser.add_argument("--bbox-out", type=Path, help="Optional text file for the generated Arnis bbox")
    parser.add_argument("--origin-lat", type=float, default=0.0, help="Latitude offset when --bbox is not set")
    parser.add_argument("--origin-lon", type=float, default=0.0, help="Longitude offset when --bbox is not set")
    parser.add_argument(
        "--coord-scale",
        type=float,
        default=1.0,
        help="Coordinate scale when --bbox is not set. lat=origin_lat+y*scale, lon=origin_lon+x*scale",
    )
    parser.add_argument(
        "--bbox-padding",
        type=float,
        default=0.000001,
        help="Padding added to the printed Arnis bbox",
    )
    parser.add_argument(
        "--skip-decoration",
        action="store_true",
        help="Skip Carto buildings whose Category is Decoration",
    )
    args = parser.parse_args()

    roads = load_geojson(args.roads)
    buildings = load_geojson(args.buildings)
    extent = source_extent([roads, buildings]) if args.bbox else None
    mapper = CoordinateMapper(extent, args.bbox, args.origin_lat, args.origin_lon, args.coord_scale)
    builder = OsmBuilder()

    road_count = convert_roads(roads, mapper, builder)
    building_count = convert_buildings(buildings, mapper, builder, args.skip_decoration)
    if not builder.node_elements:
        raise ValueError("conversion produced no nodes")

    output = builder.build()
    write_json(args.output, output)

    bbox_text = format_bbox(compute_output_bbox(builder, args.bbox_padding))
    if args.bbox_out:
        args.bbox_out.write_text(bbox_text + "\n", encoding="utf-8")

    print(f"wrote: {args.output}")
    print(f"nodes: {len(builder.node_elements)}")
    print(f"ways: {len(builder.way_elements)}")
    print(f"roads: {road_count}")
    print(f"buildings: {building_count}")
    print(f"arnis bbox: {bbox_text}")


if __name__ == "__main__":
    main()
