import copy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from rs_agent.downstream import (DownstreamConfig, build_request, check_answer,
                                  decode_response, execute_record, extract_input,
                                  prepare_query, prepare_query_graph, run_query)
from rs_agent.downstream_cli import main as cli_main


QUERY = "找到那个篮球场右侧最近的一辆车。"


def text():
    return {"E": [
        {"id": "ref", "category": "篮球场", "bbox": [100, 100, 120, 120]},
        {"id": "near", "category": "车", "bbox": [140, 100, 160, 120]},
        {"id": "far", "category": "vehicle", "bbox": [200, 100, 220, 120]},
        {"id": "left", "category": "汽车", "bbox": [40, 100, 60, 120]},
    ], "V": []}


def response(content='{"target_ids":["near"]}', finish="stop"):
    return {"id": "mock-response", "choices": [{"finish_reason": finish,
             "message": {"role": "assistant", "content": content,
                         "reasoning_content": "Synthetic test reasoning."}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20}}


def fake_client(result=None, error=None):
    create = mock.Mock(side_effect=error) if error else mock.Mock(return_value=result or response())
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
                           max_retries=0), create


class DownstreamPreparationTests(unittest.TestCase):
    def test_prepare_without_service_derives_all_candidates_and_keeps_all_nodes(self):
        original = text()
        with mock.patch("rs_agent.downstream._default_client", side_effect=AssertionError("network")) as client:
            result = prepare_query(QUERY, original)
        client.assert_not_called()
        self.assertEqual(result["status"], "ready")
        self.assertFalse(result["model_called"])
        self.assertEqual(result["prepared"]["bindings"]["candidate_ids"], ["near", "far", "left"])
        self.assertEqual(len(result["prepared"]["TEXT_star"]["E"]), 4)
        self.assertEqual(original, text())
        self.assertIn(["left", "left", "ref"], result["prepared"]["TEXT_star"]["V"])

    def test_missing_reference_blocks_before_model_request(self):
        incomplete = text()
        incomplete["E"] = incomplete["E"][1:]
        client, create = fake_client()
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "out"
            result = run_query(QUERY, incomplete, client=client, output_dir=folder)
            self.assertEqual(result["status"], "needs_evidence")
            self.assertIsNone(result["target_ids"])
            self.assertFalse((folder / "request.json").exists())
            self.assertTrue((folder / "feedback.json").exists())
        create.assert_not_called()

    def test_contradictory_input_edge_never_gets_answer(self):
        contradictory = text()
        contradictory["V"] = [["near", "left", "ref"]]
        client, create = fake_client()
        result = run_query(QUERY, contradictory, client=client)
        self.assertEqual(result["status"], "invalid_input")
        self.assertIsNone(result["target_ids"])
        create.assert_not_called()

    def test_default_workflow_request_has_thinking_and_no_json_constraint(self):
        prepared = prepare_query_graph(QUERY, text())
        request = build_request(prepared, None)
        self.assertIn("<fixed_workflow>", request["messages"][0]["content"])
        self.assertEqual(request["seed"], 42)
        self.assertEqual(request["max_tokens"], 4096)
        self.assertEqual(request["extra_body"]["chat_template_kwargs"], {"enable_thinking": True})
        self.assertNotIn("response_format", request)
        payload = json.loads(request["messages"][1]["content"])
        self.assertEqual(set(payload), {"query", "TEXT"})
        self.assertEqual(payload["TEXT"], prepared["TEXT_star"])
        self.assertNotIn("bindings", payload)

    def test_baseline_and_knowledge_modes_only_change_system_rules(self):
        prepared = prepare_query_graph(QUERY, text())
        baseline = build_request(prepared, {"mode": "baseline"})
        self.assertNotIn("<fixed_workflow>", baseline["messages"][0]["content"])
        retrieval = {"kb_version": "test-center", "matched_ids": ["rule-1"],
                     "knowledge_context": [{"id": "rule-1", "steps": ["Compare centers"]}]}
        with mock.patch("rs_agent.downstream._retrieve_knowledge", return_value=(retrieval, {"kb_version": "test-center"})):
            knowledge = build_request(prepared, {"mode": "knowledge"})
        self.assertIn("<retrieved_task_rules", knowledge["messages"][0]["content"])
        self.assertEqual(knowledge["messages"][1], baseline["messages"][1])

    def test_legacy_system_and_labels_cannot_enter_new_request(self):
        source = text()
        source["E"][1]["gold_label"] = "SECRET_GOLD"
        legacy = {"id": "legacy-one", "answer": "SECRET_ANSWER",
                  "messages": [{"role": "system", "content": "SECRET_OLD_SYSTEM"},
                               {"role": "user", "content": json.dumps({"query": QUERY, "TEXT": source,
                                                                         "answer": "SECRET_USER_LABEL"})}]}
        result = execute_record(legacy, "prepare")
        encoded = json.dumps(result["request"])
        for forbidden in ["SECRET_GOLD", "SECRET_ANSWER", "SECRET_OLD_SYSTEM", "SECRET_USER_LABEL"]:
            self.assertNotIn(forbidden, encoded)
        self.assertEqual(result["sample_id"], "legacy-one")
        self.assertEqual(result["prepared"]["audit"]["omitted_node_fields"], {"near": ["gold_label"]})


