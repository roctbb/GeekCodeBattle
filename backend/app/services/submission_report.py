"""A per-test report. Hidden tests expose only their verdict, never execution text."""
from ..extensions import db
from ..models import BattleExecution
from .checker_feedback import feedback_payload, submission_test_counts
from .test_visibility import task_tests, is_hidden, public_test


def progress_for(attempt):
    run = db.session.get(BattleExecution, attempt.id)
    return run.progress if run else None


def test_report(submission, match, task):
    if submission.verdict == 'queued':
        return []
    execution = db.session.get(BattleExecution, submission.id)
    tests = task_tests(task)
    immutable = bool((match.task_snapshot or {}).get('config'))
    if execution and execution.snapshot['task']['check_type'] == 'tests':
        from .geekexecutor import feedback_text
        tests = [{'input': feedback_text(t['input']), 'expected': feedback_text(t.get('output', t.get('expected')))}
                 if t.get('is_public', not is_hidden(t)) else {'hidden': True}
                 for t in execution.snapshot['task']['test_config']['tests']]
        immutable = True
    counts = submission_test_counts(submission)
    total = counts['tests_total']
    total = total if type(total) is int and 0 <= total <= 200 else len(tests)
    payload = feedback_payload(submission.checker_comment_raw)
    details = payload.get('details', [])
    aligned = isinstance(details, list) and len(details) == total
    public = {(t['input'], t['expected']) for t in map(public_test, filter(lambda t: not is_hidden(t), task_tests(task)))}
    rows = []
    for i in range(total):
        test = tests[i] if i < len(tests) else {'hidden': True}
        detail = details[i] if aligned and isinstance(details[i], dict) else {}
        passed = next((detail[k] for k in ('ok', 'passed') if type(detail.get(k)) is bool), None)
        if passed is None and submission.verdict == 'accepted':
            passed = True
        visible = immutable and not is_hidden(test) and (str(test.get('input', '')), str(test.get('expected', ''))) in public
        row = {'number': i + 1, 'hidden': not visible, 'passed': passed}
        if detail.get('verdict') == 'skipped': row['verdict'] = 'skipped'
        if visible:
            row.update(public_test(test))
            for dest, keys in {'actual': ('got', 'actual', 'stdout', 'actual_output'), 'error': ('error', 'stderr')}.items():
                value = next((detail[key] for key in keys if isinstance(detail.get(key), str)), None)
                if value is not None:
                    row[dest] = value[:65536]
        rows.append(row)
    return rows
