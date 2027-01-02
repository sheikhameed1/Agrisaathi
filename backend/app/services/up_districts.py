"""Canonical list of all 75 Uttar Pradesh districts with approximate centers and normalization."""

from typing import TypedDict


class DistrictInfo(TypedDict):
    name: str
    lat: float
    lon: float


UP_DISTRICTS: tuple[DistrictInfo, ...] = (
    {"name": "Agra", "lat": 27.1767, "lon": 78.0081},
    {"name": "Aligarh", "lat": 27.8974, "lon": 78.0880},
    {"name": "Ambedkar Nagar", "lat": 26.4050, "lon": 82.5254},
    {"name": "Amethi", "lat": 26.1539, "lon": 81.8143},
    {"name": "Amroha", "lat": 28.9034, "lon": 78.4673},
    {"name": "Auraiya", "lat": 26.4648, "lon": 79.5094},
    {"name": "Ayodhya", "lat": 26.7922, "lon": 82.1998},
    {"name": "Azamgarh", "lat": 26.0739, "lon": 83.1859},
    {"name": "Baghpat", "lat": 28.9477, "lon": 77.2187},
    {"name": "Bahraich", "lat": 27.5742, "lon": 81.5944},
    {"name": "Ballia", "lat": 25.7581, "lon": 84.1497},
    {"name": "Balrampur", "lat": 27.4307, "lon": 82.1812},
    {"name": "Banda", "lat": 25.4754, "lon": 80.3358},
    {"name": "Barabanki", "lat": 26.9267, "lon": 81.1834},
    {"name": "Bareilly", "lat": 28.3670, "lon": 79.4304},
    {"name": "Basti", "lat": 26.8041, "lon": 82.7611},
    {"name": "Bhadohi", "lat": 25.3947, "lon": 82.5703},
    {"name": "Bijnor", "lat": 29.3724, "lon": 78.1358},
    {"name": "Budaun", "lat": 28.0362, "lon": 79.1261},
    {"name": "Bulandshahr", "lat": 28.4069, "lon": 77.8498},
    {"name": "Chandauli", "lat": 25.2581, "lon": 83.2683},
    {"name": "Chitrakoot", "lat": 25.2039, "lon": 80.9167},
    {"name": "Deoria", "lat": 26.5024, "lon": 83.7791},
    {"name": "Etah", "lat": 27.5588, "lon": 78.6626},
    {"name": "Etawah", "lat": 26.7855, "lon": 79.0215},
    {"name": "Farrukhabad", "lat": 27.3924, "lon": 79.5800},
    {"name": "Fatehpur", "lat": 25.9277, "lon": 80.8130},
    {"name": "Firozabad", "lat": 27.1591, "lon": 78.3957},
    {"name": "Gautam Buddha Nagar", "lat": 28.4744, "lon": 77.5040},
    {"name": "Ghaziabad", "lat": 28.6692, "lon": 77.4538},
    {"name": "Ghazipur", "lat": 25.5878, "lon": 83.5783},
    {"name": "Gonda", "lat": 27.1338, "lon": 81.9619},
    {"name": "Gorakhpur", "lat": 26.7606, "lon": 83.3732},
    {"name": "Hamirpur", "lat": 25.9557, "lon": 80.1516},
    {"name": "Hapur", "lat": 28.7306, "lon": 77.7759},
    {"name": "Hardoi", "lat": 27.3949, "lon": 80.1311},
    {"name": "Hathras", "lat": 27.5950, "lon": 78.0507},
    {"name": "Jalaun", "lat": 26.1436, "lon": 79.3389},
    {"name": "Jaunpur", "lat": 25.7464, "lon": 82.6837},
    {"name": "Jhansi", "lat": 25.4484, "lon": 78.5685},
    {"name": "Kannauj", "lat": 27.0514, "lon": 79.9137},
    {"name": "Kanpur Dehat", "lat": 26.3800, "lon": 79.9500},
    {"name": "Kanpur Nagar", "lat": 26.4499, "lon": 80.3319},
    {"name": "Kasganj", "lat": 27.8087, "lon": 78.6460},
    {"name": "Kaushambi", "lat": 25.5313, "lon": 81.3752},
    {"name": "Kheri", "lat": 27.9462, "lon": 80.7787},
    {"name": "Kushinagar", "lat": 26.7405, "lon": 83.8886},
    {"name": "Lalitpur", "lat": 24.6912, "lon": 78.4138},
    {"name": "Lucknow", "lat": 26.8467, "lon": 80.9462},
    {"name": "Maharajganj", "lat": 27.1449, "lon": 83.5621},
    {"name": "Mahoba", "lat": 25.2917, "lon": 79.8712},
    {"name": "Mainpuri", "lat": 27.2286, "lon": 79.0252},
    {"name": "Mathura", "lat": 27.4924, "lon": 77.6737},
    {"name": "Mau", "lat": 25.9417, "lon": 83.5611},
    {"name": "Meerut", "lat": 28.9845, "lon": 77.7064},
    {"name": "Mirzapur", "lat": 25.1337, "lon": 82.5644},
    {"name": "Moradabad", "lat": 28.8386, "lon": 78.7733},
    {"name": "Muzaffarnagar", "lat": 29.4727, "lon": 77.7085},
    {"name": "Pilibhit", "lat": 28.6305, "lon": 79.8041},
    {"name": "Pratapgarh", "lat": 25.8975, "lon": 81.9453},
    {"name": "Prayagraj", "lat": 25.4358, "lon": 81.8463},
    {"name": "Raebareli", "lat": 26.2345, "lon": 81.2409},
    {"name": "Rampur", "lat": 28.7983, "lon": 79.0220},
    {"name": "Saharanpur", "lat": 29.9680, "lon": 77.5552},
    {"name": "Sambhal", "lat": 28.5844, "lon": 78.5700},
    {"name": "Sant Kabir Nagar", "lat": 26.7745, "lon": 83.0715},
    {"name": "Shahjahanpur", "lat": 27.8837, "lon": 79.9122},
    {"name": "Shamli", "lat": 29.4496, "lon": 77.3128},
    {"name": "Shravasti", "lat": 27.5030, "lon": 82.0542},
    {"name": "Siddharthnagar", "lat": 27.2564, "lon": 83.0958},
    {"name": "Sitapur", "lat": 27.5680, "lon": 80.6790},
    {"name": "Sonbhadra", "lat": 24.6897, "lon": 83.0684},
    {"name": "Sultanpur", "lat": 26.2648, "lon": 82.0727},
    {"name": "Unnao", "lat": 26.5393, "lon": 80.4878},
    {"name": "Varanasi", "lat": 25.3176, "lon": 82.9739},
)

