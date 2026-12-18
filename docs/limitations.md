# Limitations

RailGuard AI is an academic research prototype. This page lists what its results can and cannot support, so nobody reads more into them than the data allows.

## Data

- **MetroPT-3:** one compressor on one train, sampled every 10 s. The four failure reports give approximate windows, not row labels, and only two events fall in each of the validation and test splits. Any rate built on two events is fragile.
- **Track vibration (Zenodo 17607068):** one recording campaign with no inspection records. An anomaly score marks unusual vibration, not an inspected defect. GPS gaps and jumps lower the location confidence, which is shown with every episode.
- **FRA Form 54:** covers reportable accidents in the United States above a damage threshold. Several reports can describe one accident, some fields are filled in after the event, and the file has no exposure data (train-miles), so the analysis gives counts and never rates or risks.
- **Synthetic simulator:** a single line with simple kinematics, fixed braking and perfect state except where a scenario injects a fault. It shows the rule engine behaves as its tests say; it says nothing about real signalling.

## Models

- E0 (robust z-score) and E1 (Isolation Forest) are unsupervised baselines with thresholds fixed on the validation split. They have not been compared against a maintenance team's judgement.
- Lead times are measured against approximate windows. A negative lead time means the first alert came after the documented window started.
- Alerts outside documented windows are an upper bound on false alerts, because the windows are approximate and other unreported anomalies may exist.
- No model has been tested on a second train, a second line or another season.

## Results still to be produced on the full data

- The EXP-003 track run and the FRA analysis have been built and tested on synthetic data with the same columns. Their real-data runs need the raw files, which are kept outside the repository; see the commands in [report.md](report.md).
- Notebooks 02 (track) and 03 (FRA) are committed without outputs for the same reason. Their code is tested on synthetic data.

## Software

- The stack is for one person on their own machine. It has no authentication, TLS, backups or access control, and must not be exposed to a network.
- The database is rebuilt from pipeline outputs (`create_all`, no migrations).
- The rule engine's thresholds in `configs/safety_rules.yaml` are illustrative and have not been set by a signalling engineer.

## Claims this project does not make

- It does not predict failures, confirm defects or prevent collisions.
- It is not a safety system, and its outputs must not be used for operational decisions.