class DownstreamDecodeTests(unittest.TestCase):
    def setUp(self):
        self.prepared = prepare_query_graph(QUERY, text())

    def test_consistent_answer_only_claims_text_local_consistency(self):
        result = decode_response(response(), self.prepared)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["target_ids"], ["near"])
        self.assertEqual(result["objects"][0]["bbox"], [140, 100, 160, 120])
        self.assertEqual(result["evidence_consistency"], "consistent")
        self.assertFalse(result["observation_coverage_certified"])

    def test_nonstop_never_leaves_effective_ids_even_when_json_is_valid(self):
        for finish in ["length", None, "content_filter"]:
            with self.subTest(finish=finish), mock.patch("rs_agent.downstream.check_answer") as check:
                result = decode_response(response(finish=finish), self.prepared)
            self.assertIsNone(result["target_ids"])
            self.assertEqual(result["raw_target_ids"], ["near"])
            self.assertEqual(result["objects"], [])
            check.assert_not_called()

    def test_strict_format_and_candidate_whitelist_have_no_repairs(self):
        contents = ['```json\n{"target_ids":["near"]}\n```',
                    'Here is {"target_ids":["near"]}',
                    '{"target_ids":["near"],"extra":true}',
                    '{"target_ids":["near"],"target_ids":["far"]}',
                    '{"target_ids":["near","near"]}',
                    '{"target_ids":["missing"]}', '{"target_ids":["ref"]}',
                    '{"target_ids":[true]}', '{"target_ids":NaN}', '[]']
        for content in contents:
            with self.subTest(content=content), mock.patch("rs_agent.downstream.check_answer") as check:
                result = decode_response(response(content), self.prepared)
            self.assertEqual(result["status"], "invalid_response")
            self.assertIsNone(result["target_ids"])
            self.assertEqual(result["objects"], [])
            check.assert_not_called()

    def test_null_is_explicit_abstention_not_an_empty_guess(self):
        with mock.patch("rs_agent.downstream.check_answer") as check:
            result = decode_response(response('{"target_ids":null}'), self.prepared)
        self.assertEqual(result["status"], "abstained")
        self.assertIsNone(result["target_ids"])
        check.assert_not_called()
        empty = decode_response(response('{"target_ids":[]}'), self.prepared)
        self.assertEqual(empty["status"], "answer_conflict")
        self.assertEqual(empty["raw_target_ids"], [])

    def test_evidence_conflict_preserves_raw_answer_and_never_repairs(self):
        result = decode_response(response('{"target_ids":["far"]}'), self.prepared)
        self.assertEqual(result["status"], "answer_conflict")
        self.assertEqual(result["raw_target_ids"], ["far"])
        self.assertIsNone(result["target_ids"])
        self.assertEqual(result["objects"], [])
        self.assertIn("selection_rank_conflict", [f["code"] for f in result["feedback"]])

    def test_unready_preparation_cannot_validate_a_plausible_response(self):
        result = decode_response(response(), {"status": "needs_evidence", "feedback": []})
        self.assertEqual(result["status"], "needs_evidence")
        self.assertIsNone(result["target_ids"])


