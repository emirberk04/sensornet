"""Sensor Network – publish-subscribe prototype (Group 7, SENG315 HW III).

One FastAPI process holds the broker. Sensors (publishers) and dashboards
(subscribers) connect to it with WebSockets. The history service is a
subscriber that runs inside the same process. (The web UI is added later.)
"""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.broker.broker import Broker
from app.broker.ws import router as broker_router
from app.subscribers.history import HistorySubscriber, router as history_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.broker = Broker()
    app.state.history = HistorySubscriber(app.state.broker)
    task = asyncio.create_task(app.state.history.run())
    yield
    task.cancel()


app = FastAPI(title="Sensor Network (Pub-Sub)", version="1.0", lifespan=lifespan)
app.include_router(broker_router)
app.include_router(history_router)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(RequestValidationError)
async def bad_request(request: Request, exc: RequestValidationError):
    details = [{"field": ".".join(str(p) for p in e["loc"]), "problem": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"error": "invalid input", "details": details})


@app.get("/health")
def health():
    return {"status": "ok"}
