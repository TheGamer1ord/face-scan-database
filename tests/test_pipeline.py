"""Checks the filters and the admin match flow."""

import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["DIP_DATA_DIR"] = tempfile.mkdtemp(prefix="facescan-test-")

import app as web
import dip


def jpeg_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=95)
    return buffer.getvalue()


def portrait(kind: str) -> Image.Image:
    image = Image.new("RGB", (420, 360), (20, 24, 28))
    draw = ImageDraw.Draw(image)
    if kind == "a":
        draw.ellipse((90, 40, 330, 320), fill=(214, 164, 130))
        draw.ellipse((140, 130, 190, 180), fill=(30, 30, 30))
        draw.ellipse((230, 130, 280, 180), fill=(30, 30, 30))
        draw.arc((150, 200, 270, 270), 10, 170, fill=(120, 40, 40), width=8)
        draw.rectangle((0, 0, 420, 70), fill=(40, 70, 140))
    else:
        draw.rectangle((110, 50, 300, 320), fill=(90, 150, 110))
        draw.ellipse((150, 140, 200, 190), fill=(10, 20, 80))
        draw.ellipse((210, 140, 260, 190), fill=(10, 20, 80))
        draw.polygon([(150, 250), (250, 250), (200, 300)], fill=(180, 160, 40))
    return image


class PipelineTests(unittest.TestCase):
    def setUp(self):
        if web.DB_PATH.exists():
            web.DB_PATH.unlink()
        if web.FACES.exists():
            for path in web.FACES.glob("*"):
                path.unlink()
        web.init_db()
        self.client = web.app.test_client()

    def test_filter_identities(self):
        dip.self_check()

    def test_login_and_closest_profile(self):
        blocked = self.client.post("/api/match")
        self.assertEqual(blocked.status_code, 302)

        bad = self.client.post("/login", data={"username": "admin", "password": "nope"})
        self.assertEqual(bad.status_code, 401)

        ok = self.client.post(
            "/login",
            data={"username": "admin", "password": "admin123"},
            follow_redirects=True,
        )
        self.assertEqual(ok.status_code, 200)
        self.assertIn(b"Enrolled profiles", ok.data)

        for name, kind in (("Person A", "a"), ("Person B", "b")):
            saved = self.client.post(
                "/enroll",
                data={
                    "full_name": name,
                    "person_code": kind.upper(),
                    "department": "CSE",
                    "phone": "01700000000",
                    "notes": "lab record",
                    "photo": (io.BytesIO(jpeg_bytes(portrait(kind))), "face.jpg"),
                },
                content_type="multipart/form-data",
                follow_redirects=True,
            )
            self.assertEqual(saved.status_code, 200)
            self.assertIn(name.encode(), saved.data)

        response = self.client.post(
            "/api/match",
            data={
                "mode": "both",
                "ksize": "5",
                "sigma": "1.2",
                "photo": (io.BytesIO(jpeg_bytes(portrait("a"))), "query.jpg"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["matches"][0]["full_name"], "Person A")
        self.assertGreater(body["matches"][0]["score"], body["matches"][1]["score"])
        self.assertIn("mean", body["kernels"])
        self.assertIn("gaussian", body["kernels"])
        self.assertGreaterEqual(len(body["panels"]), 3)
        self.assertEqual(body["compared"], 2)

        mean_only = self.client.post(
            "/api/match",
            data={
                "mode": "mean",
                "ksize": "3",
                "sigma": "1.0",
                "photo": (io.BytesIO(jpeg_bytes(portrait("b"))), "query.jpg"),
            },
            content_type="multipart/form-data",
        )
        mean_body = mean_only.get_json()
        self.assertEqual(mean_body["matches"][0]["full_name"], "Person B")
        self.assertNotIn("gaussian", mean_body["kernels"])


if __name__ == "__main__":
    unittest.main()
