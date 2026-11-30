"""Twelve Python problems: windows, Hamming distance, calibration, checksums."""
from common import problem

TITLE = '10 класс · Обработка сигналов · Кооператив'
SLUG = 'grade10_signals'
DESCRIPTION = '12 задач на Python 3: окна, расстояние Хэмминга, медианная длительность и контрольная сумма. По 4 задачи каждого уровня.'
SPECS = []

SPECS.append(problem(
    '01_window', 'Самый шумный участок', 'easy', 'Окно фиксированной длины',
    '''Регистратор записал двоичный сигнал. Единица означает помеху, ноль — чистое измерение.
    Найдите окно из ровно `k` соседних измерений с наибольшим числом помех.
    Если таких окон несколько, выберите самое левое. Позиции начинаются с единицы.''',
    'В первой строке `n k`. Во второй — строка из `n` символов `0` и `1`.',
    'Два целых числа: начальная позиция выбранного окна и число единиц в нём.',
    '`1 ≤ k ≤ n ≤ 200 000`. Требуется `O(n)` времени.',
    [('7 3\n0101101\n', '2 2\n'), ('4 4\n0000\n', '1 0\n')],
    'def best_window(bits, k):',
    '''current = bits[:k].count('1')
    best = current
    start = 1
    for right in range(k, len(bits)):
        current += (bits[right] == '1') - (bits[right-k] == '1')
        if current > best:
            best = current
            start = right-k+2
    return start, best''',
    '''n, k = map(int, input().split())
    bits = input().strip()
    print(*best_window(bits, k))''', todo='Верните пару (начало окна, число помех); при равенстве выберите самое левое окно.'))

SPECS.append(problem(
    '02_hamming', 'Два сообщения', 'easy', 'Расстояние Хэмминга',
    '''Два устройства сохранили сообщения одинаковой длины. Расстояние Хэмминга —
    количество позиций, в которых символы сообщений различаются. Вычислите его.''',
    'В первой строке длина `n`, в следующих двух — двоичные строки длины `n`.',
    'Одно целое число — количество несовпадающих позиций.',
    '`1 ≤ n ≤ 200 000`.',
    [('7\n0110010\n0110011\n', '1\n'), ('4\n0000\n1111\n', '4\n')],
    'def hamming(first, second):',
    'return sum(a != b for a, b in zip(first, second))',
    '''n = int(input())
    first = input().strip()
    second = input().strip()
    print(hamming(first, second))''', todo='Посчитайте различающиеся позиции.'))

SPECS.append(problem(
    '03_median', 'Шесть измерений', 'easy', 'Медиана чётного набора',
    '''Длительность импульса измерили шесть раз. Упорядочьте измерения и найдите
    медиану: среднее арифметическое третьего и четвёртого значений в упорядоченном списке.
    Все шесть измерений учитываются, в том числе повторяющиеся.''',
    'Шесть целых чисел — измеренные длительности.',
    'Медиана с ровно одним знаком после десятичной точки, например `5.0` или `5.5`.',
    'Каждая длительность от `1` до `1 000 000`.',
    [('3 7 5 5 5 5\n', '5.0\n'), ('1 9 2 8 3 7\n', '5.0\n'), ('1 2 3 4 5 6\n', '3.5\n')],
    'def median_six(values):',
    '''ordered = sorted(values)
    return (ordered[2] + ordered[3]) / 2''',
    '''values = list(map(int, input().split()))
    print(f"{median_six(values):.1f}")''', todo='Верните медиану шести измерений.'))

SPECS.append(problem(
    '04_checksum', 'Контрольная цифра', 'easy', 'Взвешенная контрольная сумма',
    '''Идентификатор хранится строкой цифр. Цифры исходной строки слева направо получают
    веса `1, 3, 1, 3, …`. К сумме произведений нужно прибавить контрольную цифру с весом **1**,
    чтобы результат делился на 10. Найдите эту цифру и допишите к исходной строке.
    Вес контрольной цифры всегда равен 1 и не зависит от длины исходной строки.
    Ведущие нули являются частью идентификатора.''',
    'Одна непустая строка из десятичных цифр.',
    'Исходная строка с дописанной контрольной цифрой.',
    'Длина исходной строки от `1` до `100 000`.',
    [('501234567000\n', '5012345670003\n'), ('000\n', '0000\n')],
    'def check_digit(body):',
    '''total = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(body))
    return str((-total) % 10)''',
    '''body = input().strip()
    print(body + check_digit(body))''', todo='Верните контрольную цифру строкой; не преобразуйте весь идентификатор в число.'))

