"""Rebuild importable JSON packs using a fixed random seed. No network/DB calls."""
import json
import random
from pathlib import Path

from solutions import SOLVERS
from extra_tasks import SOURCES as EXTRA_SOURCES, TASKS as EXTRA_TASKS, hidden_inputs as extra_inputs

ROOT = Path(__file__).resolve().parent
CPM = 'https://xn--b1ayi3a.xn--l1afu.xn--p1ai/upload/files/Arhive_tasks/'
SOURCES = {
    'school22': ('Сириус, I группа регионов', 2022, 'школьный', '2022-10-25',
                 'https://tasks.olimpiada.ru/upload/files/tasks/73/2022/task-info-9;11-gr1-sch-sirius-22-23.pdf'),
    'mun22': ('Москва', 2022, 'муниципальный', '2022-12-11',
              CPM + '2022-23/mun/iikt/tasks-iikt-9-11-mun-msk-22-23.pdf'),
    'mun23': ('Москва', 2023, 'муниципальный', '2023-12-10',
              CPM + '2023-24/mun/iikt/tasks-iikt-7-8-mun-msk-23-24.pdf'),
    'school24': ('Москва', 2024, 'школьный', '2024-10-22',
                 CPM + '2024-25/school/iikt/tasks-iikt-9-11-sch-msk-24-25.pdf'),
    'mun24': ('Москва', 2024, 'муниципальный', '2024-12-15',
              CPM + '2024-25/mun/iikt/tasks-iikt-9-11-mun-msk-24-25.pdf'),
    'bash23': ('Республика Башкортостан', 2023, 'муниципальный', '2023-11-23',
               'https://tasks.olimpiada.ru/upload/files/tasks/73/2023/tasks-iikt-9-11-mun-bash-23-24.pdf'),
}
SOURCES.update(EXTRA_SOURCES)

