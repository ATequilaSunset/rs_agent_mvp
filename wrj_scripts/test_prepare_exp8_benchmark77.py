"""CPU-only checks of the 77-question, 55-image Exp8 public input snapshot."""
from collections import Counter
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from wrj_scripts import prepare_exp8_benchmark77 as exp


class Benchmark77Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queries, cls.images = exp.public_inputs()

    def test_exact_source_questions_and_kind(self):
        q = self.queries
        self.assertEqual(len(q), 77)
        self.assertEqual(Counter(r["source_dataset"] for r in q), {"center50": 50, "pilot27": 27})
        self.assertEqual(len({r["sample_id"] for r in q}), len(q))
        center = exp.base.read_rows(exp.CENTER / "inputs.jsonl")
        pilot = exp.base.read_rows(exp.PILOT / "questions_modified.jsonl")
        self.assertEqual([r["query"] for r in q if r["source_dataset"] == "center50"],
                         [r["question"] for r in center])
        self.assertEqual([r["query"] for r in q if r["source_dataset"] == "pilot27"],
                         [r["question"] for r in pilot])
        self.assertEqual([r["answer_kind"] for r in q if r["source_dataset"] == "pilot27"],
                         [r["answer_kind"] for r in pilot])
        self.assertTrue(all(r["answer_kind"] == "bboxes" and r["task_id"] == r["sample_id"]
                            for r in q if r["source_dataset"] == "center50"))
        # The Center50 public inputs have a TEXT path, but the combined
        # queries must not carry any GT path, graph, labels or target IDs.
        for row in q:
            self.assertTrue(set(row) <= {"sample_id", "task_id", "image_id", "source_dataset",
                                         "query", "answer_kind", "requires_masks", "task_type"})

    def test_verified_overlap_and_unique_images(self):
        self.assertEqual(len(self.images), 55)
        self.assertEqual(len({r["image_id"] for r in self.images}), 55)
        shared = [r for r in self.images if len(r["source_datasets"]) == 2]
        self.assertEqual({r["image_id"] for r in shared}, exp.EXPECTED_SHARED)
        for row in shared:
            self.assertEqual(set(row["source_image_paths"]), {"center50", "pilot27"})
            for path in row["source_image_paths"].values():
                self.assertEqual(exp.base.sha256(exp.ROOT / path), row["image_sha256"])
        self.assertEqual({r["image_id"] for r in self.queries},
                         {r["image_id"] for r in self.images})

    def test_reject_same_id_different_bytes_or_size(self):
        _, center_images = exp.center_public_inputs()
        _, pilot_images = exp.base.public_inputs()
        by_id = {r["image_id"]: r for r in center_images}
        pilot = copy.deepcopy(next(r for r in pilot_images if r["image_id"] in by_id))
        center = by_id[pilot["image_id"]]
        pilot["image_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "differing bytes"):
            exp.merge_image_rows([center], [pilot])
        pilot["image_sha256"] = center["image_sha256"]
        pilot["image_size"]["width"] += 1
        with self.assertRaisesRegex(ValueError, "dimensions"):
            exp.merge_image_rows([center], [pilot])
        with self.assertRaisesRegex(ValueError, "Duplicate image"):
            exp.merge_image_rows([center, center], [])

    def test_prepare_immutable_snapshot_and_no_graph(self):
        pilot_only_plan = exp.base.DATASET / "plan.json"
        prior = exp.base.sha256(pilot_only_plan)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plan = exp.prepare(root)
            self.assertEqual(plan, exp.prepare(root))
            self.assertEqual(plan, exp.verify_latest_preparation(root))
            self.assertEqual((plan["query_count"], plan["image_count"]), (77, 55))
            self.assertFalse(plan["gold_read"])
            self.assertFalse(plan["upstream_inference_performed"])
            self.assertFalse((root / "graphs.jsonl").exists())
            (root / "queries.jsonl").write_text("changed")
            with self.assertRaises(ValueError):
                exp.verify_latest_preparation(root)
            with self.assertRaises(FileExistsError):
                exp.prepare(root)
        self.assertEqual(exp.base.sha256(pilot_only_plan), prior)

    def test_collection_reuses_fixed_upstream(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            exp.prepare(root)
            with patch.object(exp.base, "collect", return_value={"mock": True}) as collect:
                self.assertEqual(exp.collect(root, "v1", "0"), {"mock": True})
                collect.assert_called_once_with(root, "v1", "0")
            version = exp.base.version_path(root, "v1")
            version.mkdir(parents=True)
            (version / "plan.json").write_bytes((root / "plan.json").read_bytes())
            with patch.object(exp.base, "build", return_value={"mock": True}) as build:
                self.assertEqual(exp.build(root, "v1"), {"mock": True})
                build.assert_called_once_with(root, "v1")


if __name__ == "__main__":
    unittest.main()
