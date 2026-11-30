#include <iostream>
#include <cstring>
#include <stdexcept>
#include <algorithm>
using namespace std;

long long count_parts(long long length, long long limit) {
    if (length <= limit) return 1;
    long long left = length / 2;
    return count_parts(left, limit) + count_parts(length-left, limit);
}

int main() {
    long long n, k;
    cin >> n >> k;
    cout << count_parts(n, k) << '\n';
}
