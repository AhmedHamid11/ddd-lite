#!/usr/bin/env python3
"""Renders a fix write-up as an X-style post page. Usage: x.py <spec.json> <out.html> | x.py index."""
import datetime
import html
import json
import os
import re
import struct
import subprocess
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import learning

POSTER = {"name": "DDD", "handle": "ddd"}
INDEX_PAGE_SIZE = 25
SPEC_KEYS = {"title", "date", "status", "fixed", "changes", "media", "issue", "thread", "evidence", "ripples"}
REQUIRED_SPEC_KEYS = {"title", "date", "fixed", "changes", "issue"}
IMAGE_KEYS = {"src", "alt", "crop"}
THREAD_KEYS = {"label", "text", "image", "code"}
RIPPLE_KEYS = {"what", "impact", "fix"}
IMPACT_ORDER = {"high": 0, "low": 1}


MAX_WORDS_PER_SENTENCE = 20
PLAIN_WORDS = {
    "utilize": "use", "leverage": "use", "via": "through", "deploy": "release", "deployed": "released",
    "deploys": "releases", "deployment": "release", "endpoint": "web address", "payload": "data sent",
    "refactor": "clean up", "regression": "old bug coming back", "null": "empty", "boolean": "yes/no",
    "query": "lookup", "trigger": "automatic step", "metadata": "settings", "schema": "data layout",
    "edge case": "unusual case", "i.e.": "that is", "e.g.": "for example",
    "render": "show", "rendered": "shown", "instantiate": "create", "invoke": "run",
}
JARGON_ACRONYMS = {"API", "JSON", "UUID", "CRUD", "SDK"}


class SpecError(Exception):
    pass


def repo_config(start_dir=None):
    current = os.path.abspath(start_dir or os.getcwd())
    while True:
        candidate = os.path.join(current, ".ddd-config.json")
        if os.path.isfile(candidate):
            try:
                with open(candidate) as config_file:
                    data = json.load(config_file)
                return data if isinstance(data, dict) else {}
            except (OSError, ValueError):
                return {}
        parent = os.path.dirname(current)
        if parent == current:
            return {}
        current = parent


def png_mode():
    """The PNG mode checkbox (Claude Code), or "png": true in .ddd-config.json (tools without one)."""
    config_dir = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    try:
        with open(os.path.join(config_dir, "settings.json")) as settings_file:
            plugins = json.load(settings_file).get("pluginConfigs") or {}
        if any(value.get("options", {}).get("png_mode") is True
               for key, value in plugins.items() if key.split("@")[0] == "ddd"):
            return True
    except (OSError, ValueError, AttributeError):
        pass
    return repo_config().get("png") is True


def plain_language_problems(text, where, extra_plain=None, extra_acronyms=None):
    problems = []
    plain_words = {**PLAIN_WORDS, **(extra_plain or {})}
    jargon_acronyms = JARGON_ACRONYMS | set(extra_acronyms or ())
    text = re.sub(r"\*\*|`[^`]*`", "", text)
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        word_count = len(sentence.split())
        if word_count > MAX_WORDS_PER_SENTENCE:
            problems.append(f"{where}: {word_count}-word sentence, max {MAX_WORDS_PER_SENTENCE}: \"{sentence[:60]}...\"")
    for hard_word, plain_word in plain_words.items():
        if re.search(rf"(?<![\w-]){re.escape(hard_word)}(?![\w-])", text, re.IGNORECASE):
            problems.append(f"{where}: say \"{plain_word}\" instead of \"{hard_word}\"")
    for acronym in jargon_acronyms:
        if re.search(rf"\b{re.escape(acronym)}\b", text):
            problems.append(f"{where}: \"{acronym}\" is jargon; say what it does")
    return problems


def plain_language_problems_in_spec(spec):
    texts = [("fixed", spec.get("fixed", "")), ("issue", spec.get("issue", "")), ("title", spec.get("title", ""))]
    for index, change in enumerate(spec.get("changes") or []):
        if isinstance(change, dict):
            texts.append((f"changes[{index}].what", change.get("what", "")))
    for index, post in enumerate(spec.get("thread") or []):
        if isinstance(post, dict):
            texts += [(f"thread[{index}].text", post.get("text", "")), (f"thread[{index}].label", post.get("label", ""))]
    for index, ripple in enumerate(spec.get("ripples") or []):
        if isinstance(ripple, dict):
            texts += [(f"ripples[{index}].what", ripple.get("what", "")), (f"ripples[{index}].fix", ripple.get("fix", ""))]
    return plain_language_problems_in(texts)


