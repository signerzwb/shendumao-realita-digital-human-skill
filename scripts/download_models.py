import argparse
import concurrent.futures
import hashlib
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests


MIRROR = "https://modelscope.cn"
RETRIES = 6
SLICE_SIZE = 2 * 1024**3


def hasher(item):
    name = "sha1" if item["algorithm"] == "git-sha1" else "sha256"
    digest = hashlib.new(name)
    if name == "sha1":
        digest.update(f"blob {item['bytes']}\0".encode())
    return digest


def verified(path, item):
    if not path.is_file() or path.stat().st_size != item["bytes"]:
        return False
    digest = hasher(item)
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024**2), b""):
            digest.update(chunk)
    return digest.hexdigest() == item["hash"]


def candidates(repo, item):
    repo_id = repo["repo"]
    model = repo_id.split("/")[1]
    mirror_id = f"SenseNova/{model}" if repo_id.startswith("sensenova/") else repo_id
    filename = quote(item["path"])
    return [
        f"{MIRROR}/models/{mirror_id}/resolve/master/{filename}",
        f"https://huggingface.co/{repo_id}/resolve/{repo['revision']}/{filename}",
    ]


def fetch_range(part, urls, first, last):
    expected = last - first + 1
    for attempt in range(RETRIES):
        saved = part.stat().st_size if part.is_file() else 0
        if saved == expected:
            return
        if saved > expected:
            raise RuntimeError(f"Oversized part: {part}")
        try:
            headers = {"Range": f"bytes={first + saved}-{last}", "Accept-Encoding": "identity"}
            url = urls[0] if attempt < 4 else urls[1]
            with requests.get(url, headers=headers, stream=True, timeout=(15, 65)) as response:
                response.raise_for_status()
                actual = response.headers.get("Content-Range", "")
                if response.status_code != 206 or not actual.startswith(f"bytes {first + saved}-{last}/"):
                    raise RuntimeError(f"Unexpected range: HTTP {response.status_code} {actual}")
                with part.open("ab") as stream:
                    for chunk in response.iter_content(1024**2):
                        stream.write(chunk)
        except (OSError, requests.RequestException, RuntimeError) as exc:
            print(f"Retry {part.name}: {exc}", flush=True)
            time.sleep(min(2**attempt, 10))
    if not part.is_file() or part.stat().st_size != expected:
        raise RuntimeError(f"Incomplete download: {part}")


def fetch_small(path, urls, item):
    temp = path.with_suffix(path.suffix + ".part")
    for url in urls:
        try:
            response = requests.get(url, timeout=25)
            response.raise_for_status()
            temp.write_bytes(response.content)
            if verified(temp, item):
                temp.replace(path)
                return
        except (OSError, requests.RequestException):
            continue
    raise RuntimeError(f"No source matched pinned hash: {path}")


def download(t8, models, verify_only=False):
    sys.path.insert(0, str(t8.resolve()))
    from realita_native.download import selected

    remaining = []
    for repo, item in selected("Q4_0"):
        path = models.resolve() / repo["repo"].split("/")[1] / item["path"]
        if verified(path, item):
            continue
        remaining.append((path, item, candidates(repo, item)))
    if verify_only and remaining:
        for path, _, _ in remaining:
            print(f"Missing or hash mismatch: {path}")
        raise SystemExit(1)
    remaining.sort(key=lambda entry: -entry[1]["bytes"])
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        large_files = []
        small_jobs = []
        for path, item, urls in remaining:
            path.parent.mkdir(parents=True, exist_ok=True)
            if item["bytes"] < 20 * 1024**2:
                small_jobs.append(pool.submit(fetch_small, path, urls, item))
                continue
            parts = []
            print(f"Downloading {path.name} ({item['bytes']:,} bytes)", flush=True)
            for start in range(0, item["bytes"], SLICE_SIZE):
                end = min(item["bytes"], start + SLICE_SIZE) - 1
                part = path.with_name(f"{path.name}.{start}.part")
                parts.append((part, pool.submit(fetch_range, part, urls, start, end)))
            large_files.append((path, item, parts))
        for path, item, parts in large_files:
            merged = path.with_suffix(path.suffix + ".merge")
            digest = hasher(item)
            with merged.open("wb") as output:
                for part, job in parts:
                    job.result()
                    with part.open("rb") as source:
                        for chunk in iter(lambda: source.read(8 * 1024**2), b""):
                            digest.update(chunk)
                            output.write(chunk)
            if merged.stat().st_size != item["bytes"] or digest.hexdigest() != item["hash"]:
                raise RuntimeError(f"Hash mismatch: {path}")
            merged.replace(path)
            for part, _ in parts:
                part.unlink()
            print(f"Verified {path.name}", flush=True)
        for job in small_jobs:
            job.result()
    print("All Q4_0 files match the pinned catalog.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download Realita Q4_0 with ModelScope priority and verify the T8 catalog.")
    parser.add_argument("--t8", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true", help="Verify existing files without network access")
    args = parser.parse_args()
    download(args.t8, args.models, args.verify_only)
