"""Small, self-contained lexical gate also run inside the Sky workspace."""
import re
import sys
from pathlib import Path


def validate(source, signature):
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    require(0 < len(source) <= 8192, "expected one short function")
    head, sep, body = source.strip().partition("{")
    require(sep and head.strip() == signature, "wrong function header: " + signature)
    require(re.fullmatch(r"[a-z0-9_ \t\r\n()+*/%<>=!&|{}:-]+", body)
            and "//" not in body and "/*" not in body, "only pure integer code, no comments")
    depth = 1
    for ch in body:
        require(depth > 0, "unexpected trailing code")
        depth += int(ch == "{") - int(ch == "}")
        require(depth <= 32, "nesting limit")
    require(depth == 0, "unbalanced function")
    words = set(re.findall(r"[a-z_][a-z_0-9]*", body))
    params = set(re.findall(r"([a-z_][a-z_0-9]*):", signature))
    locals_ = set(re.findall(r"\blet\s+([a-z_][a-z_0-9]*)", body))
    allowed = params | locals_ | {"let", "if", "else", "return", "i64", "true", "false"}
    require(not (words - allowed), "only use parameters, local lets and if/else")
    require(not (words & set("fn pub test namespace loop for while unsafe std fail needs".split())),
            "forbidden keyword")
    require(not re.search(r"\b(?!(?:if|return|else)\b)[a-z_]\w*\s*\(", body),
            "no calls inside a leaf function")


if __name__ == "__main__":
    validate(Path("port.blood").read_text(), sys.argv[1])
