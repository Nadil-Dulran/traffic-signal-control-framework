# 9×9 Signalized Grid Scenario

This scenario contains a 9 by 9 grid of **81 signalized intersections**. It
was generated with SUMO `netgenerate` using 250 m grid spacing, three lanes per
direction, traffic-light junctions, 42-second nominal green phases, and
3-second yellow phases. The generated network also contains SUMO internal
junctions and connections; those are not additional controlled intersections.

The route file contains 1,800 fixed routes generated with `randomTrips.py` for
the 0–3,600 second interval, using a 2-second insertion period, 500 m minimum
trip distance, and route-generation seed 42. The route set is static and shared
across experiment runs; SUMO's run seed controls simulation-side randomness.

The GUI settings center the view on the network, zoom out to show the larger
grid, and use a green background with enlarged vehicles. The network has
2,000 m between its outermost junction coordinates, so vehicles can appear
small at the initial full-network zoom; zoom in to inspect traffic at a
particular intersection.

The scenario is the default for `SimConfig`, `config/simulation_config.yaml`,
the fixed-time baseline, `src/.sumo.cfg`, and the Flask simulation startup.
The 2×2 and 3×3 scenarios remain available.