def plain_language_problems_in(texts):
    """Problems in (where, text) pairs, with the repo's own extra words from .ddd-config.json."""
    config = repo_config()
    extra_plain = config.get("plain_words") if isinstance(config.get("plain_words"), dict) else None
    extra_acronyms = config.get("jargon_acronyms") if isinstance(config.get("jargon_acronyms"), list) else None
    problems = []
    for where, text in texts:
        if isinstance(text, str):
            problems += plain_language_problems(text, where, extra_plain, extra_acronyms)
    return problems


def require_keys(record, allowed, required, where):
    if not isinstance(record, dict):
        raise SpecError(f"{where}: expected an object")
    unknown = set(record) - allowed
    missing = required - set(record)
    if unknown:
        raise SpecError(f"{where}: unknown keys {sorted(unknown)}")
    if missing:
        raise SpecError(f"{where}: missing keys {sorted(missing)}")


def image_size_in_pixels(path):
    with open(path, "rb") as image_file:
        head = image_file.read(26)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", head[16:24])
        if head[:2] == b"\xff\xd8":
            image_file.seek(2)
            while True:
                marker, length = struct.unpack(">2sH", image_file.read(4))
                if marker[1] in (0xC0, 0xC1, 0xC2):
                    height, width = struct.unpack(">xHH", image_file.read(5))
                    return width, height
                image_file.seek(length - 2, 1)
    raise SpecError(f"{path}: only PNG and JPEG images are supported")


