"""A single writer publishes masked snapshots. Readers only see complete revisions."""

import json
import math
import os
import re
import tempfile
import unicodedata
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from threading import RLock


class Conflict(ValueError):
    pass


SENSITIVE = re.compile(
    r"""(?ix)
    \b(?:api[_-]?key|password|secret|access[_-]?token|token)["']?\s*[:=]\s*
        (?:"[^"\n]*"|'[^'\n]*'|[^\s,;]+)
    |\bbearer\s+[\w.~/+=-]+
    |\b(?:sk-|ghp_|github_pat_)[\w-]{10,}
    |(?<![\w.+-])[\w.+-]{1,80}\s*@\s*[\w-]{1,63}(?:\s*\.\s*[\w-]{1,63})+
    |(?<![\w.])(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\w)
    """
)
ROLES = ("operator", "reader")
LIMIT = 750


def mask(text):
    normalized = unicodedata.normalize("NFKC", text.replace("\r\n", "\n").replace("\r", "\n"))
    return SENSITIVE.sub(lambda m: "[masked]" + "\n" * m[0].count("\n"), normalized)


def digest(text):
    return sha256(text.encode()).hexdigest()


def validate(key, expected):
    if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}", key) or mask(key) != key:
        raise ValueError("Use a short document key with letters, digits, dots, underscores or hyphens.")
    if type(expected) is not int or expected < 0:
        raise ValueError("Expected version must be a nonnegative integer.")


def passages(text, title):
    lines = text.split("\n")
    section, page, i = title, 1, 0
    fence, table = None, ""
    while i < len(lines):
        line = lines[i]
        if line == "\f":
            page += 1
            table = ""
            i += 1
            continue
        if not line.strip():
            table = ""
            i += 1
            continue
        heading = re.match(r"^#{1,6}\s+(.+)", line)
        if not fence and heading:
            section = heading[1].strip()[:120]
            table = ""
            i += 1
            continue
        header = table
        if not fence and "|" in line and i+1 < len(lines):
            if "---" in lines[i+1] and re.fullmatch(r"[ |:-]+", lines[i+1]):
                table, header = line[:180] + "\n", ""
        start, size = i, 0
        while i < len(lines) and lines[i].strip() and size + len(lines[i]) <= LIMIT:
            if i > start and not fence and re.match(r"^#{1,6}\s", lines[i]):
                break
            marker = lines[i].lstrip()[:3]
            if marker in ("```", "~~~") and fence in (None, marker):
                fence = None if fence else marker
            size += len(lines[i]) + 1
            i += 1
        if start == i:
            i += 1
        body = "\n".join(lines[start:i])
        while body:
            stop = body.rfind(" ", 1, LIMIT) if len(body) > LIMIT else LIMIT
            stop = stop if stop > 0 else LIMIT
            yield dict(section=section, page=page, start=start+1, end=i, excerpt=body[:stop]), header
            body = body[stop:].lstrip()


class Store:
    def __init__(self, path, embed, model_id):
        self.path = Path(path)
        self.embed = embed
        self.model_id = model_id
        self.lock = RLock()
        self.docs = {}
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data["model"] != model_id:
                raise RuntimeError("Index model mismatch. Use a separate workspace for this model.")
            self.docs = data["documents"]

    def _publish(self, key, record):
        documents = {**self.docs, key: record}
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as output:
            temporary = Path(output.name)
            try:
                output.write(json.dumps(dict(model=self.model_id, documents=documents), allow_nan=False).encode())
                output.flush()
                os.fsync(output.fileno())
                output.close()
                os.replace(temporary, self.path)
            finally:
                temporary.unlink(missing_ok=True)
        self.docs = documents

    def _visible(self, role):
        if role not in ROLES:
            raise ValueError("Choose a valid role.")
        for record in self.docs.values():
            if record and (role == "operator" or record["doc"]["access"] == role):
                yield record

    def library(self, role):
        with self.lock:
            return [r["doc"].copy() for r in self._visible(role)]

    def chunks(self, role):
        with self.lock:
            result = []
            for record in self._visible(role):
                source = {k: record["doc"][k] for k in ("key", "title", "version")}
                for part in record["parts"]:
                    chunk = {k: part[k] for k in ("section", "page", "start", "end", "excerpt")}
                    result.append(dict(chunk, **source, embedding=part["embedding"].copy()))
            return result

    def put(self, key, title, expected, access, text):
        validate(key, expected)
        if access not in ROLES:
            raise ValueError("Choose a valid audience.")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120 or len(title.splitlines()) != 1:
            raise ValueError("Use a single-line title of up to 120 characters.")
        if not isinstance(text, str) or not 1 <= len(text) <= 50000:
            raise ValueError("Use 1 to 50,000 characters of plain text or Markdown.")
        title = mask(title.strip())
        text = re.sub(r"\n?\f\n?", "\n\f\n", mask(text))
        fingerprint = digest(json.dumps([title, access, text]))
        with self.lock:
            if key in self.docs and self.docs[key] is None:
                raise Conflict("This key was deleted. Use a new key.")
            old = self.docs.get(key)
            version = old["doc"]["version"] if old else 0
            if old and expected in (version-1, version) and old["fingerprint"] == fingerprint:
                return old["doc"].copy()
            if expected != version:
                raise Conflict("A different version is active. Refresh before editing.")
            cache = {part["hash"]: part["embedding"] for part in old["parts"]} if old else {}

        parts, missing = [], {}
        for part, header in passages(text, title):
            context = part["section"] + "\n" + header + part["excerpt"]
            code = digest("section-v1\0" + self.model_id + "\0" + context)
            parts.append(dict(part, hash=code))
            if code not in cache:
                missing[code] = context
        if not 1 <= len(parts) <= 512:
            raise ValueError("Provide body text in at most 512 passages.")
        if missing:
            vectors = self.embed(list(missing.values()))
            if len(vectors) != len(missing) or any(len(v) != 384 or not all(map(math.isfinite, v)) for v in vectors):
                raise RuntimeError("Embedding failed. No changes were published.")
            cache.update(zip(missing, vectors))
        for part in parts:
            part["embedding"] = cache[part["hash"]]
        doc = dict(key=key, title=title, access=access, text=text, version=version+1,
                   chunks=len(parts), masked=(title+text).count("[masked]"), reused=len(parts)-len(missing),
                   updated=datetime.now(timezone.utc).isoformat())
        with self.lock:
            if key in self.docs and self.docs[key] is not old:
                raise Conflict("The document changed while indexing. Refresh and try again.")
            self._publish(key, dict(doc=doc, parts=parts, fingerprint=fingerprint))
        return doc.copy()

    def delete(self, key, expected):
        validate(key, expected)
        with self.lock:
            old = self.docs.get(key)
            if not old or old["doc"]["version"] != expected:
                raise Conflict("The document is missing or changed. Refresh before deleting.")
            self._publish(key, None)
