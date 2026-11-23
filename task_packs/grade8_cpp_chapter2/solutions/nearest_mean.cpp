#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

long long magnitude(long long x) { return x < 0 ? -x : x; }
int main() {
    int n;
    static int a[100000];
    cin >> n;
    long long total = 0;
    for (int i = 0; i < n; i++) { cin >> a[i]; total += a[i]; }
    int best = 0;
    long long distance = magnitude(1LL * a[0] * n - total);
    for (int i = 1; i < n; i++) {
        long long current = magnitude(1LL * a[i] * n - total);
        if (current < distance) { distance = current; best = i; }
    }
    cout << best + 1 << '\n';
}
