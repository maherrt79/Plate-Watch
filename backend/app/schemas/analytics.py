from typing import List
from pydantic import BaseModel

from .sighting import Sighting


class ConvoyGroup(BaseModel):
    leader_sighting: Sighting
    followers: List[Sighting]


class ODMatrixEntry(BaseModel):
    origin: str
    destination: str
    count: int
