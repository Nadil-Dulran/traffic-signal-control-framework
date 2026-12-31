# Traffic Signal Control Framework

This repository folder supports the research project **“An Efficient Hybrid Traffic Signal Control Framework for Urban Intersections.”** It combines
existing SUMO/TraCI infrastructure, a recurrent heterogeneous graph-attention
model, and a Flask simulation API. It is not yet a complete DDQN or hybrid
coordination implementation.

## Research objective

The proposed methodology is:

1. Use a Spatio-Temporal Graph Attention Network (ST-GAT) to estimate
   interaction strength between neighbouring intersections.
2. Form dynamic intersection groups from those interaction strengths.
3. Apply coordinated Double Deep Q-Network (DDQN) agents to strongly
   interacting intersections.
4. Apply independent DDQN agents to weakly interacting intersections.
5. Use a fixed-time fallback when RL action validation fails, the RL service
   is unavailable, or its response-time limit is exceeded.
6. Compare the proposed framework with fixed-time, independent-RL, and
   coordinated-RL baselines.

## Implementation status

| Area | Status | Existing implementation |
|---|---|---|
| SUMO scenarios | Implemented assets | Four copied scenarios under `src/scenarios/` |
| TraCI simulation API | Implemented | `src/sumo/app.py` and `src/sumo/Controllers/` |
| Traffic snapshot extraction | Implemented for existing HGAT | `research/environment/traffic_environment.py` |
| Reward calculation | Implemented for existing HGAT | `research/environment/reward_calculator.py` |
| Heterogeneous graph construction | Implemented | `research/graph/graph_builder.py` |
| Recurrent HGAT/actor-critic | Implemented in existing source | `research/gat/spatio_temporal_gat.py` |
| GAT policy head/dropout | Implemented | `research/gat/policy_head.py`, `research/gat/uncertainty.py` |
| GNN/MPC/EV optimizers | Integrated through existing services | `src/sumo/optimizers/` |
| ST-GAT interaction-strength estimation | Planned | No estimated-strength module is currently implemented |
| Dynamic coordination groups | Planned | No live interaction/group module is currently implemented |
| Independent DDQN | Planned | No DDQN implementation is currently present |
| Coordinated DDQN | Planned | No coordinated DDQN implementation is currently present |
| Fixed-time fallback | Planned | No standalone fallback controller is currently present |
| Action validation | Planned | No standalone validator is currently present |
| Response-time monitoring | Planned | No standalone monitor is currently present |
| Experiments/evaluation | Partially documented | Existing HGAT evaluation helper only; experiment runners remain planned |

The existing recurrent heterogeneous GAT is an actor-critic
reinforcement-learning model. It is **not** till DDQN and must not be reported as
a DDQN implementation and continue to implement.

## Repository structure

```text
traffic-signal-control-framework/
├── config/
│   ├── simulation_config.yaml
│   ├── gat_config.yaml
│   ├── ddqn_config.yaml
│   ├── experiment_config.yaml
│   └── settings.py
├── src/
│   ├── .sumo.cfg
│   ├── scenarios/
│   │   ├── grid2x2/
│   │   ├── grid3x3/
│   │   ├── Katunayake/
│   │   └── RealMapRajagiriyaToKollupitiya/
