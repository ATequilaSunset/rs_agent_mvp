"""CPU-only tests of Exp8 dataset preparation and frozen graph construction."""
import copy
from pathlib import Path
import tempfile
import unittest

import numpy as np
import yaml

from wrj_scripts import prepare_exp8_unified as exp


class Exp8PreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queries, cls.images = exp.public_inputs()

    def test_public_queries_are_latest_and_image_linkage_unique(self):
        self.assertEqual(len(self.queries), 27)
        self.assertEqual(len(self.images), 14)
        self.assertEqual(len({q["sample_id"] for q in self.queries}), 27)
        revised = next(q for q in self.queries if q["task_id"] == "SR01")
        self.assertEqual(revised["query"], "图中位于下方的那个储罐的面积比上方那个储罐的面积大多少平方像素？")
        self.assertTrue(all(set(q) == {"sample_id", "task_id", "image_id", "query", "answer_kind", "requires_masks"} for q in self.queries))

    def test_prepared_files_idempotent_and_immutable(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plan = exp.prepare(root)
            self.assertEqual(plan, exp.prepare(root))
            self.assertFalse(plan["upstream_inference_performed"])
            self.assertFalse((root / "graphs.jsonl").exists())
            (root / "queries.jsonl").write_text("changed")
            with self.assertRaises(FileExistsError):
                exp.prepare(root)

    def mock_collection(self, root):
        """Fabricated measurements in temp, NOT real inference or gold."""
        image = self.images[0]
        query = next(q for q in self.queries if q["image_id"] == image["image_id"])
        version = exp.version_path(root, "mock")
        version.mkdir(parents=True)
        exp.immutable_write(version/"images.jsonl", exp.jsonl_text([image]))
        exp.immutable_write(version/"queries.jsonl", exp.jsonl_text([query]))
        exp.immutable_write(version/"spatial_v2.yaml", exp.CONFIG.read_bytes())
        plan={"config_and_code_sha256": exp.source_hashes(), "images_sha256": exp.sha256(version/"images.jsonl"),
              "queries_sha256": exp.sha256(version/"queries.jsonl")}
        exp.save_json(version/"plan.json", plan)
        capabilities={t:{"backend":b,"model_path":f"/mock/{t}","model_sha256":"a"*64}
                      for t,b in zip(exp.TOOLS, ("lae_dino","ultralytics","sam3"))}
        exp.save_json(version/"capabilities.json",capabilities)
        artifact=version/"observations"/image["image_id"]/"artifacts"/"segment_objects"/"mask.npz"
        artifact.parent.mkdir(parents=True)
        size=image["image_size"]; mask=np.zeros((size["height"], size["width"]),dtype=np.uint8)
        mask[20:30,10:30]=1; np.savez_compressed(artifact, mask=mask)
        d={"category":"vehicle","bbox":[10,20,30,30],"confidence":.9}
        hbb={"tool":"hbb_detect","status":"ok","image_size":size,**capabilities["hbb_detect"],
             "parameters":copy.deepcopy(exp.FIXED_ARGUMENTS["hbb_detect"]),"detections":[{**d,"source_id":"h1"}]}
        obb={"tool":"obb_detect","status":"ok","image_size":size,**capabilities["obb_detect"],
             "parameters":copy.deepcopy(exp.FIXED_ARGUMENTS["obb_detect"]),"detections":[{**d,"source_id":"o1","obb_corners":[[10,20],[30,20],[30,30],[10,30]]}]}
        seg={"tool":"segment_objects","status":"ok","image_size":size,**capabilities["segment_objects"],
             "parameters":{"categories":["vehicle"],"box_prompts":[{"category":"vehicle","bbox":[10,20,30,30],"source_tool":"hbb_detect","source_id":"h1"}]},
             "hbb_guidance":{"source_tool":"hbb_detect","image_sha256":image["image_sha256"],"model_sha256":"a"*64,"source_ids":["h1"]},
             "detections":[{**d,"source_id":"s1","mask_path":str(artifact),"mask_area_px":200}]}
        files=exp.register_observations(version,image,[hbb,obb,seg])
        config=yaml.safe_load(exp.CONFIG.read_text())
        manifest={"version_id":"mock","status":"collected","tool_order":list(exp.TOOLS),"fixed_arguments":exp.FIXED_ARGUMENTS,
                  "gold_read":False,"image_errors":[],"config_and_code_sha256":exp.source_hashes(),
                  "preparer_sha256":exp.sha256(Path(exp.__file__)),"config_snapshot_sha256":exp.sha256(version/"spatial_v2.yaml"),
                  "plan_sha256":exp.sha256(version/"plan.json"),"capabilities_sha256":exp.sha256(version/"capabilities.json"),
                  "images_sha256":plan["images_sha256"],"queries_sha256":plan["queries_sha256"],"image_count":1,"query_count":1,
                  "fusion_iou_threshold":config["fusion_iou_threshold"],"spatial_policy":config["spatial_policy"],
                  "observations":[{"image_id":image["image_id"],"image_sha256":image["image_sha256"],"tools":list(exp.TOOLS),"files_sha256":files}]}
        exp.save_json(version/"collection_manifest.json",manifest)
        return version, artifact, image, capabilities, hbb, seg

    def test_build_fuses_real_schema_from_mock_three_tool_observations(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            version, *_=self.mock_collection(root)
            frozen=exp.build(root,"mock")
            self.assertEqual(frozen["status"],"frozen")
            self.assertEqual(frozen["graphs_sha256"],exp.sha256(version/"graphs.jsonl"))
            self.assertEqual(frozen["graph_count"],1)
            graph=exp.read_rows(version/"graphs.jsonl")[0]["TEXT"]
            self.assertEqual(graph["schema_version"],"spatial_v2")
            self.assertEqual(graph["metadata"]["measurement_sources"],list(exp.TOOLS))
            self.assertEqual(len(graph["E"]),1)
            self.assertEqual(graph["E"][0]["attributes"]["area_px2"],200)
            self.assertEqual(graph["E"][0]["attributes"]["axis_status"],"valid")
            with self.assertRaises(FileExistsError):
                exp.build(root,"mock")

    def test_mask_artifact_change_blocks_freeze(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            version, artifact, *_=self.mock_collection(root)
            artifact.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"artifact mismatch"):
                exp.build(root,"mock")
            self.assertFalse((version/"manifest.json").exists())

    def test_segmentation_cannot_drop_hbb_guidance_or_use_different_input(self):
        with tempfile.TemporaryDirectory() as temp:
            _,_,image,capabilities,hbb,seg=self.mock_collection(Path(temp))
            exp.verify_observation(image,"segment_objects",seg,capabilities["segment_objects"],hbb=hbb)
            bad=copy.deepcopy(seg)
            bad["parameters"]["box_prompts"]=[]
            with self.assertRaises(ValueError):
                exp.verify_observation(image,"segment_objects",bad,capabilities["segment_objects"],hbb=hbb)
            bad=copy.deepcopy(seg)
            bad["hbb_guidance"]["image_sha256"]="mismatch"
            with self.assertRaises(ValueError):
                exp.verify_observation(image,"segment_objects",bad,capabilities["segment_objects"],hbb=hbb)

    def test_incomplete_collection_never_builds(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            version,*_=self.mock_collection(root)
            manifest=exp.read_json(version/"collection_manifest.json")
            manifest["status"]="collection_incomplete"
            exp.save_json(version/"collection_manifest.json",manifest)
            with self.assertRaisesRegex(ValueError,"complete fixed three-tool collection"):
                exp.build(root,"mock")
            self.assertFalse((version/"graphs.jsonl").exists())

    def test_gpu_and_version_explicit(self):
        with self.assertRaises(ValueError):
            exp.collect(Path("/unused"),"mock","cpu")
        with self.assertRaises(ValueError):
            exp.version_path(Path("/unused"),"../old")


if __name__ == "__main__":
    unittest.main()
