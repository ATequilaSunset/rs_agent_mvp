"""CPU checks for local Qwen4 transport and ownership across the graph boundary."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image
import torch

from rs_agent.downstream import DownstreamConfig, run_query
from rs_agent.downstream_cli import main as downstream_main
from rs_agent.qwen4_downstream import MODEL, PREFILL_CHUNK, Qwen4TextClient, split_completion
from rs_agent.spatial_graph import build_spatial_graph, spatial_nodes
from rs_agent.trace import sha256
from scripts.run_spatial_end_to_end import main


END_THINK, EOS = 256, 257
ANSWER = json.dumps({"answer_type": "objects", "answer": ["o001"], "reason": "Detected aircraft",
                     "evidence": [{"kind": "node", "object_id": "o001", "attribute": "category",
                                   "value": "airplane"}]})


class Tokenizer:
    def apply_chat_template(self, messages, **kwargs):
        self.messages = messages
        self.options = kwargs
        return [1, 2] if kwargs["enable_thinking"] else [1, 2, END_THINK]

    def tokenize_segment(self, tag, allow_special):
        assert tag == "</think>" and allow_special
        return [END_THINK]

    def decode(self, ids):
        return bytes(ids).decode()


def observation():
    return {"tool": "hbb_detect", "status": "ok", "image_size": {"width": 100, "height": 80},
            "detections": [{"source_id": "h1", "category": "airplane",
                            "bbox": [10, 10, 30, 30], "confidence": .95}]}


def graph():
    return build_spatial_graph(spatial_nodes([observation()]), measurement_sources=["hbb_detect"],
                               image_size=observation()["image_size"])


class Backend:
    def __init__(self):
        self.usage = {"backend_generation_requests": 0, "input_tokens": 0, "output_tokens": 0}
        self.torch = torch
        self.processor = SimpleNamespace(tokenizer=Tokenizer())
        self.model = SimpleNamespace(device=torch.device("cpu"), generation_config=SimpleNamespace(eos_token_id=[EOS]),
                                     generate=Mock(side_effect=self.complete))
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    def generate(self, system, prompt, image, output, **kwargs):
        self.usage["backend_generation_requests"] += 1
        done = bool(json.loads(prompt)["extraction_results"]["objects"])
        step = {"requirements": [{"category": "airplane", "attributes": ["bbox"]}],
                "reason": "fixture", "action": "finish" if done else "call_tool",
                "evidence_sufficient": done}
        if not done:
            step.update(name="hbb_detect", arguments={"categories": ["airplane"]})
        return step

    def complete(self, *, input_ids, attention_mask, generation_config, logits_to_keep):
        assert not self.closed
        prefix = [] if input_ids[0, -1] == END_THINK else [*b'{"answer":null}', END_THINK]
        return torch.tensor([[*input_ids[0].tolist(), *prefix, *ANSWER.encode(), EOS]])


class SharedInferenceTests(unittest.TestCase):
    def test_borrowed_instance_lives_through_validated_graph_and_closes_once(self):
        for mode in ("live", "only", "invalid"):
            with self.subTest(mode=mode), TemporaryDirectory() as root, patch.dict(os.environ):
                folder = Path(root)
                image = folder / "original.png"
                Image.new("RGB", (100, 80)).save(image)
                source = folder / "inputs.jsonl"
                source.write_text(json.dumps({"sample_id": "test", "image": image.name,
                                              "question": "Detect the plane"}))
                out = folder / "out"
                backend = Backend()
                tools = Mock()
                tools.capabilities.return_value = {"hbb_detect": {"open_vocabulary": True}}
                tools.call.return_value = {**observation(), "image_sha256": sha256(image)}
                args = ["--input-jsonl", str(source), "--sample-id", "test", "--output-dir", str(out)]
                if mode == "only":
                    args.append("--upstream-only")
                check = (patch("rs_agent.upstream_cli.validate_upstream_run", return_value={"passed": False})
                         if mode == "invalid" else nullcontext())
                with patch("rs_agent.vlm_backend.Qwen4Backend", return_value=backend) as load, \
                        patch("rs_agent.upstream_cli.tool_registry", return_value=nullcontext(tools)), \
                        patch("rs_agent.downstream._default_client", side_effect=AssertionError("API")), check:
                    self.assertEqual(main(args), int(mode == "invalid"))
                load.assert_called_once()
                self.assertTrue(backend.closed)
                self.assertEqual(backend.usage["backend_generation_requests"], 2)
                report = json.loads((out / "report.json").read_text())
                self.assertEqual(report["downstream_model_calls"], int(mode == "live"))
                if mode != "live":
                    backend.model.generate.assert_not_called()
                    self.assertFalse((out / "downstream").exists())
                    continue
                backend.model.generate.assert_called_once()
                self.assertEqual(report["answer"]["target_ids"], ["o001"])
                request = json.loads((out / "downstream/request.json").read_text())
                self.assertEqual(request["model"], MODEL)
                payload = json.loads(request["messages"][1]["content"])
                self.assertEqual(set(payload), {"query", "TEXT"})
                self.assertEqual(payload["TEXT"], json.loads(
                    (out / "acquisition/samples/test/transition/graph.json").read_text()))
                self.assertEqual((out / "downstream/llm_final_answer.txt").read_text(), ANSWER)
                self.assertEqual(backend.processor.tokenizer.options["reasoning_effort"], "high")
                self.assertEqual(json.loads((out / "downstream/context_audit.json").read_text())["max_model_len"], 40960)

    def test_no_thinking_and_exact_context_boundary(self):
        backend = Backend()
        client = Qwen4TextClient(backend, 4099)
        result = run_query("plane", graph(), DownstreamConfig(thinking=False, max_model_len=4098), client=client)
        self.assertEqual(result["status"], "context_error")
        backend.model.generate.assert_not_called()
        result = run_query("plane", graph(), DownstreamConfig(thinking=False, max_model_len=4099), client=client)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(backend.processor.tokenizer.options["reasoning_effort"], "off")
        self.assertIsNone(result["response"]["choices"][0]["message"]["reasoning_content"])
        self.assertEqual(result["response"]["usage"]["prompt_tokens"], 3)

    def test_standalone_batch_loads_once_and_chunking_does_not_leak(self):
        backend = Backend()
        long_prompt = [1] * (PREFILL_CHUNK + 1)
        short_prompt = [1, 2]
        backend.processor.tokenizer.apply_chat_template = Mock(
            side_effect=[long_prompt, long_prompt, short_prompt, short_prompt])
        with TemporaryDirectory() as root, patch.dict(os.environ), \
                patch("rs_agent.vlm_backend.Qwen4Backend", return_value=backend) as load:
            source, out = Path(root) / "records.jsonl", Path(root) / "answers"
            source.write_text("".join(json.dumps({"sample_id": sid, "query": "plane", "TEXT": graph()}) + "\n"
                                      for sid in ("long", "short")))
            self.assertEqual(downstream_main(["run", "--input", str(source), "--output-dir", str(out)]), 0)
            self.assertEqual(json.loads((out / "summary.json").read_text())["status_counts"], {"answered": 2})
        load.assert_called_once()
        self.assertTrue(backend.closed)
        first, second = backend.model.generate.call_args_list
        self.assertEqual(first.kwargs["input_ids"].shape[-1], len(long_prompt))
        self.assertEqual(first.kwargs["generation_config"].prefill_chunk_size, PREFILL_CHUNK)
        self.assertIsNone(getattr(second.kwargs["generation_config"], "prefill_chunk_size", None))
        self.assertFalse(hasattr(backend.model.generation_config, "prefill_chunk_size"))

    def test_legacy_axis_response_is_replay_only(self):
        backend = Backend()
        legacy = json.dumps({"relation": "parallel", "value": None, "object_ids": [],
                             "angle_difference_deg": None, "reason": "missing axes"})
        backend.model.generate.side_effect = None
        backend.model.generate.return_value = torch.tensor([[1, 2, END_THINK, *legacy.encode(), EOS]])
        result = run_query("parallel?", graph(), client=Qwen4TextClient(backend, 40960))
        self.assertEqual(result["status"], "invalid_response")
        self.assertEqual(result["feedback"][-1]["code"], "obsolete_answer_format")
        replay = run_query("parallel?", graph(), replay=True, response=result["response"])
        self.assertEqual(replay["status"], "needs_evidence")
        self.assertEqual(replay["model_call_count"], 0)

    def test_incomplete_thinking_or_truncated_answer_cannot_be_used(self):
        for ending in ([], [EOS]):
            content, _, finish = split_completion(Tokenizer(), [*ANSWER.encode(), *ending], True, [EOS])
            self.assertIsNone(content)
            self.assertNotEqual(finish, "stop")
        backend = Backend()
        backend.model.generate.side_effect = None
        backend.model.generate.return_value = torch.tensor([[1, 2, END_THINK, *ANSWER.encode()]])
        result = run_query("plane", graph(), client=Qwen4TextClient(backend, 40960))
        self.assertEqual(result["status"], "invalid_response")
        self.assertIsNone(result["target_ids"])
        self.assertEqual(result["finish_reason"], "length")