# Concise restatements preserve the mathematical task and full input bounds.
# All tasks use stdin/stdout and all-or-nothing checking in this battle.
TASKS = [
    ('frog', 'Лягушка и кузнечик', 'easy', 'school22', 1, 1,
     'В клетках 1 и N сидят лягушка и кузнечик. Каждую секунду они одновременно прыгают навстречу: лягушка на 2 или 3 клетки, кузнечик на 1 или 2. Нужно оказаться в одной клетке одновременно.\n\n**Ввод:** N, 2 ≤ N ≤ 2·10⁹.\n\n**Вывод:** минимальное число секунд либо -1.',
     'Арифметика и проверка достижимости; O(1).', [('5', '1'), ('9', '2')]),
    ('central', 'Центральные квадраты', 'easy', 'school22', 2, 2,
     'В прямоугольнике N×M клеток расстояние до края — минимальное число переходов через сторону до граничной клетки. Посчитайте клетки, у которых это расстояние максимально. Граничная клетка тоже может быть центральной.\n\n**Ввод:** N и M на отдельных строках, 1 ≤ N, M ≤ 10⁹.\n\n**Вывод:** количество центральных клеток.',
     'Геометрическая формула, вырожденные прямоугольники; O(1).', [('7\n8', '2')]),
    ('swings', 'Качели', 'easy', 'school24', 1, 1,
     'Трое детей масс A, B, C садятся на два конца качелей: один против двух. Можно добавить камень на одну сторону.\n\n**Ввод:** A, B, C, D по строкам, 1…10⁹.\n\n**Вывод:** минимальная неотрицательная масса камня для разницы масс не более D.',
     'Перебор трёх разбиений; O(1).', [('30\n40\n35\n10', '15'), ('30\n20\n45\n10', '0')]),
    ('prestigious', 'Престижный номер', 'medium', 'mun22', 3, 3,
     'Найдите минимальное натуральное число с произведением десятичных цифр N.\n\n**Ввод:** N, 1 ≤ N ≤ 10¹⁸.\n\n**Вывод:** искомое число либо -1, если его нет. Ответ может не помещаться в 64-битный тип; выводите его десятичную запись.',
     'Жадное разложение на цифры, отдельный случай N=1; O(log N).', [('70', '257'), ('101', '-1')]),
    ('swamp', 'Красная Шапочка на болоте', 'medium', 'school24', 3, 3,
     'Путь идёт из 0 в N+1 через кочки 1…N. Прыжок x→y, y>x, стоит y−x энергии; приземление на i добавляет aᵢ. Энергия всегда неотрицательна.\n\n**Ввод:** E, N, затем aᵢ по строкам; 1≤E≤10⁹, 1≤N≤10⁵, |aᵢ|≤2000.\n\n**Вывод:** максимум энергии на финише либо -1.',
     'Жадный выбор полезных кочек с проверкой достижимости; O(N).', [('2\n3\n1\n-1\n1', '0'), ('1\n4\n-1\n100\n-1\n-1', '-1')]),
    ('chocolate', 'Деление шоколадки', 'medium', 'school24', 4, 5,
     'Шоколадку m×n разламывают по границам долек ровно на k непустых прямоугольников. Максимизируйте площадь самого большого.\n\n**Ввод:** m, n, k по строкам; 1≤m,n≤10⁶, 1≤k≤mn.\n\n**Вывод:** максимальная площадь.',
     'Перебор одной стороны с вычислением другой; O(min(m,n)).', [('4\n5\n4', '16')]),
    ('phone', 'Телефонный справочник', 'medium', 'mun23', 3, 3,
     'Разрешено один раз поменять местами две буквы слова либо оставить его без изменений. Получите лексикографически минимальное слово.\n\n**Ввод:** строка из строчных латинских букв длиной 2…10⁶.\n\n**Вывод:** минимальное слово.',
     'Минимум суффикса и выбор последнего вхождения; O(n).', [('aefbz', 'abfez'), ('abc', 'abc')]),
    ('triangles', 'Треугольники', 'medium', 'mun24', 2, 2,
     'В каждой клетке сетки n×m проведены обе диагонали. Посчитайте треугольники со сторонами вдоль линий рисунка, целиком лежащие в прямоугольнике 1×1, 1×2, 2×1 или 2×2 с вершинами в узлах сетки. Вершины треугольников могут быть пересечениями диагоналей.\n\n**Ввод:** n, m по строкам, 1…10⁸.\n\n**Вывод:** количество различных треугольников; каждый считать один раз.',
     'Классификация фигур без двойного подсчёта; O(1).', [('1\n1', '8'), ('1\n2', '18'), ('2\n2', '44'), ('3\n5', '196')]),
    ('lock', 'Кодовый замок', 'hard', 'school24', 5, 6,
     'Код содержит n цифр 0…b−1, ведущие нули разрешены. Каждое донесение задаёт сумму цифр на позициях единиц маски.\n\n**Ввод:** b, n, t по строкам, затем t пар строк «маска, сумма»; 2≤b≤10, n≥1, bⁿ≤60000, t≥1. Маски различны, длины n, непустые.\n\n**Вывод:** число подходящих кодов.',
     'Полный перебор кодов и раннее отсечение ограничениями; важна оценка числа вариантов.', [('8\n3\n2\n110\n7\n011\n12', '3')]),
    ('order', 'Порядок во всём', 'hard', 'mun24', 3, 4,
     'К каждому числу списка можно дописать справа любое количество цифр, включая ноль. Сделайте список неубывающим так, чтобы последнее число было минимальным.\n\n**Ввод:** n, затем n натуральных чисел по строкам; 2≤n≤3·10⁵, числа ≤10⁹.\n\n**Вывод:** минимальное последнее число целиком, без ведущих нулей.',
     'Жадное сравнение префиксов и хранение длинного хвоста без копирования; O(n·L), L≤10.', [('3\n1\n5\n7', '7'), ('2\n13\n1', '13'), ('3\n20\n2\n1', '100')]),
    ('lamps', 'Лампы', 'hard', 'bash23', 3, 3,
     'Листу i нужно aᵢ света. Каждая из q ламп освещает отрезок [lⱼ,rⱼ]. Всем лампам подают одинаковое целое x≥0; каждая добавляет x света всем листам своего отрезка. Найдите минимум x, достаточный хотя бы для k листов.\n\n**Ввод:** n k; массив a; q; q пар l r. 1≤k≤n≤10⁵, 0≤aᵢ≤10⁹, 1≤q≤10⁵, 1≤l≤r≤n.\n\n**Вывод:** минимум x либо -1. Лист с aᵢ=0 удовлетворён даже без ламп.',
     'Разностный массив покрытия, округление вверх, k-я порядковая статистика; O(n log n+q).', [('6 3\n7 5 9 8 3 6\n2\n2 4\n4 6', '5'), ('10 9\n10 8 9 5 3 1 6 7 4 2\n3\n3 5\n1 4\n7 9', '-1')]),
    ('cathetus', 'Катет', 'hard', 'bash23', 4, 5,
     'Для заданного катета x посчитайте различные прямоугольные треугольники ненулевой площади с целыми положительными сторонами. Повороты и отражения новых треугольников не дают.\n\n**Ввод:** t (1…5), затем t значений x (1…10⁹) по строкам.\n\n**Вывод:** t строк с количеством треугольников для каждого x.',
     'Разность квадратов, чётность множителей, факторизация и число делителей; O(t√x).', [('2\n15\n2', '4\n0')]),
]
TASKS.extend(EXTRA_TASKS)


