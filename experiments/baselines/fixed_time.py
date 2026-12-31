"""Run reproducible SUMO fixed-time baseline experiments."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
from typing import Any

from config.settings import PROJECT_ROOT
from research.controllers.fixed_time_controller import FixedTimeController
from research.environment.traffic_environment import SumoManager


SCENARIO_CONFIGS = {
    "grid9x9": Path("src/scenarios/grid9x9/grid9x9.sumo.cfg"),
    "grid3x3": Path("src/scenarios/grid3x3/grid3x3.sumo.cfg"),
    "grid2x2": Path("src/scenarios/grid2x2/grid2x2.sumo.cfg"),
    "Katunayake": Path("src/scenarios/Katunayake/katunayake.sumocfg"),
    "RealMapRajagiriyaToKollupitiya": Path(
        "src/scenarios/RealMapRajagiriyaToKollupitiya/mapishara.sumo.cfg"
    ),
}


def _simulation_settings(config_path: Path) -> tuple[float, float]:
    root = ET.parse(config_path).getroot()
    step_node = root.find(".//step-length")
    begin_node = root.find(".//begin")
    step_length = float(step_node.get("value", "1")) if step_node is not None else 1.0
    begin_time = float(begin_node.get("value", "0")) if begin_node is not None else 0.0
    if not math.isfinite(step_length) or step_length <= 0:
        raise ValueError(f"Invalid SUMO step-length in {config_path}.")
    return begin_time, step_length


def read_tripinfo(path: Path) -> dict[str, Any]:
    """Read completed-trip waiting and travel times; missing data stays unavailable."""
    if not path.is_file():
        return {
            "tripinfo_available": False,
            "tripinfo_completed_vehicle_count": None,
            "average_waiting_time_seconds": None,
            "average_travel_time_seconds": None,
        }

    trip_count = 0
    total_waiting_time = 0.0
    total_travel_time = 0.0
    for _, element in ET.iterparse(path, events=("end",)):
        if element.tag != "tripinfo":
            continue
        try:
            waiting_time = float(element.attrib["waitingTime"])
            travel_time = float(element.attrib["duration"])
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Invalid completed trip record in {path}.") from exc
        if not math.isfinite(waiting_time) or not math.isfinite(travel_time):
            raise ValueError(f"Non-finite trip metric in {path}.")
        trip_count += 1
        total_waiting_time += waiting_time
        total_travel_time += travel_time
        element.clear()

    return {
        "tripinfo_available": True,
        "tripinfo_completed_vehicle_count": trip_count,
        "average_waiting_time_seconds": (
            total_waiting_time / trip_count if trip_count else None
        ),
        "average_travel_time_seconds": (
            total_travel_time / trip_count if trip_count else None
        ),
    }


def run_experiment(
    scenario: str,
    seed: int,
    simulation_duration: float,
) -> dict[str, Any]:
    if scenario not in SCENARIO_CONFIGS:
        raise ValueError(
            f"Unknown scenario {scenario!r}; choose one of {tuple(SCENARIO_CONFIGS)}."
        )
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer.")
    if (
        isinstance(simulation_duration, bool)
        or not math.isfinite(float(simulation_duration))
        or simulation_duration <= 0
    ):
        raise ValueError("simulation_duration must be a positive finite number of seconds.")

    config_path = PROJECT_ROOT / SCENARIO_CONFIGS[scenario]
    if not config_path.is_file():
        raise FileNotFoundError(f"SUMO config for scenario {scenario!r} not found: {config_path}")
    begin_time, _step_length = _simulation_settings(config_path)
    target_end_time = begin_time + float(simulation_duration)
    manager = SumoManager(config_path, use_gui=False)
    controller = FixedTimeController(manager)
    queue_sum = 0.0
    lane_sample_count = 0
    arrived_count = 0
    actual_duration = 0.0
    controller_configuration: dict[str, Any] | None = None

    with tempfile.TemporaryDirectory(prefix="sumo-fixed-time-") as temporary_directory:
        tripinfo_path = Path(temporary_directory) / "tripinfo.xml"
        try:
            manager.start(
                seed=seed,
                extra_args=[
                    "--end",
                    str(target_end_time),
                    "--tripinfo-output",
                    str(tripinfo_path),
                    "--tripinfo-output.write-unfinished",
                    "false",
                ],
            )
            controller.configure()
            controller_configuration = controller.configuration()
            simulation_start = float(manager.connection.simulation.getTime())
            while float(manager.connection.simulation.getTime()) + 1e-9 < target_end_time:
                manager.step()
                snapshot = manager.get_snapshot()
                lanes = snapshot["lanes"]
                queue_sum += sum(float(lane["queue_length"]) for lane in lanes.values())
                lane_sample_count += len(lanes)
                arrived_count += len(
                    manager.connection.simulation.getArrivedIDList()
                )
            actual_duration = float(manager.connection.simulation.getTime()) - simulation_start
        finally:
            controller.close()
            manager.close()

        tripinfo_metrics = read_tripinfo(tripinfo_path)

    average_queue = queue_sum / lane_sample_count if lane_sample_count else None
    throughput_per_hour = (
        arrived_count / (actual_duration / 3600.0) if actual_duration > 0 else None
    )
    return {
        "scenario": scenario,
        "sumo_config": str(SCENARIO_CONFIGS[scenario]),
        "seed": seed,
        "requested_simulation_duration_seconds": float(simulation_duration),
        "controller_configuration": controller_configuration,
        "metrics": {
            **tripinfo_metrics,
            "average_queue_length_vehicles_per_lane": average_queue,
            "throughput_completed_vehicles_per_hour": throughput_per_hour,
            "completed_vehicles": arrived_count,
            "vehicles_arrived": arrived_count,
            "total_simulation_duration_seconds": actual_duration,
            "queue_lane_step_samples": lane_sample_count,
        },
    }


def save_results(results: list[dict[str, Any]], output_path: Path | None = None) -> Path:
    if output_path is None:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        scenarios = sorted({result["scenario"] for result in results})
        scenario_name = scenarios[0] if len(scenarios) == 1 else "multiple"
        output_path = (
            PROJECT_ROOT
            / "results"
            / "metrics"
            / "fixed_time"
            / f"{scenario_name}_{timestamp}.json"
        )
    elif not output_path.is_absolute():
        output_path = PROJECT_ROOT / output_path

    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "experiment": "fixed_time",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "runs": results,
    }
    temporary_path = output_path.with_suffix(f"{output_path.suffix}.tmp")
    temporary_path.write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(output_path)
    return output_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=SCENARIO_CONFIGS, default="grid9x9")
    parser.add_argument("--seed", type=int, default=7, help="Base SUMO random seed.")
    parser.add_argument(
        "--duration",
        type=float,
        default=600.0,
        help="Requested simulation duration in seconds per run.",
    )
    parser.add_argument("--runs", type=int, default=1, help="Number of independent runs.")
    parser.add_argument("--output", type=Path, help="Optional JSON result path.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.runs <= 0:
        raise ValueError("--runs must be greater than zero.")
    results = [
        run_experiment(
            args.scenario,
            seed=args.seed + run_index,
            simulation_duration=args.duration,
        )
        for run_index in range(args.runs)
    ]
    output_path = save_results(results, args.output)
    print(f"Saved {len(results)} fixed-time run(s) to {output_path}")
    for result in results:
        print(json.dumps({"seed": result["seed"], **result["metrics"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
