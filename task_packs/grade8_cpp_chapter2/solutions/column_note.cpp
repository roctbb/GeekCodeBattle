#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int main() {
    char encoded[201], decoded[201];
    cin.getline(encoded, 201);
    int width;
    cin >> width;
    int n = 0;
    while (encoded[n]) n++;
    int position = 0;
    for (int col = 0; col < width; col++) {
        for (int i = col; i < n; i += width) decoded[i] = encoded[position++];
    }
    decoded[n] = '\0';
    cout << decoded << '\n';
}
