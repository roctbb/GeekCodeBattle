#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

bool same_shift(const int a[], const int b[], int n, int& shift) {
    shift = b[0] - a[0];
    for (int i = 1; i < n; i++) if (b[i] - a[i] != shift) return false;
    return true;
}
int main() {
    int n, shift;
    static int a[100000], b[100000];
    cin >> n;
    for (int i = 0; i < n; i++) cin >> a[i];
    for (int i = 0; i < n; i++) cin >> b[i];
    if (same_shift(a, b, n, shift)) cout << "SHIFT " << shift << '\n';
    else cout << "BROKEN\n";
}
