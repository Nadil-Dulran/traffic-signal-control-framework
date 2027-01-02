from pathlib import Path
import xml.etree.ElementTree as ET
from types import SimpleNamespace
import shutil

import pytest

from config.settings import SimConfig
from research.environment.phase_catalog import PhaseCatalog
from research.environment.rl_environment import SumoRLEnvironment
from research.environment.traffic_environment import SumoManager

FRAMEWORK_ROOT = Path(__file__).resolve().parents[1]
SCENARIOS_ROOT = FRAMEWORK_ROOT / "src" / "scenarios"


def test_scenario_config_references_exist():
    configs = list(SCENARIOS_ROOT.glob("*/*.sumo.cfg"))
    configs.extend(SCENARIOS_ROOT.glob("*/*.sumocfg"))

    assert len(configs) == 5
    for config_path in configs:
        root = ET.parse(config_path).getroot()
        for element in root.iter():
            if element.tag.endswith("-file") and "value" in element.attrib:
                for referenced_file in element.attrib["value"].split(","):
                    assert (config_path.parent / referenced_file.strip()).is_file()


def test_root_sumo_config_references_copied_grid():
    root_config = FRAMEWORK_ROOT / "src" / ".sumo.cfg"
    root = ET.parse(root_config).getroot()

    for element in root.iter():
        if element.tag.endswith("-file") and "value" in element.attrib:
            assert (root_config.parent / element.attrib["value"]).is_file()


def test_default_simulation_config_is_grid9x9():
    assert SimConfig.SUMO_CFG.endswith("grid9x9/grid9x9.sumo.cfg")
    assert SimConfig.NET_FILE.endswith("grid9x9/grid9x9.net.xml")
    assert SimConfig.ROUTE_FILE.endswith("grid9x9/grid9x9.rou.xml")


def test_grid9x9_gui_settings_center_view_and_use_green_background():
    config_path = SCENARIOS_ROOT / "grid9x9" / "grid9x9.sumo.cfg"
    config_root = ET.parse(config_path).getroot()
    settings_value = config_root.find(".//gui-settings-file").get("value")
    settings_path = config_path.parent / settings_value
    settings_root = ET.parse(settings_path).getroot()
    viewport = settings_root.find("viewport")
    background = settings_root.find(".//background")

    assert viewport is not None
    assert (viewport.get("x"), viewport.get("y")) == ("1000", "1000")
    assert background is not None
    assert background.get("backgroundColor") == "0.20,0.50,0.20"
    routes_root = ET.parse(SCENARIOS_ROOT / "grid9x9" / "grid9x9.rou.xml").getroot()
    assert len(routes_root.findall("vehicle")) == 1800


@pytest.mark.skipif(shutil.which("sumo") is None, reason="SUMO binary is not installed")
def test_grid9x9_headless_environment_has_81_signalized_intersections():
    network_path = SCENARIOS_ROOT / "grid9x9" / "grid9x9.net.xml"
    config_path = SCENARIOS_ROOT / "grid9x9" / "grid9x9.sumo.cfg"
    environment = SumoRLEnvironment(
        config_path,
        use_gui=False,
        decision_interval=1,
        episode_length=1,
        network_file=network_path,
    )
    try:
        observation, _ = environment.reset(seed=5)
        assert len(observation["intersection_ids"]) == 81
        assert all(len(mask) >= 1 for mask in observation["action_masks"].values())
    finally:
        environment.close()


def fake_program(states):
    return SimpleNamespace(
        programID="static",
        phases=[
            SimpleNamespace(state=state, duration=5, minDur=-1, maxDur=-1)
            for state in states
        ],
    )


