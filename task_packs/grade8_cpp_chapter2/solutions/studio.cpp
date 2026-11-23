#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int n;
    long long d, a[1000];
    cin >> n >> d;
    for (int i = 0; i < n; i++) cin >> a[i];
    for (int i = 0; i < n; i++) {
        int count = 0;
        for (int j = 0; j < n; j++) {
            long long difference = a[i] - a[j];
            if (difference < 0) difference = -difference;
            if (i != j && difference <= d) count++;
        }
        cout << (i ? " " : "") << count;
    }
    cout << '\n';
}