_DISTRICT_BY_LOWER: dict[str, DistrictInfo] = {d["name"].lower(): d for d in UP_DISTRICTS}

_ALIASES: dict[str, str] = {
    "allahabad": "Prayagraj",
    "faizabad": "Ayodhya",
    "lakhimpur kheri": "Kheri",
    "lakhimpur": "Kheri",
    "sant ravidas nagar": "Bhadohi",
    "jyotiba phule nagar": "Amroha",
    "noida": "Gautam Buddha Nagar",
    "greater noida": "Gautam Buddha Nagar",
    "kanpur": "Kanpur Nagar",
    "rae bareli": "Raebareli",
    "badaun": "Budaun",
    "mahamaya nagar": "Hathras",
    "kanshiram nagar": "Kasganj",
    "prabuddha nagar": "Shamli",
    "panchsheel nagar": "Hapur",
    "bhim nagar": "Sambhal",
    "chatrapati shahuji maharaj nagar": "Amethi",
}


def normalize_up_district(raw: str | None) -> str | None:
    """Normalize a raw district string to a canonical UP district name if recognized."""
    if not raw:
        return None
    cleaned = raw.strip()
    for suffix in (" district", " tehsil", " division", " mandal"):
        if cleaned.lower().endswith(suffix):
            cleaned = cleaned[: -len(suffix)].strip()
    lower = cleaned.lower()
    if lower in _DISTRICT_BY_LOWER:
        return _DISTRICT_BY_LOWER[lower]["name"]
    if lower in _ALIASES:
        return _ALIASES[lower]
    return None


def get_up_district_center(district: str | None) -> tuple[float, float] | None:
    """Return approximate (lat, lon) center for a recognized UP district."""
    canonical = normalize_up_district(district)
    if not canonical:
        return None
    info = _DISTRICT_BY_LOWER[canonical.lower()]
    return info["lat"], info["lon"]
