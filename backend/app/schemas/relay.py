from app.schemas.base import CamelModel


class RelaySwimmerInfo(CamelModel):
    swimmer_id: int
    name: str
    surname: str
    time: int
    stroke: str | None = None


class RelayResult(CamelModel):
    total_time: int
    swimmers: list[RelaySwimmerInfo]


class BestRelayResponse(CamelModel):
    relays: list[RelayResult]
    best_time: int | None = None


class TeamResult(CamelModel):
    swimmers: list[RelaySwimmerInfo]
    total_time: int


class EqualRelaysResponse(CamelModel):
    teams: list[TeamResult]
    delta: int
    swimmers_per_relay: int


class BestRelayRequest(CamelModel):
    swimmer_ids: list[int]
    relay_type: str = "freestyle"


class EqualRelaysRequest(CamelModel):
    swimmer_ids: list[int]
    num_relays: int = 2