def hidden_inputs():
    rng = random.Random(20261017)
    cases = {key: [] for key in SOLVERS}
    cases['frog'] = [str(x) for x in list(range(2, 45)) + [10**9, 2*10**9]]
    cases['central'] = [f'{n}\n{m}' for n in range(1, 10) for m in range(1, 10)] + ['1000000000\n1', '999999999\n1000000000']
    cases['swings'] = ['1\n1\n1\n1', '1000000000\n1000000000\n1000000000\n1']
    cases['swings'] += ['\n'.join(str(rng.randint(1, 10**9)) for _ in range(4)) for _ in range(30)]
    cases['prestigious'] = [str(x) for x in [1,2,10,11,13,17,36,64,100,105,10**18,2**59,3**37,7**21]]
    cases['prestigious'] += [str(rng.randint(1, 100000)) for _ in range(30)]
    cases['swamp'] = ['1\n1\n-1', '1\n1\n1', '2\n1\n-2000', '1\n2\n0\n2000']
    for _ in range(35):
        n = rng.randint(1, 30)
        cases['swamp'].append('\n'.join(map(str, [rng.randint(1, 15), n] + [rng.randint(-10, 10) for _ in range(n)])))
    cases['swamp'].append('1\n100000\n' + '\n'.join(['1'] * 100000))
    cases['chocolate'] = [f'{m}\n{n}\n{k}' for m,n,k in [(1,1,1),(1,10,2),(5,5,2),(4,4,3),(10**6,10**6,1),(10**6,10**6,10**12),(10**6,10**6,500000000001)]]
    for _ in range(30):
        m,n = rng.randint(1, 50), rng.randint(1, 50)
        cases['chocolate'].append(f'{m}\n{n}\n{rng.randint(1,m*n)}')
    cases['phone'] = ['zaaa', 'baba', 'aa', 'zyx', 'aaaab', 'z' * 99999 + 'a']
    cases['phone'] += [''.join(rng.choice('abcxyz') for _ in range(rng.randint(2, 100))) for _ in range(50)]
    cases['triangles'] = [f'{n}\n{m}' for n in range(1, 9) for m in range(1, 9)] + ['100000000\n100000000']
    cases['lock'] = ['2\n1\n1\n1\n0', '2\n1\n1\n1\n2', '10\n4\n1\n1111\n18', '2\n15\n1\n111111111111111\n7', '2\n2\n3\n10\n0\n01\n0\n11\n1']
    for _ in range(20):
        b,n = rng.randint(2,5), rng.randint(1,5)
        masks = rng.sample(range(1, 2**n), rng.randint(1,min(6,2**n-1)))
        code = [rng.randrange(b) for _ in range(n)]
        rows = [str(b),str(n),str(len(masks))]
        for mask in masks:
            bits = f'{mask:0{n}b}'
            rows += [bits,str(sum(v for v,bit in zip(code,bits) if bit=='1'))]
        cases['lock'].append('\n'.join(rows))
    cases['order'] = ['2\n10\n1','3\n199\n1\n19','4\n99\n9\n1\n1','2\n1000000000\n1']
    for _ in range(35):
        n = rng.randint(2,50)
        cases['order'].append('\n'.join(map(str,[n]+[rng.randint(1,1000) for _ in range(n)])))
    cases['order'].append('20000\n' + '\n'.join(['9','1'] * 10000))
    cases['lamps'] = ['1 1\n0\n1\n1 1','2 2\n0 1\n1\n1 1','2 1\n1000000000 1\n2\n1 2\n1 1']
    for _ in range(35):
        n = rng.randint(1,30)
        q = rng.randint(1,30)
        rows = [f'{n} {rng.randint(1,n)}', ' '.join(str(rng.randint(0,100)) for _ in range(n)),str(q)]
        for _ in range(q):
            left = rng.randint(1,n)
            rows.append(f'{left} {rng.randint(left,n)}')
        cases['lamps'].append('\n'.join(rows))
    cases['lamps'].append('20000 20000\n' + ' '.join(['1000000000']*20000) + '\n20000\n' + '\n'.join(['1 20000']*20000))
    cases['cathetus'] = ['5\n1\n2\n3\n4\n5','5\n6\n8\n12\n15\n16','5\n1000000000\n999999937\n536870912\n999950884\n735134400']
    cases['cathetus'] += ['5\n' + '\n'.join(str(rng.randint(1,10**9)) for _ in range(5)) for _ in range(20)]
    cases.update(extra_inputs())
    return cases