SPECS.append(problem(
    '05_spikes', 'Одиночные выбросы', 'medium', 'Одновременная оконная фильтрация',
    '''В двоичной записи замените центральный бит каждого полного окна длины пять,
    если все четыре его соседа одинаковы между собой и противоположны центральному.
    Иначе сохраните исходный бит. Первые два и последние два бита остаются без изменений.
    Выполните **ровно один одновременный проход**: все решения принимаются по исходной строке,
    уже исправленные биты не влияют на следующие окна. При длине меньше пяти строка не меняется.''',
    'В первой строке `n`, во второй — двоичная строка длины `n`.',
    'Строка после одного прохода фильтра.',
    '`1 ≤ n ≤ 200 000`. Требуется `O(n)` времени.',
    [('5\n11011\n', '11111\n'), ('6\n001001\n', '000001\n')],
    'def remove_spikes(bits):',
    '''result = list(bits)
    for i in range(2, len(bits)-2):
        if bits[i-2] == bits[i-1] == bits[i+1] == bits[i+2] != bits[i]:
            result[i] = bits[i-1]
    return ''.join(result)''',
    '''n = int(input())
    bits = input().strip()
    print(remove_spikes(bits))''', todo='Верните новую строку; сравнивайте соседей только в исходной строке.'))

SPECS.append(problem(
    '06_commands', 'Какая команда пришла?', 'medium', 'Ближайший код и неоднозначность',
    '''Команды передаются разными двоичными словами одинаковой длины. Найдите команду,
    чей код имеет минимальное расстояние Хэмминга до принятой строки. Выдайте её имя,
    только если ближайшая команда единственная и её расстояние не больше `e`.
    При равенстве лучших расстояний или превышении порога выведите `UNKNOWN`.
    Даже если несколько команд попали в порог, единственный **ближайший** кандидат принимается.''',
    '''В первой строке `m length e`. Затем `m` строк вида `имя код`.
    В последней строке — принятый двоичный код длины `length`.
    Имена и коды в таблице попарно различны; имя состоит из латинских букв и цифр и не равно `UNKNOWN`.''',
    'Имя команды или `UNKNOWN`.',
    '`1 ≤ m ≤ 500`, `1 ≤ length ≤ 2 000`, `0 ≤ e ≤ length`, `m × length ≤ 200 000`.',
    [('3 4 1\nGO 0000\nSTOP 1111\nWAIT 0011\n0001\n', 'UNKNOWN\n'),
     ('2 4 2\nGO 0000\nSTOP 1111\n0001\n', 'GO\n')],
    'def recognize(received, commands, max_errors):',
    '''best = len(received)+1
    name = 'UNKNOWN'
    count = 0
    for candidate, code in commands:
        distance = sum(a != b for a, b in zip(received, code))
        if distance < best:
            best, name, count = distance, candidate, 1
        elif distance == best:
            count += 1
    return name if count == 1 and best <= max_errors else 'UNKNOWN' ''',
    '''m, length, e = map(int, input().split())
    commands = [tuple(input().split()) for _ in range(m)]
    received = input().strip()
    print(recognize(received, commands, e))''', todo='Учтите порог и количество кандидатов с наименьшим расстоянием.'))

