# SUMO Traffic Signal Control Framework

This directory contains the SUMO scenarios and Flask backend for the traffic
signal control framework.

## Project structure

```text
src/
├── .sumo.cfg                 # Default GUI configuration (grid3x3)
├── README.md                 # Setup and usage documentation
├── scenarios/                # SUMO networks, routes, and scenario configs
│   ├── Katunayake/
│   │   ├── clean_routes.py
│   │   ├── extract_routes.py
│   │   ├── generate_demand.py
│   │   ├── katunayake.net.xml
│   │   ├── katunayake.osm
│   │   ├── katunayake.rou.alt.xml
│   │   ├── katunayake.rou.xml
│   │   ├── katunayake.routes.xml
│   │   ├── katunayake.routes_temp.alt.xml
│   │   ├── katunayake.routes_temp.xml
│   │   ├── katunayake.sumocfg
│   │   ├── katunayake.trips.xml
│   │   └── katunayake_cleaned.rou.xml
│   ├── RealMapRajagiriyaToKollupitiya/
│   │   ├── map.poly.xml
│   │   ├── map.rou.xml
│   │   ├── mapishara.sumo.cfg
│   │   └── test.net.xml
│   ├── grid2x2/
│   │   ├── grid2x2.net.xml
│   │   ├── grid2x2.rou.xml
│   │   ├── grid2x2.settings.xml
│   │   └── grid2x2.sumo.cfg
│   └── grid3x3/
│       ├── e2_output.xml
│       ├── grid3x3.net.xml
│       ├── grid3x3.rou.xml
│       ├── grid3x3.settings.xml
│       └── grid3x3.sumo.cfg
└── sumo/                     # Flask API, controllers, and optimizers
    ├── app.py               # Flask and WebSocket application entry point
    ├── config.py            # Development and production configuration
    ├── API_DOCUMENTATION.md # API endpoint documentation
    ├── mpc_baseline_metrics.json
    ├── test_optimizer_standalone.py
    ├── data/
    │   └── logs/
    │       └── baseline.csv
    ├── Controllers/
    │   ├── __init__.py
    │   ├── data_controller.py
    │   ├── green_wave_controller.py
    │   ├── scenario_controller.py
    │   ├── simulation_controller.py
    │   └── state_controller.py
    └── optimizers/
        ├── evps_adapter.py
        ├── gnn_adapter.py
        └── mpc_adapter.py
```

The commands below assume they are run from the repository root:

```bash
cd traffic-signal-control-framework
```

## 1. Install SUMO

The verified macOS installation for this project is Eclipse SUMO 1.27.1 in
`/Library/Frameworks/EclipseSUMO.framework/`. The matching SUMO Python APIs
must use the same release: `traci==1.27.1` and `libsumo==1.27.1`. These exact
versions are pinned in the repository-root `requirements.txt`.

Set the environment for the current terminal:

```bash
export SUMO_INSTALL=/Library/Frameworks/EclipseSUMO.framework/Versions/1.27.1/EclipseSUMO
export SUMO_HOME="$SUMO_INSTALL/share/sumo"
export PATH="$SUMO_INSTALL/bin:$PATH"
sumo --version
sumo-gui --version
```

Both version commands should report SUMO 1.27.1. `SUMO_HOME` points to the
directory containing SUMO's `tools/`, which the Python backend uses for
TraCI and `sumolib`. For other operating systems, use the
[official SUMO downloads](https://sumo.dlr.de/docs/Downloads.php) and install
SUMO 1.27.1; other platform-specific setup instructions have not been
verified for this project.

## 2. Create a Python environment

Create and activate a virtual environment from the repository root:

### macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation scripts, run PowerShell as your user and
execute:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## 3. Run the default SUMO scenario

The default scenario is the `grid3x3` network. From the repository root:

```bash
sumo-gui -c src/.sumo.cfg
```

`SUMO_HOME` is only required by the Python backend, not by this standalone
SUMO command.

To run another scenario directly:

```bash
sumo-gui -c src/scenarios/grid2x2/grid2x2.sumo.cfg
sumo-gui -c src/scenarios/Katunayake/katunayake.sumocfg
sumo-gui -c src/scenarios/RealMapRajagiriyaToKollupitiya/mapishara.sumo.cfg
```

## 4. Run the Flask backend

Activate the virtual environment, set `SUMO_HOME`, and start the backend from
its directory so the local Python imports resolve correctly:

### macOS/Linux

```bash
source .venv/bin/activate
export SUMO_INSTALL=/Library/Frameworks/EclipseSUMO.framework/Versions/1.27.1/EclipseSUMO
export SUMO_HOME="$SUMO_INSTALL/share/sumo"
export PATH="$SUMO_INSTALL/bin:$PATH"
cd src/sumo
python app.py
```

### Windows PowerShell

```powershell
.\.venv\Scripts\Activate.ps1
$env:SUMO_HOME = "C:\path\to\SUMO\share\sumo"
Set-Location src\sumo
python app.py
```

The API starts at `http://localhost:5001`. The backend uses the
`grid3x3` configuration by default and starts SUMO through TraCI when a
simulation is started.

## 5. Verify the backend

In a second terminal, call the health endpoint:

```bash
curl http://localhost:5001/api/health
```

Expected response:

```json
{"status":"healthy","message":"API is running"}
```

List the available scenarios:

```bash
curl http://localhost:5001/api/scenarios
```

## Useful commands

Run the standalone optimizer test:

```bash
source .venv/bin/activate
cd src/sumo
python test_optimizer_standalone.py
```

Run Python tests, if test files are present:

```bash
source .venv/bin/activate
python -m pytest
```

Stop the backend with `Ctrl+C`. Stop a running SUMO GUI simulation by closing
the SUMO window or pressing `Ctrl+C` in the terminal that launched it.

## Troubleshooting

- **`SUMO_HOME` is not set:** Set it to the directory containing SUMO's
  `tools` folder before starting the backend.
- **`sumo-gui: command not found`:** Add SUMO's `bin` directory to `PATH`, then
  open a new terminal.
- **`ModuleNotFoundError` after creating the environment:** Confirm that the
  virtual environment is active and rerun
  `python -m pip install -r requirements.txt`.
- **Port 5001 is already in use:** Stop the existing backend process before
  starting another instance.
