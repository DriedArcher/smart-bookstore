import html
import re

NUMS = (r"[IVXLC]{1,7}|\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|first|second|"
        r"third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|the\s+\w+")
HEAD_WORD = re.compile(rf"^(?:chapter|book|part|volume|stave|letter|act|scene|canto|section)\s+(?:{NUMS})\b[.:\-]*(?:\s+.{{0,70}})?$",
                       re.I)
HEAD_SOLO = re.compile(r"^(?:epilogue|prologue|preface|introduction|contents|appendix|conclusion|afterword|foreword|"
                       r"the end|finis)[.:]?$", re.I)
HEAD_NUM = re.compile(r"^(?:[IVXLC]{1,7}|\d{1,3})[.)]?$")
HEAD_NUM_TITLE = re.compile(r"^(?:[IVXLC]{1,7}|\d{1,3})[.)]\s+[A-Z“\"'][^\n]{0,70}$")
ENDING = ".,;:!?\"”’'"
ITALIC = re.compile(r"(?<![\w])_([^_\n][^_]*?)_(?![\w])", re.S)
MAX_HEAD = 90


def blocks(text):
    text = text.replace("\r\n", "\n").replace("\t", "    ")
    parts = re.split(r"\n\s*\n", text.strip())
    return [[l.rstrip() for l in p.split("\n") if l.strip()] for p in parts if p.strip()]


def isHeading(lines):
    if not lines or len(lines) > 3:
        return False
    flat = " ".join(l.strip() for l in lines)
    if len(flat) > MAX_HEAD:
        return False
    first = lines[0].strip()
    if HEAD_NUM.match(first) or HEAD_NUM_TITLE.match(first) or HEAD_WORD.match(first) or HEAD_SOLO.match(first):
        return True
    letters = [c for c in flat if c.isalpha()]
    return (len(lines) == 1 and len(letters) >= 4 and flat.upper() == flat and len(flat.split()) <= 8
            and flat[-1] not in "?!," and not flat.startswith(("\"", "“")))


def bareNumber(lines):
    if len(lines) != 1:
        return False
    t = lines[0].strip()
    return bool(HEAD_NUM.match(t) or re.match(rf"^(?:chapter|book|part|letter|stave|canto)\s+(?:{NUMS})[.:]?$", t, re.I))


def isSubtitle(lines):
    if len(lines) != 1:
        return False
    t = lines[0].strip()
    return 0 < len(t) <= 60 and t[-1] not in ENDING


def isVerse(lines):
    if len(lines) < 3:
        return False
    lens = [len(l.strip()) for l in lines]
    return sum(lens) / len(lens) < 42 and max(lens) < 62


def inline(text):
    return ITALIC.sub(r"<i>\1</i>", html.escape(text))


def strongLine(line):
    t = line.strip()
    return bool(HEAD_NUM_TITLE.match(t) or HEAD_WORD.match(t))


def isStrong(lines):
    t = lines[0].strip()
    return bool(HEAD_NUM.match(t) or strongLine(t) or (HEAD_SOLO.match(t) and t.lower().rstrip(".:") != "contents"))


def isToc(lines):
    return len(lines) >= 2 and sum(strongLine(l) for l in lines) >= max(2, len(lines) * 0.7)


def classify(items):
    out = []
    i = 0
    while i < len(items):
        lines = items[i]
        if isToc(lines):
            out.append(("toc", lines))
            i += 1
            continue
        if isHeading(lines):
            j = i
            run = []
            while j < len(items) and isHeading(items[j]):
                run.append(items[j])
                j += 1
            if len(run) >= 3:
                for r in run:
                    out.append(("toc", r))
                i = j
                continue
            for r in run:
                out.append(("head", r))
            i = j
            continue
        out.append(("text", lines))
        i += 1
    merged = []
    k = 0
    while k < len(out):
        kind, lines = out[k]
        if kind == "head" and bareNumber(lines) and k + 1 < len(out):
            nk, nl = out[k + 1]
            if nk == "text" and isSubtitle(nl) and k + 2 < len(out):
                merged.append(("head", [lines[0].strip(), nl[0].strip()]))
                k += 2
                continue
            if nk == "head" and len(nl) == 1 and not bareNumber(nl) and not isHeading(nl):
                merged.append(("head", [lines[0].strip(), nl[0].strip()]))
                k += 2
                continue
        merged.append((kind, lines))
        k += 1
    return merged


def headingText(lines):
    return " - ".join(l.strip() for l in lines)


def formatBook(text):
    items = classify(blocks(text))
    parts = []
    titles = []
    started = False
    for kind, lines in items:
        flat = " ".join(l.strip() for l in lines)
        if re.match(r"^\[illustration", flat, re.I):
            continue
        if kind == "head" and not started and not isStrong(lines):
            parts.append(f"<h1 align='center' style='margin:18px 0 6px 0'>{inline(flat)}</h1>")
        elif kind == "head":
            body = "<br>".join(inline(l.strip()) for l in lines)
            if isStrong(lines):
                started = True
                titles.append(headingText(lines))
                parts.append(f"<h2 align='center' style='margin:34px 0 14px 0'>{body}</h2>")
            else:
                parts.append(f"<h3 align='center' style='margin:20px 0 10px 0'>{body}</h3>")
        elif kind == "toc":
            parts.append("<p align='center' style='color:#6b6b6b;margin:2px 0'>" +
                         "<br>".join(inline(l.strip()) for l in lines) + "</p>")
        elif not started and len(flat) <= 80:
            parts.append(f"<p align='center' style='margin:6px 0'><b>{inline(flat)}</b></p>")
        elif isVerse(lines):
            parts.append("<p style='margin:10px 0 18px 40px'>" + "<br>".join(inline(l.strip()) for l in lines) + "</p>")
        else:
            parts.append(f"<p style='margin:0 0 14px 0;text-indent:26px;line-height:155%'>{inline(flat)}</p>")
    body = "".join(parts)
    return f"<div style='font-family:Georgia,serif'>{body}</div>", titles
