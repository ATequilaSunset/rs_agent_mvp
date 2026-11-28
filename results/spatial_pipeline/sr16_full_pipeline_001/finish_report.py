"""Combine initial context failure and the real downstream run; preserve both."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


report = read(BASE / "initial_context8192_report.json")
downstream = BASE / "downstream_context16k"
answer = read(downstream / "answer.json")
request = read(downstream / "request.json")
generation = read(downstream / "generation.json")
payload = read(BASE / "current_framework/downstream_input.json")
actual_payload = json.loads(request["messages"][1]["content"])
assert actual_payload == {"query": payload["query"], "TEXT": payload["TEXT"]}
initial_context = read(BASE / "current_framework/downstream/context_audit.json")
actual_context = read(downstream / "context_audit.json")
assert actual_context["fits_context"] and not actual_context["truncated"]
assert answer["model_called"] and answer["model_call_count"] == 1
report.update(initial_downstream_attempt={"status": "context_error", "model_call_count": 0, "context_audit": initial_context},
              downstream_model_calls=answer["model_call_count"], downstream_status=answer["status"],
              model_finish_reason=generation["finish_reason"], model_raw_answer=answer.get("raw_answer"),
              model_final_text=(downstream / "llm_final_answer.txt").read_text(),
              accepted_target_ids=answer["target_ids"], accepted_objects=answer["objects"], feedback=answer["feedback"],
              actual_downstream_context_audit=actual_context,
              successful_end_to_end_answer=answer["status"] == "answered",
              runtime_context_enlarged=True, full_graph_and_original_question_sent=True,
              detection_was_not_repeated=True, answer_prompt_and_decoder_unchanged=True,
              temporary_planner_service_stopped=False)
report["paths"] = {"original_pipeline": str(BASE / "current_framework"),
                   "actual_downstream": str(downstream), "detection_visualization": str(BASE / "detections.png")}
(BASE / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
print(json.dumps({key: report[key] for key in ("category_counts", "downstream_model_calls", "downstream_status", "model_raw_answer", "accepted_target_ids", "feedback")}, ensure_ascii=False, indent=2))
