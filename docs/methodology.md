# Methodology status

The existing graph builder maps SUMO lanes and traffic lights into a
heterogeneous graph. The existing `RecurrentHGAT` applies graph attention and
a GRU-based temporal state, then produces actor-critic outputs.

This implementation is not DDQN and does not yet calculate dynamic
interaction groups. The DDQN and coordination methodology described by the
folder layout remains planned work.
