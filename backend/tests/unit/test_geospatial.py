from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.tools import ToolDispatcher
from app.clients import geocoding_client, news_client
from app.clients.geocoding_client import GeoapifyGeocodingClient, reverse_geocode_location
from app.core.config import Settings
from app.core.exceptions import ExternalServiceError
from app.schemas.auth import RegisterRequest
from app.schemas.decision import ChatRequest
from app.schemas.plot import PlotUpdateRequest
from app.services.geospatial import great_circle_distance_km
from app.services.up_districts import UP_DISTRICTS, get_up_district_center, normalize_up_district


def test_great_circle_distance_is_zero_for_same_point() -> None:
    assert great_circle_distance_km(26.38, 79.95, 26.38, 79.95) == 0


def test_great_circle_distance_uses_earth_surface_distance() -> None:
    assert great_circle_distance_km(0, 0, 1, 0) == pytest.approx(111.2, abs=0.1)


def test_registration_requires_both_location_coordinates() -> None:
    with pytest.raises(ValueError, match="provided together"):
        RegisterRequest(
            name="Test Farmer",
            phone="9876543210",
            pin="123456",
            lat=26.38,
        )


def test_plot_location_update_requires_both_coordinates() -> None:
    with pytest.raises(ValueError, match="provided together"):
        PlotUpdateRequest(lat=26.38)


@pytest.mark.asyncio
async def test_geoapify_search_returns_place_without_sending_farm_coordinates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: dict[str, object] = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict[str, object]:
            return {
                "results": [
                    {"lat": "26.5", "lon": "80.1", "formatted": "Rura, Uttar Pradesh, India"}
                ]
            }

    class FakeAsyncClient:
        async def __aenter__(self) -> "FakeAsyncClient":
            return self

        async def __aexit__(self, *_args: object) -> None:
            pass

        async def get(self, url: str, *, params: dict[str, object]) -> FakeResponse:
            observed["url"] = url
            observed["params"] = params
            return FakeResponse()

    monkeypatch.setattr(
        geocoding_client.httpx,
        "AsyncClient",
        lambda **_kwargs: FakeAsyncClient(),
    )
    place = await GeoapifyGeocodingClient("test-key").search_place("Rura", "Kanpur Dehat")

    assert place == {"lat": 26.5, "lon": 80.1, "formatted": "Rura, Uttar Pradesh, India"}
    params = observed["params"]
    assert isinstance(params, dict)
    assert params["text"] == "Rura, Kanpur Dehat, India"
    assert "lat" not in params and "lon" not in params


@pytest.mark.asyncio
async def test_geoapify_search_requires_an_api_key() -> None:
    with pytest.raises(ExternalServiceError, match="not configured"):
        await GeoapifyGeocodingClient("").search_place("Rura", "Kanpur Dehat")


def test_chat_request_requires_both_device_coordinates() -> None:
    with pytest.raises(ValueError, match="provided together"):
        ChatRequest(message="How far is Rura?", device_lat=26.38)


@pytest.mark.asyncio
async def test_geoapify_road_route_parses_distance_and_duration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict[str, object]:
            return {
                "features": [
                    {"properties": {"distance": 14320, "time": 1250}},
                ]
            }

    class FakeAsyncClient:
        async def __aenter__(self) -> "FakeAsyncClient":
            return self

        async def __aexit__(self, *_args: object) -> None:
            pass

        async def get(self, _url: str, *, params: dict[str, object]) -> FakeResponse:
            return FakeResponse()

    monkeypatch.setattr(
        geocoding_client.httpx,
        "AsyncClient",
        lambda **_kwargs: FakeAsyncClient(),
    )
    route = await GeoapifyGeocodingClient("test-key").get_road_route(26.38, 79.95, 26.48, 79.90)
    assert route == {"distance_km": 14.3, "duration_min": 21}


