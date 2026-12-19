"""Configuration defaults for the standalone traffic-signal framework."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCENARIO_DIR = PROJECT_ROOT / "src" / "scenarios" / "grid3x3"


class SimConfig:
    SUMO_BINARY = "sumo-gui"
    SUMO_CFG = str(SCENARIO_DIR / "grid3x3.sumo.cfg")
    NET_FILE = str(SCENARIO_DIR / "grid3x3.net.xml")
    ROUTE_FILE = str(SCENARIO_DIR / "grid3x3.rou.xml")
    STEP_LENGTH = 1.0
    WARMUP_STEPS = 500
    MIN_GREEN_TIME = 5


class GraphConfig:
    NUM_ACTIONS = 2
    NUM_SIGNAL_PHASES = 4
    INTERSECTION_INPUT_DIM = NUM_SIGNAL_PHASES + 2
    LANE_INPUT_DIM = 3
    EDGE_INPUT_DIM = 2


class ModelConfig:
    NUM_HEADS = 2
    DROPOUT_RATE = 0.15
    USE_GRU = True


class TrainConfig:
    STEPS_TO_COLLECT = 3600
    SSL_EPOCHS = 100
    HIDDEN_DIM = 64
    SSL_LEARNING_RATE = 0.001
    TRAIN_SPLIT = 0.8
    MARL_EPISODES = 300
    MARL_STEPS_PER_EPISODE = 1000
    MARL_LEARNING_RATE = 1e-4
    ACTION_INTERVAL = 15
    MARL_GAMMA = 0.99
    MARL_TESTING_EPISODES = 10
    PPO_EPOCHS = 6
    GAE_LAMBDA = 0.95
    PPO_EPSILON = 0.15
    ENTROPY_COEF = 0.08
    VALUE_LOSS_COEF = 0.5
    EPSILON_START = 1.0
    EPSILON_END = 0.05
    EPSILON_DECAY = 0.90
    W_QUEUE = 0.8
    W_WAIT = 0.5
    LR_STEP_SIZE = 80
    LR_GAMMA = 0.6
    EASY_UNTIL_EPISODE = 30
    MEDIUM_UNTIL_EPISODE = 100
    UNCERTAINTY_THRESHOLD = 0.05
    MC_SAMPLES = 20


class FileConfig:
    EXPERIMENTS_FOLDER = str(PROJECT_ROOT / "experiments")
    RAW_DATA_DIR = str(PROJECT_ROOT / "results" / "raw_data")
    DATASET_PATH = str(Path(RAW_DATA_DIR) / "traffic_data.pt")
    MODELS_DIR = str(PROJECT_ROOT / "results" / "checkpoints")
    PRETRAINED_MODEL_PATH = str(Path(MODELS_DIR) / "pretrained_gat.pth")
    FINAL_MARL_MODEL_PATH = str(Path(MODELS_DIR) / "final_marl_model.pth")
    FINAL_MARL_OLD_MODEL_PATH = str(Path(MODELS_DIR) / "actor_critic_model.pth")
    PLOTS_DIR = str(PROJECT_ROOT / "results" / "plots")
