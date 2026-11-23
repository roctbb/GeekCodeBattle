#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int changes(int n) {
    int previous = n % 10;
    int result = 0;
    n /= 10;
    while (n > 0) {
        int current = n % 10;
        if (current != previous) result++;
        previous = current;
        n /= 10;
    }
    return result;
}
int main() {
    int n;
    cin >> n;
    cout << changes(n) << '\n';
}
