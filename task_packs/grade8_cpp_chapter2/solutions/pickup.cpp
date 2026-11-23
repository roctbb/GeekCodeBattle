#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int a, b, t;
    cin >> a >> b >> t;
    bool opened;
    if (a < b) opened = (a <= t && t < b);
    else opened = (t >= a || t < b);
    cout << (opened ? "OPEN" : "CLOSED") << '\n';
}
