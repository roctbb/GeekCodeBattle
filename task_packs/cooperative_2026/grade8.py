"""Nine C++17 problems using the chapter's arrays, recursion and linear passes."""
from common import problem

TITLE = '8 класс · Алгоритмы снабжения колонии · Кооператив'
SLUG = 'grade8_algorithms'
DESCRIPTION = '9 задач на C++17: подсчёт значений, рекурсия, префиксные суммы, два указателя и конечные автоматы. По 3 задачи каждого уровня.'
SPECS = []
HEAD = '''
#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

const int MAX_N = 100000;
'''

SPECS.append(problem(
    '01_kits', 'Ремонтные комплекты', 'easy', 'Подсчёт значений',
    '''На складе находятся детали `k` типов, пронумерованных от 1 до `k`.
    Для одного ремонтного комплекта нужна ровно одна деталь каждого типа.
    Каждую деталь можно использовать только в одном комплекте. Найдите максимальное
    число полных комплектов. Если хотя бы одного типа нет, ответ равен нулю.''',
    'В первой строке `n k`. Во второй — `n` номеров типов деталей.',
    'Одно целое число — максимальное число полных комплектов.',
    '`1 ≤ n ≤ 100 000`, `1 ≤ k ≤ 100 000`, каждый номер от `1` до `k`. Требуется `O(n + k)` времени.',
    [('8 3\n1 2 3 1 2 3 1 1\n', '2\n'), ('4 3\n1 1 2 2\n', '0\n')],
    'int max_kits(const int kinds[], int n, int k)',
    '''for (int i = 0; i < n; ++i) ++frequency[kinds[i]];
    int answer = n;
    for (int type = 1; type <= k; ++type) answer = min(answer, frequency[type]);
    return answer;''',
    '''int main() {
        ios::sync_with_stdio(false);
        cin.tie(nullptr);
        int n, k;
        cin >> n >> k;
        for (int i = 0; i < n; ++i) cin >> kinds[i];
        cout << max_kits(kinds, n, k) << '\\n';
    }''', head=HEAD+'\nint kinds[MAX_N];\nint frequency[MAX_N + 1] = {};\n',
    todo='Посчитайте детали каждого типа в frequency и найдите число комплектов.'))

SPECS.append(problem(
    '02_alarms', 'Эпизоды тревоги', 'easy', 'Автомат из двух состояний',
    '''Датчик сообщает показания по порядку. Тревожным считается измерение **строго больше**
    порога `t`. Один эпизод тревоги — максимальная непустая серия соседних тревожных
    измерений. Между двумя эпизодами есть хотя бы одно измерение не больше порога.
    Посчитайте эпизоды. Серии в самом начале и конце записи тоже учитываются.''',
    'В первой строке `n t`. Во второй — `n` целых показаний.',
    'Одно число — количество эпизодов тревоги.',
    '`1 ≤ n ≤ 100 000`, показания и порог по модулю не больше `10⁹`.',
    [('8 5\n6 7 5 9 1 8 8 8\n', '3\n'), ('3 0\n0 0 0\n', '0\n')],
    'int count_alarms(const long long values[], int n, long long threshold)',
    '''bool alarm = false;
    int answer = 0;
    for (int i = 0; i < n; ++i) {
        bool next_alarm = values[i] > threshold;
        if (next_alarm && !alarm) ++answer;
        alarm = next_alarm;
    }
    return answer;''',
    '''int main() {
        ios::sync_with_stdio(false);
        cin.tie(nullptr);
        int n;
        long long threshold;
        cin >> n >> threshold;
        for (int i = 0; i < n; ++i) cin >> values[i];
        cout << count_alarms(values, n, threshold) << '\\n';
    }''', head=HEAD+'\nlong long values[MAX_N];\n',
    todo='Храните состояние датчика и считайте начала новых эпизодов.'))

SPECS.append(problem(
    '03_antenna', 'Складная антенна', 'easy', 'Рекурсивное разбиение',
    '''Антенну длины `n` нужно разделить на секции длиной не больше `k`.
    Действует строгое правило: секцию длины `length > k` делят на две части
    `⌊length/2⌋` и `⌈length/2⌉`, затем к каждой части применяют то же правило.
    Секцию длины не больше `k` больше не делят. Посчитайте итоговое количество секций.
    Требуется результат именно этого деления, а не произвольное разбиение на минимум частей.''',
    'Два целых числа `n k`.',
    'Одно число — количество секций после завершения всех делений.',
    '`1 ≤ n, k ≤ 100 000`. Наибольшая глубина рекурсии меньше 20.',
    [('10 3\n', '4\n'), ('6 6\n', '1\n')],
    'long long count_parts(long long length, long long limit)',
    '''if (length <= limit) return 1;
    long long left = length / 2;
    return count_parts(left, limit) + count_parts(length-left, limit);''',
    '''int main() {
        long long n, k;
        cin >> n >> k;
        cout << count_parts(n, k) << '\\n';
    }''', head=HEAD.replace('const int MAX_N = 100000;', ''), todo='Опишите базовый случай и сложите результаты двух рекурсивных вызовов.'))

