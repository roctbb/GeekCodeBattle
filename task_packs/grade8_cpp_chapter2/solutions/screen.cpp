#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

void dimensions(long long n, long long& rows, long long& cols) {
    rows = 1;
    for (long long d = 1; d <= n / d; d++) if (n % d == 0) rows = d;
    cols = n / rows;
}
int main() {
    int q;
    cin >> q;
    while (q--) {
        long long n, rows, cols;
        cin >> n;
        dimensions(n, rows, cols);
        cout << rows << ' ' << cols << ' ' << 2 * (rows + cols) << '\n';
    }
}
