#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;



int bridge_length;
bool broken[82] = {};
long long memo[82]; // -1 означает, что ответ ещё не вычислен.

long long ways(int position) {
    // TODO: Опишите базовые случаи и переходы; сохраняйте вычисленные ответы в memo.
    throw logic_error("Заполните функцию");
}

int main() {
    int b;
    cin >> bridge_length >> b;
    for (int i = 0; i < b; ++i) {
        int position;
        cin >> position;
        broken[position] = true;
    }
    fill(memo, memo+82, -1);
    cout << ways(0) << '\n';
}
