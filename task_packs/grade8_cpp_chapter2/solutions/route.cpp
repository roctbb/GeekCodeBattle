#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    char commands[201];
    cin.getline(commands, 201);
    int x = 0, y = 0, returned = 0;
    for (int i = 0; commands[i]; i++) {
        switch (commands[i]) {
            case 'N': y++; break;
            case 'S': y--; break;
            case 'E': x++; break;
            case 'W': x--; break;
        }
        if (x == 0 && y == 0 && returned == 0) returned = i + 1;
    }
    cout << x << ' ' << y << ' ' << returned << '\n';
}
