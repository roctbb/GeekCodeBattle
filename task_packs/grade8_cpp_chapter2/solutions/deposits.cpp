#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int n;
    long long amount, step, total = 0;
    cin >> n >> amount >> step;
    for (int day = 0; day < n; day++) {
        total += amount;
        amount += step;
    }
    cout << total << '\n';
}
