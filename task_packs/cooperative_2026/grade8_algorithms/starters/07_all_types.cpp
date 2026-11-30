#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

const int MAX_N = 100000;

int kinds[MAX_N];
int frequency[MAX_N + 1] = {};

void shortest_cover(const int kinds[], int n, int k, int &answer_left, int &answer_right) {
    // TODO: Найдите минимальное окно со всеми типами; верните границы через ссылки.
    throw logic_error("Заполните функцию");
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int n, k, left, right;
    cin >> n >> k;
    for (int i = 0; i < n; ++i) cin >> kinds[i];
    shortest_cover(kinds, n, k, left, right);
    if (left == 0) cout << 0 << '\n';
    else cout << left << ' ' << right << '\n';
}
