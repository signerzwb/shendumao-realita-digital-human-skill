"""Render image + driving audio locally using T8 Realita v1.0.0."""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--t8", type=Path, required=True, help="T8 source checkout")
    parser.add_argument("--models", type=Path, required=True, help="Parent directory of base and GGUF folders")
    parser.add_argument("--manifest", type=Path, required=True, help="JSON array of local image and audio jobs")
    parser.add_argument("--resident-gib", type=float, default=0, help="0 uses block loading")
    parser.add_argument("--min-free-gib", type=float, default=8)
    parser.add_argument("--check", action="store_true", help="Check inputs, weights, runtime and CUDA without rendering")
    return parser.parse_args()


def load_jobs(manifest):
    manifest = manifest.resolve()
    entries = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if not isinstance(entries, list) or not entries:
        raise ValueError("The manifest must be a non-empty array")
    outputs = set()
    for job in entries:
        for field in ("image", "audio", "output"):
            job[field] = (manifest.parent / job[field]).resolve()
        for field in ("image", "audio"):
            if not job[field].is_file():
                raise FileNotFoundError(job[field])
        output = job["output"]
        if output.suffix.lower() != ".mp4" or output in outputs:
            raise ValueError(f"The output must be a unique MP4 path: {output}")
        outputs.add(output)
        for dimension in ("width", "height"):
            value = job[dimension]
            if type(value) is not int or value <= 0 or value % 32:
                raise ValueError(f"{dimension} must be a positive multiple of 32")
        if not job["prompt"].strip() or not job["motion"].strip():
            raise ValueError("prompt and motion must be non-empty")
    return entries


def progress(*items):
    print(f"{time.strftime('%H:%M:%S')} |", *items, flush=True)


def main():
    args = arguments()
    jobs = load_jobs(args.manifest)
    sys.path.insert(0, str(args.t8.resolve()))
    import numpy as np
    import torch
    from PIL import Image, ImageOps
    from realita_native.engine import Engine, resolve_precision, tensor_batch
    from realita_native.local import LocalPipeline  # Validates runtime dependencies before a job starts.
    from realita_native.memory import device_memory
    from realita_native.timeline import DRIVING_RATE, FPS, audio_target_frames

    model = args.models.resolve() / "SenseNova-Realita-V1.0"
    resolve_precision(model, "Q4_0")
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("A CUDA GPU with BF16 support is required for this configuration.")
    subprocess.run(["ffmpeg", "-version"], check=True, stdout=subprocess.DEVNULL)
    free, total = device_memory(torch.device("cuda:0"))
    name = torch.cuda.get_device_name(0)
    progress(name, f"{free / 2**30:.2f}/{total / 2**30:.2f} GiB free", "Q4_0 files present")
    if args.check:
        return
    if free < args.min_free_gib * 2**30:
        raise RuntimeError("Currently available VRAM is below the selected threshold.")
    engine = Engine()
    try:
        for job in jobs:
            destination = job["output"]
            receipt = destination.with_suffix(".json")
            if destination.exists() and not receipt.exists():
                raise FileExistsError(f"Existing video without a receipt, preserve and inspect it: {destination}")
            if destination.exists():
                progress("Already complete", destination)
                continue
            width, height = job["width"], job["height"]
            with Image.open(job["image"]) as original:
                image = ImageOps.fit(original.convert("RGB"), (width, height), Image.Resampling.LANCZOS)
            reference = torch.from_numpy(np.asarray(image, dtype=np.float32))[None] / 255
            raw = subprocess.check_output([
                "ffmpeg", "-nostdin", "-v", "error", "-i", str(job["audio"]), "-vn",
                "-ar", str(DRIVING_RATE), "-ac", "1", "-f", "f32le", "-",
            ])
            samples = np.frombuffer(raw, dtype="<f4").copy()
            if not len(samples):
                raise ValueError(f"No audio samples: {job['audio']}")
            waveform = {"waveform": torch.from_numpy(samples)[None, None], "sample_rate": DRIVING_RATE}
            frame_count = audio_target_frames(len(samples), DRIVING_RATE)
            timeline = [{"end_frame": frame_count - 1, "motion_text": job["motion"]}]
            batch = tensor_batch("RefA2V", reference, job["prompt"], timeline, width, height, FPS, audio=waveform)
            warm = engine.model is not None
            progress(destination.name, batch["video_shape"].tolist(), "warm" if warm else "cold")
            torch.cuda.reset_peak_memory_stats()
            result = engine.render(
                model, "Q4_0", batch, destination, seed=job.get("seed", 42),
                resident_gib=args.resident_gib, status=progress, progress=progress,
                preview=lambda path, count: progress("Preview", path.name, count),
            )
            result.update(gpu=name, width=width, height=height, fps=FPS, warm=warm,
                          driver_seconds=len(samples) / DRIVING_RATE,
                          peak_torch_allocated_bytes=torch.cuda.max_memory_allocated(),
                          peak_torch_reserved_bytes=torch.cuda.max_memory_reserved())
            receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            progress("Complete", destination)
    finally:
        engine.unload()


if __name__ == "__main__":
    main()
