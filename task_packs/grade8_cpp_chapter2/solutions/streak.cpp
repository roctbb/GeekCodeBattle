#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int n;
    cin >> n;
    int previous;
    cin >> previous;
    int start = 1, length = 1, best_start = 1, best_length = 1;
    for (int i = 2; i <= n; i++) {
        int current;
        cin >> current;
        if (current > previous) length++;
        else { start = i; length = 1; }
        if (length > best_length) { best_length = length; best_start = start; }
        previous = current;
    }
    cout << best_length << ' ' << best_start << '\n';
}
