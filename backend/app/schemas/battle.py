"""Inputs of the battle tools exposed over MCP."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Weather = Literal["clear", "sun", "rain", "sandstorm", "hail"]
Status = Literal["none", "burn", "paralysis", "poison", "toxic", "sleep", "freeze"]
MAX_TOTAL_EVS = 510


class _Input(BaseModel):
    # Reject typos such as "sp_atk" instead of silently simulating the wrong build.
    model_config = ConfigDict(extra="forbid")


class _Stats(_Input):
    def by_stat(self) -> dict[str, int]:
        """Explicitly provided values keyed by the dataset's hyphenated stat names."""
        return {
            name.replace("_", "-"): value
            for name, value in self.model_dump(exclude_none=True).items()
        }


class EvSpread(_Stats):
    hp: int | None = Field(default=None, ge=0, le=252)
    attack: int | None = Field(default=None, ge=0, le=252)
    defense: int | None = Field(default=None, ge=0, le=252)
    special_attack: int | None = Field(default=None, ge=0, le=252)
    special_defense: int | None = Field(default=None, ge=0, le=252)
    speed: int | None = Field(default=None, ge=0, le=252)

    @model_validator(mode="after")
    def _check_total(self) -> EvSpread:
        total = sum(self.by_stat().values())
        if total > MAX_TOTAL_EVS:
            raise ValueError(f"EVs add up to {total}; the maximum is {MAX_TOTAL_EVS}")
        return self


class IvSpread(_Stats):
    hp: int | None = Field(default=None, ge=0, le=31)
    attack: int | None = Field(default=None, ge=0, le=31)
    defense: int | None = Field(default=None, ge=0, le=31)
    special_attack: int | None = Field(default=None, ge=0, le=31)
    special_defense: int | None = Field(default=None, ge=0, le=31)
    speed: int | None = Field(default=None, ge=0, le=31)


class StatStages(_Stats):
    attack: int | None = Field(default=None, ge=-6, le=6)
    defense: int | None = Field(default=None, ge=-6, le=6)
    special_attack: int | None = Field(default=None, ge=-6, le=6)
    special_defense: int | None = Field(default=None, ge=-6, le=6)
    speed: int | None = Field(default=None, ge=-6, le=6)


class PokemonBuild(_Input):
    """A Pokemon with as much of its set as is known. Only `pokemon` is required."""

    pokemon: str | int = Field(description="Name or National Dex number")
    level: int | None = Field(default=None, ge=1, le=100, description="Default 50")
    ability: str | None = Field(
        default=None, description="Omit if unknown: simulations then cover every possible ability"
    )
    nature: str | None = Field(default=None, description="English nature name, e.g. 'jolly'")
    item: str | None = Field(
        default=None, description="Held item in English or Italian. Omit if none or unknown"
    )
    evs: EvSpread | None = Field(
        default=None,
        description=(
            "If both evs and nature are omitted, a 252/252/4 attacker spread with a "
            "power-boosting nature is assumed. If only one is given, the other is 0 EVs / neutral"
        ),
    )
    ivs: IvSpread | None = Field(default=None, description="Unset stats default to 31")
    moves: list[str] | None = Field(
        default=None,
        max_length=4,
        description="Known moves. Omit to consider every legal move in the learnset",
    )
    status: Status = "none"
    current_hp_percent: float = Field(default=100, ge=1, le=100)
    stages: StatStages | None = Field(default=None, description="Stat stages already applied")
    spikes: int = Field(default=0, ge=0, le=3, description="Spikes layers on this side")
    stealth_rock: bool = Field(default=False, description="Stealth Rock on this side")


class MoveRules(_Input):
    """Limits on which learnset moves are legal."""

    level_cap: int | None = Field(
        default=None,
        ge=1,
        le=100,
        description="Drop level-up moves above this level; also the default level of builds",
    )
    exclude_tutor: bool = False
    exclude_egg: bool = False
