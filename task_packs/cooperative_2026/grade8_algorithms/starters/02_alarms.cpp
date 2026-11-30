#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

const int MAX_N = 100000;

long long values[MAX_N];

int count_alarms(const long long values[], int n, long long threshold) {
    // TODO: Храните состояние датчика и считайте начала новых эпизодов.
    throw logic_error("Заполните функцию");
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int n;
    long long threshold;
    cin >> n >> threshold;
    for (int i = 0; i < n; ++i) cin >> values[i];
    cout << count_alarms(values, n, threshold) << '\n';
}
