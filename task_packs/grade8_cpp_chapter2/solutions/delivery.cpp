#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    long long n, k;
    cin >> n >> k;
    long long boxes = n / k + (n % k != 0);
    cout << boxes << ' ' << boxes * k - n << '\n';
}
