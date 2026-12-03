"""Phase 2 tests for IMD client, adapters, cache, and Open-Meteo fallback."""

import httpx
import pytest
import respx

from mausam_agent.tools.imd.adapters.cityweather_adapter import LiveIMDClient
from mausam_agent.tools.imd.cache import IMDCache
from mausam_agent.tools.imd.client import FakeIMDClient
from mausam_agent.tools.imd.models import IMDSchemaError, IMDUnavailableError


@pytest.mark.asyncio
async def test_fake_imd_client_current_and_alerts() -> None:
    client = FakeIMDClient()
    cur = await client.get_current_weather("43150", "Visakhapatnam")
    assert cur.location == "Visakhapatnam"
    assert cur.temp_c == 29.4
    assert cur.source == "IMD"

    alerts = await client.get_warnings("Coastal Andhra Pradesh")
    assert len(alerts.alerts) == 1
    assert alerts.alerts[0].color_code == "Orange"


@pytest.mark.asyncio
async def test_live_imd_client_parses_list_and_caches() -> None:
    cache = IMDCache()
    client = LiveIMDClient(cache=cache)
    url = "https://mausam.imd.gov.in/api/cityweather_loc.php?id=43150"

    with respx.mock(assert_all_called=True) as mock:
        route = mock.get(url).mock(
            return_value=httpx.Response(
                200,
                json=[
                    {
                        "Temp": "30.5",
                        "Min_Temp": "24.0",
                        "Max_Temp": "32.0",
                        "Humidity": "70",
                        "Weather": "Partly Cloudy",
                        "Date_Time": "2026-12-03 11:30",
                    }
                ],
            )
        )
        res1 = await client.get_current_weather("43150", "Visakhapatnam")
        res2 = await client.get_current_weather("43150", "Visakhapatnam")
        assert route.call_count == 1
        assert res1.temp_c == 30.5
        assert res2.temp_c == 30.5
        assert "IST" in res1.observed_at_ist


@pytest.mark.asyncio
async def test_live_imd_client_schema_error_on_missing_temp() -> None:
    client = LiveIMDClient(cache=IMDCache())
    url = "https://mausam.imd.gov.in/api/cityweather_loc.php?id=99999"

    with respx.mock:
        respx.get(url).mock(return_value=httpx.Response(200, json={"Humidity": "60"}))
        with pytest.raises(IMDSchemaError):
            await client.get_current_weather("99999", "Unknown")


@pytest.mark.asyncio
async def test_live_imd_client_http_500_raises_unavailable() -> None:
    client = LiveIMDClient(cache=IMDCache())
    url = "https://mausam.imd.gov.in/api/cityweather_loc.php?id=99998"

    with respx.mock:
        respx.get(url).mock(return_value=httpx.Response(503))
        with pytest.raises(IMDUnavailableError):
            await client.get_current_weather("99998", "Unknown")
