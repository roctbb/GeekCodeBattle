"""Check generated files, compile starters/references, run 168 cases, smoke real import."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import ZipFile

from build import ROOT, LEVELS, MODULES, bundle, dump, make_pack


def compile_cpp(source, target, compiler, starter=False):
    flags = ['-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror']
    if starter:
        flags.append('-Wno-unused-parameter')
    result = subprocess.run([compiler, *flags, str(source), '-o', str(target)],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, f'{source}: compilation failed\n{result.stderr}'


def run_reference(row, command):
    times = []
    for i, case in enumerate(row['config']['tests'], 1):
        started = time.perf_counter()
        result = subprocess.run(command, input=case['input'], capture_output=True, text=True, timeout=3)
        times.append(time.perf_counter()-started)
        assert result.returncode == 0, (row['title'], i, result.stderr[:1000])
        assert result.stdout == case['expected'], (row['title'], i, 'expected', case['expected'][:300], 'actual', result.stdout[:300])
    return dict(task=row['config']['pack_task_id'], tests=len(times),
                max_seconds=round(max(times), 4), total_seconds=round(sum(times), 4))


def verify_files(grade, module):
    folder = ROOT/module.SLUG
    expected = make_pack(grade, module)
    saved = json.loads((folder/'all.json').read_text())
    assert saved == expected, f'{module.SLUG}: run build.py'
    assert len(saved['tasks']) == (12 if grade == 10 else 9)
    assert [sum(t['difficulty'] == level for t in saved['tasks']) for level in LEVELS] == ([4]*3 if grade == 10 else [3]*3)
    for level in LEVELS:
        assert json.loads((folder/f'{level}.json').read_text())['tasks'] == [t for t in saved['tasks'] if t['difficulty'] == level]
    for path in [folder/'all.json']+[folder/f'{level}.json' for level in LEVELS]:
        assert path.stat().st_size < 4*1024*1024
    for spec, row in zip(module.SPECS, saved['tasks']):
        key = spec['key']; extension = 'py' if grade == 10 else 'cpp'
        tests = row['config']['tests']
        assert len(tests) == 8 and sum(not t.get('hidden') for t in tests) == 6
        assert len({t['input'] for t in tests}) == 8
        assert all(set(t) <= {'input', 'expected', 'hidden'} for t in tests)
        assert all(isinstance(t['input'], str) and isinstance(t['expected'], str) for t in tests)
        assert json.loads((folder/'tests'/f'{key}.json').read_text()) == tests
        assert json.loads((folder/'public_tests'/f'{key}.json').read_text()) == [t for t in tests if not t.get('hidden')]
        assert (folder/'starters'/f'{key}.{extension}').read_text() == spec['starter']
        assert (folder/'solutions'/f'{key}.{extension}').read_text() == spec['solution']
        assert (folder/'statements'/f'{key}.md').read_text() == '# '+spec['title']+'\n\n'+row['statement_md']
        assert row['starter_code'] == {spec['language']:spec['starter']} and 'TODO' in spec['starter']
        assert '## Шаблон решения' not in row['statement_md']
        assert row['languages'] == ['python' if grade == 10 else 'cpp']
    with ZipFile(folder/'student.zip') as archive:
        names = archive.namelist()
        assert all(n == 'README.txt' or n.startswith(('statements/', 'starters/', 'public_tests/')) for n in names)
        assert len(names) == 3*len(saved['tasks'])+1
        for name in names:
            if name.startswith('public_tests/'):
                tests = json.loads(archive.read(name))
                assert len(tests) == 6 and all(not t.get('hidden') for t in tests)
    return saved


def verify_regression_cases(packages):
    """The small saved suite must still reject common conceptual mistakes."""
    rows = {grade: {s['key']: row for s, row in zip(module.SPECS, packages[grade]['tasks'])} for grade, module in MODULES}
    case = lambda grade, key: rows[grade][key]['config']['tests']
    assert any('.5\n' in c['expected'] for c in case(10, '03_median'))
    assert any(c['expected'] == c['input'].strip()+'0\n' for c in case(10, '04_checksum'))
    assert any(c['input'].strip().endswith('?') for c in case(10, '08_erasure'))
    assert any(c['input'].strip().startswith('?') for c in case(10, '08_erasure'))
    assert {'INVALID\n', 'AMBIGUOUS\n', '00\n'} <= {c['expected'] for c in case(10, '12_rescue')}
    # Exact block matches must not discard other candidates at distance one.
    assert case(10, '12_rescue')[6]['expected'] == 'AMBIGUOUS\n'
    assert any(int(c['expected']) > 2**31-1 for c in case(8, '06_bridge'))
    assert any(int(c['expected']) > 2**31-1 for c in case(8, '08_shipments'))
    assert any(c['input'] == '\n' and c['expected'] == '1\n0:\n' for c in case(8, '09_quotes'))
    assert any(int(c['expected']) != (int(c['input'].split()[0])+int(c['input'].split()[1])-1)//int(c['input'].split()[1])
               for c in case(8, '03_antenna'))
    # A fixture with several commands inside the radius but a unique closest one.
    assert any(c['input'].startswith('3 4 2\n') and c['expected'] == 'C0\n' for c in case(10, '06_commands'))
    return dict(checks=11, description='Границы, неоднозначность, веса, ведущие нули, переполнение и пустые поля')


def verify_import(packages, directory):
    """Use the real teacher API, then start cooperative games on disposable SQLite."""
    sys.path.insert(0, str(ROOT.parents[1]/'backend'))
    from app import create_app
    from app.extensions import db
    from app.models import Task, TaskPackage
    app = create_app(dict(TESTING=True, DEBUG=False, SECRET_KEY='pack-validation-only', JWT_SECRET='pack-validation-only',
                          SQLALCHEMY_DATABASE_URI='sqlite:///'+str(directory/'import.db'), AUTO_CREATE_DB=True,
                          ENABLE_DEV_LOGIN=True, ENABLE_GEEKCLASS_LOGIN=False, CELERY_ENABLED=False,
                          SOCKETIO_MESSAGE_QUEUE='', REDIS_URL='redis://127.0.0.1:1/0', GEEKEXECUTOR_URL='',
                          GUARD_URL='', ROUND_TIMEOUT_BACKGROUND_ENABLED=False, SESSION_COOKIE_SECURE=False,
                          PROXY_FIX_ENABLED=False))
    teacher = app.test_client()
    result = teacher.post('/api/v1/auth/dev-login', json=dict(external_id='pack-validation-teacher', name='Teacher', role='teacher'))
    assert result.status_code == 200
    imported = []
    for grade, module in MODULES:
        payload = packages[grade]
        response = teacher.post('/api/v1/task-packages/import', data=dump(payload), content_type='application/json')
        assert response.status_code == 201 and not response.json['errors'], response.json
        assert len(response.json['created_ids']) == len(payload['tasks'])
        package_id = response.json['package']['id']
        exported = teacher.get(f'/api/v1/task-packages/{package_id}/export')
        assert exported.status_code == 200
        saved = {t['config']['pack_task_id']: t for t in exported.json['tasks']}
        for row in payload['tasks']:
            same = saved[row['config']['pack_task_id']]
            assert all(same[k] == row[k] for k in ('title', 'statement_md', 'difficulty', 'languages', 'check_type', 'starter_code'))
            assert {k: v for k, v in same['config'].items() if k != '_package'} == row['config']
            assert same['config']['_package'] == {k: payload[k] for k in ('name', 'description', 'version', 'languages')}
        battle_response = teacher.post('/api/v1/battles', json=dict(title=module.TITLE, mode='cooperative', duration_seconds=1800, package_ids=[package_id]))
        assert battle_response.status_code == 201, battle_response.json
        battle_id = battle_response.json['id']; invite = f'PACK-CHECK-{grade}'
        assert teacher.put(f'/api/v1/battles/{battle_id}/invite', json={'code': invite}).status_code == 200
        assert teacher.post(f'/api/v1/battles/{battle_id}/open-lobby').status_code == 200
        student = app.test_client()
        assert student.post('/api/v1/auth/dev-login', json=dict(external_id=f'pack-student-{grade}', name='Student', role='student')).status_code == 200
        assert student.post('/api/v1/battles/join', json={'code': invite}).status_code == 200
        assert teacher.post(f'/api/v1/battles/{battle_id}/start').status_code == 200
        state = student.get(f'/api/v1/battles/{battle_id}/cooperative')
        assert state.status_code == 200 and len(state.json['tasks']) == len(payload['tasks'])
        for task in state.json['tasks']:
            assert len(task['public_tests']) == 6 and task['languages'] == payload['languages']
            assert 'config' not in task and 'tests' not in task
            assert 'TODO' in task['starter_code'][payload['languages'][0]]
            assert '## Шаблон решения' not in task['statement_md']
        assert sorted(t['level'] for t in state.json['tasks']) == sorted([1, 2, 3]*(4 if grade == 10 else 3))
        assert student.post('/api/v1/task-packages/import', json=payload).status_code == 403
        imported.append(dict(grade=grade, tasks=len(payload['tasks']), exported=True, cooperative_start=True,
                             open_tests_per_task=6, language=payload['languages'][0]))
    with app.app_context():
        assert Task.query.count() == 21 and TaskPackage.query.count() == 2
        db.session.remove(); db.engine.dispose()
    return imported


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', default=shutil.which('clang++') or shutil.which('g++'))
    args = parser.parse_args()
    if not args.compiler:
        parser.error('C++17 compiler required')
    packages = {grade: verify_files(grade, module) for grade, module in MODULES}
    regression = verify_regression_cases(packages)
    results = []
    with tempfile.TemporaryDirectory(prefix='cooperative-packs-verify-') as name:
        directory = Path(name)
        for grade, module in MODULES:
            folder = ROOT/module.SLUG
            for spec, row in zip(module.SPECS, packages[grade]['tasks']):
                key = spec['key']
                if grade == 10:
                    for location in ('solutions', 'starters'):
                        source = folder/location/f'{key}.py'
                        compile(source.read_text(), str(source), 'exec')
                    command = [sys.executable, str(folder/'solutions'/f'{key}.py')]
                else:
                    target = directory/key
                    compile_cpp(folder/'solutions'/f'{key}.cpp', target, args.compiler)
                    compile_cpp(folder/'starters'/f'{key}.cpp', directory/(key+'-starter'), args.compiler, starter=True)
                    command = [str(target)]
                result = run_reference(row, command)
                results.append(result)
                print(f'OK {grade}: {row["title"]} — 8 tests, max {result["max_seconds"]:.3f}s', flush=True)
        imports = verify_import(packages, directory)
    report = dict(valid=True, tasks=21, tests=168, public_tests=126, hidden_tests=42,
                  languages=['Python 3', 'C++17'], starters_compile=True,
                  import_smoke=imports, regression=regression, results=results,
                  max_case_seconds=max(r['max_seconds'] for r in results),
                  total_execution_seconds=round(sum(r['total_seconds'] for r in results), 4),
                  scope='Локальные процессы и SQLite; рабочая БД, GeekExecutor и внешние сервисы не вызываются.')
    (ROOT/'validation.json').write_text(dump(report), encoding='utf-8')
    bundle()
    print(dump({key: report[key] for key in ('valid', 'tasks', 'tests', 'public_tests', 'hidden_tests', 'max_case_seconds', 'total_execution_seconds')}))


if __name__ == '__main__':
    main()
