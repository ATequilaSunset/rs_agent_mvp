"""Summarize new Planner responses and distinguish unavailable rounds from []."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
run = root / 'run_001'


def read(path):
    return json.loads(path.read_text())


def inspect_round(folder):
    audit = read(folder / 'audit.json')
    decision = folder / 'decision'
    record = dict(round=audit['round'], read_only=audit['read_only'],
                  error=audit.get('error'), error_code=audit.get('error_code'),
                  error_stage=audit.get('error_stage'), result='no_response')
    if (decision / 'request.json').is_file():
        request = read(decision / 'request.json')
        record['input_tokens'] = len(request['input_token_ids'][0])
    path = decision / 'response.json'
    if path.is_file():
        generation = read(path)
        record['response'] = str(path.relative_to(root))
        if not generation['complete']:
            record['result'] = 'truncated'
            return record
        try:
            output = json.loads(generation['content'])
        except ValueError:
            record['result'] = 'unparseable'
            return record
        if 'decision' in audit:
            assert output == audit['decision'], folder
        req = output.get('requirements')
        record['result'] = ('empty' if req == [] else 'nonempty'
                            if isinstance(req, list) else 'missing_or_invalid')
        record['requirements'] = req
        record['action'] = output.get('name', output.get('action'))
    return record


inputs = [json.loads(line)['sample_id'] for line in
          (root / 'inputs/inputs.jsonl').read_text().splitlines()]
cases = read(run / 'report.json')['cases']
assert [c['sample_id'] for c in cases] == inputs
summary = []
for case in cases:
    path = run / 'samples' / case['sample_id'] / 'upstream'
    rounds = [inspect_round(folder) for folder in sorted(path.glob('round_*'))]
    assert len(rounds) == case['counters']['main_decision_requests']
    summary.append(dict(sample_id=case['sample_id'], status=case['status'],
                        transition_passed=case['transition_passed'], rounds=rounds))
totals = {}
for label, rows in [('first', [c['rounds'][0] for c in summary]),
                    ('second', [c['rounds'][1] for c in summary if len(c['rounds']) >= 2]),
                    ('all', [r for c in summary for r in c['rounds']])]:
    totals[label] = {key: sum(row['result'] == key for row in rows)
                     for key in ('nonempty', 'empty', 'no_response', 'truncated',
                                 'unparseable', 'missing_or_invalid')}
result = dict(totals=totals, cases=summary, validation=read(run / 'validation.json'))
(root / 'summary.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
print(totals)
