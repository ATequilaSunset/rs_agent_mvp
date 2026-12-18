"""Planner-preview contract: resize actual visual input, preserve tool source."""
from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from PIL import Image
import torch

from rs_agent.trace import sha256
from rs_agent.vlm_backend import planner_image_preview, Qwen4Backend


class PreviewTests(unittest.TestCase):
    def test_decision_thumbnail_preserves_aspect_and_original_image(self):
        image = Image.new("RGB", (4592, 3072))
        preview, audit = planner_image_preview(image, "decision", 1024)
        self.assertEqual(preview.size, (1024, 685))
        self.assertEqual(image.size, (4592, 3072))
        self.assertTrue(audit["resize_applied"])
        self.assertEqual(audit["original_image_size"], [4592, 3072])

    def test_default_small_images_and_perception_keep_original_pixels(self):
        image = Image.new("RGB", (1600, 1200))
        for purpose, limit in (("decision", None), ("perceive_detection", 1024), ("perceive_attributes", 1024)):
            result, audit = planner_image_preview(image, purpose, limit)
            self.assertIs(result, image)
            self.assertFalse(audit["resize_applied"])
        small = Image.new("RGB", (200, 300))
        self.assertIs(planner_image_preview(small, "decision", 1024)[0], small)

    def test_invalid_limit_rejected_before_model_loading(self):
        for limit in (True, 0, 31, 1024., "1024", 8193):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                Qwen4Backend({"decision_image_longest_edge": limit}, "unused")

    def test_generation_receives_preview_and_archives_original_identity(self):
        class Batch(dict):
            def to(self, device):
                return self
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "original.png"
            Image.new("RGB", (1600, 1200)).save(source)
            original_hash = sha256(source)
            received = []
            def process(messages, **kwargs):
                received.append(messages[1]["content"][0]["image"].size)
                return Batch(input_ids=torch.tensor([[1, 3]]))
            backend = Qwen4Backend.__new__(Qwen4Backend)
            backend.config = {"decision_image_longest_edge": 1024}
            backend.processor = SimpleNamespace(apply_chat_template=process,
                tokenizer=SimpleNamespace(decode=lambda *a, **kw: "{}"))
            backend.model = SimpleNamespace(generation_config=SimpleNamespace(eos_token_id=2),
                generate=Mock(return_value=torch.tensor([[1, 3, 5, 2]])))
            backend.torch = SimpleNamespace(inference_mode=nullcontext, cuda=SimpleNamespace(empty_cache=Mock()))
            backend.usage = {"backend_generation_requests": 0, "input_tokens": 0, "output_tokens": 0, "backend_elapsed_seconds": 0.}
            self.assertEqual(backend.generate("system", "prompt", source, root / "decision", purpose="decision", max_tokens=32), {})
            self.assertEqual(received, [(1024, 768)])
            request = json.loads((root / "decision/request.json").read_text())
            self.assertEqual(request["image_path"], str(source))
            self.assertEqual(request["image_sha256"], original_hash)
            self.assertEqual(sha256(source), original_hash)
            audit = request["image_preprocessing"]
            self.assertEqual(audit["original_image_size"], [1600, 1200])
            self.assertEqual(audit["presented_image_size"], [1024, 768])
            self.assertEqual(sha256(audit["preview_file"]), audit["preview_sha256"])


if __name__ == "__main__":
    unittest.main()
