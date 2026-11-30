#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

const int MAX_N = 100000;

long long energy[MAX_N + 1], prefix_sum[MAX_N + 1], answer_sum[MAX_N];
int prefix_negative[MAX_N + 1], query_left[MAX_N], query_right[MAX_N], answer_negative[MAX_N];
// energy[1..n] и query_left/right[0..q-1] уже заполнены.
// Заполните answer_sum[0..q-1] и answer_negative[0..q-1].

void energy_summary(int n, int q) {
    // TODO: Постройте два префиксных массива и заполните ответы на запросы.
    throw logic_error("Заполните функцию");
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int n, q;
    cin >> n;
    for (int i = 1; i <= n; ++i) cin >> energy[i];
    cin >> q;
    for (int i = 0; i < q; ++i) cin >> query_left[i] >> query_right[i];
    energy_summary(n, q);
    for (int i = 0; i < q; ++i) cout << answer_sum[i] << ' ' << answer_negative[i] << '\n';
}
