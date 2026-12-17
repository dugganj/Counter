# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import html
import re

import Utils as ut

GUIDE_FILE = ut.APP_DIR / "docs" / "UserGuide.md"
QUICK_START_FILE = ut.APP_DIR / "docs" / "QuickStart.md"
PLACES_FILE = ut.APP_DIR / "HelpPlaces.json"
CONTENTS_LEVELS = (2, 3)
TAG_OR_TEXT = re.compile(r"(<[^>]*>)")
TAG = re.compile(r"<[^>]+>")
SECTION_TAG = re.compile(r'<h([1-3]) id="([^"]+)">')
INTERNAL_LINK = "#"
HEADING = re.compile(r"(#{1,6})\s+(.*)")
LIST_ITEM = re.compile(r"( *)([-*]|\d+\.)\s+(.*)")
TABLE_SEPARATOR = re.compile(r"\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?")
FENCE = "```"
INLINE = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|\*(.+?)\*|\[([^\]]+)\]\(([^)]+)\)")
INDENT_STEP = 2


def inlineMatch(match):
    code, strong, emphasis, linkText, linkTarget = match.groups()
    if code is not None:
        ret = f"<code>{html.escape(code)}</code>"
    elif strong is not None:
        ret = f"<strong>{inline(strong)}</strong>"
    elif emphasis is not None:
        ret = f"<em>{inline(emphasis)}</em>"
    elif linkTarget.startswith(INTERNAL_LINK) and slug(linkTarget) != "":
        # Only links to a section of the same page become links; any other link stays text, so the help page can never leave Counter.
        ret = f'<a href="#{slug(linkTarget)}" data-section="{slug(linkTarget)}">{inline(linkText)}</a>'
    else:
        ret = f"{inline(linkText)} ({html.escape(linkTarget)})"
    return ret


def inline(text):
    parts = []
    position = 0
    for match in INLINE.finditer(text):
        parts.append(html.escape(text[position : match.start()]))
        parts.append(inlineMatch(match))
        position = match.end()
    parts.append(html.escape(text[position:]))
    ret = "".join(parts)
    return ret


def slug(text):
    ret = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return ret


def tableCells(line):
    ret = list(map(str.strip, line.strip().strip("|").split("|")))
    return ret


def renderTable(lines):
    header = tableCells(lines[0])
    rows = list(map(tableCells, lines[2:]))
    head = "".join(map(lambda x: f"<th>{inline(x)}</th>", header))
    body = "".join(map(lambda x: "<tr>" + "".join(map(lambda y: f"<td>{inline(y)}</td>", x)) + "</tr>", rows))
    ret = f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
    return ret


def listTag(marker):
    if marker in ("-", "*"):
        ret = "ul"
    else:
        ret = "ol"
    return ret


def renderList(lines):
    out = []
    stack = []
    for line in lines:
        match = LIST_ITEM.fullmatch(line)
        if match is None:
            out.append(f" {inline(line.strip())}")
            continue
        indent = len(match.group(1)) // INDENT_STEP
        tag = listTag(match.group(2))
        while stack and stack[-1][0] > indent:
            out.append(f"</li></{stack.pop()[1]}>")
        if stack and stack[-1][0] == indent:
            out.append("</li>")
        else:
            out.append(f"<{tag}>")
            stack.append((indent, tag))
        out.append(f"<li>{inline(match.group(3))}")
    while stack:
        out.append(f"</li></{stack.pop()[1]}>")
    ret = "".join(out)
    return ret


def isTableStart(lines, index):
    ret = lines[index].lstrip().startswith("|") and index + 1 < len(lines) and TABLE_SEPARATOR.fullmatch(lines[index + 1].strip()) is not None
    return ret


def takeWhile(lines, index, test):
    end = index
    while end < len(lines) and test(lines[end]):
        end += 1
    ret = (lines[index:end], end)
    return ret


def isListLine(line):
    ret = LIST_ITEM.fullmatch(line) is not None or (line.startswith(" ") and line.strip() != "")
    return ret


def isParagraphLine(line):
    ret = line.strip() != "" and HEADING.fullmatch(line) is None and LIST_ITEM.fullmatch(line) is None and not line.startswith(FENCE) and not line.lstrip().startswith("|")
    return ret


def uniqueSlug(text, seen):
    base = slug(text)
    seen[base] = seen.get(base, 0) + 1
    if seen[base] == 1:
        ret = base
    else:
        ret = f"{base}-{seen[base]}"
    return ret


