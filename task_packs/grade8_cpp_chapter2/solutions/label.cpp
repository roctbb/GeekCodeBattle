#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    int width;
    cin >> width;
    cin.ignore(10000, '\n');
    char text[201];
    cin.getline(text, 201);
    int length = 0;
    while (text[length]) length++;
    for (int i = 0; i < width; i++) {
        cout << (i < length ? text[i] : '.');
    }
    cout << '\n';
}
