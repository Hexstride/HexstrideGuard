import unittest
import json
from pathlib import Path
from retrain import prepare
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from demo import generate
from guard import create_app, load_profiles


class GuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as folder:
            cls.samples = generate(folder)
            cls.client = TestClient(create_app(load_profiles(folder)))

    def post(self, payload):
        return self.client.post("/v1/score", json=payload)

    def test_two_games(self):
        for i, sample in enumerate(self.samples):
            result = self.post(sample.model_dump()).json()
            self.assertEqual(result["decision"], "review" if i % 2 else "no_flag")
            self.assertTrue(result["synthetic_baseline"])

    def test_cross_profile(self):
        payload = self.samples[0].model_dump()
        payload["profile"] = self.samples[-1].profile
        self.assertEqual(self.post(payload).status_code, 422)

    def test_unknown(self):
        payload = self.samples[0].model_dump()
        payload["profile"] = "unknown"
        self.assertEqual(self.post(payload).status_code, 404)

    def test_invalid(self):
        for value in [True, None, "NaN", 1e15]:
            payload = self.samples[0].model_dump()
            payload["metrics"]["accuracy"] = value
            self.assertEqual(self.post(payload).status_code, 422)

    def test_order(self):
        payload = self.samples[0].model_dump()
        expected = self.post(payload).json()
        payload["metrics"] = dict(reversed(payload["metrics"].items()))
        self.assertEqual(self.post(payload).json(), expected)

    def test_reviewed_update(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            sample = generate(root)[0]
            src = root / (sample.profile + ".json")
            old = src.read_bytes()
            dest = root / "next" / src.name
            reviews = root / "reviews.jsonl"
            row = sample.model_dump()
            row["verdict"] = "unverified"
            reviews.write_text(json.dumps(row))
            with self.assertRaises(ValueError):
                prepare(src, reviews, dest)
            self.assertFalse(dest.exists())
            row["verdict"] = "verified_normal"
            reviews.write_text(json.dumps(row))
            self.assertEqual(prepare(src, reviews, dest), 1)
            self.assertEqual(src.read_bytes(), old)
            result = json.loads(dest.read_bytes())
            self.assertEqual(len(result["train"]), 1001)
            self.assertEqual(result["calibration"], json.loads(old)["calibration"])
            with self.assertRaises(ValueError):
                prepare(dest, reviews, root / "again" / src.name)