def renderBlock(lines, index, seen):
    line = lines[index]
    heading = HEADING.fullmatch(line)
    if heading is not None:
        level = len(heading.group(1))
        text = heading.group(2).strip()
        ret = (f'<h{level} id="{uniqueSlug(text, seen)}">{inline(text)}</h{level}>', index + 1)
    elif line.startswith(FENCE):
        code, end = takeWhile(lines, index + 1, lambda x: not x.startswith(FENCE))
        ret = (f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>", end + 1)
    elif isTableStart(lines, index):
        rows, end = takeWhile(lines, index, lambda x: x.lstrip().startswith("|"))
        ret = (renderTable(rows), end)
    elif LIST_ITEM.fullmatch(line) is not None:
        items, end = takeWhile(lines, index, isListLine)
        ret = (renderList(items), end)
    else:
        text, end = takeWhile(lines, index + 1, isParagraphLine)
        ret = (f"<p>{inline(' '.join(map(str.strip, [line, *text])))}</p>", end)
    return ret


def renderMarkdown(text):
    lines = text.splitlines()
    blocks = []
    seen = {}
    index = 0
    while index < len(lines):
        if lines[index].strip() == "":
            index += 1
            continue
        block, index = renderBlock(lines, index, seen)
        blocks.append(block)
    ret = "\n".join(blocks)
    return ret


def guideHtml():
    ret = renderMarkdown(GUIDE_FILE.read_text(encoding="utf-8"))
    return ret


def quickStartHtml():
    ret = renderMarkdown(QUICK_START_FILE.read_text(encoding="utf-8"))
    return ret


def plainText(fragment):
    ret = html.unescape(TAG.sub("", fragment))
    return ret


def contents(pageHtml):
    entries = []
    for match in re.finditer(r'<h([1-6]) id="([^"]+)">(.*?)</h\1>', pageHtml):
        level = int(match.group(1))
        if level in CONTENTS_LEVELS:
            entries.append({"id": match.group(2), "text": plainText(match.group(3)), "level": level})
    ret = entries
    return ret


def sectionIds(pageHtml):
    ret = list(map(lambda x: x.group(2), SECTION_TAG.finditer(pageHtml)))
    return ret


def headingIds(markdown):
    # The ID of each heading text, as the rendered page gives it: the first heading of a name keeps the plain slug.
    ret = {}
    for match in re.finditer(r'<h[1-6] id="([^"]+)">(.*?)</h[1-6]>', renderMarkdown(markdown)):
        ret.setdefault(plainText(match.group(2)), match.group(1))
    return ret


def loadPlaces():
    ret = ut.readJson(PLACES_FILE)["places"]
    return ret


def placeSections(places, markdown):
    ids = headingIds(markdown)
    ret = dict(map(lambda x: (x[0], ids.get(x[1])), places.items()))
    return ret


def missingSections(places, markdown):
    ids = headingIds(markdown)
    ret = sorted(set(filter(lambda x: x not in ids, places.values())))
    return ret


def queryPattern(query):
    words = query.split()
    if not words:
        ret = None
    else:
        ret = re.compile(r"\s+".join(map(re.escape, words)), re.IGNORECASE)
    return ret


def markText(text, pattern, matches, section):
    raw = html.unescape(text)
    parts = []
    position = 0
    for match in pattern.finditer(raw):
        parts.append(html.escape(raw[position : match.start()]))
        parts.append(f'<mark class="hit" data-hit="{len(matches)}">{html.escape(match.group(0))}</mark>')
        matches.append(section)
        position = match.end()
    if position == 0:
        ret = text
    else:
        parts.append(html.escape(raw[position:]))
        ret = "".join(parts)
    return ret


def markMatches(pageHtml, query):
    # Search works on the rendered page, text between tags only, so a match is never inside a tag and every list item and table cell is searched.
    pattern = queryPattern(query)
    matches = []
    if pattern is None:
        ret = (pageHtml, matches)
        return ret
    section = None
    out = []
    for part in TAG_OR_TEXT.split(pageHtml):
        if part.startswith("<"):
            heading = SECTION_TAG.match(part)
            if heading is not None:
                section = heading.group(2)
            out.append(part)
        elif part != "":
            out.append(markText(part, pattern, matches, section))
    ret = ("".join(out), matches)
    return ret
