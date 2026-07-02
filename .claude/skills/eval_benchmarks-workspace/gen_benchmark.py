import json, datetime, os, statistics

ws = '/home/cody/ai/benchmarks/.claude/skills/eval_benchmarks-workspace/iteration-1'
eval_name = 'Gemma-4-12B-it-MTP-GGUF'

with_skill_grading = json.load(open(f'{ws}/eval-Gemma-4-12B/with_skill/grading.json'))
without_skill_grading = json.load(open(f'{ws}/eval-Gemma-4-12B/without_skill/grading.json'))
with_skill_timing = json.load(open(f'{ws}/eval-Gemma-4-12B/with_skill/timing.json'))
without_skill_timing = json.load(open(f'{ws}/eval-Gemma-4-12B/without_skill/timing.json'))


def stats(vals):
    return {
        'mean': statistics.mean(vals),
        'stddev': statistics.stdev(vals) if len(vals) > 1 else 0.0,
        'min': min(vals),
        'max': max(vals),
    }

runs = [
    {
        'eval_id': 1,
        'eval_name': eval_name,
        'configuration': 'with_skill',
        'run_number': 1,
        'result': {
            'pass_rate': with_skill_grading['summary']['pass_rate'],
            'passed': with_skill_grading['summary']['passed'],
            'failed': with_skill_grading['summary']['failed'],
            'total': with_skill_grading['summary']['total'],
            'time_seconds': with_skill_timing['total_duration_seconds'],
            'tokens': with_skill_timing['total_tokens'],
            'tool_calls': 3,
            'errors': 0,
        },
        'expectations': with_skill_grading['expectations'],
    },
    {
        'eval_id': 1,
        'eval_name': eval_name,
        'configuration': 'without_skill',
        'run_number': 1,
        'result': {
            'pass_rate': without_skill_grading['summary']['pass_rate'],
            'passed': without_skill_grading['summary']['passed'],
            'failed': without_skill_grading['summary']['failed'],
            'total': without_skill_grading['summary']['total'],
            'time_seconds': without_skill_timing['total_duration_seconds'],
            'tokens': without_skill_timing['total_tokens'],
            'tool_calls': 14,
            'errors': 0,
        },
        'expectations': without_skill_grading['expectations'],
    },
]

w_vals = [r['result'] for r in runs if r['configuration'] == 'with_skill']
wo_vals = [r['result'] for r in runs if r['configuration'] == 'without_skill']

summary = {
    'with_skill': {
        'pass_rate': stats([v['pass_rate'] for v in w_vals]),
        'time_seconds': stats([v['time_seconds'] for v in w_vals]),
        'tokens': stats([v['tokens'] for v in w_vals]),
    },
    'without_skill': {
        'pass_rate': stats([v['pass_rate'] for v in wo_vals]),
        'time_seconds': stats([v['time_seconds'] for v in wo_vals]),
        'tokens': stats([v['tokens'] for v in wo_vals]),
    },
    'delta': {
        'pass_rate': f"{w_vals[0]['pass_rate'] - wo_vals[0]['pass_rate']:+.2f}",
        'time_seconds': f"{w_vals[0]['time_seconds'] - wo_vals[0]['time_seconds']:+.1f}",
        'tokens': f"{w_vals[0]['tokens'] - wo_vals[0]['tokens']:+.0f}",
    },
}

benchmark = {
    'metadata': {
        'skill_name': 'eval_benchmarks',
        'skill_path': '/home/cody/ai/benchmarks/.claude/skills/eval_benchmarks',
        'timestamp': datetime.datetime.now().isoformat() + 'Z',
        'evals_run': [1],
        'runs_per_configuration': 1,
    },
    'runs': runs,
    'run_summary': summary,
    'notes': [
        'Both configurations produced complete reports with all sections, so pass_rate is tied at 100%.',
        'With-skill run was much faster and used fewer tokens because it used the bundled generate_report.py script.',
        'The with-skill output closely matches the existing project Markdown style and structure.',
    ],
}

open(f'{ws}/benchmark.json', 'w').write(json.dumps(benchmark, indent=2))
print('wrote', f'{ws}/benchmark.json')
