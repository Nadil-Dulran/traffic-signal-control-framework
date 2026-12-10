# SUMO Traffic Signal Control Framework

This directory contains the SUMO scenarios and Flask backend for the traffic
signal control framework.

## Project structure

```text
src/
├── .sumo.cfg                 # Default GUI configuration (grid3x3)
├── requirements.txt          # Python dependencies for the backend
├── scenarios/                # SUMO networks, routes, and scenario configs
│   ├── Katunayake/
│   ├── RealMapRajagiriyaToKollupitiya/
│   ├── grid2x2/
│   └── grid3x3/
└── sumo/                     # Flask API and traffic-control modules
    ├── app.py
    ├── Controllers/
    └── optimizers/
```

The commands below assume they are run from the repository root:

```bash
cd traffic-signal-control-framework
```

## 1. Install SUMO

Install SUMO and make sure both `sumo` and `sumo-gui` are available on your
`PATH`.

### macOS

```bash
brew install sumo
sumo --version
sumo-gui --version
```

Set `SUMO_HOME` for the current terminal:

```bash
export SUMO_HOME="$(brew --prefix sumo)/share/sumo"
```

### Ubuntu/Debian

```bash
sudo add-apt-repository ppa:sumo/stable
sudo apt-get update
sudo apt-get install sumo sumo-tools
sumo --version
sumo-gui --version
```

Set `SUMO_HOME` for the current terminal if it is not already configured:

```bash
export SUMO_HOME=/usr/share/sumo
```

### Windows

Install SUMO from the [official SUMO downloads](https://sumo.dlr.de/docs/Downloads.php)
page, then set `SUMO_HOME` in PowerShell:

```powershell
$env:SUMO_HOME = "C:\Program Files (x86)\Eclipse\Sumo"
```

Add the SUMO `bin` directory to `PATH`, then verify the installation:

```powershell
sumo --version
sumo-gui --version
```

To keep `SUMO_HOME` after restarting PowerShell, add it as a user environment
variable instead of setting it only for the current terminal.

## 2. Create a Python environment

Create and activate a virtual environment from the repository root:

### macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r src/requirements.txt
```

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r src\requirements.txt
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
export SUMO_HOME="$(brew --prefix sumo)/share/sumo" # macOS only
cd src/sumo
python app.py
```

On Linux, replace the `SUMO_HOME` assignment with:

```bash
export SUMO_HOME=/usr/share/sumo
```

### Windows PowerShell

```powershell
.\.venv\Scripts\Activate.ps1
$env:SUMO_HOME = "C:\Program Files (x86)\Eclipse\Sumo"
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
  `python -m pip install -r src/requirements.txt`.
- **Port 5001 is already in use:** Stop the existing backend process before
  starting another instance.
