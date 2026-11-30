"""Small, dependency-free authoring helpers for the two cooperative task packs."""
from inspect import cleandoc


def clean(text):
    return cleandoc(text).strip() + '\n'


def problem(key, title, level, topic, body, inputs, outputs, limits, examples,
            signature, answer, wrapper, *, head='', todo='Реализуйте функцию.'):
    """The reference and starter share exactly the same input/output wrapper."""
    language = 'cpp' if signature.startswith(('int ', 'long long ', 'void ')) else 'python'
    if language == 'python':
        solution = clean(head) + '\n\n' if head else ''
        starter = solution
        solution += signature + '\n' + '\n'.join('    ' + line if line else '' for line in clean(answer).splitlines()) + '\n\n' + clean(wrapper)
        starter += signature + '\n    # TODO: ' + todo + '\n    raise NotImplementedError("Заполните функцию")\n\n' + clean(wrapper)
    else:
        prefix = clean(head) + '\n'
        solution = prefix + signature + ' {\n' + '\n'.join('    ' + line if line else '' for line in clean(answer).splitlines()) + '\n}\n\n' + clean(wrapper)
        starter = prefix + signature + ' {\n    // TODO: ' + todo + '\n    throw logic_error("Заполните функцию");\n}\n\n' + clean(wrapper)
    return dict(key=key, title=title, level=level, topic=topic, body=clean(body),
                inputs=clean(inputs), outputs=clean(outputs), limits=limits,
                examples=examples, solution=solution, starter=starter, language=language,
                todo=todo)