SPECS.append(problem(
    '04_energy', 'Сводка энергосети', 'medium', 'Два префиксных массива',
    '''Регистратор записал изменения энергии за `n` минут. Отрицательное значение означает
    расход, положительное — поступление, ноль — отсутствие изменения. Для каждого запроса
    `[l, r]` найдите сумму изменений и число минут с **отрицательным** значением.
    Обе границы входят в запрос; минуты нумеруются с единицы.''',
    '''В первой строке `n`. Во второй — `n` изменений энергии. Затем число запросов `q`
    и `q` строк с парами `l r`.''',
    'Для каждого запроса отдельная строка: сумма изменений и количество отрицательных значений.',
    '`1 ≤ n, q ≤ 100 000`, `|a[i]| ≤ 10⁹`, `1 ≤ l ≤ r ≤ n`. Требуется `O(n + q)` времени. Для сумм нужен `long long`.',
    [('5\n4 -2 0 -7 5\n3\n1 5\n2 4\n3 3\n', '0 2\n-9 2\n0 0\n'),
     ('1\n-1000000000\n1\n1 1\n', '-1000000000 1\n')],
    'void energy_summary(int n, int q)',
    '''prefix_sum[0] = 0;
    prefix_negative[0] = 0;
    for (int i = 1; i <= n; ++i) {
        prefix_sum[i] = prefix_sum[i-1]+energy[i];
        prefix_negative[i] = prefix_negative[i-1]+(energy[i] < 0);
    }
    for (int i = 0; i < q; ++i) {
        answer_sum[i] = prefix_sum[query_right[i]]-prefix_sum[query_left[i]-1];
        answer_negative[i] = prefix_negative[query_right[i]]-prefix_negative[query_left[i]-1];
    }''',
    '''int main() {
        ios::sync_with_stdio(false);
        cin.tie(nullptr);
        int n, q;
        cin >> n;
        for (int i = 1; i <= n; ++i) cin >> energy[i];
        cin >> q;
        for (int i = 0; i < q; ++i) cin >> query_left[i] >> query_right[i];
        energy_summary(n, q);
        for (int i = 0; i < q; ++i) cout << answer_sum[i] << ' ' << answer_negative[i] << '\\n';
    }''', head=HEAD+'''
long long energy[MAX_N + 1], prefix_sum[MAX_N + 1], answer_sum[MAX_N];
int prefix_negative[MAX_N + 1], query_left[MAX_N], query_right[MAX_N], answer_negative[MAX_N];
// energy[1..n] и query_left/right[0..q-1] уже заполнены.
// Заполните answer_sum[0..q-1] и answer_negative[0..q-1].
''', todo='Постройте два префиксных массива и заполните ответы на запросы.'))

SPECS.append(problem(
    '05_radio', 'Зона радиосвязи', 'medium', 'Два указателя в отсортированном массиве',
    '''Маяки стоят на прямой, их координаты уже записаны по неубыванию. Найдите
    максимальное число маяков, которые можно объединить в группу так, чтобы расстояние
    между крайними было **не больше** `D`. Маяки с одинаковыми координатами считаются
    разными. Достаточно вывести размер группы, её состав восстанавливать не нужно.''',
    'В первой строке `n D`. Во второй — `n` отсортированных координат.',
    'Максимальное число маяков в подходящей группе.',
    '`1 ≤ n ≤ 100 000`, `0 ≤ D ≤ 10¹⁸`, `0 ≤ x[i] ≤ 10¹⁸`. Требуется `O(n)` времени.',
    [('6 3\n0 1 3 4 8 9\n', '3\n'), ('4 0\n5 5 5 7\n', '3\n')],
    'int largest_group(const long long positions[], int n, long long distance)',
    '''int left = 0;
    int answer = 0;
    for (int right = 0; right < n; ++right) {
        while (positions[right]-positions[left] > distance) ++left;
        answer = max(answer, right-left+1);
    }
    return answer;''',
    '''int main() {
        ios::sync_with_stdio(false);
        cin.tie(nullptr);
        int n;
        long long distance;
        cin >> n >> distance;
        for (int i = 0; i < n; ++i) cin >> positions[i];
        cout << largest_group(positions, n, distance) << '\\n';
    }''', head=HEAD+'\nlong long positions[MAX_N];\n',
    todo='Поддерживайте допустимую группу двумя указателями и найдите её максимальный размер.'))