SPECS.append(problem(
    '07_units', 'Восстановить длительности', 'medium', 'Медианный масштаб и округление',
    '''Шесть калибровочных измерений относятся к импульсу длиной в одну единицу времени.
    Не меньше четырёх из шести равны истинной ширине `w`. Остальные могут отличаться от неё.
    Определите `w` по медиане. Затем восстановите число единиц в каждом рабочем измерении.
    Его длина равна `q × w + ошибка`, где `q` — целое от 1 до 9, а ошибка от −2 до 2.
    Поскольку `w ≥ 5`, ближайшее число единиц определяется однозначно.''',
    'В первой строке `n`. Во второй — шесть калибровочных длин. В третьей — `n` рабочих длин.',
    'В первой строке ширина `w`, во второй — восстановленные числа единиц через пробел.',
    '`1 ≤ n ≤ 100 000`, `5 ≤ w ≤ 100`, все измеренные длины положительны.',
    [('4\n3 7 5 5 5 5\n3 7 13 22\n', '5\n1 1 3 4\n'),
     ('3\n10 10 1 10 100 10\n8 12 88\n', '10\n1 1 9\n')],
    'def restore_units(calibration, lengths):',
    '''ordered = sorted(calibration)
    width = (ordered[2]+ordered[3])//2
    units = [(2*value+width)//(2*width) for value in lengths]
    return width, units''',
    '''n = int(input())
    calibration = list(map(int, input().split()))
    lengths = list(map(int, input().split()))
    width, units = restore_units(calibration, lengths)
    print(width)
    print(*units)''', todo='Верните ширину единицы и список восстановленных длительностей.'))

SPECS.append(problem(
    '08_erasure', 'Стертая цифра', 'medium', 'Восстановление по контрольной сумме',
    '''Последняя цифра идентификатора — контрольная, её вес равен 1. Все предыдущие
    цифры слева направо получают веса `1, 3, 1, 3, …`. Сумма произведений вместе с контрольной
    цифрой делится на 10. Ровно одна цифра, в том числе, возможно, последняя, заменена на `?`.
    Восстановите идентификатор. При этих весах ответ существует и единственный.
    Ведущие нули нужно сохранить.''',
    'Одна строка из цифр и ровно одного символа `?`.',
    'Восстановленная строка.',
    'Длина строки от `2` до `100 001`.',
    [('501234567000?\n', '5012345670003\n'), ('?000\n', '0000\n')],
    'def restore_digit(number):',
    '''missing = number.index('?')
    last = len(number)-1
    total = 0
    for i, ch in enumerate(number):
        weight = 1 if i == last or i % 2 == 0 else 3
        if ch != '?':
            total += int(ch)*weight
    weight = 1 if missing == last or missing % 2 == 0 else 3
    digit = next(d for d in range(10) if (total+weight*d) % 10 == 0)
    return number[:missing]+str(digit)+number[missing+1:]''',
    '''number = input().strip()
    print(restore_digit(number))''', todo='Восстановите цифру с учётом её веса; последняя цифра всегда имеет вес 1.'))

SPECS.append(problem(
    '09_two_windows', 'Два участка ремонта', 'hard', 'Два непересекающихся окна',
    '''В двоичной записи единицы обозначают помехи. Можно очистить два непересекающихся
    окна длины ровно `k` каждое. Соседние окна разрешены. Выберите их так, чтобы убрать
    как можно больше единиц. Пусть `l1 < l2` — их начала, с единицы.
    При равенстве результата выберите наименьшее `l1`, затем наименьшее `l2`.''',
    'В первой строке `n k`. Во второй — двоичная строка длины `n`.',
    'Три целых числа: `l1 l2 число_убранных_единиц`.',
    '`1 ≤ k`, `2k ≤ n ≤ 200 000`. Требуется `O(n)` времени.',
    [('7 2\n1100111\n', '1 5 4\n'), ('6 2\n000000\n', '1 3 0\n')],
    'def two_repairs(bits, k):',
    '''prefix = [0]
    for ch in bits:
        prefix.append(prefix[-1]+(ch == '1'))
    windows = [prefix[i+k]-prefix[i] for i in range(len(bits)-k+1)]
    left = 0
    best = -1
    answer = (0, 0)
    for right in range(k, len(windows)):
        candidate = right-k
        if windows[candidate] > windows[left]:
            left = candidate
        total = windows[left]+windows[right]
        pair = (left+1, right+1)
        if total > best or (total == best and pair < answer):
            best, answer = total, pair
    return answer[0], answer[1], best''',
    '''n, k = map(int, input().split())
    bits = input().strip()
    print(*two_repairs(bits, k))''', todo='Верните начала двух окон и число исправленных помех; не перебирайте все пары окон.'))

