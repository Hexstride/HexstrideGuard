"""Prepare a new baseline from manually verified normal sessions."""
import argparse
from pathlib import Path
from typing import Literal

from guard import Baseline, Detector, Session


class Review(Session):
    verdict: Literal["verified_normal"]


def prepare(source: Path, reviews: Path, target: Path):
    if source.parent.resolve() == target.parent.resolve():
        raise ValueError("Use a separate directory for the candidate baseline")
    base = Baseline.model_validate_json(source.read_bytes())
    seen = set(base.reviewed_ids)
    count = 0
    with reviews.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not line.strip():
                continue
            item = Review.model_validate_json(line)
            if item.profile != base.profile or set(item.metrics) != set(base.features):
                raise ValueError("Review does not match the baseline schema")
            if item.session_id in seen:
                raise ValueError("Duplicate review ID")
            seen.add(item.session_id)
            base.reviewed_ids.append(item.session_id)
            base.train.append([item.metrics[key] for key in base.features])
            count += 1
    if count == 0:
        raise ValueError("No reviewed sessions")
    Detector(base)  # Check that the candidate fits before writing it.
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf8") as output:
        output.write(base.model_dump_json())
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "reviews", "target"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(f"Added {prepare(args.source, args.reviews, args.target)} verified sessions.")
