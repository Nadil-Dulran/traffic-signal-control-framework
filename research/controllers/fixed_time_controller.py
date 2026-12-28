"""Standalone predetermined traffic-signal schedules executed by SUMO."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Any, Mapping

import traci

from config.settings import SimConfig
from research.environment.phase_catalog import PhaseCatalog
from research.environment.traffic_environment import SumoManager


@dataclass(frozen=True)
class ScheduledPhase:
    index: int
    state: str
    kind: str
    duration: float


@dataclass(frozen=True)
class FixedTimeSchedule:
    intersection_id: str
    source_program_id: str
    execution_program_id: str
    source_program_type: Any
    converted_from_actuated: bool
    phases: tuple[ScheduledPhase, ...]

    @property
    def cycle_duration(self) -> float:
        return sum(phase.duration for phase in self.phases)


class FixedTimeController:
    """Configure independent deterministic phase schedules for each traffic light.

    Static SUMO programs are left active and run with their network-defined
    sequence and durations. Non-static programs are replaced in memory with
    static programs that preserve the original phase order and clearances.
    """

    def __init__(
        self,
        manager: SumoManager,
        minimum_green_time: float | None = None,
    ) -> None:
        self.manager = manager
        self.minimum_green_time = (
            float(SimConfig.MIN_GREEN_TIME)
            if minimum_green_time is None
            else float(minimum_green_time)
        )
        if not math.isfinite(self.minimum_green_time) or self.minimum_green_time < 0:
            raise ValueError("minimum_green_time must be finite and non-negative.")
        self.schedules: dict[str, FixedTimeSchedule] = {}
        self._active = False

    @staticmethod
    def _is_static(program_type: Any) -> bool:
        return program_type == 0 or str(program_type).lower() == "static"

    @staticmethod
    def _duration(value: float, tls_id: str, phase_index: int) -> float:
        duration = float(value)
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError(
                f"Traffic light {tls_id!r} phase {phase_index} has invalid duration {value!r}."
            )
        return duration

    def build_schedules(
        self,
        program_logics: Mapping[str, Any],
    ) -> dict[str, FixedTimeSchedule]:
        """Derive immutable timing schedules from active SUMO program logic."""
        if not program_logics:
            raise ValueError("SUMO did not provide any traffic-light programs.")

        catalog = PhaseCatalog(program_logics)
        schedules: dict[str, FixedTimeSchedule] = {}
        for tls_id in catalog.intersection_ids:
            logic = program_logics[tls_id]
            program_type = catalog.program_type(tls_id)
            is_static = self._is_static(program_type)
            planned_phases: list[ScheduledPhase] = []

            for phase in catalog.phases(tls_id):
                duration = self._duration(phase.duration, tls_id, phase.index)
                if not is_static and phase.kind == "green":
                    minimum = (
                        phase.minimum_duration
                        if phase.minimum_duration is not None
                        else self.minimum_green_time
                    )
                    maximum = (
                        phase.maximum_duration
                        if phase.maximum_duration is not None
                        else duration
                    )
                    if maximum < minimum:
                        raise ValueError(
                            f"Traffic light {tls_id!r} phase {phase.index} has "
                            f"maximum green {maximum} below minimum green {minimum}."
                        )
                    # The actuated phase duration is the documented nominal timing;
                    # clamp it into configured bounds to make the schedule deterministic.
                    duration = min(max(duration, minimum), maximum)

                planned_phases.append(
                    ScheduledPhase(
                        index=phase.index,
                        state=phase.state,
                        kind=phase.kind,
                        duration=duration,
                    )
                )

            source_program_id = str(logic.programID)
            execution_program_id = (
                source_program_id
                if is_static
                else f"{source_program_id}_fixed_time"
            )
            schedules[tls_id] = FixedTimeSchedule(
                intersection_id=tls_id,
                source_program_id=source_program_id,
                execution_program_id=execution_program_id,
                source_program_type=program_type,
                converted_from_actuated=not is_static,
                phases=tuple(planned_phases),
            )
        return schedules

    def configure(self) -> dict[str, FixedTimeSchedule]:
        """Configure all programs while reusing the manager's active TraCI session."""
        connection = self.manager.connection
        if connection is None:
            raise RuntimeError("SUMO is not running; start the manager before configuring control.")

        program_logics = self.manager.get_program_logics()
        schedules = self.build_schedules(program_logics)
        for tls_id, schedule in schedules.items():
            if not schedule.converted_from_actuated:
                continue

            original_logic = program_logics[tls_id]
            current_phase = connection.trafficlight.getPhase(tls_id)
            fixed_phases = [
                traci.trafficlight.Phase(
                    phase.duration,
                    phase.state,
                    name=getattr(original_logic.phases[phase.index], "name", ""),
                )
                for phase in schedule.phases
            ]
            fixed_logic = traci.trafficlight.Logic(
                schedule.execution_program_id,
                0,
                current_phase,
                fixed_phases,
                getattr(original_logic, "subParameter", None),
            )
            connection.trafficlight.setProgramLogic(tls_id, fixed_logic)
            connection.trafficlight.setProgram(tls_id, schedule.execution_program_id)

        self.schedules = schedules
        self._active = True
        return dict(self.schedules)

    def get_schedule(self, tls_id: str) -> FixedTimeSchedule:
        try:
            return self.schedules[tls_id]
        except KeyError as exc:
            raise KeyError(f"Unknown traffic light {tls_id!r}.") from exc

    def configuration(self) -> dict[str, Any]:
        if not self._active:
            raise RuntimeError("Configure the fixed-time controller before requesting its config.")
        return {
            "policy": "configured_static_schedule",
            "minimum_green_time_fallback_seconds": self.minimum_green_time,
            "actuated_nominal_timing_policy": (
                "Use each configured green phase duration as its nominal, "
                "clamped to configured minDur/maxDur; preserve configured "
                "non-green phase durations and original phase order."
            ),
            "intersections": {
                tls_id: {
                    **asdict(schedule),
                    "cycle_duration": schedule.cycle_duration,
                }
                for tls_id, schedule in self.schedules.items()
            },
        }

    def close(self) -> None:
        self._active = False
        self.schedules.clear()
