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
