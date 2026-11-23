#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int n, m, a[100][100];
    cin >> n >> m;
    for (int r = 0; r < n; r++) for (int c = 0; c < m; c++) cin >> a[r][c];
    int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
    for (int r = 0; r < n; r++) {
        for (int c = 0; c < m; c++) {
            int sum = a[r][c], count = 1;
            for (int direction = 0; direction < 4; direction++) {
                int nr = r + dr[direction], nc = c + dc[direction];
                if (nr >= 0 && nr < n && nc >= 0 && nc < m) { sum += a[nr][nc]; count++; }
            }
            cout << (c ? " " : "") << sum / count;
        }
        cout << '\n';
    }
}
