#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int product_of_digits(int n) {
    int result = 1;
    do { result *= n % 10; n /= 10; } while (n > 0);
    return result;
}
int main() {
    int n, steps = 0;
    cin >> n;
    while (n >= 10) { n = product_of_digits(n); steps++; }
    cout << n << ' ' << steps << '\n';
}
