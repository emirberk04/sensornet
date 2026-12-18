# Sensor Network – Publish-Subscribe prototype

SENG315 / SENG451 Homework III – Group 7
Ela Soydan, Nourıa Mahamoud Osman, Emir Berk Alan

Sensors publish telemetry to topics, subscribers receive only the topics
they asked for, and a broker in the middle connects them.

Work in progress: broker (Nourıa), subscribers (Ela), devices, UI and
deployment (Emir).

## Run on your computer

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
