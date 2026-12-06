import re
from dataclasses import dataclass, field
from typing import List, Dict, Tuple

@dataclass
class Issue:
    line: int
    message: str
    kind: str = 'error'

class LuaChecker:
    # Roblox-специфичные глобалы и сервисы
    ROBLOX_GLOBALS = {
        'game', 'workspace', 'script', 'plugin', 'shared', 'env',
        'Enum', 'Instance', 'Vector3', 'Vector2', 'CFrame', 'Color3',
        'BrickColor', 'UDim', 'UDim2', 'Rect', 'Ray', 'Region3',
        'TweenInfo', 'NumberSequence', 'ColorSequence', 'NumberRange',
        'PhysicalProperties', 'Random', 'tick', 'time', 'wait',
        'spawn', 'delay', 'coroutine', 'task', 'print', 'warn', 'error',
        'tostring', 'tonumber', 'type', 'typeof', 'ipairs', 'pairs',
        'next', 'select', 'unpack', 'rawget', 'rawset', 'rawequal',
        'setmetatable', 'getmetatable', 'require', 'loadstring',
        'pcall', 'xpcall', 'assert', 'collectgarbage',
        'math', 'string', 'table', 'os', 'io', 'bit32',
        'utf8', 'debug', 'RunService', 'Players', 'Lighting',
        'ReplicatedStorage', 'ServerStorage', 'StarterGui',
        'UserInputService', 'TweenService', 'SoundService',
        'HttpService', 'DataStoreService', 'MessagingService',
        'PathfindingService', 'CollectionService', 'GuiService',
    }

    # Ключевые слова Lua
    KEYWORDS = {
        'and', 'break', 'do', 'else', 'elseif', 'end',
        'false', 'for', 'function', 'goto', 'if', 'in',
        'local', 'nil', 'not', 'or', 'repeat', 'return',
        'then', 'true', 'until', 'while',
    }

    # Блоки которые требуют end
    BLOCK_OPENERS = {'do', 'then', 'function', 'repeat'}
    BLOCK_CLOSERS = {'end', 'until'}

    def check(self, code: str, filename: str) -> dict:
        errors: List[Issue] = []
        warnings: List[Issue] = []

        lines = code.splitlines()
        total_lines = len(lines)

        # Шаг 1: убираем строки и комментарии для структурного анализа
        clean_lines, string_errors = self._strip_strings_and_comments(lines)
        errors.extend(string_errors)

        # Шаг 2: проверка скобок
        bracket_errors = self._check_brackets(lines, clean_lines)
        errors.extend(bracket_errors)

        # Шаг 3: проверка блоков
        block_errors = self._check_blocks(clean_lines)
        errors.extend(block_errors)

        # Шаг 4: построчный анализ
        line_errors, line_warnings = self._check_lines(lines, clean_lines)
        errors.extend(line_errors)
        warnings.extend(line_warnings)

        # Шаг 5: проверка функций
        func_warnings = self._check_functions(clean_lines)
        warnings.extend(func_warnings)

        # Сортировка по строкам
        errors.sort(key=lambda x: x.line)
        warnings.sort(key=lambda x: x.line)

        # Статистика
        func_count = sum(1 for l in clean_lines if re.search(r'\bfunction\b', l))
        local_count = sum(1 for l in clean_lines if re.search(r'\blocal\b', l))
        roblox_calls = sum(
            1 for l in clean_lines
            for g in self.ROBLOX_GLOBALS
            if re.search(rf'\b{g}\b', l)
        )

        info = {
            'Строк кода': total_lines,
            'Функций': func_count,
            'Локальных переменных': local_count,
            'Roblox API вызовов': roblox_calls,
        }

        return {
            'errors': [{'line': e.line, 'message': e.message} for e in errors],
            'warnings': [{'line': w.line, 'message': w.message} for w in warnings],
            'info': info,
        }

    def _strip_strings_and_comments(self, lines: List[str]) -> Tuple[List[str], List[Issue]]:
        """Убирает строки и комментарии, возвращает чистый код и ошибки"""
        errors = []
        result = []
        in_multiline_string = False
        in_multiline_comment = False
        ml_start_line = 0
        ml_level = 0

        for lineno, line in enumerate(lines, 1):
            if in_multiline_comment:
                close = ']' + '=' * ml_level + ']'
                if close in line:
                    idx = line.index(close)
                    line = line[idx + len(close):]
                    in_multiline_comment = False
                else:
                    result.append('')
                    continue

            if in_multiline_string:
                close = ']' + '=' * ml_level + ']'
                if close in line:
                    idx = line.index(close)
                    line = ' ' + line[idx + len(close):]
                    in_multiline_string = False
                else:
                    result.append('')
                    continue

            cleaned = ''
            i = 0
            while i < len(line):
                c = line[i]

                # Однострочный комментарий --
                if c == '-' and i + 1 < len(line) and line[i+1] == '-':
                    # Проверяем на многострочный --[[ ]]
                    rest = line[i+2:]
                    ml_match = re.match(r'\[(?P<eq>=*)\[', rest)
                    if ml_match:
                        ml_level = len(ml_match.group('eq'))
                        in_multiline_comment = True
                        ml_start_line = lineno
                        close = ']' + '=' * ml_level + ']'
                        if close in rest[ml_match.end():]:
                            in_multiline_comment = False
                        break
                    else:
                        break  # остаток строки — комментарий

                # Многострочная строка [[ или [==[
                elif c == '[' and i + 1 < len(line) and line[i+1] in '[=':
                    ml_match = re.match(r'\[(?P<eq>=*)\[', line[i:])
                    if ml_match:
                        ml_level = len(ml_match.group('eq'))
                        close = ']' + '=' * ml_level + ']'
                        after = line[i + ml_match.end():]
                        if close in after:
                            end_idx = after.index(close)
                            cleaned += ' ' * (ml_match.end() + end_idx + len(close))
                            i += ml_match.end() + end_idx + len(close)
                            continue
                        else:
                            in_multiline_string = True
                            ml_start_line = lineno
                            cleaned += ' '
                            break
                    else:
                        cleaned += c
                        i += 1

                # Строки в кавычках
                elif c in ('"', "'"):
                    quote = c
                    i += 1
                    while i < len(line):
                        if line[i] == '\\':
                            i += 2
                            continue
                        if line[i] == quote:
                            i += 1
                            break
                        i += 1
                    else:
                        errors.append(Issue(lineno, f"Незакрытая строка ({quote})"))
                    cleaned += ' '
                    continue

                else:
                    cleaned += c
                    i += 1

            result.append(cleaned)

        if in_multiline_comment:
            errors.append(Issue(ml_start_line, "Незакрытый многострочный комментарий --[["))
        if in_multiline_string:
            errors.append(Issue(ml_start_line, "Незакрытая многострочная строка [["))

        return result, errors

    def _check_brackets(self, raw_lines: List[str], clean_lines: List[str]) -> List[Issue]:
        """Проверяет скобки (), {}, []"""
        errors = []
        stack = []  # (char, line)
        pairs = {')': '(', '}': '{', ']': '['}
        openers = set('([{')
        closers = set(')]}')

        for lineno, line in enumerate(clean_lines, 1):
            for ch in line:
                if ch in openers:
                    stack.append((ch, lineno))
                elif ch in closers:
                    expected = pairs[ch]
                    if not stack:
                        errors.append(Issue(lineno, f"Лишняя закрывающая скобка '{ch}'"))
                    elif stack[-1][0] != expected:
                        open_ch, open_line = stack[-1]
                        errors.append(Issue(
                            lineno,
                            f"Скобка '{ch}' не совпадает с открытой '{open_ch}' (строка {open_line})"
                        ))
                        stack.pop()
                    else:
                        stack.pop()

        for ch, line in stack:
            errors.append(Issue(line, f"Незакрытая скобка '{ch}'"))

        return errors

    def _check_blocks(self, clean_lines: List[str]) -> List[Issue]:
        """Проверяет блоки if/then/end, function/end, do/end, while/do/end, repeat/until"""
        errors = []
        stack = []  # (keyword, line)

        for lineno, line in enumerate(clean_lines, 1):
            tokens = re.findall(r'\b\w+\b', line)

            i = 0
            while i < len(tokens):
                tok = tokens[i]

                if tok == 'function':
                    stack.append(('function', lineno))

                elif tok == 'if':
                    stack.append(('if', lineno))

                elif tok == 'while':
                    stack.append(('while', lineno))

                elif tok == 'for':
                    stack.append(('for', lineno))

                elif tok == 'do':
                    # do принадлежит while/for или самостоятельный
                    if stack and stack[-1][0] in ('while', 'for'):
                        pass  # do — часть while/for, end закроет их
                    else:
                        stack.append(('do', lineno))

                elif tok == 'then':
                    # then принадлежит if/elseif
                    pass

                elif tok == 'repeat':
                    stack.append(('repeat', lineno))

                elif tok == 'until':
                    if not stack or stack[-1][0] != 'repeat':
                        errors.append(Issue(lineno, "'until' без 'repeat'"))
                    else:
                        stack.pop()

                elif tok == 'elseif':
                    if not stack or stack[-1][0] != 'if':
                        errors.append(Issue(lineno, "'elseif' без 'if'"))

                elif tok == 'else':
                    if not stack or stack[-1][0] != 'if':
                        errors.append(Issue(lineno, "'else' без 'if'"))

                elif tok == 'end':
                    if not stack:
                        errors.append(Issue(lineno, "Лишний 'end' — нет открытого блока"))
                    else:
                        top = stack[-1][0]
                        if top in ('if', 'function', 'do', 'while', 'for'):
                            stack.pop()
                        else:
                            errors.append(Issue(lineno, f"'end' закрывает неожиданный блок '{top}'"))
                            stack.pop()

                i += 1

        for kw, ln in stack:
            errors.append(Issue(ln, f"Блок '{kw}' не закрыт (нет 'end')"))

        return errors

    def _check_lines(self, raw_lines: List[str], clean_lines: List[str]):
        """Построчные проверки"""
        errors = []
        warnings = []

        for lineno, (raw, clean) in enumerate(zip(raw_lines, clean_lines), 1):
            stripped = clean.strip()
            if not stripped:
                continue

            # Проверка: then должен быть после if/elseif условия
            if re.search(r'\bif\b', stripped) and not re.search(r'\bthen\b', stripped):
                # Допустимо если строка продолжается
                if not stripped.endswith(',') and not stripped.endswith('and') and not stripped.endswith('or'):
                    # Проверим следующие строки
                    pass  # Многострочные if — сложно, пропускаем

            # = вместо == в условиях
            if re.search(r'\b(if|while|elseif)\b.*[^=!<>]=[^=]', stripped):
                warnings.append(Issue(lineno, "Возможно '=' вместо '==' в условии"))

            # Пустые условия: if () then
            if re.search(r'\bif\s*\(\s*\)\s*then\b', stripped):
                errors.append(Issue(lineno, "Пустое условие в 'if'"))

            # Двойной local
            if re.search(r'\blocal\s+local\b', stripped):
                errors.append(Issue(lineno, "Двойное 'local'"))

            # return не в конце функции (не критично, warning)
            # Проверка на :, . после nil
            if re.search(r'\bnil\s*[\.\:]', stripped):
                warnings.append(Issue(lineno, "Вызов метода на nil"))

            # Оператор .. для конкатенации
            if re.search(r'[^.]\.[^.\w\(\[]', stripped) and not re.search(r'^\s*[\w\.]+\s*=', stripped):
                pass  # Сложно без полного парсера

            # Числовые литералы
            if re.search(r'\b0x[^0-9a-fA-F\s]', stripped):
                errors.append(Issue(lineno, "Некорректный hex-литерал"))

            # Проверка запятых
            if re.search(r',\s*,', stripped):
                errors.append(Issue(lineno, "Двойная запятая ',,'"))

            # Точка с запятой как разделитель (не ошибка в Lua, но warning)
            if stripped.count(';') > 3:
                warnings.append(Issue(lineno, "Много ';' — Lua не требует точку с запятой"))

            # Проверка: function без имени не в присваивании
            if re.search(r'^\s*function\s*\(', stripped):
                warnings.append(Issue(lineno, "Анонимная функция не присваивается"))

            # Roblox: wait() устарел
            if re.search(r'\bwait\s*\(', stripped):
                warnings.append(Issue(lineno, "wait() устарел — используй task.wait()"))

            # spawn() устарел
            if re.search(r'\bspawn\s*\(', stripped):
                warnings.append(Issue(lineno, "spawn() устарел — используй task.spawn()"))

            # delay() устарел
            if re.search(r'\bdelay\s*\(', stripped):
                warnings.append(Issue(lineno, "delay() устарел — используй task.delay()"))

            # loadstring в executor
            if re.search(r'\bloadstring\s*\(', stripped):
                warnings.append(Issue(lineno, "loadstring() — убедись что разрешён в executor"))

        return errors, warnings

    def _check_functions(self, clean_lines: List[str]) -> List[Issue]:
        """Проверяет объявления функций"""
        warnings = []
        for lineno, line in enumerate(clean_lines, 1):
            # function без скобок аргументов
            m = re.search(r'\bfunction\b\s+[\w\.:]+\s*([^\(]|$)', line)
            if m and 'end' not in line:
                warnings.append(Issue(lineno, "Функция без скобок аргументов '()'"))

        return warnings
