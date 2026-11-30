#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

const int MAX_N = 100000;

long long positions[MAX_N];

int largest_group(const long long positions[], int n, long long distance) {
    // TODO: Поддерживайте допустимую группу двумя указателями и найдите её максимальный размер.
    throw logic_error("Заполните функцию");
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
