#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

void order_ends(int& a, int& b) {
    if (a > b) {
        int temporary = a;
        a = b;
        b = temporary;
    }
}
int main() {
    int a, b, c, d;
    cin >> a >> b >> c >> d;
    order_ends(a, b);
    order_ends(c, d);
    int left = a > c ? a : c;
    int right = b < d ? b : d;
    if (left > right) cout << "EMPTY\n";
    else cout << left << ' ' << right << '\n';
}
