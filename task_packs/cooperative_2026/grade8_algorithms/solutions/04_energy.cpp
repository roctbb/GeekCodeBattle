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
    prefix_sum[0] = 0;
    prefix_negative[0] = 0;
    for (int i = 1; i <= n; ++i) {
        prefix_sum[i] = prefix_sum[i-1]+energy[i];
        prefix_negative[i] = prefix_negative[i-1]+(energy[i] < 0);
    }
    for (int i = 0; i < q; ++i) {
        answer_sum[i] = prefix_sum[query_right[i]]-prefix_sum[query_left[i]-1];
        answer_negative[i] = prefix_negative[query_right[i]]-prefix_negative[query_left[i]-1];
    }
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