class FakeManager:
    def __init__(self):
        self.time = 0.0
        self.expected = 3
        self.natural_after = None
        self.started_seeds = []
        self.close_count = 0
        self.active = False
        self.actions = []
        self.programs = {
            "tls-b": fake_program(["Grr", "yrr", "rrG", "ryr"]),
            "tls-a": fake_program(["G", "y", "r"]),
        }

    def start(self, seed=None):
        self.started_seeds.append(seed)
        self.time = 0.0
        self.expected = 3
        self.active = True

    def close(self):
        if self.active:
            self.close_count += 1
            self.active = False

    def get_program_logics(self):
        return self.programs

    def get_snapshot(self):
        return {
            "intersections": {
                tls_id: {
                    "phase_index": 0,
                    "phase_elapsed": self.time,
                    "time_to_switch": max(0, 5 - self.time),
                }
                for tls_id in self.programs
            },
            "lanes": {
                "lane-a": {
                    "queue_length": 2,
                    "waiting_time": 3,
                    "occupancy": 0.25,
                    "vehicle_count": 4,
                },
                "lane-b": {
                    "queue_length": 0,
                    "waiting_time": 0,
                    "occupancy": 0,
                    "vehicle_count": 0,
                },
            },
            "global": {
                "simulation_time": self.time,
                "min_expected_number": self.expected,
            },
        }

    def get_controlled_lanes(self, tls_id):
        return {"tls-a": ["lane-b"], "tls-b": ["lane-a"]}[tls_id]

    def apply_actions(self, actions, phase_catalog):
        self.actions.append((actions, phase_catalog))

    def step(self):
        self.time += 1
        if self.natural_after is not None and self.time >= self.natural_after:
            self.expected = 0


def make_test_config(tmp_path):
    config_path = tmp_path / "test.sumocfg"
    config_path.write_text(
        '<configuration><time><step-length value="1.0"/></time></configuration>',
        encoding="utf-8",
    )
    return config_path


def test_environment_reset_observation_actions_and_episode_horizon(tmp_path):
    manager = FakeManager()
    environment = SumoRLEnvironment(
        make_test_config(tmp_path),
        decision_interval=10,
        episode_length=2,
        sumo_manager=manager,
    )

    observation, info = environment.reset(seed=19)
    assert manager.started_seeds == [19]
    assert observation["intersection_ids"] == ("tls-a", "tls-b")
    assert observation["lane_ids"] == ("lane-a", "lane-b")
    assert observation["intersections"]["tls-b"]["lane_ids"] == ("lane-a",)
    assert observation["intersections"]["tls-b"]["current_phase"] == 0
    assert observation["intersections"]["tls-b"]["phase_elapsed"] == 0
    assert observation["lanes"]["lane-a"] == {
        "queue_length": 2,
        "waiting_time": 3,
        "occupancy": 0.25,
        "vehicle_count": 4,
    }
    assert observation["action_masks"] == {
        "tls-a": [True, False],
        "tls-b": [True, True],
    }
    assert info["action_mapping"]["tls-b"] == {0: 0, 1: 2}

    with pytest.raises(ValueError, match="Unknown traffic light"):
        environment.step({"missing": 0})
    with pytest.raises(ValueError, match="invalid"):
        environment.step({"tls-a": 1})
    assert manager.actions == []

    _, reward, terminated, truncated, step_info = environment.step({"tls-b": 1})
    assert isinstance(reward, float)
    assert not terminated
    assert truncated
    assert step_info["simulation_time"] == 2
    assert environment.get_done()
    assert manager.actions[0][0] == {"tls-b": 1}
    with pytest.raises(RuntimeError, match="Episode is complete"):
        environment.step({})

    environment.close()
    environment.close()
    assert manager.close_count == 1
    with pytest.raises(RuntimeError, match="not running"):
        environment.get_state()


def test_environment_reports_natural_termination(tmp_path):
    manager = FakeManager()
    manager.natural_after = 1
    environment = SumoRLEnvironment(
        make_test_config(tmp_path),
        decision_interval=1,
        sumo_manager=manager,
    )
    environment.reset(seed=1)
    _, _, terminated, truncated, _ = environment.step({})

    assert terminated
    assert not truncated
    environment.close()


