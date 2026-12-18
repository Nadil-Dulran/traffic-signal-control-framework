# Architecture status

The copied implementation consists of a SUMO/TraCI control API, scenario
assets, a heterogeneous traffic graph builder, and a recurrent HGAT
actor-critic model. The SUMO API's optimizer adapters reuse implementation from
the parent repository's `services/` directories.

The DDQN agents, dynamic coordination, hybrid controller, fallback/response
time handling, and proposed experiment runners are extension points only.
They must be implemented and validated before the architecture can be called
a complete hybrid framework.
