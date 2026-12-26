# ChaosLab

A local infrastructure failure simulator with an editable topology, deterministic discrete-event engine, live controls, SQLite storage and downloadable reports.

## Windows

Run `start.bat` from the repository root. Open http://127.0.0.1:5173 . The API is at http://127.0.0.1:8000/docs .

## Linux

Run `bash start.sh`. Requirements are Python 3.11+ and Node.js 20+ with npm. Installation requires access to PyPI and npm.

## Manual development

Create a virtual environment with `python -m venv .venv`, activate it and run `python -m pip install -r requirements.txt`.

Run `python -m uvicorn app.api.main:app --app-dir backend --host 127.0.0.1 --port 8000`.

In another terminal run `cd frontend`, `npm ci`, then `npm run dev`.

## Tests and production

Run `python -m pytest backend/tests -v`. Run `npm run build` in frontend for TypeScript and production assets. Start the API after building to serve frontend/dist at http://127.0.0.1:8000 .

For the engine CLI run `$env:PYTHONPATH='backend'; python -m app.simulation.cli --scenario 0` in PowerShell. On Linux use `PYTHONPATH=backend python -m app.simulation.cli --scenario 0`.

## Troubleshooting

Check that ports 5173 and 8000 are free. The Vite development server proxies API and WebSocket traffic to port 8000. Set VITE_API_URL for a different API origin and configure CORS accordingly. Set CHAOSLAB_DB to choose a writable SQLite file. Docker is optional and is not required for simulation.

## Scope

The engine is an educational model. Default parameters are editable assumptions. Results do not predict production behavior. See PROGRESS.md for acceptance coverage and limitations. The local API has no authentication and should remain bound to localhost.

