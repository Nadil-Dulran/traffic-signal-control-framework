"""Gymnasium-style RL facade over the framework's SUMO manager."""

from __future__ import annotations

import math
import numbers
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Mapping

import sumolib

from config.settings import SimConfig, TrainConfig
from research.environment.phase_catalog import PhaseCatalog
from research.environment.reward_calculator import calculate_reward as reward_from_snapshot
from research.environment.traffic_environment import SumoManager


class SumoRLEnvironment:
    """Control SUMO with green-phase action ordinals and dictionary observations.

    ``step`` advances ``decision_interval`` SUMO simulation steps (or fewer when
    the episode horizon is reached) and returns
    ``(observation, reward, terminated, truncated, info)``.
    """

    def __init__(
        self,
        config_path: str | Path = SimConfig.SUMO_CFG,
        use_gui: bool = False,
        decision_interval: int | None = None,
        episode_length: float | None = None,
        minimum_green_time: float | None = None,
        *,
        sumo_manager: SumoManager | None = None,
        network_file: str | Path | None = None,
    ) -> None:
        self.config_path = Path(config_path)
        self.decision_interval = (
            TrainConfig.ACTION_INTERVAL if decision_interval is None else decision_interval
        )
        self.episode_length = episode_length
        self._validate_settings(self.decision_interval, self.episode_length)
        self.minimum_green_time = (
            float(SimConfig.MIN_GREEN_TIME)
            if minimum_green_time is None
            else float(minimum_green_time)
        )
        if not math.isfinite(self.minimum_green_time) or self.minimum_green_time < 0:
            raise ValueError("minimum_green_time must be finite and non-negative.")
        self.manager = (
            sumo_manager
            if sumo_manager is not None
            else SumoManager(
                self.config_path,
                use_gui=use_gui,
                minimum_green_time=self.minimum_green_time,
            )
        )
        self.network_file = self._resolve_network_file(network_file)
        self.step_length = self._read_step_length()
        if self.episode_length is not None and self.episode_length < self.step_length:
            raise ValueError("episode_length must be at least one SUMO simulation step.")
        self.adjacency: dict[str, tuple[str, ...]] = {}
        self.phase_catalog: PhaseCatalog | None = None
        self._snapshot: dict[str, Any] | None = None
        self._episode_start_time = 0.0
        self._active = False
        self._terminated = False
        self._truncated = False

    @staticmethod
    def _validate_settings(decision_interval: int, episode_length: float | None) -> None:
        if isinstance(decision_interval, bool) or not isinstance(decision_interval, int):
            raise ValueError("decision_interval must be a positive integer number of SUMO steps.")
        if decision_interval <= 0:
            raise ValueError("decision_interval must be greater than zero.")
        if episode_length is not None and (
            isinstance(episode_length, bool)
            or not isinstance(episode_length, numbers.Real)
            or not math.isfinite(float(episode_length))
            or episode_length <= 0
        ):
            raise ValueError("episode_length must be a positive finite number of seconds.")

    def _resolve_network_file(self, network_file: str | Path | None) -> Path | None:
        if network_file is not None:
            path = Path(network_file)
            if not path.is_absolute():
                path = self.config_path.parent / path
            if not path.is_file():
                raise FileNotFoundError(f"SUMO network file not found: {path}")
            return path
        if not self.config_path.is_file():
            return None
        config_root = ET.parse(self.config_path).getroot()
        net_element = config_root.find(".//net-file")
        if net_element is None or "value" not in net_element.attrib:
            return None
        path = self.config_path.parent / net_element.attrib["value"]
        return path if path.is_file() else None

    def _read_step_length(self) -> float:
        if self.config_path.is_file():
            config_root = ET.parse(self.config_path).getroot()
            step_element = config_root.find(".//step-length")
            if step_element is not None and "value" in step_element.attrib:
                step_length = float(step_element.attrib["value"])
                if step_length <= 0:
                    raise ValueError("SUMO step-length must be greater than zero.")
                return step_length
        return float(SimConfig.STEP_LENGTH)

    def _load_adjacency(self) -> dict[str, tuple[str, ...]]:
        if self.network_file is None:
            return {}
        net = sumolib.net.readNet(str(self.network_file), withNodeNeighbors=True)
        nodes_by_tls: dict[str, set[str]] = {}
        node_to_tls: dict[str, str] = {}
        for traffic_light in net.getTrafficLights():
            node_ids = {
                connection_list[0].getEdge().getToNode().getID()
                for connection_list in traffic_light.getConnections()
                if connection_list
            }
            nodes_by_tls[traffic_light.getID()] = node_ids
            for node_id in node_ids:
                node_to_tls[node_id] = traffic_light.getID()

        adjacency: dict[str, set[str]] = {
            tls_id: set() for tls_id in self.phase_catalog.intersection_ids
        }
        for tls_id, node_ids in nodes_by_tls.items():
            if tls_id not in adjacency:
                continue
            for node_id in node_ids:
                node = net.getNode(node_id)
                for edge in node.getOutgoing():
                    neighbor = node_to_tls.get(edge.getToNode().getID())
                    if neighbor is not None and neighbor != tls_id and neighbor in adjacency:
                        adjacency[tls_id].add(neighbor)
        return {
            tls_id: tuple(sorted(neighbors))
            for tls_id, neighbors in adjacency.items()
        }

    def reset(
        self,
        seed: int | None = None,
        options: Mapping[str, Any] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        reset_options = {} if options is None else dict(options)
        unknown_options = set(reset_options) - {"decision_interval", "episode_length"}
        if unknown_options:
            raise ValueError(f"Unsupported reset options: {sorted(unknown_options)}.")
        if seed is not None and (
            isinstance(seed, bool) or not isinstance(seed, numbers.Integral)
        ):
            raise ValueError("seed must be an integer or None.")

        decision_interval = reset_options.get("decision_interval", self.decision_interval)
        episode_length = reset_options.get("episode_length", self.episode_length)
        self._validate_settings(decision_interval, episode_length)
        if episode_length is not None and episode_length < self.step_length:
            raise ValueError("episode_length must be at least one SUMO simulation step.")
        self._active = False
        self.phase_catalog = None
        self._snapshot = None
        self._terminated = False
        self._truncated = False
        self.manager.close()

        try:
            self.manager.start(seed=None if seed is None else int(seed))
            self.phase_catalog = PhaseCatalog.from_program_logics(
                self.manager.get_program_logics()
            )
            self.decision_interval = decision_interval
            self.episode_length = episode_length
            self.adjacency = self._load_adjacency()
            self._snapshot = self.manager.get_snapshot()
            self._episode_start_time = self._simulation_time(self._snapshot)
            self._active = True
            observation = self.get_state()
        except Exception as exc:
            try:
                self.manager.close()
            except Exception as cleanup_error:
                exc.add_note(f"SUMO cleanup after reset failure also failed: {cleanup_error}")
            raise

        info = {
            "seed": None if seed is None else int(seed),
            "decision_interval": self.decision_interval,
            "episode_length": self.episode_length,
            "action_mapping": {
                tls_id: self.phase_catalog.action_mapping(tls_id)
                for tls_id in self.phase_catalog.intersection_ids
            },
        }
        return observation, info

    @staticmethod
    def _simulation_time(snapshot: Mapping[str, Any]) -> float:
        return float(snapshot.get("global", {}).get("simulation_time", 0.0))

    def _require_snapshot(self) -> dict[str, Any]:
        if not self._active or self._snapshot is None or self.phase_catalog is None:
            raise RuntimeError("Environment is not running; call reset() first.")
        return self._snapshot

    def get_state(self) -> dict[str, Any]:
        snapshot = self._require_snapshot()
        catalog = self.phase_catalog
        intersection_ids = catalog.intersection_ids
        action_masks = catalog.action_masks()
        lane_ids = tuple(sorted(snapshot["lanes"]))
        intersections: dict[str, dict[str, Any]] = {}
        for tls_id in intersection_ids:
            phase_info = snapshot["intersections"][tls_id]
            intersections[tls_id] = {
                "current_phase": int(phase_info["phase_index"]),
                "phase_elapsed": float(phase_info["phase_elapsed"]),
                "time_to_next_switch": float(phase_info["time_to_switch"]),
                "lane_ids": tuple(self.manager.get_controlled_lanes(tls_id)),
                "valid_action_mask": action_masks[tls_id],
            }

        lanes: dict[str, dict[str, float]] = {}
        for lane_id in lane_ids:
            lane_info = snapshot["lanes"][lane_id]
            lanes[lane_id] = {
                "queue_length": float(lane_info["queue_length"]),
                "waiting_time": float(lane_info["waiting_time"]),
                "occupancy": float(lane_info["occupancy"]),
                "vehicle_count": float(lane_info["vehicle_count"]),
            }

        graph_edges = tuple(
            (tls_id, neighbor)
            for tls_id in intersection_ids
            for neighbor in self.adjacency.get(tls_id, ())
        )
        return {
            "intersection_ids": intersection_ids,
            "lane_ids": lane_ids,
            "intersections": intersections,
            "lanes": lanes,
            "action_masks": action_masks,
            "adjacency": self.adjacency,
            "graph_adjacency": graph_edges,
        }

    def step(
        self, actions: Mapping[str, int]
    ) -> tuple[dict[str, Any], float, bool, bool, dict[str, Any]]:
        snapshot = self._require_snapshot()
        if self.get_done():
            raise RuntimeError("Episode is complete; call reset() before stepping again.")
        if not isinstance(actions, Mapping):
            raise ValueError("actions must map traffic-light IDs to local green-action indices.")

        catalog = self.phase_catalog
        validated_actions: dict[str, int] = {}
        for tls_id, action in actions.items():
            if tls_id not in catalog.intersection_ids:
                raise ValueError(f"Unknown traffic light in actions: {tls_id!r}.")
            if isinstance(action, bool) or not isinstance(action, numbers.Integral):
                raise ValueError(f"Action for traffic light {tls_id!r} must be an integer.")
            catalog.action_to_phase(tls_id, int(action))
            validated_actions[tls_id] = int(action)

        self.manager.apply_actions(validated_actions, catalog)
        ticks = self.decision_interval
        if self.episode_length is not None:
            elapsed = self._simulation_time(snapshot) - self._episode_start_time
            remaining = max(0.0, self.episode_length - elapsed)
            ticks = min(
                ticks,
                max(1, math.floor((remaining + 1e-9) / self.step_length)),
            )

        for _ in range(ticks):
            self.manager.step()
            self._snapshot = self.manager.get_snapshot()
            if self._natural_termination(self._snapshot) or self._horizon_reached(
                self._snapshot
            ):
                break

        snapshot = self._require_snapshot()
        self._terminated = self._natural_termination(snapshot)
        self._truncated = self._horizon_reached(snapshot)
        observation = self.get_state()
        reward = self.calculate_reward(snapshot)
        info = {
            "simulation_time": self._simulation_time(snapshot),
            "elapsed_episode_time": self._simulation_time(snapshot) - self._episode_start_time,
            "action_masks": observation["action_masks"],
            "snapshot": snapshot,
        }
        return observation, reward, self._terminated, self._truncated, info

    def calculate_reward(self, snapshot: Mapping[str, Any] | None = None) -> float:
        current_snapshot = self._require_snapshot() if snapshot is None else snapshot
        return float(reward_from_snapshot(current_snapshot))

    @staticmethod
    def _natural_termination(snapshot: Mapping[str, Any]) -> bool:
        global_data = snapshot.get("global", {})
        return global_data.get("min_expected_number") == 0

    def _horizon_reached(self, snapshot: Mapping[str, Any]) -> bool:
        if self.episode_length is None:
            return False
        elapsed = self._simulation_time(snapshot) - self._episode_start_time
        return elapsed + 1e-9 >= self.episode_length

    def get_done(self) -> bool:
        snapshot = self._require_snapshot()
        return self._natural_termination(snapshot) or self._horizon_reached(snapshot)

    def close(self) -> None:
        try:
            self.manager.close()
        finally:
            self._active = False
            self._snapshot = None
            self.phase_catalog = None
            self._terminated = False
            self._truncated = False
