"""Reproducibly build the two importable packages and pupil-only archives."""
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import grade10
import grade8
from cases import cases_for

ROOT = Path(__file__).resolve().parent
LEVELS = ('easy', 'medium', 'hard')
MODULES = ((10, grade10), (8, grade8))
VERSION = '1.0.0'


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2)+'\n'


def statement_for(spec):
    parts = [spec['body'].strip(), '## Входные данные', spec['inputs'].strip(),
             '## Выходные данные', spec['outputs'].strip(), '## Ограничения', spec['limits']]
    for i, (data, expected) in enumerate(spec['examples'], 1):
        parts += [f'## Пример {i}', 'Ввод:', '```text\n'+data.removesuffix('\n')+'\n```',
                  'Вывод:', '```text\n'+expected.removesuffix('\n')+'\n```']
    parts += ['## Шаблон решения',
              'Скопируйте полную программу в редактор и заполните функцию с `TODO`. '
              'Чтение и вывод уже готовы. Можно отправить и собственную полную программу.',
              '```'+('cpp' if spec['language'] == 'cpp' else 'python')+'\n'+spec['starter'].rstrip()+'\n```',
              'Для зачёта требуется пройти все 8 тестов: 6 открытых и 2 скрытых. '
              'Лимиты: 3 секунды и 256 МиБ на тест. Выводите только ответ.']
    return '\n\n'.join(parts)+'\n'


def make_pack(grade, module):
    rows = []
    for spec in module.SPECS:
        rows.append(dict(title=spec['title'], statement_md=statement_for(spec), difficulty=spec['level'],
                         check_type='tests', languages=[spec['language']], config=dict(
                             pack_task_id=f'cooperative-2026/{module.SLUG}/{spec["key"]}',
                             topic=spec['topic'], time_limit_ms=3000, memory_limit_mb=256,
                             tests=cases_for(spec, grade))))
    return dict(format='task-package-v1', name=module.TITLE, version=VERSION,
                description=module.DESCRIPTION, languages=[module.SPECS[0]['language']], tasks=rows)