def inline_markup(text):
    escaped = html.escape(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    escaped = re.sub(r"`(.+?)`", r"<code>\1</code>", escaped)
    return escaped


def paragraphs(text):
    return "".join(f"<p>{inline_markup(part)}</p>" for part in text.split("\n\n") if part.strip())


def image_html(image, output_directory, badge, where):
    require_keys(image, IMAGE_KEYS, {"src", "alt"}, where)
    source_path = os.path.join(output_directory, image["src"])
    if not os.path.isfile(source_path):
        raise SpecError(f"{where}: image not found: {source_path}")
    alt_text = html.escape(image["alt"])
    source = html.escape(image["src"])
    badge_html = f'<span class="badge {badge.lower()}">{badge}</span>' if badge else ""
    crop = image.get("crop")
    if crop is None:
        picture = f'<img src="{source}" alt="{alt_text}">'
        frame_style = ""
    else:
        if not (isinstance(crop, list) and len(crop) == 4 and all(isinstance(n, (int, float)) for n in crop)):
            raise SpecError(f"{where}.crop: expected [x, y, width, height] in source pixels")
        crop_x, crop_y, crop_width, crop_height = crop
        source_width, source_height = image_size_in_pixels(source_path)
        if crop_x < 0 or crop_y < 0 or crop_x + crop_width > source_width or crop_y + crop_height > source_height:
            raise SpecError(f"{where}.crop: box falls outside the {source_width}x{source_height} image")
        scale = 100 / crop_width
        picture = (f'<img class="cropped" src="{source}" alt="{alt_text}" style="width:{source_width * scale:.4f}%;'
                   f'margin-left:{-crop_x * scale:.4f}%;margin-top:{-crop_y * scale:.4f}%">')
        frame_style = f' style="aspect-ratio:{crop_width}/{crop_height}"'
    return (f'<a class="shot" href="{source}" target="_blank" title="Open full screenshot"{frame_style}>'
            f'{picture}{badge_html}</a>')


def changes_html(changes):
    if not isinstance(changes, list) or not changes:
        raise SpecError("changes: expected a non-empty list")
    rows = []
    for index, change in enumerate(changes):
        require_keys(change, {"what", "before", "after"}, {"what", "before", "after"}, f"changes[{index}]")
        rows.append(
            f'<div class="change"><div class="what">{inline_markup(change["what"])}</div>'
            f'<div class="pair"><div class="side before"><span class="tag">Before</span>'
            f'<span class="value">{inline_markup(change["before"])}</span></div>'
            f'<svg class="arrow" viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg>'
            f'<div class="side after"><span class="tag">After</span>'
            f'<span class="value">{inline_markup(change["after"])}</span></div></div></div>')
    return f'<div class="changes">{"".join(rows)}</div>'


def media_html(media, output_directory):
    if media is None:
        return ""
    require_keys(media, {"before", "after"}, {"before", "after"}, "media")
    return ('<div class="media">'
            + image_html(media["before"], output_directory, "Before", "media.before")
            + image_html(media["after"], output_directory, "After", "media.after")
            + "</div>")


ICONS = {
    "reply": "M1.751 10c0-4.42 3.584-8 8.005-8h4.366c4.49 0 7.501 3.58 7.501 8.13 0 4.49-3.6 8.04-8.1 8.04H12.5l-4.6 3.02v-3.32C4.43 17.04 1.751 13.85 1.751 10z",
    "repost": "M4.5 3.88l4.432 4.14-1.364 1.46L5.5 7.55V16c0 1.1.896 2 2 2H13v2H7.5c-2.209 0-4-1.79-4-4V7.55L1.432 9.48.068 8.02 4.5 3.88zM16.5 6H11V4h5.5c2.209 0 4 1.79 4 4v8.45l2.068-1.93 1.364 1.46-4.432 4.14-4.432-4.14 1.364-1.46 2.068 1.93V8c0-1.1-.896-2-2-2z",
    "like": "M16.697 5.5c-1.222-.06-2.679.51-3.89 2.16l-.805 1.09-.806-1.09C9.984 6.01 8.526 5.44 7.304 5.5c-1.243.07-2.349.78-2.91 1.91-.552 1.12-.633 2.78.479 4.82 1.074 1.97 3.257 4.27 7.129 6.61 3.87-2.34 6.052-4.64 7.126-6.61 1.111-2.04 1.03-3.7.477-4.82-.561-1.13-1.666-1.84-2.908-1.91z",
    "bookmark": "M4 4.5C4 3.12 5.119 2 6.5 2h11C18.881 2 20 3.12 20 4.5v18.44l-8-5.71-8 5.71V4.5z",
    "share": "M12 2.59l5.7 5.7-1.41 1.42L13 6.41V16h-2V6.41l-3.3 3.3-1.41-1.42L12 2.59zM21 15l-.02 3.51c0 1.38-1.12 2.49-2.5 2.49H5.5C4.11 21 3 19.88 3 18.5V15h2v3.5c0 .28.22.5.5.5h12.98c.28 0 .5-.22.5-.5L19 15h2z",
}


def actions_html():
    buttons = "".join(f'<span class="action"><svg viewBox="0 0 24 24"><path d="{path}"/></svg></span>'
                      for path in ICONS.values())
    return f'<div class="actions">{buttons}</div>'


def head_html(author, extra=""):
    initial = html.escape(author["name"][:1].upper())
    return (f'<div class="avatar">{initial}</div>'
            f'<div class="who"><span class="name">{html.escape(author["name"])}'
            f'<svg class="verified" viewBox="0 0 22 22"><path d="M20.4 11c0-1.3-.8-2.5-2-3 .4-1.3.1-2.7-.8-3.6s-2.3-1.2-3.6-.8c-.5-1.2-1.7-2-3-2s-2.5.8-3 2c-1.3-.4-2.7-.1-3.6.8S3.2 6.7 3.6 8c-1.2.5-2 1.7-2 3s.8 2.5 2 3c-.4 1.3-.1 2.7.8 3.6s2.3 1.2 3.6.8c.5 1.2 1.7 2 3 2s2.5-.8 3-2c1.3.4 2.7.1 3.6-.8s1.2-2.3.8-3.6c1.2-.5 2-1.7 2-3z"/><path class="tick" d="M9.6 14.6 6.9 11.9l1.1-1.1 1.6 1.6 4.4-4.4 1.1 1.1z"/></svg></span>'
            f'<span class="handle">@{html.escape(author["handle"])}{extra}</span></div>')


def context_html(label):
    return f'<div class="context">{html.escape(label)}</div>' if label else ""


def evidence_list_html(evidence, output_directory):
    items = []
    for relative_path in evidence:
        if not os.path.exists(os.path.join(output_directory, relative_path)):
            raise SpecError(f"evidence: file not found: {relative_path}")
        items.append(f'<li><a href="{html.escape(relative_path)}" target="_blank">{html.escape(relative_path)}</a></li>')
    return f'<ul class="files">{"".join(items)}</ul>'


def ripples_by_impact(ripples):
    if ripples is None:
        return None
    if not isinstance(ripples, list):
        raise SpecError("ripples: expected a list")
    for index, ripple in enumerate(ripples):
        require_keys(ripple, RIPPLE_KEYS, RIPPLE_KEYS, f"ripples[{index}]")
        if ripple["impact"] not in IMPACT_ORDER:
            raise SpecError(f'ripples[{index}].impact: expected "high" or "low"')
    return sorted(ripples, key=lambda ripple: IMPACT_ORDER[ripple["impact"]])


def map_node_html(kind, tag, text):
    return f'<div class="node {kind}"><span class="tag">{tag}</span>{inline_markup(text)}</div>'


def change_map_html(title, changes, ripples):
    changed = "".join(map_node_html("changed", "Changed", change["what"]) for change in changes)
    if ripples is None:
        touched = map_node_html("unknown", "Not recorded", "No check of what else this touches was recorded.")
    elif not ripples:
        touched = map_node_html("clear", "Clear", "Nothing else is affected.")
    else:
        touched = "".join(map_node_html(ripple["impact"], f'{ripple["impact"].capitalize()} impact', ripple["what"])
                          for ripple in ripples)
    return (f'<div class="map"><div class="map-side map-left">{changed}</div>'
            f'<div class="map-hub">{html.escape(title)}</div>'
            f'<div class="map-side map-right">{touched}</div></div>')


def ripple_list_html(ripples):
    if not ripples:
        return ""
    rows = "".join(
        f'<div class="ripple {ripple["impact"]}"><span class="tag">{ripple["impact"].capitalize()} impact</span>'
        f'<div class="ripple-what">{inline_markup(ripple["what"])}</div>'
        f'<div class="ripple-fix">{inline_markup(ripple["fix"])}</div></div>' for ripple in ripples)
    return f'<div class="ripples">{rows}</div>'


def ripple_summary_html(ripples):
    if not ripples:
        return ""
    high_count = sum(1 for ripple in ripples if ripple["impact"] == "high")
    low_count = len(ripples) - high_count
    return f"<p><b>{high_count} high impact</b>, {low_count} low impact. High ones come first.</p>"


def map_post_html(title, changes, ripples, author, short_date):
    body = ("<p>Left is what changed. Right is what else it touches.</p>"
            f"{ripple_summary_html(ripples)}{change_map_html(title, changes, ripples)}{ripple_list_html(ripples)}")
    return reply_html("What changed and what it touches", body, author, short_date)


def reply_html(label, body, author, short_date):
    return (f'<article class="post reply"><div class="rail"><div class="avatar">'
            f'{html.escape(author["name"][:1].upper())}</div></div><div class="content">'
            f'{context_html(label)}'
            f'<div class="who"><span class="name">{html.escape(author["name"])}</span>'
            f'<span class="handle">@{html.escape(author["handle"])} · {short_date}</span></div>'
            f'<div class="text">{body}</div>{actions_html()}</div></article>')


def thread_html(thread, author, issue, short_date, output_directory, evidence):
    if not isinstance(thread, list):
        raise SpecError("thread: expected a list")
    posts = [{"label": "What was wrong", "text": issue}] + thread
    if evidence:
        posts.append({"label": "Files behind this", "text": "Open any file to check it yourself."})
    rendered = []
    for index, post in enumerate(posts):
        where = "issue" if index == 0 else f"thread[{index - 1}]"
        require_keys(post, THREAD_KEYS, {"text"}, where)
        body = paragraphs(post["text"])
        if "image" in post:
            body += f'<div class="media">{image_html(post["image"], output_directory, "", where + ".image")}</div>'
        if "code" in post:
            body += f'<pre>{html.escape(post["code"])}</pre>'
        if index == len(posts) - 1 and evidence:
            body += evidence_list_html(evidence, output_directory)
        rendered.append(reply_html(post.get("label", ""), body, author, short_date))
    return "".join(rendered)


STYLE = """
:root{--bg:#000;--text:#e7e9ea;--muted:#71767b;--line:#2f3336;--hover:#16181c;--blue:#1d9bf0;
--red:#f4212e;--red-bg:rgba(244,33,46,.12);--green:#00ba7c;--green-bg:rgba(0,186,124,.12);--code:#16181c}
@media (prefers-color-scheme:light){:root{--bg:#fff;--text:#0f1419;--muted:#536471;--line:#eff3f4;
--hover:#f7f9f9;--code:#f7f9f9;--red-bg:rgba(244,33,46,.08);--green-bg:rgba(0,186,124,.1)}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:17px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased}
.shell{display:flex;justify-content:center;gap:28px}
.col{width:100%;min-width:0;max-width:860px;min-height:100vh;border-left:1px solid var(--line);border-right:1px solid var(--line)}
.top{position:sticky;top:0;z-index:2;display:flex;align-items:center;gap:28px;height:53px;padding:0 16px;
background:color-mix(in srgb,var(--bg) 85%,transparent);backdrop-filter:blur(12px);font-size:20px;font-weight:700}
.top svg{width:20px;height:20px;fill:none;stroke:var(--text);stroke-width:2}
.post{border-bottom:1px solid var(--line);padding:12px 16px}
.main .head{display:flex;gap:12px;align-items:center}
.avatar{flex:none;width:40px;height:40px;border-radius:50%;background:var(--blue);color:#fff;display:grid;place-items:center;font-weight:700}
.who{display:flex;flex-direction:column;min-width:0}
.reply .who{flex-direction:row;gap:4px;flex-wrap:wrap}
.name{font-weight:700;display:inline-flex;align-items:center;gap:2px}
.handle{color:var(--muted)}
.verified{width:18px;height:18px;fill:var(--blue)} .verified .tick{fill:#fff}
.main .text{font-size:21px;line-height:1.5;margin-top:14px}
.text p{margin:0 0 10px} .text p:last-child{margin:0}
code{font:13px ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--code);padding:1px 5px;border-radius:4px}
pre{font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--code);border:1px solid var(--line);border-radius:16px;padding:12px 14px;margin:12px 0 0;overflow-x:auto;white-space:pre}
.changes{margin-top:14px;border:1px solid var(--line);border-radius:16px;overflow:hidden}
.change{padding:12px 14px} .change+.change{border-top:1px solid var(--line)}
.what{color:var(--muted);font-size:15px;margin-bottom:8px}
.pair{display:grid;grid-template-columns:minmax(0,1fr) 20px minmax(0,1fr);gap:8px;align-items:stretch}
.side{border-radius:12px;padding:10px 12px;display:flex;flex-direction:column;gap:4px}
.side .tag{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.04em}
.side .value{overflow-wrap:anywhere;font-size:19px;font-weight:600;font-variant-numeric:tabular-nums}
.before{background:var(--red-bg)} .before .tag{color:var(--red)} .before .value{text-decoration:line-through;text-decoration-color:var(--red);text-decoration-thickness:2px}
.after{background:var(--green-bg)} .after .tag{color:var(--green)}
.arrow{align-self:center;width:20px;height:20px;fill:none;stroke:var(--muted);stroke-width:2}
.media{margin-top:12px;display:grid;gap:2px;border:1px solid var(--line);border-radius:16px;overflow:hidden}
.shot{position:relative;display:block;overflow:hidden;background:var(--code)}
.shot img{display:block;width:100%;max-height:560px;object-fit:cover;object-position:top} .shot img.cropped{max-width:none;max-height:none}
.badge{position:absolute;right:10px;top:10px;font-size:12px;font-weight:700;color:#fff;padding:2px 8px;border-radius:4px}
.badge.before{background:var(--red)} .badge.after{background:var(--green)}
.status{color:var(--text);font-weight:700}
.meta{color:var(--muted);margin:14px 0 0;padding-bottom:14px;border-bottom:1px solid var(--line)}
.actions{display:flex;justify-content:space-between;max-width:425px;padding-top:10px}
.main .actions{max-width:none;padding:10px 4px 0}
.action svg{width:19px;height:19px;fill:var(--muted)}
.main .action svg{width:22px;height:22px}
.reply{display:grid;grid-template-columns:40px minmax(0,1fr);gap:12px;padding-top:12px;padding-bottom:12px}
.rail{position:relative}
.reply:not(:last-of-type) .rail:after{content:"";position:absolute;left:19px;top:44px;bottom:-16px;width:2px;background:var(--line)}
.reply:not(:last-of-type){border-bottom:none;padding-bottom:4px}
.context{color:var(--muted);font-size:15px;font-weight:700;margin-bottom:2px}
.reply .text{margin-top:2px}
.files{margin:8px 0 0;padding:0;list-style:none} .files li{padding:4px 0;overflow-wrap:anywhere}
.files a{color:var(--blue);text-decoration:none}
a{color:inherit}
.pager{display:flex;justify-content:space-between;align-items:center;padding:16px;color:var(--muted)}
.pager a{color:var(--blue);font-weight:700;text-decoration:none}
.back{display:flex;color:inherit}
[hidden]{display:none!important}
.banner{position:sticky;top:60px;z-index:3;margin:8px auto;width:max-content;max-width:90%;padding:10px 18px;border-radius:999px;background:var(--blue);color:#fff;font-weight:700;cursor:pointer;box-shadow:0 2px 10px rgba(0,0,0,.25)}
.post.new{box-shadow:inset 4px 0 0 var(--blue)}
.map{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;margin-top:10px}
.map-side{display:flex;flex-direction:column;gap:8px}
.map{--wire:color-mix(in srgb,var(--muted) 55%,transparent)}
.map-left{border-right:2px solid var(--wire)} .map-right{border-left:2px solid var(--wire)}
.node{position:relative;display:flex;flex-direction:column;gap:2px;border:1px solid var(--line);border-radius:12px;padding:8px 10px;font-size:15px;line-height:1.35;overflow-wrap:anywhere}
.map-left .node{margin-right:18px} .map-right .node{margin-left:18px}
.map-left .node:after,.map-right .node:before,.map-hub:before,.map-hub:after{content:"";position:absolute;top:50%;width:19px;height:2px;background:var(--wire)}
.map-left .node:after{left:100%} .map-right .node:before{right:100%}
.map-hub{position:relative;margin:0 18px;max-width:170px;padding:10px 12px;border-radius:12px;background:var(--blue);color:#fff;font-size:15px;font-weight:700;text-align:center}
.map-hub:before{right:100%} .map-hub:after{left:100%}
.node .tag,.ripple .tag{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
.node.changed{background:var(--green-bg)} .node.changed .tag,.node.clear .tag{color:var(--green)}
.node.high,.ripple.high{background:var(--red-bg);border-color:var(--red)} .node.high .tag,.ripple.high .tag{color:var(--red)}
.ripples{margin-top:12px;display:flex;flex-direction:column;gap:8px}
.ripple{display:flex;flex-direction:column;gap:2px;border:1px solid var(--line);border-radius:12px;padding:8px 12px}
.ripple-what{font-weight:600} .ripple-fix{color:var(--muted);font-size:15px}
@media (max-width:520px){.main .text{font-size:18px}.pair{grid-template-columns:1fr}.arrow{transform:rotate(90deg);justify-self:center}
.map{grid-template-columns:1fr;gap:8px}.map-left,.map-right{border:none}.map .node{margin:0}.map-hub{margin:0;max-width:none}
.map .node:before,.map .node:after,.map-hub:before,.map-hub:after{display:none}}
"""


BACK_ARROW = '<svg viewBox="0 0 24 24"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>'


def back_html(back_href):
    if back_href is None:
        return BACK_ARROW
    return f'<a class="back" href="{html.escape(back_href)}" aria-label="Back to all threads">{BACK_ARROW}</a>'


def render(spec, output_directory, back_href=None):
    if isinstance(spec, dict) and "author" in spec:
        raise SpecError("author: the poster is always DDD; remove this key")
    require_keys(spec, SPEC_KEYS, REQUIRED_SPEC_KEYS, "spec")
    problems = plain_language_problems_in_spec(spec)
    if problems:
        raise SpecError("writing is not plain enough:\n  " + "\n  ".join(problems))
    author = POSTER
    try:
        date = datetime.date.fromisoformat(spec["date"])
    except (TypeError, ValueError):
        raise SpecError("date: expected YYYY-MM-DD")
    short_date = f"{date:%b} {date.day}"
    long_date = f"{date:%b} {date.day}, {date.year}"
    status_html = f' · <span class="status">{html.escape(spec["status"])}</span>' if spec.get("status") else ""
    main_post = (
        f'<article class="post main"><div class="head">{head_html(author)}</div>'
        f'<div class="text">{paragraphs(spec["fixed"])}</div>'
        f'{changes_html(spec["changes"])}{media_html(spec.get("media"), output_directory)}'
        f'<div class="meta">{long_date}{status_html}</div>{actions_html()}</article>')
    ripples = ripples_by_impact(spec.get("ripples"))
    replies = (map_post_html(spec["title"], spec["changes"], ripples, author, short_date)
               + thread_html(spec.get("thread", []), author, spec["issue"], short_date, output_directory,
                             spec.get("evidence") or []))
    return (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{html.escape(spec["title"])}</title><style>{STYLE}</style></head><body>'
        f'<div class="shell"><main class="col"><header class="top">'
        f'{back_html(back_href)}Post</header>'
        f'{main_post}<section class="thread">{replies}</section></main></div></body></html>\n')


def ddd_home():
    return learning.home()


def threads_directory(home):
    return os.path.join(home, "threads")


def read_thread_summaries(home):
    summaries = []
    directory = threads_directory(home)
    if not os.path.isdir(directory):
        return summaries
    for folder_name in os.listdir(directory):
        folder = os.path.join(directory, folder_name)
        if not (os.path.isfile(os.path.join(folder, "x-spec.json")) and os.path.isfile(os.path.join(folder, "x.html"))):
            continue
        try:
            with open(os.path.join(folder, "x-spec.json")) as spec_file:
                spec = json.load(spec_file)
            datetime.date.fromisoformat(spec["date"])
            rendered_at = datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(folder, "x.html")))
            summaries.append({"folder": folder_name, "title": str(spec["title"]), "date": spec["date"],
                              "rendered_at": rendered_at, "status": str(spec.get("status", "")),
                              "fixed": str(spec["fixed"])})
        except (OSError, KeyError, TypeError, ValueError):
            continue
    summaries.sort(key=lambda summary: (summary["rendered_at"], summary["folder"]), reverse=True)
    return summaries


