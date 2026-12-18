"""Sensor Network – publish-subscribe prototype (Group 7, SENG315 HW III).

Project setup. The broker, the subscribers and the web UI are added later.
"""
from fastapi import FastAPI

app = FastAPI(title="Sensor Network (Pub-Sub)", version="1.0")


@app.get("/health")
def health():
    return {"status": "ok"}
