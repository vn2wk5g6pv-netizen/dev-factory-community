"""Opt-in test identifiers and exception types, never exception messages.

Identifiers can themselves be sensitive. This is a conservative format parser,
not a guarantee that a summary is suitable for sharing with a model provider.
"""

import re


_NAME = r'[A-Za-z_][A-Za-z0-9_]*'
_QUALIFIED = rf'{_NAME}(?:\.{_NAME})*'
_UNITTEST = re.compile(rf'(?:FAIL|ERROR): ({_NAME}) \(({_QUALIFIED})\)')
_PYTEST = re.compile(rf'(?:[A-Za-z0-9_][A-Za-z0-9_.-]*/)*'
                     rf'[A-Za-z0-9_][A-Za-z0-9_.-]*\.py(?:::{_NAME})*')
_EXCEPTION = re.compile(rf'({_QUALIFIED})(?::|$)')
_SPECIAL_EXCEPTIONS = {'Failed', 'KeyboardInterrupt', 'SystemExit', 'GeneratorExit',
                       'StopIteration', 'StopAsyncIteration', 'ExceptionGroup',
                       'BaseExceptionGroup'}


def check_summary(output: str) -> str:
    """Return at most ten distinct ASCII records within a 2 KiB budget."""
    entries = []

    def add(label, value):
        entry = f'{label}: {value}'
        if (entry not in entries and len(entries) < 10
                and len('\n'.join([*entries, entry])) <= 2048):
            entries.append(entry)

    def exception(text):
        match = _EXCEPTION.match(text)
        if match:
            name = match[1].rsplit('.', 1)[-1]
            if name.endswith(('Error', 'Exception')) or name in _SPECIAL_EXCEPTIONS:
                add('Exception', match[1])

    for line in output.splitlines():
        match = _UNITTEST.fullmatch(line)
        if match:
            method, scope = match.groups()
            identifier = scope if scope.endswith('.' + method) else scope + '.' + method
            add('Test', identifier)
            continue
        if line.startswith(('FAILED ', 'ERROR ')):
            node, _, detail = line.partition(' ')[2].partition(' - ')
            if _PYTEST.fullmatch(node):
                add('Test', node)
                exception(detail)
            continue
        exception(re.sub(r'^E[ \t]+', '', line))

    return '\n'.join(entries) or 'No recognized failing test identifiers or exception types.'
