#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;



int bridge_length;
bool broken[82] = {};
long long memo[82]; // -1 означает, что ответ ещё не вычислен.

long long ways(int position) {
    if (position > bridge_length || broken[position]) return 0;
    if (position == bridge_length) return 1;
    if (memo[position] != -1) return memo[position];
    memo[position] = ways(position+1)+ways(position+2);
    return memo[position];
}

int main() {
    int b;
    cin >> bridge_length >> b;
    for (int i = 0; i < b; ++i) {
        int position;
        cin >> position;
        broken[position] = true;
    }
    fill(memo, memo+82, -1);
    cout << ways(0) << '\n';
}