SPECS.append(problem(
    '06_bridge', 'Разрушенный мост', 'medium', 'Рекурсия с мемоизацией',
    '''Робот начинает в позиции 0 и должен попасть ровно в позицию `n`.
    За один ход он перемещается вперёд на одну или две позиции. Часть позиций разрушена:
    на них наступать нельзя, но перепрыгивать разрешено. Посчитайте способы прохода.
    Порядок шагов имеет значение. Стартовая позиция цела, конечная может быть разрушена.
    Если пройти невозможно, ответ равен нулю.''',
    '''В первой строке `n b`. Далее `b` различных номеров разрушенных позиций
    от 1 до `n`; при `b = 0` номеров нет.''',
    'Количество способов пройти мост.',
    '`1 ≤ n ≤ 80`, `0 ≤ b ≤ n`. Ответ помещается в `long long`.',
    [('4 1\n2\n', '1\n'), ('5 0\n', '8\n')],
    'long long ways(int position)',
    '''if (position > bridge_length || broken[position]) return 0;
    if (position == bridge_length) return 1;
    if (memo[position] != -1) return memo[position];
    memo[position] = ways(position+1)+ways(position+2);
    return memo[position];''',
    '''int main() {
        int b;
        cin >> bridge_length >> b;
        for (int i = 0; i < b; ++i) {
            int position;
            cin >> position;
            broken[position] = true;
        }
        fill(memo, memo+82, -1);
        cout << ways(0) << '\\n';
    }''', head=HEAD.replace('const int MAX_N = 100000;', '')+'''
int bridge_length;
bool broken[82] = {};
long long memo[82]; // -1 означает, что ответ ещё не вычислен.
''', todo='Опишите базовые случаи и переходы; сохраняйте вычисленные ответы в memo.'))

SPECS.append(problem(
    '07_all_types', 'Всё для ремонта', 'hard', 'Частоты внутри скользящего окна',
    '''По ленте идут детали типов от 1 до `k`. Выберите самый короткий непрерывный
    участок, содержащий хотя бы одну деталь каждого типа. Если подходящих участков
    одинаковой минимальной длины несколько, выберите самый левый.
    Если собрать все типы невозможно, выведите `0`.''',
    'В первой строке `n k`. Во второй — `n` номеров типов.',
    'Номера первого и последнего элементов выбранного участка с единицы; либо одно число `0`.',
    '`1 ≤ n, k ≤ 100 000`, типы от `1` до `k`. Требуется `O(n + k)` времени.',
    [('5 3\n1 2 1 3 2\n', '2 4\n'), ('4 3\n1 2 2 1\n', '0\n')],
    'void shortest_cover(const int kinds[], int n, int k, int &answer_left, int &answer_right)',
    '''int left = 0, distinct = 0, best_length = n+1;
    answer_left = answer_right = 0;
    for (int right = 0; right < n; ++right) {
        if (frequency[kinds[right]]++ == 0) ++distinct;
        while (distinct == k) {
            if (right-left+1 < best_length) {
                best_length = right-left+1;
                answer_left = left+1;
                answer_right = right+1;
            }
            if (--frequency[kinds[left++]] == 0) --distinct;
        }
    }''',
    '''int main() {
        ios::sync_with_stdio(false);
        cin.tie(nullptr);
        int n, k, left, right;
        cin >> n >> k;
        for (int i = 0; i < n; ++i) cin >> kinds[i];
        shortest_cover(kinds, n, k, left, right);
        if (left == 0) cout << 0 << '\\n';
        else cout << left << ' ' << right << '\\n';
    }''', head=HEAD+'\nint kinds[MAX_N];\nint frequency[MAX_N + 1] = {};\n',
    todo='Найдите минимальное окно со всеми типами; верните границы через ссылки.'))

