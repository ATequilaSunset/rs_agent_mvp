"""Validate this recorded delivery and freeze its artifacts; no model calls."""
from pathlib import Path
from datetime import datetime, timezone
from html.parser import HTMLParser
import hashlib
import json
import xml.etree.ElementTree as ET

ROOT = Path('/data/lz/pythonProjects/RS_Agent_MVP')
OUT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    temporary.replace(path)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ('href', 'src') and value and not value.startswith(('data:', 'http:', 'https:', '#')):
                self.paths.append(value)


def main():
    checks = []

    def check(name, okay):
        checks.append({'name': name, 'passed': bool(okay)})
        if not okay:
            raise AssertionError(name)

    # Both files are linked by the index; create honest pending records before
    # checking links, then replace each atomically with its completed content.
    save(OUT / 'manifest.json', {'status': 'assembling'})
    save(OUT / 'validation.json', {'status': 'assembling'})
    contract = read(OUT / 'final_contract_check.json')
    projection = read(OUT / 'projection_independent_audit.json')
    independent = read(OUT / 'final_independent_audit.json')
    unit = read(OUT / 'unit_test_run.json')
    check('50_contract_cases', contract['passed'] and contract['passed_samples'] == 50)
    check('76_actual_unit_tests', unit['exit_code'] == 0 and unit['test_count'] == 76)
    check('52_independent_projection_checks', projection['passed'] and projection['test_count'] == 52)
    check('reviewed_projection_revision', sha(ROOT / 'src/rs_agent/query_graph.py') == projection['reviewed_source_sha256'])
    check('all_tested_source_revisions', all(sha(ROOT / r) == h for r, h in unit['code_sha256'].items()))
    check('final_independent_audit', independent['passed'] and not independent['failed_checks'])
    live = []
    for folder in ('live_synthetic_query', 'live_gt_12995'):
        path = OUT / folder
        answer, request = read(path / 'answer.json'), read(path / 'request.json')
        choice = read(path / 'response.json')['choices'][0]
        prepared, generation, trace = read(path / 'prepare.json'), read(path / 'generation.json'), read(path / 'trace.json')
        check(folder + '_real_single_pass', answer['status'] == 'answered' and answer['model_call_count'] == 1 and not answer['replay_only'] and trace['automatic_retries'] == 0)
        check(folder + '_thinking_stop', choice['finish_reason'] == 'stop' and bool(choice['message'].get('reasoning_content', '').strip()))
        check(folder + '_query_TEXT_only', json.loads(request['messages'][1]['content']) == {'query': prepared['query'], 'TEXT': prepared['TEXT_star']})
        check(folder + '_workflow_and_budget', request['extra_body']['chat_template_kwargs']['enable_thinking'] and '<fixed_workflow>' in request['messages'][0]['content'] and generation['input_tokens'] + generation['max_tokens'] <= generation['max_model_len'])
        check(folder + '_no_answer_repair', answer['target_ids'] == answer['raw_target_ids'] and answer['evidence_consistency'] == 'consistent')
        live.append({'sample_id': answer['sample_id'], 'target_ids': answer['target_ids'], 'model_calls': 1, 'thinking_characters': len((path / 'llm_thinking.txt').read_text())})
    summary = read(OUT / 'replay_B50/summary.json')
    check('B50_not_new_inference', summary['sample_count'] == 50 and summary['status_counts'] == {'answered': 50} and summary['replay_only'] and summary['model_call_count'] == 0)
    for path in (OUT / 'replay_B50/samples').iterdir():
        answer = read(path / 'answer.json')
        check(path.name + '_replay', answer['replay_only'] and answer['model_call_count'] == 0 and answer['status'] == 'answered')
    negative = []
    for path in sorted((OUT / 'replay_A_failures/samples').iterdir()):
        answer = read(path / 'answer.json')
        check(path.name + '_conflict_without_repair', answer['status'] == 'answer_conflict' and answer['raw_target_ids'] and answer['target_ids'] is None and answer['objects'] == [] and answer['replay_only'] and answer['model_call_count'] == 0)
        negative.append({'sample_id': answer['sample_id'], 'codes': [f['code'] for f in answer['feedback']], 'raw_target_ids': answer['raw_target_ids'], 'effective_target_ids': None})
    blocked = read(OUT / 'blocked_between/answer.json')
    check('undefined_between_no_call', blocked['status'] == 'unsupported_query' and blocked['model_call_count'] == 0 and not (OUT / 'blocked_between/response.json').exists())
    check('prepare_no_call', read(OUT / 'prepare_demo/answer.json')['status'] == 'ready' and not (OUT / 'prepare_demo/response.json').exists())
    shutdown = read(OUT / 'service/shutdown.json')
    check('owned_service_closed', shutdown['target_pid'] == 2712763 and shutdown['status'] == 'stopped' and shutdown['port_closed'] and shutdown['group_members_after'] == [] and shutdown['gpu_after']['returncode'] == 0)
    link_count = 0
    for page in OUT.rglob('*.html'):
        parser = Links()
        parser.feed(page.read_text())
        check(str(page.relative_to(OUT)) + '_links', all((page.parent / value).is_file() for value in parser.paths))
        link_count += len(parser.paths)
    for figure in OUT.rglob('*.svg'):
        ET.parse(figure)
    check('five_vector_graphs', len(list(OUT.rglob('TEXT_star.svg'))) == 5)
    snapshot = OUT / 'source_code_snapshot'
    source_hashes = {str(p.relative_to(snapshot)): sha(p) for p in sorted(snapshot.rglob('*')) if p.is_file()}
    validation = {'passed': True, 'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'checks': checks, 'check_count': len(checks), 'actual_new_model_calls': 2, 'historical_response_replay_count': 52, 'gold_or_task_files_used_to_prepare_requests': False, 'source_code_sha256': source_hashes, 'local_link_count': link_count}
    save(OUT / 'validation.json', validation)
    manifest = {'schema_version': 1, 'status': 'complete', 'stage': '3: query+TEXT -> TEXT_star -> LLM -> answer/feedback', 'completed_at_utc': datetime.now(timezone.utc).isoformat(), 'geometry_semantics': 'center_v1', 'default_mode': 'workflow (B)', 'thinking': True, 'actual_new_model_calls': 2, 'actual_new_model_runs': live, 'offline_checks': {'contract_cases': 50, 'unit_tests': 76, 'independent_projection_checks': 52, 'saved_B_responses_consistent': 50, 'saved_A_failures_rejected': 2}, 'historical_replay_is_not_new_accuracy_measurement': True, 'negative_replay_feedback': negative, 'validation_passed': True, 'independent_audit': 'final_independent_audit.json', 'source_code_sha256': source_hashes, 'entrypoint': 'python -m rs_agent.downstream_cli prepare|run|replay', 'index': 'index.html', 'scope': ['Observed E only; no task/reference labels/gold used to bind roles or build prompts.', 'All E retained, all class candidates to reference retained; center_v1 geometry derived from observed E with provenance.', 'No direction/top-k answer selection during projection.', 'Post-response checks reject conflicts without repair or retry.', 'Single-reference direction/all/distance queries; undefined/multi-reference between returns unsupported_query.', 'Upstream completeness remains unknown; feedback does not automatically invoke detection.'], 'owned_service_cleanup': 'service/shutdown.json'}
    manifest['artifact_sha256'] = {str(p.relative_to(OUT)): sha(p) for p in sorted(OUT.rglob('*')) if p.is_file() and p != OUT / 'manifest.json'}
    save(OUT / 'manifest.json', manifest)
    assert all(sha(OUT / relative) == digest for relative, digest in manifest['artifact_sha256'].items())
    print(json.dumps({'complete': True, 'checks': len(checks), 'frozen_artifacts': len(manifest['artifact_sha256']), 'actual_new_model_calls': 2, 'index': str(OUT / 'index.html')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
