from .base import CarInterface, Command


class NullCar(CarInterface):
    """Accepts and discards commands. Used when only vision and overlay are wanted (video replay)."""

    def _transmit(self, cmd: Command):
        pass


class RecordingCar(CarInterface):
    """Keeps every command it was sent. A test double for the driver and for any real-car adapter."""

    def __init__(self):
        super().__init__()
        self.sent: list[Command] = []

    def _transmit(self, cmd: Command):
        self.sent.append(cmd)
