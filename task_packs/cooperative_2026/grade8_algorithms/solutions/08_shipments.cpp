#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

const int MAX_N = 100000;

long long weights[MAX_N];

long long count_shipments(const long long weights[], int n, long long limit) {
    int left = 0;
    long long sum = 0, answer = 0;
    for (int right = 0; right < n; ++right) {
        sum += weights[right];
        while (sum > limit) sum -= weights[left++];
        answer += right-left+1;
    }
    return answer;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int n;
    long long limit;
    cin >> n >> limit;
    for (int i = 0; i < n; ++i) cin >> weights[i];
    cout << count_shipments(weights, n, limit) << '\n';
}
