#!/usr/bin/env python3
"""Generate hand-drawn deck illustrations with an Azure OpenAI image deployment (Entra ID via Azure CLI).

    export IMAGE_ENDPOINT='https://<resource>.cognitiveservices.azure.com/openai/deployments/<deployment>/images/generations?api-version=2024-02-01'
    python .github/skills/hand-drawn-illustration/scripts/generate.py spec.yaml --out evals/presentation/assets/images
    python .github/skills/hand-drawn-illustration/scripts/generate.py spec.yaml --dry-run   # print prompts only

spec.yaml is a list of images:

    - name: hd-judge          # file name without extension -> hd-judge.jpg
      shape: panel            # cover (16:9, subject in right 45%) | panel (2:3 side panel) | square
      subject: A robot in a judge wig weighs two papers on a balance scale ...

The shared style suffix and recurring characters are added automatically. The bearer token comes from
`az account get-access-token --resource https://cognitiveservices.azure.com`, using AZURE_CONFIG_DIR
(default ~/.azure-global, so a China-cloud login in ~/.azure is left alone). No API key is used.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

STYLE = (
    "Style: loose hand-drawn pen-and-ink doodle with light pencil hatching and a very light, sparse watercolor wash, "
    "like a notebook sketch. Plain off-white paper background (#F7F4EE). Muted, restrained palette: charcoal ink "
    "lines (#333333), soft slate blue (#4A6C8C), warm grey, and only a tiny touch of muted brick red (#B5533C). "
    "No glow, no neon, no gradients. No text, no words, no letters, no numbers, no watermarks, no logos."
)
ROBOT = "a simple friendly little robot (boxy body, round head, two dot eyes, small antenna)"
SHAPES = {
    "cover": ("1536x1024", "Wide landscape composition. Everything is drawn in the right 45% of the frame; "
                           "the left 55% is completely empty plain paper. "),
    "panel": ("1024x1536", "Tall portrait composition. "),
    "square": ("1024x1024", ""),
}


def build_prompt(item: dict) -> str:
    subject = item["subject"].strip().replace("{robot}", ROBOT)
    subject = subject[:1].upper() + subject[1:]
    return SHAPES[item.get("shape", "panel")][1] + subject + " " + STYLE


def get_token(config_dir: str) -> str:
    env = dict(os.environ, AZURE_CONFIG_DIR=os.path.expanduser(config_dir))
    try:
        return subprocess.check_output(
            ["az", "account", "get-access-token", "--resource", "https://cognitiveservices.azure.com",
             "--query", "accessToken", "-o", "tsv"], env=env, text=True, stderr=subprocess.PIPE).strip()
    except subprocess.CalledProcessError as e:
        sys.exit(f"Azure CLI token failed ({e.stderr.strip()[:300]}).\nSign in first:\n"
                 f"  AZURE_CONFIG_DIR={config_dir} az cloud set --name AzureCloud\n"
                 f"  AZURE_CONFIG_DIR={config_dir} az login --use-device-code --allow-no-subscriptions")


def generate(endpoint: str, token: str, item: dict, quality: str) -> bytes:
    size = SHAPES[item.get("shape", "panel")][0]
    body = json.dumps({"prompt": build_prompt(item), "size": size, "n": 1, "quality": quality}).encode()
    req = urllib.request.Request(endpoint, body, {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read()[:400].decode(errors='replace')}") from None
    return base64.b64decode(data["data"][0]["b64_json"])


def save_jpeg(png: bytes, shape: str, path: Path) -> tuple[int, int]:
    from PIL import Image

    im = Image.open(io.BytesIO(png)).convert("RGB")
    if shape == "cover":  # 3:2 -> 16:9, centre crop
        w, h = im.size
        target = round(w * 9 / 16)
        top = (h - target) // 2
        im = im.crop((0, top, w, top + target))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, "JPEG", quality=84, optimize=True, progressive=True)
    return im.size


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", help="YAML or JSON list of {name, shape, subject}")
    ap.add_argument("--out", default=".", help="output folder for <name>.jpg")
    ap.add_argument("--only", nargs="*", help="generate only these names")
    ap.add_argument("--endpoint", default=os.environ.get("IMAGE_ENDPOINT"))
    ap.add_argument("--az-config-dir", default=os.environ.get("AZURE_CONFIG_DIR", "~/.azure-global"))
    ap.add_argument("--quality", default="high", choices=["low", "medium", "high"])
    ap.add_argument("--keep-png", action="store_true", help="also keep the raw PNG next to the JPEG")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    text = Path(args.spec).read_text(encoding="utf-8")
    if args.spec.endswith(".json"):
        items = json.loads(text)
    else:
        import yaml

        items = yaml.safe_load(text)
    items = [i for i in items if not args.only or i["name"] in args.only]
    for i in items:
        if i.get("shape", "panel") not in SHAPES:
            sys.exit(f"{i['name']}: shape must be one of {list(SHAPES)}")
    if args.dry_run:
        for i in items:
            print(f"## {i['name']} ({SHAPES[i.get('shape', 'panel')][0]})\n{build_prompt(i)}\n")
        return 0
    if not args.endpoint:
        sys.exit("set IMAGE_ENDPOINT or pass --endpoint (the full .../images/generations?api-version=... URL)")

    token = get_token(args.az_config_dir)
    out = Path(args.out)

    def run(item: dict) -> str:
        png = generate(args.endpoint, token, item, args.quality)
        if args.keep_png:
            (out / f"{item['name']}.png").write_bytes(png)
        size = save_jpeg(png, item.get("shape", "panel"), out / f"{item['name']}.jpg")
        return f"ok {item['name']}.jpg {size[0]}x{size[1]}"

    failed = 0
    with ThreadPoolExecutor(4) as ex:
        for item, fut in [(i, ex.submit(run, i)) for i in items]:
            try:
                print(fut.result(), flush=True)
            except Exception as e:
                failed += 1
                print(f"FAIL {item['name']}: {e}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