def archive(path, files):
    """Fixed metadata makes archives reproducible, too."""
    with ZipFile(path, 'w', compression=ZIP_DEFLATED, compresslevel=9) as output:
        for filename, arcname in sorted(files, key=lambda pair: pair[1]):
            info = ZipInfo(arcname, date_time=(2026, 12, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            output.writestr(info, filename.read_bytes())


def write_pack(grade, module):
    pack = make_pack(grade, module)
    folder = ROOT/module.SLUG
    for subfolder in ('statements', 'starters', 'solutions', 'tests', 'public_tests'):
        (folder/subfolder).mkdir(parents=True, exist_ok=True)
    (folder/'all.json').write_text(dump(pack), encoding='utf-8')
    for level in LEVELS:
        part = {**pack, 'name': module.TITLE+' · '+level,
                'tasks': [row for row in pack['tasks'] if row['difficulty'] == level]}
        (folder/f'{level}.json').write_text(dump(part), encoding='utf-8')
    catalog = [f'# {module.TITLE}', '', '| Уровень | Задача | Тема | Шаблон | Эталон | Тесты |',
               '|---|---|---|---|---|---|']
    for spec, row in zip(module.SPECS, pack['tasks']):
        key = spec['key']; extension = 'cpp' if spec['language'] == 'cpp' else 'py'
        (folder/'statements'/f'{key}.md').write_text('# '+spec['title']+'\n\n'+row['statement_md'], encoding='utf-8')
        (folder/'starters'/f'{key}.{extension}').write_text(spec['starter'], encoding='utf-8')
        (folder/'solutions'/f'{key}.{extension}').write_text(spec['solution'], encoding='utf-8')
        (folder/'tests'/f'{key}.json').write_text(dump(row['config']['tests']), encoding='utf-8')
        (folder/'public_tests'/f'{key}.json').write_text(dump([t for t in row['config']['tests'] if not t.get('hidden')]), encoding='utf-8')
        catalog.append(f'| {spec["level"]} | [{spec["title"]}](statements/{key}.md) | {spec["topic"]} | '
                       f'[{extension}](starters/{key}.{extension}) | [{extension}](solutions/{key}.{extension}) | '
                       f'[6 открытых + 2 скрытых](tests/{key}.json) |')
    (folder/'CATALOG.md').write_text('\n'.join(catalog)+'\n', encoding='utf-8')
    counts = {level: sum(row['difficulty'] == level for row in pack['tasks']) for level in LEVELS}
    readme = f'''# {module.TITLE}

{module.DESCRIPTION}

В этом пакете {len(pack['tasks'])} задач: {counts['easy']} easy, {counts['medium']} medium, {counts['hard']} hard.
Для каждой задачи **8 тестов: 6 открытых и 2 скрытых**. Итого {8*len(pack['tasks'])} тестов, из них {6*len(pack['tasks'])} открытых.
Язык: {'Python 3' if grade == 10 else 'C++17'}. Шаблоны — полные программы с незаполненной основной функцией.

## Импорт в GeekCodeBattle

1. Войдите преподавателем и откройте «Пакеты задач» → «Новый пакет» / импорт JSON.
2. Импортируйте **all.json**. Файл содержит условия, шаблоны внутри условий, язык и все тесты.
3. Создайте батл, выберите режим «Оборона колонии · до 6 игроков» и этот пакет.
4. Откройте лобби, сообщите ученикам код и запустите после их входа.

Для первых запусков можно выбрать отдельные уровни easy.json, medium.json, hard.json.
Импортируйте **либо all.json, либо отдельные уровни**: это одни и те же задачи.
Повторный импорт через интерфейс создаёт новые записи.

В редакторе ученик копирует шаблон из условия; автоматическая вставка стартового кода не требуется.
В кооперативе полное решение даёт одну башню: easy — I, medium — II, hard — III.
Порядок решения свободный. Исходники эталонов не входят в импортируемые условия.

## Файлы

- CATALOG.md — перечень задач со ссылками на все материалы.
- statements/ — условия, примеры и стартовые программы.
- starters/ — отдельные стартовые программы для учеников.
- solutions/ — полные эталонные решения для преподавателя.
- tests/ — восемь проверок каждой задачи; `hidden: true` отмечает две скрытые.
- public_tests/ — шесть открытых проверок каждой задачи для локального запуска.
- student.zip — условия, шаблоны и открытые тесты, без эталонов и скрытых проверок.

Веб-интерфейс использует стандартный формат `task-package-v1`. В каждом JSON меньше 4 МиБ.
Лимиты одной проверки: 3 секунды, 256 МиБ. Эталоны проверены локально; сведения — в ../validation.json.
Скрипты сборки и проверки находятся на уровень выше: ../build.py и ../verify.py.
'''
    (folder/'README.md').write_text(readme, encoding='utf-8')
    student_readme = folder/'STUDENT_README.txt'
    student_readme.write_text(module.TITLE+'\n\nОткройте условие в statements/, затем соответствующую программу в starters/.\n'
                              'Заполните TODO и отправьте полную программу в GeekCodeBattle.\n'
                              'В public_tests/ находятся 6 открытых проверок каждой задачи.\n'
                              'Все задачи независимы. Обсуждать решения в команде разрешено.\n', encoding='utf-8')
    files = [(p, str(p.relative_to(folder))) for sub in ('statements', 'starters', 'public_tests') for p in (folder/sub).iterdir()]
    files.append((student_readme, 'README.txt'))
    archive(folder/'student.zip', files)
    for path in [folder/'all.json']+[folder/f'{level}.json' for level in LEVELS]:
        assert path.stat().st_size < 4*1024*1024, (path, 'exceeds the API limit')
    return dict(pack=module.SLUG, tasks=len(pack['tasks']), tests=8*len(pack['tasks']),
                public_tests=6*len(pack['tasks']), hidden_tests=2*len(pack['tasks']),
                levels=counts, bytes=(folder/'all.json').stat().st_size)


def bundle():
    files = [(p, str(p.relative_to(ROOT))) for _, module in MODULES for p in (ROOT/module.SLUG).rglob('*')
             if p.is_file() and p.suffix != '.pyc']
    files += [(p, p.name) for p in ROOT.iterdir() if p.is_file() and p.suffix in {'.py', '.md', '.json'}]
    archive(ROOT/'cooperative_2026_teacher.zip', files)


def main():
    reports = [write_pack(grade, module) for grade, module in MODULES]
    bundle()
    print(dump(reports))


if __name__ == '__main__':
    main()
