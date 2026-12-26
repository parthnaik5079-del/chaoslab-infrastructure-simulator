# ChaosLab research project

## Abstract
ChaosLab studies how infrastructure failures and recovery policies affect availability and latency in a repeatable virtual environment.

## Introduction and problem
Distributed applications can fail through resource contention and dependency delays. Production experiments carry operational risk. A discrete-event simulator allows controlled studies with recorded seeds.

## Motivation and research gap
The project combines architecture editing, failure injection and measurable recovery in a single local teaching environment. The claimed gap is a project motivation and requires a systematic literature review before any novelty claim.

## Literature survey
Queueing theory supplies an analytical baseline. Discrete-event simulation models resource contention and event ordering. Reliability engineering provides availability and outage measures. Specific academic references require verification before submission.

## Objectives and methodology
Compare architectures using identical seeds, workloads and equivalent failures. Record configuration and results. Validate a single-core queue against M/M/1 theory and a timed outage against its specified duration.

## Architecture and data flow
The browser edits a graph and sends validated configurations to FastAPI. A worker advances the engine. Metrics and events flow over WebSockets. SQLAlchemy stores runs in SQLite and ReportLab produces reports.

## Use cases
A student selects an architecture, starts traffic, injects a failure, observes recovery, saves results and compares runs.

## Entity relationships
Projects and runs are stored as indexed records with JSON bodies. Comparisons reference saved runs by identifier.

## Algorithms and formulas
For an M/M/1 queue, utilization is arrival rate divided by service rate and mean response time is 1 divided by the difference between service rate and arrival rate. Availability is available observation time divided by total observation time. Error rate is failed requests divided by resolved requests.

## Technology and modules
React and React Flow provide the interface. FastAPI provides REST and WebSockets. SimPy models events and resources. NetworkX supports graph analysis. SQLite and SQLAlchemy store results.

## Experiments and measured results
Run the acceptance tests and record the output in PROGRESS.md. The measured values apply only to the tested configuration.

## Comparison and limitations
Compare runs under matched conditions. The model abstracts networking, memory and service behavior. The simulator omits real operating-system scheduling and production measurements.

## Future scope and conclusion
Further work can validate distributions against traces and extend isolated lab measurements. The project demonstrates repeatable infrastructure experiments.

## References
[TO VERIFY] SimPy documentation, queueing theory textbooks and reliability engineering literature. Verify editions and bibliographic details before citing.

