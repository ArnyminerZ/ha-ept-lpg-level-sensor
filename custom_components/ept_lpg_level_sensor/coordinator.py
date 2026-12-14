"""Coordinator for EPT Tech LPG Level Sensor."""

import asyncio
from datetime import timedelta
import logging
import statistics
import struct
from typing import Any

from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CHARACTERISTIC_UUID,
    CONF_GAS_TYPE,
    CONF_UPDATE_INTERVAL,
    DEFAULT_GAS_TYPE,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    GAS_SPEEDS,
)

_LOGGER = logging.getLogger(__name__)

FRAME_MIN_LENGTH = 10
MEASURE_TIMEOUT = 20.0  # seconds to wait for a non-zero distance per connection
CONNECT_ATTEMPTS = 3  # connection tries inside one connect
MAX_ATTEMPTS = 3  # connections per update (the vendor app also retries)
RETRY_DELAY = 3.0  # seconds between attempts
SETTLE_TIME = 4.0  # seconds to gather extra frames after the first valid one
SETTLE_FRAMES = 3  # stop early once this many valid frames are collected
POLL_INTERVAL = 0.5  # seconds between fallback reads


class _ConnectError(UpdateFailed):
    """Raised when the BLE connection itself could not be established."""


class EPTLpgCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Class to manage fetching EPT LPG sensor data."""

    def __init__(self, hass: HomeAssistant, address: str, config_entry: ConfigEntry) -> None:
        """Initialize."""
        self.address = address
        self.config_entry = config_entry

        # Get update interval from options, fallback to config_entry data or default
        update_mins = config_entry.options.get(
            CONF_UPDATE_INTERVAL,
            config_entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
        )
        update_interval = timedelta(minutes=float(update_mins))

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=update_interval,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from BLE device."""
        frame: tuple[int, int, int, int] | None = None
        last_error: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                result = await self._fetch_frame()
            except _ConnectError as err:
                # establish_connection already retried internally; don't pile on.
                if frame is None:
                    raise
                last_error = err
                break
            except (BleakError, UpdateFailed, TimeoutError) as err:
                last_error = err
                _LOGGER.debug("Attempt %d/%d failed: %s", attempt, MAX_ATTEMPTS, err)
            else:
                # Keep the freshest frame (it carries battery/tilt even with no distance)
                frame = result
                if result[0] != 0:
                    break
                _LOGGER.debug(
                    "Attempt %d/%d: sensor reported no distance yet", attempt, MAX_ATTEMPTS
                )
            if attempt < MAX_ATTEMPTS:
                await asyncio.sleep(RETRY_DELAY)

        if frame is None:
            raise UpdateFailed(f"Failed to read sensor {self.address}: {last_error}")

        raw_median, battery_mv, pitch, roll = frame

        gas_type = self.config_entry.options.get(
            CONF_GAS_TYPE,
            self.config_entry.data.get(CONF_GAS_TYPE, DEFAULT_GAS_TYPE),
        )
        speed_of_sound = GAS_SPEEDS.get(gas_type, GAS_SPEEDS[DEFAULT_GAS_TYPE])

        previous = self.data or {}
        if raw_median:
            # Distance = (Time of Flight * Speed of Sound) / 2
            tof_us: int | None = raw_median
            distance_cm: float | None = (tof_us * speed_of_sound) / 2.0
        else:
            # The sensor never produced a measurement (distance 0 means "still
            # measuring"). Keep the last known value rather than reporting empty.
            _LOGGER.warning(
                "Sensor %s reported no measurement (distance 0); keeping previous value",
                self.address,
            )
            tof_us = previous.get("raw")
            distance_cm = previous.get("distance")

        # Same mapping as the vendor app: 1.5 V -> 0 %, 3.0 V -> 100 %
        battery_pct = max(0, min(100, round((battery_mv - 1500) / 15)))

        service_info = bluetooth.async_last_service_info(
            self.hass, self.address, connectable=True
        )
        rssi = service_info.rssi if service_info else None

        _LOGGER.info(
            "Fetched EPT LPG data: raw_tof=%s, distance=%s cm, battery=%d mV (%d%%), "
            "pitch=%d, roll=%d, RSSI=%s",
            tof_us,
            None if distance_cm is None else round(distance_cm, 2),
            battery_mv,
            battery_pct,
            pitch,
            roll,
            rssi,
        )

        return {
            "raw": tof_us,
            "distance": distance_cm,
            "battery_voltage": battery_mv,
            "battery_level": battery_pct,
            "pitch": pitch,
            "roll": roll,
            "rssi": rssi,
        }

    async def _fetch_frame(self) -> tuple[int, int, int, int]:
        """Connect once and return (raw, battery_mv, pitch, roll)."""
        ble_device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if not ble_device:
            raise UpdateFailed(f"Device with address {self.address} not found on any adapter/proxy")

        _LOGGER.debug("Connecting to EPT LPG sensor at %s", self.address)
        try:
            client = await establish_connection(
                BleakClientWithServiceCache,
                ble_device,
                name=ble_device.name or "EPT LPG Sensor",
                max_attempts=CONNECT_ATTEMPTS,
            )
        except Exception as err:
            raise _ConnectError(f"Failed to connect to {self.address}: {err}") from err

        try:
            return await self._collect_frame(client)
        finally:
            try:
                await client.disconnect()
            except BleakError as err:
                _LOGGER.debug("Error while disconnecting: %s", err)

    async def _collect_frame(self, client: BleakClientWithServiceCache) -> tuple[int, int, int, int]:
        """Wait for a valid measurement and return (raw, battery_mv, pitch, roll).

        The sensor sends distance 0 while it is still measuring, so notifications
        are subscribed to (with periodic reads as fallback) until non-zero
        distances arrive. Returns raw 0 if none arrives before the timeout.
        """
        frames: list[tuple[int, int, int, int]] = []

        def handle(data: bytes | bytearray) -> None:
            _LOGGER.debug("Raw data: %s (length: %d)", bytes(data).hex(), len(data))
            if len(data) < FRAME_MIN_LENGTH:
                return
            frames.append(_parse_frame(data))

        def on_notify(_sender: Any, data: bytearray) -> None:
            handle(data)

        notifying = False
        try:
            await client.start_notify(CHARACTERISTIC_UUID, on_notify)
            notifying = True
        except (BleakError, ValueError, KeyError) as err:
            _LOGGER.debug("Notifications unavailable (%s); falling back to reads", err)

        loop = asyncio.get_running_loop()
        deadline = loop.time() + MEASURE_TIMEOUT
        settle_deadline: float | None = None

        while True:
            if not notifying:
                try:
                    handle(await client.read_gatt_char(CHARACTERISTIC_UUID))
                except BleakError as err:
                    if not frames:
                        raise
                    _LOGGER.debug("Read failed after receiving data: %s", err)

            valid = [f for f in frames if f[0] != 0]
            now = loop.time()
            if valid and settle_deadline is None:
                settle_deadline = now + SETTLE_TIME
            if len(valid) >= SETTLE_FRAMES or (settle_deadline and now >= settle_deadline):
                break
            if now >= deadline:
                break
            if not client.is_connected:
                _LOGGER.debug("Sensor disconnected before a measurement arrived")
                break
            await asyncio.sleep(POLL_INTERVAL)

        if notifying and client.is_connected:
            try:
                await client.stop_notify(CHARACTERISTIC_UUID)
            except (BleakError, ValueError, KeyError):
                pass

        if not frames:
            raise UpdateFailed("No data received from sensor")

        valid = [f for f in frames if f[0] != 0]
        last = frames[-1]
        if valid:
            raw = int(statistics.median(f[0] for f in valid))
            last = valid[-1]
        else:
            raw = 0
        return raw, last[1], last[2], last[3]


def _parse_frame(data: bytes | bytearray) -> tuple[int, int, int, int]:
    """Parse a frame: (raw distance, battery mV, pitch, roll).

    Layout (little endian), as used by the vendor app:
    int32 distance, int16 pitch, int16 roll, int16 battery (mV).
    """
    distance, pitch, roll, battery = struct.unpack_from("<ihhh", data, 0)
    return distance, battery, pitch, roll
