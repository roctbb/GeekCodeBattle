#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

const int MAX_N = 100000;

int kinds[MAX_N];
int frequency[MAX_N + 1] = {};

void shortest_cover(const int kinds[], int n, int k, int &answer_left, int &answer_right) {
    int left = 0, distinct = 0, best_length = n+1;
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
    }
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
