"""Engine-independent, server-side session anomaly triage."""
import os
from pathlib import Path
from typing import Annotated

import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sklearn.ensemble import IsolationForest

Key = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")]
Number = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e12, le=1e12)]


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile: Key
    session_id: Key
    metrics: dict[Key, Number] = Field(min_length=2, max_length=64)


class Baseline(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile: Key
    features: list[Key] = Field(min_length=2, max_length=64)
    train: list[list[Number]] = Field(min_length=200)
    calibration: list[list[Number]] = Field(min_length=199)
    synthetic: bool = False
    reviewed_ids: list[Key] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_rows(self):
        if len(set(self.features)) != len(self.features):
            raise ValueError("Duplicate feature names")
        for rows in (self.train, self.calibration):
            if any(len(row) != len(self.features) for row in rows):
                raise ValueError("Row width does not match features")
        if np.any(np.ptp(self.train, axis=0) == 0):
            raise ValueError("Remove constant features")
        return self


class Detector:
    def __init__(self, data: Baseline):
        self.profile = data.profile
        self.features = data.features
        self.synthetic = data.synthetic
        self.model = IsolationForest(n_estimators=128, random_state=42).fit(data.train)
        self.reference = -self.model.score_samples(data.calibration)
        self.low, self.high = np.percentile(data.train, [1, 99], axis=0)

    def score(self, session: Session):
        if session.profile != self.profile or set(session.metrics) != set(self.features):
            raise ValueError("Profile or metric names do not match the baseline")
        row = [session.metrics[k] for k in self.features]
        raw = -self.model.score_samples([row])[0]
        # Conservative upper-tail rank, retaining ties.
        p = (1 + int(np.sum(self.reference >= raw))) / (len(self.reference) + 1)
        unusual = [
            dict(metric=k, observed=v, typical_range=[float(lo), float(hi)])
            for k, v, lo, hi in zip(self.features, row, self.low, self.high)
            if not lo <= v <= hi
        ]
        return dict(session_id=session.session_id, profile=self.profile,
                    synthetic_baseline=self.synthetic, tail_p=p,
                    decision="review" if p <= 0.01 else "no_flag",
                    unusual_metrics=unusual)


def load_profiles(directory):
    profiles = {}
    for path in sorted(Path(directory).glob("*.json")):
        data = Baseline.model_validate_json(path.read_bytes())
        if data.profile in profiles:
            raise ValueError("Duplicate profile: " + data.profile)
        profiles[data.profile] = Detector(data)
    if not profiles:
        raise ValueError("No baseline files found. Run python demo.py first.")
    return profiles


def create_app(profiles):
    app = FastAPI(title="Hexstride Guard", version="0.2.0")

    @app.get("/profiles")
    def list_profiles():
        return {k: dict(features=v.features, synthetic=v.synthetic) for k, v in profiles.items()}

    @app.post("/v1/score")
    def score(session: Session):
        detector = profiles.get(session.profile)
        if detector is None:
            raise HTTPException(404, "Unknown profile")
        try:
            return detector.score(session)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    return app


if __name__ == "__main__":
    import uvicorn
    profiles = load_profiles(os.getenv("GUARD_BASELINES", "demo_data"))
    uvicorn.run(create_app(profiles), host="127.0.0.1", port=8765)
