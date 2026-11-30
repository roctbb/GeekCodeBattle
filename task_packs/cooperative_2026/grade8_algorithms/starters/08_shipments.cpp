#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

const int MAX_N = 100000;

long long weights[MAX_N];

long long count_shipments(const long long weights[], int n, long long limit) {
    // TODO: Посчитайте все допустимые непустые окна, включая окна из нулевых весов.
    throw logic_error("Заполните функцию");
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