class DownstreamLifecycleTests(unittest.TestCase):
    def setUp(self):
        counter = mock.patch("rs_agent.downstream._count_input_tokens", return_value=100)
        self.token_counter = counter.start()
        self.addCleanup(counter.stop)

    def test_single_live_call_archives_actual_response_and_trace(self):
        client, create = fake_client()
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "result"
            result = run_query(QUERY, text(), client=client, output_dir=folder, sample_id="one")
            self.assertEqual(result["status"], "answered")
            self.assertTrue(result["model_called"])
            self.assertEqual(result["model_call_count"], 1)
            self.assertEqual(create.call_count, 1)
            for filename in ["raw_input.json", "prepare.json", "request.json", "response.json",
                             "llm_thinking.txt", "llm_final_answer.txt", "answer.json", "feedback.json", "trace.json",
                             "TEXT_star.json", "bindings.json", "projection_audit.json", "generation.json"]:
                self.assertTrue((folder / filename).is_file(), filename)
            self.assertEqual((folder / "llm_thinking.txt").read_text(), "Synthetic test reasoning.")
            self.assertFalse(json.loads((folder / "trace.json").read_text())["replay_only"])

    def test_api_failure_is_one_attempt_and_does_not_fabricate_targets(self):
        client, create = fake_client(error=RuntimeError("synthetic service failure"))
        result = run_query(QUERY, text(), client=client)
        self.assertEqual(result["status"], "api_error")
        self.assertIsNone(result["target_ids"])
        self.assertEqual(result["objects"], [])
        self.assertEqual(create.call_count, 1)

    def test_context_overflow_blocks_without_truncation_or_client_call(self):
        self.token_counter.return_value = 40900
        client, create = fake_client()
        with tempfile.TemporaryDirectory() as root:
            result = run_query(QUERY, text(), client=client, output_dir=Path(root))
            generation = json.loads((Path(root) / "generation.json").read_text())
            request = json.loads((Path(root) / "request.json").read_text())
            self.assertEqual(result["status"], "context_error")
            self.assertEqual(generation["input_tokens"], 40900)
            self.assertIsNone(generation["usage"])
            self.assertFalse(result["model_called"])
            self.assertEqual(len(json.loads(request["messages"][1]["content"])["TEXT"]["E"]), 4)
        create.assert_not_called()

    def test_injected_retry_policy_rejected_before_claiming_model_call(self):
        client, create = fake_client()
        client.max_retries = 2
        result = run_query(QUERY, text(), client=client)
        self.assertEqual(result["status"], "configuration_error")
        self.assertEqual(result["model_call_count"], 0)
        create.assert_not_called()

    def test_nonfinite_python_input_still_produces_structured_failure_artifacts(self):
        bad = text()
        bad["E"][1]["bbox"][0] = float("nan")
        client, create = fake_client()
        with tempfile.TemporaryDirectory() as root:
            result = run_query(QUERY, bad, client=client, output_dir=Path(root))
            self.assertEqual(result["status"], "invalid_input")
            self.assertTrue((Path(root) / "trace.json").is_file())
            self.assertTrue((Path(root) / "feedback.json").is_file())
            self.assertEqual(json.loads((Path(root) / "raw_input.json").read_text())["encoding"], "python_repr")
        create.assert_not_called()

    def test_replay_is_labelled_and_never_constructs_or_calls_a_client(self):
        client, create = fake_client(error=AssertionError("must not call"))
        with mock.patch("rs_agent.downstream._default_client", side_effect=AssertionError("network")) as default:
            result = run_query(QUERY, text(), response=response(), replay=True, client=client)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["execution_mode"], "replay")
        self.assertTrue(result["replay_only"])
        self.assertFalse(result["model_called"])
        self.assertEqual(result["model_call_count"], 0)
        create.assert_not_called()
        default.assert_not_called()

    def test_supplied_response_cannot_masquerade_as_live_inference(self):
        with self.assertRaises(ValueError):
            run_query(QUERY, text(), response=response())

    def test_nonempty_output_refuses_before_model_call_and_preserves_files(self):
        client, create = fake_client()
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            (folder / "sentinel").write_text("keep")
            with self.assertRaises(FileExistsError):
                run_query(QUERY, text(), client=client, output_dir=folder)
            self.assertEqual((folder / "sentinel").read_text(), "keep")
        create.assert_not_called()

    def test_configuration_secret_is_redacted(self):
        with tempfile.TemporaryDirectory() as root:
            prepare_query(QUERY, text(), {"api_key": "synthetic-secret"}, output_dir=Path(root))
            config = (Path(root) / "config.json").read_text()
            self.assertNotIn("synthetic-secret", config)
            self.assertIn("REDACTED", config)


