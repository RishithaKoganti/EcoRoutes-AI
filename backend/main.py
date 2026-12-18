"""FastAPI entry point.  Run:  uvicorn backend.main:app --reload"""
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import service
from .forecasting import forecast_district

app = FastAPI(title="EcoRoute API", version="1.0",
              description="Demand forecasting and green vehicle routing")


class RouteRequest(BaseModel):
    district: str = "SP"
    n_customers: int = Field(60, ge=10, le=100)
    stops_per_route: int = Field(12, ge=4, le=25)
    pop_size: int = Field(80, ge=20, le=200)
    generations: int = Field(120, ge=10, le=400)
    mutpb: float = Field(0.2, ge=0, le=0.3)  # cxpb (0.7) + mutpb must not exceed 1


class OptimizeRequest(RouteRequest):
    seed: int = 0


class BenchmarkRequest(RouteRequest):
    runs: int = Field(5, ge=2, le=15)


@app.exception_handler(ValueError)
def bad_input(_: Request, exc: ValueError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/districts")
def districts():
    return service.districts()


@app.get("/forecast/{district}")
def forecast(district: str):
    if district not in [d["code"] for d in service.districts(100)["districts"]]:
        raise HTTPException(404, f"Unknown district '{district}'")
    return forecast_district(district)


@app.post("/optimize")
def optimize(req: OptimizeRequest):
    return service.optimize(**req.model_dump())


@app.post("/benchmark")
def benchmark(req: BenchmarkRequest):
    return service.benchmark(**req.model_dump())
