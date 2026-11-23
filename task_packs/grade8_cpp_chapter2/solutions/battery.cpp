#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int s, d;
    cin >> s >> d;
    int result = s + d;
    if (result < 0) result = 0;
    if (result > 100) result = 100;
    cout << result << ' ' << result - s << '\n';
}