class DownstreamCLITests(unittest.TestCase):
    def test_batch_prepare_handles_plain_and_legacy_without_network(self):
        records = [{"sample_id": "plain", "query": QUERY, "TEXT": text(), "answer": "ignored"},
                   {"id": "../legacy", "messages": [{"role": "system", "content": "ignored system"},
                    {"role": "user", "content": json.dumps({"query": QUERY, "TEXT": text()})}]}]
        with tempfile.TemporaryDirectory() as root:
            source = Path(root) / "input.jsonl"
            source.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records))
            output = Path(root) / "out"
            with mock.patch("rs_agent.downstream._default_client", side_effect=AssertionError("network")) as client, mock.patch("sys.stdout", new_callable=io.StringIO):
                code = cli_main(["prepare", "--input", str(source), "--output-dir", str(output)])
            self.assertEqual(code, 0)
            client.assert_not_called()
            answers = [json.loads(line) for line in (output / "answers.jsonl").read_text().splitlines()]
            self.assertEqual([a["status"] for a in answers], ["ready", "ready"])
            self.assertEqual(len(list((output / "samples").iterdir())), 2)
            self.assertFalse((Path(root) / "legacy").exists())

    def test_single_replay_cli_saves_mode_and_zero_real_calls(self):
        with tempfile.TemporaryDirectory() as root:
            source, saved, out = Path(root) / "input.json", Path(root) / "response.json", Path(root) / "out"
            source.write_text(json.dumps({"query": QUERY, "TEXT": text()}))
            saved.write_text(json.dumps(response()))
            with mock.patch("rs_agent.downstream._default_client", side_effect=AssertionError("network")), mock.patch("sys.stdout", new_callable=io.StringIO):
                code = cli_main(["replay", "--input", str(source), "--response", str(saved), "--output-dir", str(out)])
            self.assertEqual(code, 0)
            summary = json.loads((out / "summary.json").read_text())
            self.assertTrue(summary["replay_only"])
            self.assertEqual(summary["model_call_count"], 0)

    def test_invalid_legacy_record_reports_failure_without_inference(self):
        legacy = {"id": "bad", "messages": [{"role": "user", "content": "not JSON"}]}
        client, create = fake_client()
        result = execute_record(legacy, "live", client=client)
        self.assertEqual(result["status"], "invalid_input")
        self.assertIsNone(result["target_ids"])
        create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
