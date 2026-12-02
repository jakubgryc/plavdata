import logging
import random
import time
from dataclasses import dataclass

logger = logging.getLogger(__name__)



@dataclass
class SwimmerData:
    csps_id: int
    name: str
    surname: str
    birth_year: int
    sex: str
    membership_start: str | None
    membership_end: str | None


def wait_random(lower: float = 0.5, upper: float = 1.5) -> None:
    wait_time = random.uniform(lower, upper)
    logger.info(f"Waiting for {wait_time:.2f} seconds to avoid rate limiting...")
    time.sleep(wait_time)
