"""Generate two deliberately distinct synthetic telemetry schemas."""
import json
from pathlib import Path
import numpy as np
from guard import Session, load_profiles


def generate(folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    rng = np.random.default_rng(7)
    examples = []
    specs = [
        ("arena.ranked.mouse.v1", ["accuracy", "reaction_ms", "hit_rate_per_min"],
         [.35, 310, 12], [.08, 40, 3], [.98, 65, 45]),
        ("race.solo.pad.v1", ["lap_seconds", "off_track_seconds", "speed_kmh"],
         [95, 4, 155], [6, 1, 9], [53, .01, 290])
    ]
    for name, keys, center, spread, outlier in specs:
        rows = rng.normal(center, spread, (1400, len(keys))).clip(min=0).round(4).tolist()
        data = dict(profile=name, features=keys, train=rows[:1000],
                    calibration=rows[1000:], synthetic=True)
        (folder / (name + ".json")).write_text(json.dumps(data), encoding="utf8")
        for label, values in [("typical", center), ("outlier", outlier)]:
            examples.append(Session(profile=name, session_id=name+"."+label,
                                    metrics=dict(zip(keys, values))))
    return examples


if __name__ == "__main__":
    examples = generate("demo_data")
    models = load_profiles("demo_data")
    for session in examples:
        print(json.dumps(models[session.profile].score(session)))
    Path("example.json").write_text(examples[1].model_dump_json(indent=2), encoding="utf8")
