"""Build original chapter 2 problems, statements and standalone C++ references."""
import json
from pathlib import Path

from content import SPECS
from cases import hidden_inputs, oracle

ROOT = Path(__file__).resolve().parent
LEVELS = ('easy', 'medium', 'hard')
VERSION = '2.0.0'
TITLE = '8 класс · Глава 2 · Знакомство с C++'
LESSON_ROOT = 'конспекты/grade8_2026/02-Protsedurnyy-C'


def make_packs():
    sources=json.loads((ROOT/'sources.json').read_text())
    packs={level:dict(format='task-package-v1',name=f'{TITLE} · {level}',version=VERSION,
                     description=f'Новые авторские задачи по темам grade8_2026, глава 2 «Процедурный C++». Уровень {level}. C++17, стандартный ввод и вывод.',tasks=[]) for level in LEVELS}
    for spec in SPECS:
        key=spec['key']; examples=spec['examples']
        cases=[]; seen=set()
        for data,expected in examples:
            actual=oracle(key,data)
            assert actual==expected,(key,'public example',actual,expected)
            assert data not in seen,(key,'duplicate public input')
            cases.append(dict(input=data,expected=expected)); seen.add(data)
        for data in hidden_inputs(key):
            if data not in seen:
                cases.append(dict(input=data,expected=oracle(key,data),hidden=True)); seen.add(data)
        statement=spec['body']+'\n\n## Входные данные\n\n'+spec['input_format']+'\n\n## Выходные данные\n\n'+spec['output_format']
        for i,(data,expected) in enumerate(examples,1):
            statement+=f'\n\n## Пример {i}\n\nВвод:\n\n```text\n{data.rstrip(chr(10))}\n```\n\nВывод:\n\n```text\n{expected}\n```'
            if not data: statement+='\n\nВвод пустой.'
            if not expected: statement+='\n\nВыведите пустую строку.'
        statement+='\n\nЛимиты: 3 секунды, 256 МБ. Отправляйте полную программу на C++17. Выводите только ответ, без приглашений ко вводу.'
        source_path=LESSON_ROOT+'/'+spec['lesson']
        packs[spec['level']]['tasks'].append(dict(title=spec['title'],statement_md=statement,difficulty=spec['level'],
            check_type='tests',languages=['cpp'],config=dict(pack_task_id='grade8-cpp-ch2/'+key,
            time_limit_ms=3000,memory_limit_mb=256,topic=spec['topic'],source=dict(repository='codingprojects_lessons',
            path=source_path,sha256=sources['files'][source_path],revision=sources['revision'],
            relation='Тематическая опора: условие и проверяемое действие придуманы для батла.', design='original', difference=spec['difference']),tests=cases)))
    return packs


def build():
    packs=make_packs()
    for level,pack in packs.items():
        (ROOT/f'{level}.json').write_text(json.dumps(pack,ensure_ascii=False,indent=2)+'\n')
    combined=dict(format='task-package-v1',name=TITLE,version=VERSION,
                  description='24 новые авторские задачи по темам главы 2 grade8_2026. 8 easy, 10 medium, 6 hard.',
                  tasks=[row for p in packs.values() for row in p['tasks']])
    path=ROOT/'all.json'; path.write_text(json.dumps(combined,ensure_ascii=False,indent=2)+'\n')
    assert path.stat().st_size<4*1024*1024, 'Package exceeds API 4 MiB limit'
    solutions=ROOT/'solutions'; solutions.mkdir(exist_ok=True)
    statements=ROOT/'statements'; statements.mkdir(exist_ok=True)
    for spec in SPECS:
        code='#include <iostream>\n#include <iomanip>\n#include <string>\nusing namespace std;\n\n'+spec['cpp'].strip()+'\n'
        (solutions/f'{spec["key"]}.cpp').write_text(code)
    lines=['# Каталог батла: глава 2, 8 класс','',
           '| Уровень | Задача | Материал | Тестов | Эталон |','|---|---|---|---|---|']
    for level,p in packs.items():
        for row in p['tasks']:
            c=row['config']; key=c['pack_task_id'].split('/')[-1]
            (statements/f'{key}.md').write_text('# '+row['title']+'\n\n'+row['statement_md']+'\n')
            lines.append(f'| {level} | [{row["title"]}](statements/{key}.md) | {c["topic"]} | {len(c["tests"])} | [C++17](solutions/{key}.cpp) |')
    lines+=['','По названиям доступны условия с публичными примерами. Полные наборы тестов — в JSON только для преподавателя.']
    (ROOT/'CATALOG.md').write_text('\n'.join(lines)+'\n')
    design=['# Темы и новые постановки','',
            'Конспекты задают темы и масштаб решения. Условия, входные данные и требуемые действия придуманы для этого батла.','',
            '| Задача | Учебный материал | Новое действие |','|---|---|---|']
    for spec in SPECS:
        design.append(f'| {spec["title"]} | {spec["topic"]} | {spec["difference"]} |')
    (ROOT/'DESIGN.md').write_text('\n'.join(design)+'\n')
    print(json.dumps(dict(tasks={k:len(v['tasks']) for k,v in packs.items()},
                         tests=sum(len(row['config']['tests']) for row in combined['tasks']),bytes=path.stat().st_size),ensure_ascii=False))


if __name__=='__main__':
    build()
