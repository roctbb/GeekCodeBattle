#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int n;
    static int a[100000];
    cin >> n;
    for (int i = 0; i < n; i++) cin >> a[i];
    for (int i = 0; i < n; i++) {
        int result = a[i];
        if (i < n - 1 && a[i] > 0) result--;
        if (i > 0 && a[i - 1] > 0) result++;
        cout << (i ? " " : "") << result;
    }
    cout << '\n';
}
