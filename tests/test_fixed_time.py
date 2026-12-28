import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from experiments.baselines.fixed_time import read_tripinfo, run_experiment, save_results
from research.controllers.fixed_time_controller import FixedTimeController
from research.environment.traffic_environment import SumoManager


def program(program_id, program_type, definitions):
    return SimpleNamespace(
        programID=program_id,
        type=program_type,
        currentPhaseIndex=0,
        subParameter={},
        phases=[
            SimpleNamespace(
                state=state,
                duration=duration,
                minDur=minimum,
                maxDur=maximum,
                name=f"phase-{index}",
            )
            for index, (state, duration, minimum, maximum) in enumerate(definitions)
        ],
    )


def test_static_schedule_preserves_every_configured_phase_and_duration():
    controller = FixedTimeController(manager=SimpleNamespace(connection=None))
    schedules = controller.build_schedules(
        {
            "junction": program(
                "static-program",
                0,
                [
                    ("Grr", 18, -1, -1),
                    ("yrr", 3, -1, -1),
                    ("rrr", 2, -1, -1),
                    ("rrG", 22, -1, -1),
                    ("rry", 4, -1, -1),
                ],
            )
        }
    )
    schedule = schedules["junction"]

    assert not schedule.converted_from_actuated
    assert schedule.execution_program_id == "static-program"
    assert [phase.index for phase in schedule.phases] == [0, 1, 2, 3, 4]
    assert [phase.kind for phase in schedule.phases] == [
        "green",
        "yellow",
        "all_red",
        "green",
        "yellow",
    ]
    assert [phase.duration for phase in schedule.phases] == [18, 3, 2, 22, 4]
    assert schedule.cycle_duration == 49


def test_actuated_program_gets_deterministic_bounded_nominal_schedule():
    controller = FixedTimeController(manager=SimpleNamespace(connection=None))
    actuated_program = program(
        "actuated-program",
        3,
        [
            ("Grr", 42, 5, 50),
            ("yrr", 3, -1, -1),
            ("rrr", 2, -1, -1),
            ("rrG", 60, 10, 45),
            ("rry", 4, -1, -1),
        ],
    )

    first = controller.build_schedules({"actuated": actuated_program})["actuated"]
    second = controller.build_schedules({"actuated": actuated_program})["actuated"]

    assert first == second
    assert first.converted_from_actuated
    assert first.execution_program_id == "actuated-program_fixed_time"
    assert [phase.duration for phase in first.phases] == [42, 3, 2, 45, 4]
    assert [phase.kind for phase in first.phases] == [
        "green",
        "yellow",
        "all_red",
        "green",
        "yellow",
    ]


def test_schedules_support_intersections_with_different_phase_counts():
    controller = FixedTimeController(manager=SimpleNamespace(connection=None))
    schedules = controller.build_schedules(
        {
            "one-green": program(
                "single",
                0,
                [("G", 30, -1, -1), ("y", 4, -1, -1), ("r", 5, -1, -1)],
            ),
            "three-green": program(
                "three",
                3,
                [
                    ("Grr", 20, 5, 30),
                    ("yrr", 2, -1, -1),
                    ("rrr", 1, -1, -1),
                    ("rGr", 25, 5, 30),
                    ("ryr", 3, -1, -1),
                    ("rrG", 35, 5, 30),
                    ("rry", 4, -1, -1),
                ],
            ),
        }
    )

    assert len(schedules["one-green"].phases) == 3
    assert len(schedules["three-green"].phases) == 7
    assert [p.index for p in schedules["three-green"].phases if p.kind == "green"] == [
        0,
        3,
        5,
    ]


