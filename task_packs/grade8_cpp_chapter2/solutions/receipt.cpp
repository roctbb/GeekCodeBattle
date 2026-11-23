#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int n, discount;
    cin >> n >> discount;
    long long total = 0;
    for (int i = 0; i < n; i++) {
        long long quantity, price;
        cin >> quantity >> price;
        total += quantity * price;
    }
    long long paid = total * (100 - discount) / 100;
    cout << paid / 100 << '.' << setw(2) << setfill('0') << paid % 100 << '\n';
}
