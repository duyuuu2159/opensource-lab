"""GPX track statistics using only the Python standard library."""
from __future__ import annotations
from datetime import datetime
from math import asin, cos, isfinite, radians, sin, sqrt
import re
import xml.etree.ElementTree as ET

EARTH_RADIUS_M = 6371008.8
_FORBIDDEN = re.compile(rb'<!DOCTYPE|<!ENTITY', re.IGNORECASE)

class GPXError(ValueError):
    """Input is not a supported GPX 1.1 track document."""

def _local(tag):
    return tag.rsplit('}', 1)[-1] if isinstance(tag, str) else ''

def _namespace(tag):
    if isinstance(tag, str) and tag.startswith('{') and '}' in tag:
        return tag[1:].split('}', 1)[0]
    return ''

def _haversine(lat1, lon1, lat2, lon2):
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dlam = radians(lon2 - lon1)
    a = sin(dphi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(dlam / 2) ** 2
    return 2 * EARTH_RADIUS_M * asin(min(1.0, sqrt(a)))

def _coordinate(raw_lat, raw_lon):
    try:
        lat = float(raw_lat)
        lon = float(raw_lon)
    except (TypeError, ValueError):
        return None
    if not (isfinite(lat) and isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon

def _elevation(point):
    for child in point:
        if _local(child.tag) == 'ele':
            try:
                value = float((child.text or '').strip())
            except ValueError:
                return None
            return value if isfinite(value) else None
    return None

def _time(point):
    for child in point:
        if _local(child.tag) == 'time':
            text = (child.text or '').strip()
            if not text:
                return None
            if text.endswith(('Z', 'z')):
                text = text[:-1] + '+00:00'
            try:
                dt = datetime.fromisoformat(text)
            except ValueError:
                return None
            if dt.utcoffset() is None:
                return None
            return dt.timestamp()
    return None

def summarize_gpx(data):
    """Return counts, distance, elevation change, and time span for GPX tracks."""
    if isinstance(data, str):
        raw = data.encode('utf-8')
    elif isinstance(data, (bytes, bytearray)):
        raw = bytes(data)
    else:
        raise TypeError('GPX input must be str or bytes')
    if raw.startswith(b'\xef\xbb\xbf'):
        raw = raw[3:]
    if _FORBIDDEN.search(raw):
        raise GPXError('DOCTYPE and ENTITY declarations are not accepted')
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise GPXError('malformed XML') from exc
    if _local(root.tag) != 'gpx':
        raise GPXError('root element must be gpx')
    ns = _namespace(root.tag)
    if ns not in {'', 'http://www.topografix.com/GPX/1/1'}:
        raise GPXError('only GPX 1.1 namespaces are supported')
    tracks = [child for child in root if _local(child.tag) == 'trk']
    if not tracks:
        raise GPXError('GPX document contains no trk elements')
    trk_count = len(tracks)
    seg_count = point_count = valid_count = 0
    invalid_coord = invalid_time = missing_ele = 0
    distance = ascent = descent = 0.0
    timestamps = []
    for trk in tracks:
        segments = [child for child in trk if _local(child.tag) == 'trkseg']
        seg_count += len(segments)
        for seg in segments:
            segment_points = []
            for node in seg:
                if _local(node.tag) != 'trkpt':
                    continue
                point_count += 1
                coord = _coordinate(node.get('lat'), node.get('lon'))
                if coord is None:
                    invalid_coord += 1
                    continue
                valid_count += 1
                segment_points.append(coord)
                stamp = _time(node)
                if stamp is None:
                    invalid_time += 1
                else:
                    timestamps.append(stamp)
            for first, second in zip(segment_points, segment_points[1:]):
                distance += _haversine(first[0], first[1], second[0], second[1])
            elevations = []
            for node in seg:
                if _local(node.tag) != 'trkpt':
                    continue
                if _coordinate(node.get('lat'), node.get('lon')) is None:
                    continue
                value = _elevation(node)
                if value is None:
                    missing_ele += 1
                else:
                    elevations.append(value)
            for before, after in zip(elevations, elevations[1:]):
                change = after - before
                if change > 0:
                    ascent += change
                else:
                    descent -= change
    duration = (max(timestamps) - min(timestamps)) if len(timestamps) >= 2 else 0.0
    return {
        'tracks': trk_count, 'segments': seg_count, 'points': point_count,
        'valid_points': valid_count, 'invalid_point_count': invalid_coord,
        'invalid_time_count': invalid_time, 'missing_elevation_count': missing_ele,
        'distance_meters': round(distance, 3), 'ascent_m': round(ascent, 3),
        'descent_m': round(descent, 3), 'duration_seconds': round(duration, 3),
        'warnings': [] if invalid_coord == 0 else ['some points had invalid coordinates and were skipped'],
    }

def summarize_text(text):
    return summarize_gpx(text)