def index_post_html(summary):
    status = f' · <span class="status">{html.escape(summary["status"])}</span>' if summary["status"] else ""
    link = f'threads/{urllib.parse.quote(summary["folder"])}/x.html'
    time_text = summary["rendered_at"].strftime("%H:%M")
    return (f'<article class="post main" data-thread="{html.escape(summary["folder"])}">'
            f'<div class="head">{head_html(POSTER)}</div>'
            f'<div class="text"><p><a href="{link}"><b>{html.escape(summary["title"])}</b></a></p>'
            f'{paragraphs(summary["fixed"])}</div>'
            f'<div class="meta">{html.escape(summary["date"])} · {time_text}{status}</div></article>')


def index_file_name(number):
    return "index.html" if number == 1 else f"index-{number}.html"


def pager_html(number, page_count):
    newer = f'<a href="{index_file_name(number - 1)}">Newer</a>' if number > 1 else "<span></span>"
    older = f'<a href="{index_file_name(number + 1)}">Older</a>' if number < page_count else "<span></span>"
    return f'<nav class="pager">{newer}<span>Page {number} of {page_count}</span>{older}</nav>'


NEW_THREAD_SCRIPT = """
(function () {
  var storageKey = "ddd-seen-threads";
  var posts = Array.prototype.slice.call(document.querySelectorAll("article[data-thread]"));
  var current = posts.map(function (post) { return post.getAttribute("data-thread"); });
  var seen = null;
  try { seen = JSON.parse(localStorage.getItem(storageKey)); } catch (error) { seen = null; }
  localStorage.setItem(storageKey, JSON.stringify(current));
  if (!Array.isArray(seen)) return;
  var fresh = posts.filter(function (post) { return seen.indexOf(post.getAttribute("data-thread")) < 0; });
  if (!fresh.length) return;
  fresh.forEach(function (post) { post.classList.add("new"); });
  var banner = document.getElementById("ddd-new-banner");
  banner.textContent = fresh.length === 1 ? "1 new thread to view" : fresh.length + " new threads to view";
  banner.hidden = false;
  banner.addEventListener("click", function () {
    banner.hidden = true;
    fresh[0].scrollIntoView({ behavior: "smooth", block: "center" });
  });
})();
"""


