"""Dreo API for controlling fans."""

import logging
from typing import TYPE_CHECKING, Dict

from .constant import HORIZONTAL_ANGLE_ADJ_KEY, HORIZONTAL_OSCILLATION_ANGLE_KEY, OSCILLATION_KEY, SHAKEHORIZON_KEY, SHAKEHORIZONANGLE_KEY

from .pydreofanbase import PyDreoFanBase
from .controls import numeric_modes
from .models import DreoDeviceDetails

_LOGGER = logging.getLogger(__name__)

if TYPE_CHECKING:
    from pydreo import PyDreo


class PyDreoTowerFan(PyDreoFanBase):
    """Base class for Dreo Fan API Calls."""

    def __init__(self, device_definition: DreoDeviceDetails, details: Dict[str, list], dreo: "PyDreo"):
        """Initialize air devices."""
        super().__init__(device_definition, details, dreo)

        self._shakehorizon = None
        self._oscillating = None
        self._shakehorizonangle = None
        self._oscillation_angle_key = None
        self._horizontal_angle = None

    @staticmethod
    def _parse_hangleadj(value: object) -> int | None:
        """Read a signed fixed position, including zero, from a device report."""
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            return None
        try:
            return int(value)
        except ValueError:
            return None

    @staticmethod
    def _parse_hoscangle(value: str) -> int | None:
        """Parse hoscangle string (`left,right`) into total sweep width.

        Returns the computed width (`right - left`) when the input is valid and ordered.
        Returns None when input is missing, malformed, or not an increasing range.
        """
        if not isinstance(value, str):
            return None
        angles = value.split(",", maxsplit=1)
        if len(angles) != 2:
            return None
        try:
            left = int(angles[0])
            right = int(angles[1])
        except ValueError:
            return None
        if left < right:
            return right - left
        return None

    def parse_preset_modes(self, details: dict) -> list[tuple[str, int]] | None:
        """Parse numeric presets from the device controls."""
        return numeric_modes(details, self.device_definition.preset_modes)

    @property
    def oscillating(self) -> bool:
        """Returns `True` if either horizontal or vertical oscillation is on."""
        if self._shakehorizon is not None:
            return self._shakehorizon
        elif self._oscillating is not None:
            return self._oscillating
        return None

    @oscillating.setter
    def oscillating(self, value: bool) -> None:
        """Enable or disable oscillation"""
        _LOGGER.debug("oscillating: oscillating.setter")

        if self._shakehorizon is not None:
            if self._shakehorizon == value:
                _LOGGER.debug("oscillating: oscillating - value already %s, skipping command", value)
                return
            self._send_command(SHAKEHORIZON_KEY, value)
        elif self._oscillating is not None:
            if self._oscillating == value:
                _LOGGER.debug("oscillating: oscillating - value already %s, skipping command", value)
                return
            self._send_command(OSCILLATION_KEY, value)
        else:
            raise NotImplementedError("Attempting to set oscillating on a device that doesn't support.")

    @property
    def horizontal_angle(self) -> int | None:
        """Return the reported fixed horizontal position in degrees."""
        return self._horizontal_angle

    @horizontal_angle.setter
    def horizontal_angle(self, value: float) -> None:
        """Set the fixed position independently of the oscillation sweep."""
        if self._horizontal_angle is None:
            raise NotImplementedError("This tower fan has not reported a fixed horizontal angle.")
        angle = int(value)
        if angle != self._horizontal_angle:
            self._send_command(HORIZONTAL_ANGLE_ADJ_KEY, angle)

    @property
    def shakehorizonangle(self) -> int:
        """Get the current oscillation angle"""
        if self._shakehorizonangle is not None:
            return self._shakehorizonangle

    @shakehorizonangle.setter
    def shakehorizonangle(self, value: int) -> None:
        """Set the oscillation angle."""
        _LOGGER.debug("shakehorizonangle: shakehorizonangle.setter")
        new_value = int(value)
        if self._oscillation_angle_key is None:
            raise RuntimeError("Oscillation angle command key has not been initialized from device state yet.")
        if self._shakehorizonangle == new_value:
            _LOGGER.debug("shakehorizonangle: shakehorizonangle - value already %s, skipping command", new_value)
            return
        if self._oscillation_angle_key == HORIZONTAL_OSCILLATION_ANGLE_KEY:
            half = new_value // 2
            command_value = f"{-half},{half}"
        elif self._oscillation_angle_key == SHAKEHORIZONANGLE_KEY:
            command_value = new_value
        else:
            raise RuntimeError(f"Internal error: unsupported oscillation angle key {self._oscillation_angle_key}. This is a bug in the integration.")

        self._send_command(self._oscillation_angle_key, command_value)

    def update_state(self, state: dict):
        """Process the state dictionary from the REST API."""
        _LOGGER.debug("update_state: update_state")
        super().update_state(state)

        self._horizontal_angle = self._parse_hangleadj(self.get_state_update_value(state, HORIZONTAL_ANGLE_ADJ_KEY))
        shakehorizonangle = self.get_state_update_value(state, SHAKEHORIZONANGLE_KEY)
        if shakehorizonangle is not None:
            self._oscillation_angle_key = SHAKEHORIZONANGLE_KEY
        self._shakehorizon = self.get_state_update_value(state, SHAKEHORIZON_KEY)
        self._shakehorizonangle = shakehorizonangle
        # If shakehorizonangle is unavailable (including first-state load), fall back to hoscangle.
        if self._shakehorizonangle is None and self._oscillation_angle_key != SHAKEHORIZONANGLE_KEY:
            hoscangle = self.get_state_update_value(state, HORIZONTAL_OSCILLATION_ANGLE_KEY)
            parsed_hoscangle = self._parse_hoscangle(hoscangle)
            if parsed_hoscangle is not None:
                self._shakehorizonangle = parsed_hoscangle
                self._oscillation_angle_key = HORIZONTAL_OSCILLATION_ANGLE_KEY
        self._oscillating = self.get_state_update_value(state, OSCILLATION_KEY)

    def handle_server_update(self, message):
        """Process a websocket update"""
        _LOGGER.debug("handle_server_update: handle_server_update")
        super().handle_server_update(message)

        angle = self._parse_hangleadj(self.get_server_update_key_value(message, HORIZONTAL_ANGLE_ADJ_KEY))
        if angle is not None:
            self._horizontal_angle = angle

        # Some tower fans use SHAKEHORIZON and some seem to use OSCON
        val_shakehorizon = self.get_server_update_key_value(message, SHAKEHORIZON_KEY)
        if isinstance(val_shakehorizon, bool):
            self._shakehorizon = val_shakehorizon

        val_shakehorizonangle = self.get_server_update_key_value(message, SHAKEHORIZONANGLE_KEY)
        if isinstance(val_shakehorizonangle, int):
            self._shakehorizonangle = val_shakehorizonangle
            self._oscillation_angle_key = SHAKEHORIZONANGLE_KEY

        val_hoscangle = self.get_server_update_key_value(message, HORIZONTAL_OSCILLATION_ANGLE_KEY)
        parsed_hoscangle = self._parse_hoscangle(val_hoscangle)
        if parsed_hoscangle is not None and not isinstance(val_shakehorizonangle, int):
            self._shakehorizonangle = parsed_hoscangle
            self._oscillation_angle_key = HORIZONTAL_OSCILLATION_ANGLE_KEY

        val_horiz_oscillation = self.get_server_update_key_value(message, OSCILLATION_KEY)
        if isinstance(val_horiz_oscillation, bool):
            self._oscillating = val_horiz_oscillation
