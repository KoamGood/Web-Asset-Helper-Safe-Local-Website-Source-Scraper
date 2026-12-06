import re

from bs4 import BeautifulSoup


def format_html(html: str) -> str:
    """Normalize HTML for readable local inspection without executing it."""
    if not html.strip():
        return html
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.select(
        "script, iframe, frame, object, embed, applet, template"
    ):
        tag.decompose()
    for tag in soup.find_all(True):
        for attribute in list(tag.attrs):
            name = attribute.lower()
            value = tag.attrs[attribute]
            text_value = " ".join(value) if isinstance(value, list) else str(value)
            if name.startswith("on") or (
                name in {"href", "src", "action", "formaction"}
                and text_value.strip().lower().startswith(
                    ("javascript:", "data:", "vbscript:")
                )
            ):
                del tag.attrs[attribute]
    return soup.prettify(formatter="minimal")


def format_css(css: str) -> str:
    """Lexically format CSS while leaving quoted strings and comments unchanged."""
    result: list[str] = []
    indent = 0
    quote: str | None = None
    escaped = False
    block_comment = False

    for index, character in enumerate(css):
        if block_comment:
            result.append(character)
            if character == "*" and index + 1 < len(css) and css[index + 1] == "/":
                block_comment = False
            continue

        if quote:
            result.append(character)
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            continue

        if character == "/" and index + 1 < len(css) and css[index + 1] == "*":
            result.append(character)
            block_comment = True
            continue
        if character in {"'", '"'}:
            quote = character
            result.append(character)
            continue
        if character.isspace():
            if result and result[-1] not in {"\n", " ", "\t"}:
                result.append(" ")
            continue
        if character == "{":
            result.append(" {\n")
            indent += 1
            result.append("    " * indent)
            continue
        if character == "}":
            indent = max(0, indent - 1)
            if result[-1:] == ["\n"]:
                result.append("}")
            else:
                result.append("\n" + "    " * indent + "}\n")
            continue
        if character == ";":
            result.append(";\n")
            result.append("    " * indent)
            continue
        result.append(character)

    formatted = "".join(result)
    return re.sub(r"[ \t]+\n", "\n", formatted).strip() + ("\n" if formatted else "")


def format_javascript(javascript: str) -> str:
    """Conservatively format JavaScript outside strings, templates, and comments."""
    result: list[str] = []
    indent = 0
    paren_depth = 0
    quote: str | None = None
    escaped = False
    line_comment = False
    block_comment = False
    regex_mode = False
    regex_class = False
    line_start = True
    pending_space = False
    index = 0

    def indent_text() -> str:
        return "    " * indent

    def append_indented_newline() -> None:
        nonlocal line_start
        text = "".join(result)
        while text.endswith(" "):
            result.pop()
            text = "".join(result)
        result.append("\n")
        result.append(indent_text())
        line_start = True

    def looks_like_regex(previous: str) -> bool:
        previous = previous.rstrip()
        if not previous:
            return True
        if previous[-1] in "(=[{:;,!?&|":
            return True
        return bool(re.search(r"\b(?:return|case|throw|typeof|yield|void|in|of|delete)\s*$", previous))

    while index < len(javascript):
        character = javascript[index]
        following = javascript[index + 1] if index + 1 < len(javascript) else ""

        if line_comment:
            if character in "\r\n":
                line_comment = False
                append_indented_newline()
                if character == "\r" and following == "\n":
                    index += 2
                    continue
            else:
                result.append(character)
            index += 1
            continue

        if block_comment:
            result.append(character)
            if character == "*" and following == "/":
                result.append("/")
                index += 2
                block_comment = False
            else:
                index += 1
            continue

        if regex_mode:
            result.append(character)
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == "[":
                regex_class = True
            elif character == "]":
                regex_class = False
            elif character == "/" and not regex_class:
                regex_mode = False
            index += 1
            continue

        if quote:
            result.append(character)
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            index += 1
            continue

        if character == "/" and following == "/":
            result.append("//")
            line_comment = True
            index += 2
            continue
        if character == "/" and following == "*":
            result.append("/*")
            block_comment = True
            index += 2
            continue
        if character in {"'", '"', "`"}:
            quote = character
            result.append(character)
            line_start = False
            index += 1
            continue
        if character == "/" and looks_like_regex("".join(result)):
            regex_mode = True
            result.append(character)
            index += 1
            continue
        if character.isspace():
            pending_space = bool(result and not line_start)
            index += 1
            continue

        if character == "{":
            if pending_space and result and result[-1] != " ":
                result.append(" ")
            pending_space = False
            result.append("{")
            append_indented_newline()
            indent += 1
            index += 1
            continue
        if character == "}":
            if indent > 0:
                indent -= 1
            append_indented_newline()
            while result and result[-1] == " ":
                result.pop()
            result.append("}")
            line_start = False
            pending_space = True
            index += 1
            continue
        if character == ";":
            result.append(";")
            pending_space = False
            if paren_depth == 0:
                append_indented_newline()
            index += 1
            continue
        if character == "(":
            paren_depth += 1
            result.append("(")
            pending_space = False
            index += 1
            continue
        if character == ")":
            paren_depth = max(0, paren_depth - 1)
            result.append(")")
            pending_space = True
            index += 1
            continue
        if character == "[":
            result.append("[")
            pending_space = False
            index += 1
            continue
        if character == "]":
            result.append("]")
            pending_space = False
            index += 1
            continue

        if pending_space and result and result[-1] not in {" ", "\n", "(", "[", "{", ".", ":"}:
            result.append(" ")
        pending_space = False
        result.append(character)
        line_start = False
        index += 1

    formatted = "".join(result).rstrip()
    formatted = re.sub(r"\n[ \t]+\n", "\n\n", formatted)
    return (formatted + "\n") if formatted else javascript
