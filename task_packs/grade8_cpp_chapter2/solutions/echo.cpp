#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    char text[201];
    cin.getline(text, 201);
    for (int i = 0; text[i]; i++) {
        if (i == 0 || text[i] != text[i - 1]) cout << text[i];
    }
    cout << '\n';
}