SPECS.append(problem(
    '10_reference_frame', 'Эталонный кадр', 'hard', 'Сумма расстояний Хэмминга за линейное время',
    '''Получено `n` двоичных кадров длины `length`. Выберите **один из полученных кадров**,
    для которого сумма расстояний Хэмминга до всех полученных кадров минимальна.
    При равенстве выберите кадр с наименьшим номером. Одинаковые кадры разрешены и
    учитываются каждый отдельно. Расстояние кадра до самого себя равно нулю.
    Произвольный новый кадр составлять нельзя.''',
    'В первой строке `n length`. Затем `n` двоичных строк длины `length`.',
    'Номер выбранного кадра с единицы и сумма расстояний через пробел.',
    '`1 ≤ n ≤ 100 000`, `1 ≤ length ≤ 2 000`, `n × length ≤ 200 000`. Требуется `O(n × length)` времени.',
    [('3 3\n000\n111\n001\n', '3 3\n'), ('3 2\n01\n01\n10\n', '1 2\n')],
    'def reference_frame(frames, length):',
    '''ones = [0]*length
    for frame in frames:
        for i, ch in enumerate(frame):
            ones[i] += ch == '1'
    best_score = len(frames)*length+1
    best_index = 0
    for index, frame in enumerate(frames):
        score = sum(ones[i] if ch == '0' else len(frames)-ones[i] for i, ch in enumerate(frame))
        if score < best_score:
            best_score, best_index = score, index+1
    return best_index, best_score''',
    '''n, length = map(int, input().split())
    frames = [input().strip() for _ in range(n)]
    print(*reference_frame(frames, length))''', todo='Оцените все полученные кадры без попарного сравнения; верните номер и сумму расстояний.'))

SPECS.append(problem(
    '11_calibration', 'Калибровка по записи', 'hard', 'Серии, медиана и нормализация',
    '''Запись начинается и заканчивается светлым полем — нулями произвольной длины,
    возможно нулевой. Между полями находится сигнал: он начинается и заканчивается единицей
    и состоит из чередующихся серий единиц и нулей. Удалите только внешние нулевые поля.
    Первые три и последние три серии — калибровочные, каждая должна занимать одну единицу
    времени. Истинная ширина единицы `w ≥ 5`; как минимум четыре из этих шести измерений
    равны `w`. Каждая серия имеет измеренную длину `q × w + ошибка`, где `1 ≤ q ≤ 9`,
    а ошибка от −2 до 2. Для калибровочных серий `q = 1`.
    Найдите `w` по медиане и восстановите сигнал: серию из `q` единиц времени замените
    `q` одинаковыми битами её цвета. Калибровочные серии входят в результат.''',
    'Одна двоичная строка — полная запись с внешними полями.',
    'В первой строке ширина `w`, во второй — восстановленная двоичная строка без внешних полей.',
    '''Длина записи до `200 000`. После удаления полей остаётся не меньше семи серий.
    `5 ≤ w ≤ 100`. Гарантии измерений выполнены.''',
    [('00111110000011111000000000011111000001111100\n', '5\n10100101\n'),
     ('11111000001111100000111110000011111\n', '5\n1010101\n')],
    'def calibrate(bits):',
    '''signal = bits.strip('0')
    runs = []
    previous = signal[0]
    count = 0
    for ch in signal:
        if ch != previous:
            runs.append(count)
            count = 0
            previous = ch
        count += 1
    runs.append(count)
    guards = sorted(runs[:3]+runs[-3:])
    width = (guards[2]+guards[3])//2
    result = ''.join(('1' if i % 2 == 0 else '0')*((2*value+width)//(2*width)) for i, value in enumerate(runs))
    return width, result''',
    '''bits = input().strip()
    width, restored = calibrate(bits)
    print(width)
    print(restored)''', todo='Выделите серии, оцените масштаб по шести крайним сериям и восстановите сигнал.'))