def test_environment_reset_restarts_simulation_with_new_seed_and_options(tmp_path):
    manager = FakeManager()
    environment = SumoRLEnvironment(
        make_test_config(tmp_path),
        decision_interval=4,
        sumo_manager=manager,
    )
    environment.reset(seed=11)
    manager.time = 3
    observation, info = environment.reset(
        seed=12,
        options={"decision_interval": 2, "episode_length": 5},
    )

    assert manager.started_seeds == [11, 12]
    assert manager.close_count == 1
    assert observation["intersections"]["tls-a"]["phase_elapsed"] == 0
    assert info["decision_interval"] == 2
    assert info["episode_length"] == 5
    environment.close()


def test_manager_does_not_skip_configured_clearance_phase():
    catalog = PhaseCatalog(
        {"tls": fake_program(["Grr", "yrr", "rrr", "rrG", "ryr"])}
    )

    class TrafficLights:
        def __init__(self, elapsed):
            self.elapsed = elapsed
            self.current_phase = 0
            self.set_phase_calls = []

        def getPhase(self, _tls_id):
            return self.current_phase

        def getSpentDuration(self, _tls_id):
            return self.elapsed

        def setPhase(self, tls_id, phase):
            self.set_phase_calls.append((tls_id, phase))

    traffic_lights = TrafficLights(elapsed=5)
    manager = SumoManager("unused.sumocfg", use_gui=False)
    manager.connection = SimpleNamespace(trafficlight=traffic_lights)
    manager.apply_actions({"tls": 1}, catalog)

    assert traffic_lights.set_phase_calls == [("tls", 1)]

    traffic_lights.elapsed = 4
    traffic_lights.set_phase_calls.clear()
    manager.apply_actions({"tls": 1}, catalog)
    assert traffic_lights.set_phase_calls == []

    traffic_lights.current_phase = 1
    manager.apply_actions({"tls": 1}, catalog)
    assert traffic_lights.set_phase_calls == []


def test_manager_start_raises_runtime_error_instead_of_exiting(monkeypatch):
    def fail_start(*args, **kwargs):
        raise OSError("SUMO could not start")

    monkeypatch.setattr(
        "research.environment.traffic_environment.sumolib.checkBinary",
        lambda binary: binary,
    )
    monkeypatch.setattr("research.environment.traffic_environment.traci.start", fail_start)
    manager = SumoManager("missing.sumocfg", use_gui=False)

    with pytest.raises(RuntimeError, match="Unable to start SUMO") as error:
        manager.start(seed=3)
    assert isinstance(error.value.__cause__, OSError)


@pytest.mark.skipif(shutil.which("sumo") is None, reason="SUMO binary is not installed")
def test_headless_grid3x3_environment_integration():
    environment = SumoRLEnvironment(
        SCENARIOS_ROOT / "grid3x3" / "grid3x3.sumo.cfg",
        use_gui=False,
        decision_interval=1,
        episode_length=12,
    )
    try:
        observation, info = environment.reset(seed=7)
        assert len(observation["intersection_ids"]) == 9
        assert len(observation["graph_adjacency"]) > 0
        assert len(info["action_mapping"]) == 9
        target_tls = observation["intersection_ids"][0]
        next_observation, reward, terminated, truncated, step_info = environment.step(
            {tls_id: 0 for tls_id in observation["intersection_ids"]}
        )
        assert len(next_observation["intersections"]) == 9
        assert isinstance(reward, float)
        assert not terminated
        assert not truncated
        assert step_info["simulation_time"] == 1

        for _ in range(4):
            next_observation, _, _, _, _ = environment.step({target_tls: 1})
        next_observation, _, _, _, _ = environment.step({target_tls: 1})
        transition_phase = next_observation["intersections"][target_tls]["current_phase"]
        assert transition_phase == 1
        assert environment.phase_catalog.phase(target_tls, transition_phase).kind == "yellow"

        for _ in range(3):
            next_observation, _, _, _, _ = environment.step({target_tls: 1})
        assert next_observation["intersections"][target_tls]["current_phase"] == 2

        reset_observation, reset_info = environment.reset(seed=8)
        assert reset_info["seed"] == 8
        assert reset_observation["intersections"][target_tls]["phase_elapsed"] == 0
    finally:
        environment.close()
