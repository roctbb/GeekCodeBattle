#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int n, m, a[100][100], best = 0, best_sum = 0;
    cin >> n >> m;
    for (int i = 0; i < n; i++) {
        int sum = 0;
        for (int j = 0; j < m; j++) { cin >> a[i][j]; sum += a[i][j]; }
        if (i == 0 || sum > best_sum) { best_sum = sum; best = i; }
    }
    for (int j = 0; j < m; j++) {
        int temporary = a[0][j];
        a[0][j] = a[best][j];
        a[best][j] = temporary;
    }
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < m; j++) cout << (j ? " " : "") << a[i][j];
        cout << '\n';
    }
}
