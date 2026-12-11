"""Deterministic rule retrieval. Reads a frozen KB; never solves scene queries."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def retrieve(query, text=None, kb_dir=HERE):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a nonempty string")
    kb_dir = Path(kb_dir)
    config = json.loads((kb_dir / "retrieval_config.json").read_text(encoding="utf-8"))
    manifest = json.loads((kb_dir / "manifest.json").read_text(encoding="utf-8"))
    data = (kb_dir / "entries.jsonl").read_bytes()
    if hashlib.sha256(data).hexdigest() != manifest["entries_sha256"]:
        raise ValueError("entries.jsonl does not match its manifest")
    if hashlib.sha256((kb_dir / "retrieval_config.json").read_bytes()).hexdigest() != manifest["retrieval_config_sha256"]:
        raise ValueError("Retrieval config does not match its manifest")
    entries = read_jsonl(kb_dir / "entries.jsonl")
    indexed = {entry["id"]: entry for entry in entries}
    normalized = query.casefold()
    scored = []
    for entry in entries:
        matched = sorted({trigger for trigger in entry["triggers"] if trigger.casefold() in normalized})
        if not matched:
            continue
        # Long, specific phrases outrank single-character keywords.
        score = sum(min(len(trigger), config["trigger_length_cap"]) for trigger in matched)
        scored.append((entry, matched, score))
    scored.sort(key=lambda item: (-item[2], item[0]["id"]))
    seeds = scored[:config["seed_top_k"]]
    reasons = {}
    for entry, matched, score in seeds:
        reasons[entry["id"]] = [{"kind": "query_trigger", "matched": matched, "score": score}]
    for entry_id in config["always_include"]:
        reasons.setdefault(entry_id, []).append({"kind": "protocol_baseline"})
    visiting = set()
    ordered = []

    def include(entry_id):
        if entry_id in ordered:
            return
        if entry_id in visiting:
            raise ValueError("Cyclic rule dependencies")
        visiting.add(entry_id)
        for dependency in indexed[entry_id].get("dependencies", []):
            reasons.setdefault(dependency, []).append({"kind": "dependency", "required_by": entry_id})
            include(dependency)
        visiting.remove(entry_id)
        ordered.append(entry_id)

    for entry, _, _ in seeds:
        include(entry["id"])
    for entry_id in config["always_include"]:
        include(entry_id)
    rules = []
    for entry_id in ordered:
        entry = indexed[entry_id]
        rules.append({"id": entry_id, "title": entry["title"], "hit_reasons": reasons[entry_id],
                      "entry": entry})
    context_fields = ("id", "title", "applies_when", "required_evidence", "steps", "exceptions", "if_missing")
    knowledge_context = [{key: indexed[entry_id][key] for key in context_fields} for entry_id in ordered]
    # Scene content is intentionally not examined: no IDs, coordinate ranking or
    # presence/absence filters. Missing evidence must never suppress a rule hit.
    return {
        "query": query, "task_id": manifest["task_id"], "kb_version": manifest["kb_version"],
        "entries_sha256": manifest["entries_sha256"], "retrieval_config_sha256": manifest["retrieval_config_sha256"],
        "seed_top_k": config["seed_top_k"], "seed_ids": [entry["id"] for entry, _, _ in seeds],
        "dependency_expansion": True, "hard_rule_cap": None,
        "text_used_for_ranking": False, "matched_ids": ordered, "rules": rules,
        "knowledge_context": knowledge_context,
        "knowledge_context_characters": len(json.dumps(knowledge_context, ensure_ascii=False, separators=(",", ":"))),
        "serialized_rule_characters": len(json.dumps(rules, ensure_ascii=False, separators=(",", ":"))),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", required=True)
    parser.add_argument("--text", type=Path, help="Optional JSON TEXT; not used by this retrieval version")
    parser.add_argument("--kb-dir", type=Path, default=HERE)
    parser.add_argument("--context-only", action="store_true", help="Emit the rule pack without retrieval/provenance metadata")
    args = parser.parse_args()
    text = json.loads(args.text.read_text(encoding="utf-8")) if args.text else None
    result = retrieve(args.query, text, args.kb_dir)
    print(json.dumps(result["knowledge_context"] if args.context_only else result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
