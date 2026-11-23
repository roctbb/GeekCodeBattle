#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int n, m;
    cin >> n >> m;
    for (int row = 0; row < n; row++) {
        for (int col = 0; col < m; col++) {
            cout << (col == row % m ? '#' : '.');
        }
        cout << '\n';
    }
}
