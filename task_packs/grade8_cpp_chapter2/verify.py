"""Compile C++17 references and run every saved public and hidden testcase."""
import argparse
import concurrent.futures
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from build import ROOT, SPECS, make_packs


def verify_task(row, directory, compiler):
    key=row['config']['pack_task_id'].split('/')[-1]
    executable=directory/key
    compiled=subprocess.run([compiler,'-std=c++17','-O2','-Wall','-Wextra','-Werror',
                             str(ROOT/'solutions'/f'{key}.cpp'),'-o',str(executable)],
                            capture_output=True,text=True,timeout=60)
    if compiled.returncode:
        raise RuntimeError(f'{key}: compilation failed\n{compiled.stderr}')
    for index,case in enumerate(row['config']['tests'],1):
        result=subprocess.run([str(executable)],input=case['input'],capture_output=True,text=True,timeout=3)
        # Permit one conventional final newline, preserving spaces and blank lines.
        actual=result.stdout.removesuffix('\n')
        if result.returncode or actual!=case['expected']:
            raise AssertionError(f'{key}, test {index}: returncode={result.returncode}, '
                                 f'expected={case["expected"][:150]!r}, actual={actual[:150]!r}, '
                                 f'stderr={result.stderr[:200]}')
    return dict(task=key,tests=len(row['config']['tests']))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',default=shutil.which('g++') or shutil.which('clang++'))
    args=parser.parse_args()
    if not args.compiler:
        parser.error('C++ compiler required: g++ or clang++')
    packs=make_packs()
    for level,pack in packs.items():
        assert json.loads((ROOT/f'{level}.json').read_text())==pack, f'{level}.json is stale; run build.py'
    rows=[row for pack in packs.values() for row in pack['tasks']]
    assert json.loads((ROOT/'all.json').read_text())['tasks']==rows
    assert len(rows)==len(SPECS)==24
    with tempfile.TemporaryDirectory(prefix='grade8-cpp-ch2-') as directory:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            results=list(executor.map(lambda row:verify_task(row,Path(directory),args.compiler),rows))
    print(json.dumps(dict(valid=True,language='C++17',tasks=len(results),
                          tests=sum(r['tests'] for r in results)),ensure_ascii=False))


if __name__=='__main__':
    main()
