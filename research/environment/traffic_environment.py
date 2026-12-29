"""Low-level TraCI lifecycle and snapshot access for SUMO."""

from __future__ import annotations

import math
import os
import uuid
from pathlib import Path
from typing import Any, Sequence

import sumolib
import traci

from config.settings import SimConfig


class SumoManager:
    """Owns one TraCI connection and exposes SUMO observations and controls."""

    def __init__(
        self,
        config_path: str | Path,
        use_gui: bool = True,
        minimum_green_time: float | None = None,
    ) -> None:
        self.config_path = str(config_path)
        self.use_gui = use_gui
        self.minimum_green_time = (
            float(SimConfig.MIN_GREEN_TIME)
            if minimum_green_time is None
            else float(minimum_green_time)
        )
        if not math.isfinite(self.minimum_green_time) or self.minimum_green_time < 0:
            raise ValueError("minimum_green_time must be finite and non-negative.")
        self.connection: Any | None = None
        self._connection_label = f"sumo_rl_{uuid.uuid4().hex}"

        if "SUMO_HOME" not in os.environ:
            print("WARNING: SUMO_HOME environment variable is not set.")

    def _require_connection(self) -> Any:
        if self.connection is None:
            raise RuntimeError("SUMO is not running; call start() first.")
        return self.connection

    def start(
        self,
        seed: int | None = None,
        extra_args: Sequence[str] = (),
    ) -> None:
        if self.connection is not None:
            raise RuntimeError("SUMO is already running; close it before starting again.")

        sumo_binary = sumolib.checkBinary("sumo-gui" if self.use_gui else "sumo")
        command = [sumo_binary, "-c", self.config_path, "--start"]
        if seed is not None:
            command.extend(["--seed", str(seed)])
        command.extend(str(argument) for argument in extra_args)

        try:
            traci.start(command, label=self._connection_label)
            self.connection = traci.getConnection(self._connection_label)
        except Exception as exc:
            try:
                traci.getConnection(self._connection_label).close()
            except Exception as cleanup_error:
                exc.add_note(f"SUMO cleanup after startup failure also failed: {cleanup_error}")
            raise RuntimeError(f"Unable to start SUMO with config {self.config_path!r}.") from exc

    def get_program_logics(self) -> dict[str, Any]:
        connection = self._require_connection()
        program_logics: dict[str, Any] = {}
        for tls_id in sorted(connection.trafficlight.getIDList()):
            active_program = connection.trafficlight.getProgram(tls_id)
            logics = connection.trafficlight.getAllProgramLogics(tls_id)
            logic = next((item for item in logics if item.programID == active_program), None)
            if logic is None:
                raise RuntimeError(
                    f"Active program {active_program!r} for traffic light {tls_id!r} "
                    "was not returned by SUMO."
                )
            program_logics[tls_id] = logic
        return program_logics

    def get_snapshot(self) -> dict[str, Any]:
        connection = self._require_connection()
        intersection_data: dict[str, dict[str, Any]] = {}
        for tls_id in sorted(connection.trafficlight.getIDList()):
            intersection_data[tls_id] = {
                "phase_index": connection.trafficlight.getPhase(tls_id),
                "phase_elapsed": connection.trafficlight.getSpentDuration(tls_id),
                "time_to_switch": max(
                    0.0,
                    connection.trafficlight.getNextSwitch(tls_id)
                    - connection.simulation.getTime(),
                ),
            }

        lane_data: dict[str, dict[str, Any]] = {}
        for lane_id in sorted(connection.lane.getIDList()):
            lane_data[lane_id] = {
                "queue_length": connection.lane.getLastStepHaltingNumber(lane_id),
                "waiting_time": connection.lane.getWaitingTime(lane_id),
                "occupancy": connection.lane.getLastStepOccupancy(lane_id),
                "vehicle_count": connection.lane.getLastStepVehicleNumber(lane_id),
                "avg_speed": connection.lane.getLastStepMeanSpeed(lane_id),
                "co2": connection.lane.getCO2Emission(lane_id),
            }

        return {
            "intersections": intersection_data,
            "lanes": lane_data,
            "global": {
                "arrived_vehicles": connection.simulation.getArrivedNumber(),
                "simulation_time": connection.simulation.getTime(),
                "min_expected_number": connection.simulation.getMinExpectedNumber(),
            },
        }

    def apply_actions(self, actions: dict[str, int], phase_catalog: Any) -> None:
        """Request the next programmed phase, never jumping over clearance phases."""
        connection = self._require_connection()
        for tls_id, action in actions.items():
            target_phase = phase_catalog.action_to_phase(tls_id, action)
            current_phase = connection.trafficlight.getPhase(tls_id)
            if current_phase == target_phase:
                continue
            if current_phase not in phase_catalog.green_phase_indices(tls_id):
                continue

            current = phase_catalog.phase(tls_id, current_phase)
            fixed_static_duration = (
                phase_catalog.program_type(tls_id) == 0
                and current.minimum_duration == current.duration
                and current.maximum_duration == current.duration
            )
            # SUMO reports a static phase's nominal duration as both minDur
            # and maxDur even when neither constraint was set in the network.
            minimum_green = (
                self.minimum_green_time
                if fixed_static_duration or current.minimum_duration is None
                else current.minimum_duration
            )
            elapsed = connection.trafficlight.getSpentDuration(tls_id)
            if elapsed < minimum_green:
                continue

            phases = phase_catalog.phases(tls_id)
            next_phase = (current_phase + 1) % len(phases)
            connection.trafficlight.setPhase(tls_id, next_phase)

    def step(self) -> None:
        self._require_connection().simulationStep()

    def get_controlled_lanes(self, tls_id: str) -> list[str]:
        return sorted(set(self._require_connection().trafficlight.getControlledLanes(tls_id)))

    def close(self) -> None:
        if self.connection is None:
            return
        connection = self.connection
        self.connection = None
        connection.close()
