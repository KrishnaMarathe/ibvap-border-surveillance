# UCSD anomaly dataset

`datasets/ucsd-anomaly` contains the UCSD Ped1/Ped2 anomaly dataset supplied by the team. It is prepared for **offline anomaly-detection research** only.

Run this after replacing or extracting the dataset:

```powershell
.\.venv\Scripts\python.exe tools\prepare_ucsd_anomaly.py
```

The command creates `datasets/ucsd-anomaly/ucsd_anomaly_manifest.json`. Training clips are normal pedestrian scenes; test clips contain anomalous frames. This dataset has no labelled guns, drones, vehicles, or Indian number plates, so it must not be used for those models or to claim live border-system accuracy.

## Model trained in IBVAP

The dataset has now trained the IBVAP anomaly-scoring component at
`models/ucsd_anomaly_baseline.npz`. It learns a baseline of normal scene
appearance from 935 sampled normal frames. Train it again after changing the
dataset with:

```powershell
.\.venv\Scripts\python.exe tools\train_ucsd_anomaly.py
```

For research evaluation, enable score reporting when starting the backend:

```powershell
$env:SIH_ENABLE_UCSD_ANOMALY_SCORING="1"
python -m backend.server
```

Score reporting is intentionally not an alert trigger. The UCSD pedestrian
dataset must first be recalibrated with authorised footage from each deployed
border camera, otherwise ordinary changes in terrain, weather, or illumination
will create false positives.