SPECS.append(problem(
    '08_shipments', 'Сколько допустимых отправок?', 'hard', 'Подсчёт всех допустимых окон',
    '''Грузы идут в фиксированном порядке. Отправкой считается непустой непрерывный
    участок ленты. Его можно перевезти, если сумма весов **не больше** `S`.
    Посчитайте все допустимые отправки. Пересекающиеся участки считаются отдельно.
    Веса неотрицательны: грузы нулевого веса тоже занимают место в последовательности.
    Например, при весах `0 0` и `S = 0` подходят три участка.''',
    'В первой строке `n S`. Во второй — `n` весов.',
    'Число допустимых непустых участков.',
    '`1 ≤ n ≤ 100 000`, `0 ≤ S ≤ 10¹⁴`, `0 ≤ a[i] ≤ 10⁹`. Требуется `O(n)` времени. Ответ — `long long`.',
    [('4 3\n1 2 0 3\n', '8\n'), ('2 0\n0 0\n', '3\n')],
    'long long count_shipments(const long long weights[], int n, long long limit)',
    '''int left = 0;
    long long sum = 0, answer = 0;
    for (int right = 0; right < n; ++right) {
        sum += weights[right];
        while (sum > limit) sum -= weights[left++];
        answer += right-left+1;
    }
    return answer;''',
    '''int main() {
        ios::sync_with_stdio(false);
        cin.tie(nullptr);
        int n;
        long long limit;
        cin >> n >> limit;
        for (int i = 0; i < n; ++i) cin >> weights[i];
        cout << count_shipments(weights, n, limit) << '\\n';
    }''', head=HEAD+'\nlong long weights[MAX_N];\n',
    todo='Посчитайте все допустимые непустые окна, включая окна из нулевых весов.'))

CSV_HEAD = HEAD.replace('const int MAX_N = 100000;', '')+'''
const int MAX_TEXT = 200000;
char text[MAX_TEXT + 1], content[MAX_TEXT + 1];
int field_end[MAX_TEXT + 1], content_size = 0, field_count = 0;

// Готовые функции. Хранение полей и формат вывода реализованы за вас.
void append_char(char ch) { content[content_size++] = ch; }
void finish_field() { field_end[field_count++] = content_size; }
'''
SPECS.append(problem(
    '09_quotes', 'Кавычки внутри кавычек', 'hard', 'Конечный автомат и экранирование',
    '''Разберите одну корректную текстовую запись. Поля отделяются точкой с запятой.
    Поле может быть взято в двойные кавычки: тогда точки с запятой внутри — обычный текст,
    а две подряд двойные кавычки `""` внутри поля обозначают одну кавычку в его содержимом.
    Внешние кавычки в результат не входят. Поле без внешних кавычек не содержит кавычек.
    После закрывающей внешней кавычки идёт разделитель или конец строки.
    Пустые поля разрешены, в том числе в конце. Пустая строка означает одно пустое поле.
    Все пробелы в содержимом полей сохраняются. Вложенных полей и переводов строки внутри поля нет.

    В шаблоне готовы `append_char(ch)` — добавить символ в текущее поле, и
    `finish_field()` — закончить поле, даже пустое. В конце записи завершите последнее поле.''',
    'Одна строка длины от 0 до 200 000. Символы — печатные ASCII, включая пробел. Запись всегда корректна.',
    '''Сначала число полей. Затем каждое поле на отдельной строке в формате `длина:содержимое`.
    Например, пустое поле записывается `0:`, поле из одного пробела — `1: `.
    Число и двоеточие служат только форматом вывода и не входят в содержимое.''',
    'Длина входной строки не больше `200 000`. Требуется `O(n)` времени.',
    [('a;"b;c";\n', '3\n1:a\n3:b;c\n0:\n'), ('"a""b";x\n', '2\n3:a"b\n1:x\n')],
    'void parse_fields(const char line[], int n)',
    '''bool quoted = false;
    for (int i = 0; i < n; ++i) {
        char ch = line[i];
        if (ch == '"') {
            if (quoted && i+1 < n && line[i+1] == '"') {
                append_char('"');
                ++i;
            } else quoted = !quoted;
        } else if (ch == ';' && !quoted) finish_field();
        else append_char(ch);
    }
    finish_field();''',
    '''int main() {
        ios::sync_with_stdio(false);
        cin.tie(nullptr);
        cin.getline(text, MAX_TEXT + 1);
        parse_fields(text, static_cast<int>(strlen(text)));
        cout << field_count << '\\n';
        int start = 0;
        for (int i = 0; i < field_count; ++i) {
            cout << field_end[i]-start << ':';
            for (int j = start; j < field_end[i]; ++j) cout << content[j];
            cout << '\\n';
            start = field_end[i];
        }
    }''', head=CSV_HEAD, todo='Реализуйте автомат и вызывайте append_char / finish_field; вывод уже готов.'))
