#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;



const int MAX_TEXT = 200000;
char text[MAX_TEXT + 1], content[MAX_TEXT + 1];
int field_end[MAX_TEXT + 1], content_size = 0, field_count = 0;

// Готовые функции. Хранение полей и формат вывода реализованы за вас.
void append_char(char ch) { content[content_size++] = ch; }
void finish_field() { field_end[field_count++] = content_size; }

void parse_fields(const char line[], int n) {
    // TODO: Реализуйте автомат и вызывайте append_char / finish_field; вывод уже готов.
    throw logic_error("Заполните функцию");
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    cin.getline(text, MAX_TEXT + 1);
    parse_fields(text, static_cast<int>(strlen(text)));
    cout << field_count << '\n';
    int start = 0;
    for (int i = 0; i < field_count; ++i) {
        cout << field_end[i]-start << ':';
        for (int j = start; j < field_end[i]; ++j) cout << content[j];
        cout << '\n';
        start = field_end[i];
    }
}
