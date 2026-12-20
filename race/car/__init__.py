"""Swappable car control: `make_car("sim", sim=...)`, `make_car("null")`, or register a real-car adapter."""
from typing import Callable

from .base import STOP, WHEEL_STRAIGHT, SPEED_STOP, CarInterface, Command
from .null import NullCar, RecordingCar
from .sim import SimCar
from .udp import UdpCar

_REGISTRY: dict[str, Callable[..., CarInterface]] = {"null": NullCar, "recording": RecordingCar, "sim": SimCar, "udp": UdpCar}


def register_car(name: str, factory: Callable[..., CarInterface]):
    """Add a car type (e.g. an HTTP or Bluetooth adapter) without touching the driver."""
    _REGISTRY[name] = factory


def make_car(name: str, **options) -> CarInterface:
    try:
        return _REGISTRY[name](**options)
    except KeyError:
        raise ValueError(f"unknown car '{name}', available: {sorted(_REGISTRY)}") from None


__all__ = ["CarInterface", "Command", "NullCar", "RecordingCar", "SimCar", "UdpCar", "STOP", "WHEEL_STRAIGHT", "SPEED_STOP",
           "make_car", "register_car"]