def build():
    cases = hidden_inputs()
    tasks = []
    for key,title,difficulty,src,number,page,statement,reason,samples in TASKS:
        region,year,stage,date,url = SOURCES[src]
        source = dict(competition='ВсОШ по информатике', year=year, stage=stage,
                      region=region, grades='9–11', date=date, task_number=number,
                      url=url, page=page, accessed='2026-10-17')
        tests = [dict(input=i, expected=o) for i,o in samples]
        for i in cases[key]:
            tests.append(dict(input=i, expected=SOLVERS[key](i), hidden=True))
        for sample in tests[:len(samples)]:
            assert SOLVERS[key](sample['input']) == sample['expected'], key
        tasks.append(dict(title=f'{title} · {year}', statement_md=statement +
                          f'\n\n*ВсОШ, {stage} этап, {region}, {year}, 9–11 классы. '
                          f'[Источник, задача {number}]({url}#page={page}). '
                          'Условие сокращено; ввод и вывод — стандартные.*',
                          difficulty=difficulty, check_type='tests', languages=['python','cpp'],
                          config=dict(time_limit_ms=3000, memory_limit_mb=256, tests=tests,
                                      source=source, pack_task_id=f'vsosh-9-11-v1/{key}',
                                      difficulty_reason=reason)))
    tasks.sort(key=lambda task: ['easy','medium','hard'].index(task['difficulty']))
    common = dict(format='task-package-v1',version='1.1.0',
                  description='ВсОШ 2020–2025, сильные участники 9–11 классов. Авторская оценка сложности; сокращённые условия и собственные тесты, все тесты обязательны.')
    for level,label in [('easy','Разминка'),('medium','Основной раунд'),('hard','Вызов'),(None,'Все уровни')]:
        payload = dict(common,name=f'ВсОШ · 9–11 · {label}',tasks=[t for t in tasks if level is None or t['difficulty']==level])
        (ROOT / f'{level or "all"}.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    catalog = ['# Каталог ВсОШ 2020–2025: 50 задач',
               '', '33 задачи школьного и 17 муниципального этапов для сильных участников 9–11 классов. '
               'Сложность — оценка для этого учебного батла. Условия сокращены, ссылки ведут к первичным документам.', '']
    for level,label in [('easy','Разминка — 9 задач'),('medium','Основной раунд — 22 задачи'),('hard','Вызов — 19 задач')]:
        catalog += [f'## {label}', '', '| Задача | Год | Этап, регион | Алгоритмическая идея | Источник |',
                    '| --- | --- | --- | --- | --- |']
        for task in tasks:
            if task['difficulty'] != level:
                continue
            source = task['config']['source']
            catalog.append(f'| {task["title"]} | {source["year"]} | {source["stage"]}, {source["region"]} | '
                           f'{task["config"]["difficulty_reason"]} | '
                           f'[№ {source["task_number"]}, стр. {source["page"]}]({source["url"]}#page={source["page"]}) |')
        catalog.append('')
    catalog += ['## О первичных документах', '',
                'В московских документах 2023 года имена файлов `7-8` фактически содержат комплекты 9–11 классов. '
                'Класс и номера задач проверены по содержимому PDF. Там, где точная дата в документе не указана, '
                '`config.source.date` оставлена пустой; год сохранён. Источники проверены 17.10.2026.', '']
    (ROOT/'CATALOG.md').write_text('\n'.join(catalog))
    print(f'Built {len(tasks)} tasks, {sum(len(t["config"]["tests"]) for t in tasks)} tests')


if __name__ == '__main__':
    build()
