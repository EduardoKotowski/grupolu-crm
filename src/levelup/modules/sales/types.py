from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DealStage:
    id: str
    name: str
    probability: int
    status: str = 'aberta'
