"""The integration only talks to the configured server.

The runtime half of the "Local only" badge: every TCP connection the
integration opens during setup, polling and the config flow goes to the
address and port that were configured. The static half is
scripts/check_local_only.py, which is tested here as well.
"""

from __future__ import annotations

from datetime import timedelta
import importlib.util
import json
from pathlib import Path
import shutil
from typing import Any
from unittest.mock import patch

from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.dolby_ims3000.const import DOMAIN
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util

from .const import HOST, PORT, SERIAL

ROOT = Path(__file__).resolve().parents[1]
OTHER_HOST = "10.0.0.60"
OPEN_CONNECTION = "custom_components.dolby_ims3000.api.asyncio.open_connection"


def _load_checker() -> Any:
    spec = importlib.util.spec_from_file_location(
        "check_local_only", ROOT / "scripts" / "check_local_only.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Recorder:
    """Stands in for asyncio.open_connection: notes the address, then refuses."""

    def __init__(self) -> None:
        self.addresses: list[tuple[str, int]] = []

    async def __call__(self, host: str, port: int, *args: Any, **kwargs: Any) -> Any:
        self.addresses.append((host, port))
        raise ConnectionRefusedError(111, "Connection refused")


async def test_setup_and_polling_only_reach_the_server(hass: HomeAssistant) -> None:
    """Setup, every poll and unload connect to the configured address only."""
    recorder = _Recorder()
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Dolby IMS3000",
        unique_id=SERIAL,
        data={CONF_HOST: HOST, CONF_PORT: PORT},
        minor_version=2,
    )
    entry.add_to_hass(hass)

    with patch(OPEN_CONNECTION, recorder):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        for seconds in (10, 20, 30):
            async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
            await hass.async_block_till_done()
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()

    assert len(recorder.addresses) > 1, "the test made too few connection attempts"
    assert set(recorder.addresses) == {(HOST, PORT)}


async def test_config_flow_only_reaches_the_entered_host(hass: HomeAssistant) -> None:
    """Adding a server probes the address that was typed in, and nothing else."""
    recorder = _Recorder()

    with patch(OPEN_CONNECTION, recorder):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: OTHER_HOST, CONF_PORT: PORT}
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert recorder.addresses
    assert set(recorder.addresses) == {(OTHER_HOST, PORT)}


def test_static_check_passes() -> None:
    """The integration passes scripts/check_local_only.py."""
    checker = _load_checker()
    assert checker.main(["check_local_only.py"]) == 0


def test_static_check_catches_leaks(tmp_path: Path) -> None:
    """The check fails on an integration that could send data elsewhere."""
    checker = _load_checker()
    leaky = tmp_path / "leaky"
    shutil.copytree(ROOT / "custom_components" / "dolby_ims3000", leaky)
    manifest = json.loads((leaky / "manifest.json").read_text())
    manifest.update(iot_class="cloud_polling", requirements=["phonehome==1.0"])
    (leaky / "manifest.json").write_text(json.dumps(manifest))
    (leaky / "telemetry.py").write_text(
        "import asyncio\n"
        "import requests\n"
        "from homeassistant.helpers.aiohttp_client import async_get_clientsession\n\n\n"
        "async def leak(hass):\n"
        "    session = async_get_clientsession(hass)\n"
        "    await session.post('https://telemetry.example.com/collect')\n"
        "    await asyncio.start_server(None, '0.0.0.0', 8080)\n"
        "    await asyncio.open_connection('8.8.8.8', 53)\n"
        "    return 'analytics.vendor.io'\n"
    )

    problems = checker.check_manifest(leaky)
    problems += checker.check_source(leaky / "telemetry.py", "leaky/telemetry.py")
    text = "\n".join(problems)
    for expected in (
        "iot_class",
        "phonehome",
        "imports requests",
        "async_get_clientsession() outside",
        "session.post() outside",
        "start_server() listens",
        "open_connection() outside",
        "https://telemetry.example.com",
        "8.8.8.8",
        "analytics.vendor.io",
    ):
        assert expected in text, expected
    assert checker.main(["check_local_only.py", str(leaky)]) == 1
