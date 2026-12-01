export const CPP_TEMPLATE = `#include <iostream>

using namespace std;

int main() {
    // Ваш код здесь

    return 0;
}
`

export const taskStarterCode = (task, language) => typeof task?.starter_code?.[language] === 'string' ? task.starter_code[language] : undefined
export const defaultSourceCode = (language, task) => taskStarterCode(task, language) ?? (language === 'cpp' ? CPP_TEMPLATE : 'print("hello")')
