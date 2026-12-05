"""Read bounded Python snapshots without extracting or executing repository files."""
import asyncio
import io
import re
import tokenize
import zipfile
import os
from pathlib import PurePosixPath
from urllib.parse import quote

import httpx
from fastapi import HTTPException

MIB = 1024 * 1024
ARCHIVE_LIMIT = 16 * MIB
IGNORED = {".git", ".venv", "venv", "__pycache__", "site-packages", "node_modules", "build", "dist"}
REPO = re.compile(r"(?:https://github\.com/)?([\w-]+)/([\w.-]+?)(?:\.git)?/?", re.ASCII)
REF = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._/-]{0,170}")


def archive(data, strip_root=False):
    files, skipped, size = {}, [], 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries = z.infolist()
            if len(entries) > 30000:
                raise HTTPException(413, "Archive exceeds 30,000 entries.")
            for entry in entries:
                path = PurePosixPath(entry.filename)
                if path.is_absolute() or ".." in path.parts or "\\" in entry.filename:
                    raise HTTPException(422, "Archive contains an invalid path.")
                if path.suffix != ".py" or IGNORED.intersection(path.parts) or entry.is_dir():
                    continue
                if entry.file_size > 512 * 1024:
                    skipped.append(str(path) + " (file exceeds 512 KiB)")
                    continue
                size += entry.file_size
                if len(files) >= 1500 or size > 12 * MIB:
                    raise HTTPException(413, "Python snapshot exceeds 1,500 files or 12 MiB. Upload a smaller package.")
                key = str(PurePosixPath(*path.parts[1:])) if strip_root else str(path)
                if key in files:
                    raise HTTPException(422, "Duplicate Python path in ZIP.")
                raw = z.read(entry)
                try:
                    encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
                    files[key] = raw.decode(encoding)
                except (SyntaxError, UnicodeError, LookupError):
                    skipped.append(key + " (unreadable encoding)")
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError) as exc:
        raise HTTPException(422, "Unreadable or unsupported ZIP archive.") from exc
    return files, skipped


async def github(repo, ref):
    match = REPO.fullmatch(repo.strip())
    if not match or not REF.fullmatch(ref) or ".." in ref or match[2] in {".", ".."}:
        raise HTTPException(422, "Enter a GitHub owner/repository and a valid revision.")
    url = f"https://codeload.github.com/{match[1]}/{match[2]}/legacy.zip/{quote(ref, safe='')}"
    try:
        async with asyncio.timeout(60), httpx.AsyncClient(timeout=20, proxy=os.getenv("HTTPS_PROXY") or os.getenv("https_proxy")) as client:
            async with client.stream("GET", url) as response:
                if response.status_code != 200:
                    raise HTTPException(422, f"GitHub returned {response.status_code}. Check public access and revision.")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > ARCHIVE_LIMIT:
                        raise HTTPException(413, "Repository archive exceeds 16 MiB.")
    except (httpx.HTTPError, TimeoutError) as exc:
        raise HTTPException(502, "GitHub is unreachable. Retry or upload the ZIP.") from exc
    return await asyncio.to_thread(archive, data, True)