def test_actuated_nominal_duration_respects_minimum_and_invalid_bounds_fail():
    controller = FixedTimeController(manager=SimpleNamespace(connection=None))
    bounded = controller.build_schedules(
        {
            "junction": program(
                "program",
                3,
                [("G", 2, 5, 20), ("y", 3, -1, -1)],
            )
        }
    )["junction"]
    assert bounded.phases[0].duration == 5

    with pytest.raises(ValueError, match="maximum green"):
        controller.build_schedules(
            {
                "junction": program(
                    "bad",
                    3,
                    [("G", 10, 12, 11), ("y", 3, -1, -1)],
                )
            }
        )


def test_tripinfo_metrics_preserve_unavailable_and_genuine_zero(tmp_path):
    missing = read_tripinfo(tmp_path / "missing.xml")
    assert missing["tripinfo_available"] is False
    assert missing["average_waiting_time_seconds"] is None
    assert missing["tripinfo_completed_vehicle_count"] is None

    tripinfo = tmp_path / "tripinfo.xml"
    tripinfo.write_text(
        '<tripinfos><tripinfo id="a" duration="10" waitingTime="0"/>'
        '<tripinfo id="b" duration="20" waitingTime="4"/></tripinfos>',
        encoding="utf-8",
    )
    metrics = read_tripinfo(tripinfo)
    assert metrics == {
        "tripinfo_available": True,
        "tripinfo_completed_vehicle_count": 2,
        "average_waiting_time_seconds": 2,
        "average_travel_time_seconds": 15,
    }

    empty = tmp_path / "empty.xml"
    empty.write_text("<tripinfos />", encoding="utf-8")
    empty_metrics = read_tripinfo(empty)
    assert empty_metrics["tripinfo_available"] is True
    assert empty_metrics["tripinfo_completed_vehicle_count"] == 0
    assert empty_metrics["average_travel_time_seconds"] is None


def test_save_results_writes_json(tmp_path):
    destination = save_results(
        [{"scenario": "grid3x3", "seed": 4, "metrics": {}}],
        tmp_path / "results.json",
    )

    assert destination.is_file()
    assert '"seed": 4' in destination.read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("sumo") is None, reason="SUMO binary is not installed")
def test_fixed_time_grid3x3_headless_integration(tmp_path):
    result = run_experiment("grid3x3", seed=17, simulation_duration=30)

    assert result["scenario"] == "grid3x3"
    assert result["seed"] == 17
    assert result["requested_simulation_duration_seconds"] == 30
    assert result["controller_configuration"]["intersections"]
    assert result["metrics"]["total_simulation_duration_seconds"] == pytest.approx(30)
    assert isinstance(result["metrics"]["vehicles_arrived"], int)
    assert result["metrics"]["average_queue_length_vehicles_per_lane"] is not None
    output_path = save_results([result], tmp_path / "grid3x3.json")
    saved_run = json.loads(output_path.read_text(encoding="utf-8"))["runs"][0]
    assert saved_run["controller_configuration"]["intersections"]
    if result["metrics"]["tripinfo_completed_vehicle_count"] == 0:
        assert result["metrics"]["average_waiting_time_seconds"] is None


@pytest.mark.skipif(shutil.which("sumo") is None, reason="SUMO binary is not installed")
def test_actuated_grid2x2_runs_converted_green_and_yellow_sequence():
    config_path = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "scenarios"
        / "grid2x2"
        / "grid2x2.sumo.cfg"
    )
    manager = SumoManager(config_path, use_gui=False)
    controller = FixedTimeController(manager)
    try:
        manager.start(seed=23, extra_args=["--end", "50"])
        schedules = controller.configure()
        schedule = schedules["J00"]
        observed_phases = set()
        for _ in range(50):
            manager.step()
            observed_phases.add(manager.connection.trafficlight.getPhase("J00"))

        assert schedule.converted_from_actuated
        assert manager.connection.trafficlight.getProgram("J00") == (
            schedule.execution_program_id
        )
        assert {0, 1, 2}.issubset(observed_phases)
        assert schedule.phases[1].kind == "yellow"
    finally:
        controller.close()
        manager.close()
