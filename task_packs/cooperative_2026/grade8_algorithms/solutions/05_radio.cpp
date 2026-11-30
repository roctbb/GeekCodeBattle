#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

const int MAX_N = 100000;

long long positions[MAX_N];

int largest_group(const long long positions[], int n, long long distance) {
    int left = 0;
    int answer = 0;
    for (int right = 0; right < n; ++right) {
        while (positions[right]-positions[left] > distance) ++left;
        answer = max(answer, right-left+1);
    }
    return answer;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int n;
    long long distance;
    cin >> n >> distance;
    for (int i = 0; i < n; ++i) cin >> positions[i];
    cout << largest_group(positions, n, distance) << '\n';
}
