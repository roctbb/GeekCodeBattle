#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

const int MAX_N = 100000;

int kinds[MAX_N];
int frequency[MAX_N + 1] = {};

int max_kits(const int kinds[], int n, int k) {
    for (int i = 0; i < n; ++i) ++frequency[kinds[i]];
    int answer = n;
    for (int type = 1; type <= k; ++type) answer = min(answer, frequency[type]);
    return answer;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int n, k;
    cin >> n >> k;
    for (int i = 0; i < n; ++i) cin >> kinds[i];
    cout << max_kits(kinds, n, k) << '\n';
}
