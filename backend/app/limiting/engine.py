import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

SCRIPTS = Path(__file__).parent
CLOCK = """local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
"""


@dataclass(frozen=True)
class Policy:
    limit: int
    parameter: int  # Window seconds or millitokens per second.


def setting(name, default, scale=1):
    try:
        value = Decimal(os.getenv(name, str(default)))
        if not value.is_finite() or not 0 < value <= 1_000_000:
            raise ValueError(name)
        units = int(value * scale)
        if not units or value != Decimal(units) / scale:
            raise ValueError(name)
        return units
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"Invalid limiter setting {name}") from error


def policies():
    return {
        "fixed-window": Policy(setting("FIXED_WINDOW_LIMIT", 10), setting("FIXED_WINDOW_SECONDS", 60)),
        "sliding-window": Policy(setting("SLIDING_WINDOW_LIMIT", 10), setting("SLIDING_WINDOW_SECONDS", 60)),
        "token-bucket": Policy(setting("TOKEN_BUCKET_CAPACITY", 10), setting("TOKEN_BUCKET_REFILL_RATE", 1, 1000)),
    }


def algorithm_source(algorithm):
    return (SCRIPTS / (algorithm.replace("-", "_") + ".lua")).read_text()