@pytest.mark.asyncio
async def test_dispatcher_device_road_distance_maps_and_news(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_search_place(self: GeoapifyGeocodingClient, place_name: str, district: str) -> dict[str, object]:
        return {"lat": 26.48, "lon": 79.90, "formatted": f"{place_name}, {district}, India"}

    async def fake_road_route(
        self: GeoapifyGeocodingClient, _s_lat: float, _s_lon: float, _e_lat: float, _e_lon: float
    ) -> dict[str, object]:
        return {"distance_km": 15.6, "duration_min": 24}

    monkeypatch.setattr(GeoapifyGeocodingClient, "search_place", fake_search_place)
    monkeypatch.setattr(GeoapifyGeocodingClient, "get_road_route", fake_road_route)

    class FakePlotRepo:
        async def get_selected_plot(self, _farmer_id: object) -> dict[str, object]:
            return {"lat": 26.38, "lon": 79.95, "district": "Kanpur Dehat", "location_accuracy": "approximate"}

    class FakeChatRepo:
        async def log_tool_call(self, **_kwargs: object) -> None:
            pass

    class FakeLLM:
        async def search_web(self, *, query: str, region: str) -> dict[str, object]:
            return {
                "summary": f"Latest update on {query} in {region}.",
                "sources": [{"name": "PIB India", "url": "https://pib.gov.in/example"}],
            }

    dispatcher = ToolDispatcher(
        farmer_id=uuid4(),
        request_id="req-1",
        plot_repo=FakePlotRepo(),  # type: ignore[arg-type]
        market_repo=SimpleNamespace(),  # type: ignore[arg-type]
        decision_repo=SimpleNamespace(),  # type: ignore[arg-type]
        constraint_repo=SimpleNamespace(),  # type: ignore[arg-type]
        chat_repo=FakeChatRepo(),  # type: ignore[arg-type]
        market_weather_svc=SimpleNamespace(),  # type: ignore[arg-type]
        decision_svc=SimpleNamespace(),  # type: ignore[arg-type]
        action_svc=SimpleNamespace(),  # type: ignore[arg-type]
        rag_svc=SimpleNamespace(),  # type: ignore[arg-type]
        settings=Settings(geoapify_api_key="test-key"),
        device_location=(26.40, 79.96),
        llm=FakeLLM(),
    )

    dist = await dispatcher.execute("get_distance_from_farm", {"place_name": "Rura"})
    assert dist["origin_type"] == "device_gps"
    assert dist["distance_km"] == 15.6
    assert dist["duration_min"] == 24
    assert dist["distance_type"] == "road distance (driving)"

    maps = await dispatcher.execute(
        "open_google_maps",
        {
            "origin_lat": dist["origin_lat"],
            "origin_lon": dist["origin_lon"],
            "destination_lat": dist["destination_lat"],
            "destination_lon": dist["destination_lon"],
            "destination_name": dist["destination"],
        },
    )
    assert maps["ready"] is True
    assert dispatcher.external_action is not None
    assert dispatcher.external_action["type"] == "google_maps"
    assert "https://www.google.com/maps/dir/?api=1" in dispatcher.external_action["url"]

    news = await dispatcher.execute("search_latest_news", {"query": "wheat MSP"})
    assert "wheat MSP" in news["summary"]
    assert any(s.get("url") == "https://pib.gov.in/example" for s in dispatcher.sources)


@pytest.mark.asyncio
async def test_dispatcher_requests_device_gps_and_falls_back_to_rss_news(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakePlotRepo:
        async def get_selected_plot(self, _farmer_id: object) -> dict[str, object]:
            return {"lat": 26.38, "lon": 79.95, "district": "Kanpur Dehat", "location_accuracy": "approximate"}

    class FakeChatRepo:
        async def log_tool_call(self, **_kwargs: object) -> None:
            pass

    class FailingSearchLLM:
        async def search_web(self, *, query: str, region: str) -> dict[str, object]:
            raise ExternalServiceError("429 quota exceeded")

    class FakeRssResponse:
        text = (
            "<rss><channel><item>"
            "<title>Kanpur Dehat mandi update - Amar Ujala</title>"
            "<pubDate>Sat, 02 Jan 2027 07:00:00 GMT</pubDate>"
            "<link>https://news.google.com/rss/articles/example</link>"
            "</item></channel></rss>"
        )

        def raise_for_status(self) -> None:
            pass

    class FakeAsyncClient:
        async def __aenter__(self) -> "FakeAsyncClient":
            return self

        async def __aexit__(self, *_args: object) -> None:
            pass

        async def get(self, _url: str, *, params: dict[str, object]) -> FakeRssResponse:
            return FakeRssResponse()

    monkeypatch.setattr(news_client.httpx, "AsyncClient", lambda **_kwargs: FakeAsyncClient())

    dispatcher = ToolDispatcher(
        farmer_id=uuid4(),
        request_id="req-2",
        plot_repo=FakePlotRepo(),  # type: ignore[arg-type]
        market_repo=SimpleNamespace(),  # type: ignore[arg-type]
        decision_repo=SimpleNamespace(),  # type: ignore[arg-type]
        constraint_repo=SimpleNamespace(),  # type: ignore[arg-type]
        chat_repo=FakeChatRepo(),  # type: ignore[arg-type]
        market_weather_svc=SimpleNamespace(),  # type: ignore[arg-type]
        decision_svc=SimpleNamespace(),  # type: ignore[arg-type]
        action_svc=SimpleNamespace(),  # type: ignore[arg-type]
        rag_svc=SimpleNamespace(),  # type: ignore[arg-type]
        settings=Settings(geoapify_api_key="test-key"),
        device_location=None,
        llm=FailingSearchLLM(),
    )

    loc = await dispatcher.execute("get_current_device_location", {})
    assert loc["available"] is False
    assert loc["status"] == "requesting_from_device"
    assert dispatcher.request_location is True

    news = await dispatcher.execute("search_latest_news", {"query": "Kanpur Dehat"})
    assert "Kanpur Dehat mandi update" in news["summary"]
    assert any(s.get("url") == "https://news.google.com/rss/articles/example" for s in dispatcher.sources)


@pytest.mark.asyncio
async def test_dispatcher_uses_nominatim_and_osrm_without_geoapify_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed_queries: list[dict[str, object]] = []

    class FakePlotRepo:
        async def get_selected_plot(self, _farmer_id: object) -> dict[str, object]:
            return {"lat": 26.38, "lon": 79.95, "district": "Kanpur Dehat", "location_accuracy": "approximate"}

    class FakeChatRepo:
        async def log_tool_call(self, **_kwargs: object) -> None:
            pass

    class FakeNominatimResponse:
        def raise_for_status(self) -> None:
            pass

        def json(self) -> list[dict[str, object]]:
            return [{"lat": "28.3947", "lon": "79.4569", "display_name": "Phoenix United, Bareilly, India"}]

    class FakeOsrmResponse:
        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict[str, object]:
            return {"routes": [{"distance": 6600, "duration": 420}]}

    class FakeAsyncClient:
        async def __aenter__(self) -> "FakeAsyncClient":
            return self

        async def __aexit__(self, *_args: object) -> None:
            pass

        async def get(self, url: str, *, params: dict[str, object], headers: dict[str, str]) -> object:
            observed_queries.append({"url": url, "params": params})
            if "nominatim" in url:
                return FakeNominatimResponse()
            return FakeOsrmResponse()

    monkeypatch.setattr(geocoding_client.httpx, "AsyncClient", lambda **_kwargs: FakeAsyncClient())

    dispatcher = ToolDispatcher(
        farmer_id=uuid4(),
        request_id="req-3",
        plot_repo=FakePlotRepo(),  # type: ignore[arg-type]
        market_repo=SimpleNamespace(),  # type: ignore[arg-type]
        decision_repo=SimpleNamespace(),  # type: ignore[arg-type]
        constraint_repo=SimpleNamespace(),  # type: ignore[arg-type]
        chat_repo=FakeChatRepo(),  # type: ignore[arg-type]
        market_weather_svc=SimpleNamespace(),  # type: ignore[arg-type]
        decision_svc=SimpleNamespace(),  # type: ignore[arg-type]
        action_svc=SimpleNamespace(),  # type: ignore[arg-type]
        rag_svc=SimpleNamespace(),  # type: ignore[arg-type]
        settings=Settings(geoapify_api_key=""),
        device_location=(28.3600, 79.4306),
        llm=None,
    )

    dist = await dispatcher.execute("get_distance_from_farm", {"place_name": "Phoenix Mall Bareilly"})
    assert dist["origin_type"] == "device_gps"
    assert dist["distance_km"] == 6.6
    assert dist["duration_min"] == 7
    assert dist["distance_type"] == "road distance (driving)"
    # Verify Kanpur Dehat was NOT forced onto the Bareilly live-GPS query
    nom_params = observed_queries[0]["params"]
    assert isinstance(nom_params, dict)
    assert "Kanpur Dehat" not in str(nom_params["q"])


def test_up_districts_list_and_normalization() -> None:
    assert len(UP_DISTRICTS) == 75
    assert normalize_up_district("Bareilly District") == "Bareilly"
    assert normalize_up_district("Allahabad") == "Prayagraj"
    assert normalize_up_district("Faizabad") == "Ayodhya"
    assert get_up_district_center("Lucknow") == (26.8467, 80.9462)


@pytest.mark.asyncio
async def test_reverse_geocode_location_extracts_up_district(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeReverseResponse:
        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict[str, object]:
            return {
                "address": {
                    "suburb": "Peer Bahoda",
                    "city": "Bareilly",
                    "state_district": "Bareilly District",
                    "state": "Uttar Pradesh",
                }
            }

    class FakeAsyncClient:
        async def __aenter__(self) -> "FakeAsyncClient":
            return self

        async def __aexit__(self, *_args: object) -> None:
            pass

        async def get(self, _url: str, *, params: dict[str, object], headers: dict[str, str]) -> FakeReverseResponse:
            return FakeReverseResponse()

    monkeypatch.setattr(geocoding_client.httpx, "AsyncClient", lambda **_kwargs: FakeAsyncClient())
    resolved = await reverse_geocode_location(28.36, 79.43)
    assert resolved["district"] == "Bareilly"
    assert resolved["state"] == "Uttar Pradesh"
    assert "Bareilly" in str(resolved["location_label"])
