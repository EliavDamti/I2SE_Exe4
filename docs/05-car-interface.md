# Sprint 5 - car control interface

The driver talks to any car through one small interface, `race.car.CarInterface`. Vision and control never know
whether they drive the simulator, a test double or the real RC car.

| Signal | Range | Meaning |
|--------|-------|---------|
| `wheel` | 0-100 % | 50 = straight, <50 = left, >50 = right |
| `speed` | 0-100 % | 0 = stop, 100 = full throttle, no reverse |

## Contract

- `send(wheel, speed)` clamps both to 0-100, turns a non-finite value into straight / stop, transmits, and returns the `Command` actually sent.
- `close()` (or leaving a `with` block) always sends `wheel=50, speed=0` first, and is safe to call twice. A closed car refuses further commands.
- A new car implements only `_transmit(cmd)` (and optionally `_open` / `_close`).

## Included cars

| Name | Class | Use |
|------|-------|-----|
| `null` | `NullCar` | discard commands (video replay) |
| `recording` | `RecordingCar` | keep every command (tests) |
| `sim` | `SimCar` | the FPV simulator; `send` advances one frame |

## Adding the real car

```python
from race.car import CarInterface, register_car

class HttpCar(CarInterface):
    def __init__(self, url): super().__init__(); self.url = url
    def _transmit(self, cmd): requests.get(self.url, params={"wheel": cmd.wheel, "speed": cmd.speed}, timeout=0.2)

register_car("http", HttpCar)
car = make_car("http", url="http://192.168.4.1/drive")
```

The transport is chosen once the real controller is known; only this adapter changes.
