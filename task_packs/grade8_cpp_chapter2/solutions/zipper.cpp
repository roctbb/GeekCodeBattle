#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int string_length(const char s[]) {
    int n = 0;
    while (s[n]) n++;
    return n;
}
int main() {
    char a[201], b[201];
    cin.getline(a, 201);
    cin.getline(b, 201);
    int n = string_length(a), m = string_length(b);
    for (int i = 0; i < n || i < m; i++) {
        if (i < n) cout << a[i];
        if (i < m) cout << b[i];
    }
    cout << '\n';
}
