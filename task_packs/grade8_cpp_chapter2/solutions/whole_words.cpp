#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int length(const char s[]) { int n = 0; while (s[n]) n++; return n; }
int main() {
    char text[201], pattern[21], replacement[21];
    cin.getline(text, 201);
    cin.getline(pattern, 21);
    cin.getline(replacement, 21);
    int size = length(pattern), i = 0;
    while (text[i]) {
        if (text[i] == ' ') { cout << ' '; i++; continue; }
        int end = i;
        while (text[end] && text[end] != ' ') end++;
        bool matches = end - i == size;
        for (int j = 0; matches && j < size; j++) if (text[i + j] != pattern[j]) matches = false;
        if (matches) cout << replacement;
        else for (int j = i; j < end; j++) cout << text[j];
        i = end;
    }
    cout << '\n';
}
