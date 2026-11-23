#include <iostream>
#include <iomanip>
#include <string>
using namespace std;

int word_count(const string& line) {
    int result = 0;
    bool inside = false;
    for (int i = 0; i < int(line.size()); i++) {
        char c = line[i];
        if (c == ' ' || c == '\t') inside = false;
        else { if (!inside) result++; inside = true; }
    }
    return result;
}
int main() {
    string line;
    int row = 0, blocks = 0, start = 0, words = 0;
    int best_start = 0, best_end = 0, best_words = 0;
    while (getline(cin, line)) {
        row++;
        int count = word_count(line);
        if (count > 0) {
            if (words == 0) { blocks++; start = row; }
            words += count;
            if (words > best_words) { best_words = words; best_start = start; best_end = row; }
        } else words = 0;
    }
    cout << blocks << ' ' << best_start << ' ' << best_end << ' ' << best_words << '\n';
}