def index_html(summaries, number, page_count):
    first = (number - 1) * INDEX_PAGE_SIZE
    posts = "".join(index_post_html(summary) for summary in summaries[first:first + INDEX_PAGE_SIZE])
    if not posts:
        posts = '<article class="post"><div class="text"><p>No threads yet.</p></div></article>'
    banner = ""
    script = ""
    if number == 1:
        banner = '<div id="ddd-new-banner" class="banner" hidden></div>'
        script = f"<script>{NEW_THREAD_SCRIPT}</script>"
    return (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>DDD threads</title><style>{STYLE}</style></head><body>'
        f'<div class="shell"><main class="col"><header class="top">DDD threads</header>'
        f'{banner}{posts}{pager_html(number, page_count)}</main></div>{script}</body></html>\n')


def write_index(home):
    os.makedirs(home, exist_ok=True)
    summaries = read_thread_summaries(home)
    page_count = max(1, -(-len(summaries) // INDEX_PAGE_SIZE))
    for number in range(1, page_count + 1):
        with open(os.path.join(home, index_file_name(number)), "w") as index_file:
            index_file.write(index_html(summaries, number, page_count))
    for name in os.listdir(home):
        match = re.fullmatch(r"index-(\d+)\.html", name)
        if match and int(match.group(1)) > page_count:
            os.remove(os.path.join(home, name))
    return os.path.join(home, "index.html")


# Where a machine without a system browser keeps a private copy: python/, browsers/, lib/.
RENDER_DIR = os.path.expanduser("~/.local/share/ddd-render")
SCREENSHOT = """
import pathlib, sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1100, "height": 1400})
    page.goto(pathlib.Path(sys.argv[1]).resolve().as_uri())
    page.screenshot(path=sys.argv[2], full_page=True)
    browser.close()
"""


def write_png(html_path):
    """Picture of the whole page, beside it. Never fails the page: says why instead."""
    png_path = os.path.splitext(os.path.abspath(html_path))[0] + ".png"
    environment = dict(os.environ)
    for name, folder in (("PYTHONPATH", "python"), ("PLAYWRIGHT_BROWSERS_PATH", "browsers"), ("LD_LIBRARY_PATH", "lib")):
        path = os.path.join(RENDER_DIR, folder)
        if os.path.isdir(path):
            environment[name] = path
    if os.path.exists(png_path):
        os.remove(png_path)  # a stale picture is worse than none
    try:
        run = subprocess.run([sys.executable, "-c", SCREENSHOT, html_path, png_path],
                             env=environment, capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        return "png skipped: the browser took over 90 seconds"
    if run.returncode != 0 or not os.path.exists(png_path):
        lines = run.stderr.strip().splitlines()
        return f"png skipped: {lines[-1] if lines else 'the browser failed'} (needs Python Playwright with Chromium)"
    return f"png {png_path}"


def main():
    arguments = sys.argv[1:]
    if arguments == ["index"]:
        print(f"ok {write_index(ddd_home())}")
        return
    if len(arguments) != 2:
        print("usage: x.py <spec.json> <out.html> | x.py index")
        sys.exit(2)
    spec_path, output_path = arguments
    output_directory = os.path.dirname(os.path.abspath(output_path))
    home = ddd_home()
    in_threads = os.path.dirname(output_directory) == threads_directory(home)
    try:
        with open(spec_path) as spec_file:
            spec_data = json.load(spec_file)
        page = render(spec_data, output_directory, "../../index.html" if in_threads else None)
    except (SpecError, json.JSONDecodeError) as error:
        print(f"spec error: {error}")
        sys.exit(1)
    with open(output_path, "w") as out_file:
        out_file.write(page)
    if in_threads:
        print(f"ok {os.path.abspath(output_path)}")
        print(f"index {write_index(home)}")
    else:
        print(f"ok {os.path.abspath(output_path)}")
    if png_mode():
        print(write_png(output_path))


if __name__ == "__main__":
    main()