RESCUE_HEAD = '''
def make_candidates(blocks, codes):
    """Готовая функция: ВСЕ цифры на расстоянии не больше одного, не только ближайшие."""
    return [[str(digit) for digit, code in enumerate(codes)
             if sum(a != b for a, b in zip(block, code)) <= 1] for block in blocks]


def valid_message(number):
    """Готовая проверка: веса тела 1,3,1,3,...; последняя цифра с весом 1."""
    return (sum(int(ch)*(1 if i % 2 == 0 else 3) for i, ch in enumerate(number[:-1]))
            + int(number[-1])) % 10 == 0
'''
SPECS.append(problem(
    '12_rescue', 'Спасение пакета', 'hard', 'Кандидаты Хэмминга и общая контрольная сумма',
    '''Цифры от 0 до 9 кодируются десятью разными двоичными словами одной длины.
    В каждом принятом блоке мог измениться не более чем один бит. Кандидатами являются
    **все** цифры, код которых отличается от принятого блока не больше чем в одном месте.
    Даже точное совпадение не позволяет отбросить другой код на расстоянии один.
    Последняя цифра сообщения — контрольная с весом 1; предыдущие слева направо имеют
    веса `1, 3, 1, 3, …`. Общая сумма произведений должна делиться на 10.
    Рассмотрите все допустимые сообщения. Если оно одно, выведите его; если их несколько —
    `AMBIGUOUS`; если ни одного — `INVALID`. Сохраняйте ведущие нули.
    У каждого блока не больше трёх кандидатов; блоков с несколькими кандидатами не больше двух.
    Блок без кандидатов возможен. Функции получения кандидатов и проверки суммы уже готовы.''',
    '''В первой строке `n length`. Следующие десять строк — коды цифр от 0 до 9 по порядку.
    Затем `n` строк — принятые блоки. Все слова имеют длину `length`.''',
    'Восстановленное сообщение, `AMBIGUOUS` или `INVALID`.',
    '`2 ≤ n ≤ 2 000`, `4 ≤ length ≤ 64`. Гарантии количества кандидатов выполнены.',
    [('2 4\n0000\n0001\n0010\n0011\n0100\n0101\n0110\n0111\n1000\n1001\n1010\n0111\n', 'INVALID\n'),
     ('2 6\n000000\n000111\n011001\n011110\n101010\n101101\n110011\n110100\n111111\n111000\n000000\n000000\n', '00\n')],
    'def rescue(candidates):',
    '''if any(not items for items in candidates):
        return 'INVALID'
    fixed = [items[0] for items in candidates]
    ambiguous = [i for i, items in enumerate(candidates) if len(items) > 1]
    answers = set()
    def visit(step):
        if step == len(ambiguous):
            number = ''.join(fixed)
            if valid_message(number):
                answers.add(number)
            return
        position = ambiguous[step]
        for digit in candidates[position]:
            fixed[position] = digit
            visit(step+1)
    visit(0)
    if not answers:
        return 'INVALID'
    return next(iter(answers)) if len(answers) == 1 else 'AMBIGUOUS' ''',
    '''n, length = map(int, input().split())
    codes = [input().strip() for _ in range(10)]
    blocks = [input().strip() for _ in range(n)]
    print(rescue(make_candidates(blocks, codes)))''', head=RESCUE_HEAD,
    todo='Переберите варианты только неоднозначных позиций и проверьте сообщения целиком.'))

# A compact codebook with one deliberately confusable pair (digits 0 and 5).
RESCUE_CODES = [''] * 10
RESCUE_CODES[0] = '0' * 14
RESCUE_CODES[5] = '11' + '0' * 12
for _index, _digit in enumerate(d for d in range(10) if d not in (0, 5)):
    RESCUE_CODES[_digit] = '00111' + ''.join(bit * 3 for bit in f'{_index:03b}')


def rescue_input(blocks, codes=RESCUE_CODES):
    return f'{len(blocks)} {len(codes[0])}\n' + '\n'.join(codes + list(blocks)) + '\n'


SPECS[-1]['examples'] = [
    (rescue_input([RESCUE_CODES[0], RESCUE_CODES[0]]), '00\n'),
    (rescue_input(['10' + '0' * 12] * 2), 'AMBIGUOUS\n'),
]
