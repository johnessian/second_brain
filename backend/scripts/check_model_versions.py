#!/usr/bin/env python3
"""
Model Version Checker Script

Displays current vs available versions for AI models used in the transcription system.
Shows cached models, disk usage, and upgrade recommendations.

Usage:
    python backend/scripts/check_model_versions.py

Phase 13 Week 2 Task 2.1
"""

import sys
import os
from pathlib import Path

# Add backend to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import subprocess
import shutil
from datetime import datetime


def get_package_version(package_name: str) -> str:
    """Get installed version of a Python package."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "show", package_name],
            capture_output=True,
            text=True
        )
        for line in result.stdout.split('\n'):
            if line.startswith('Version:'):
                return line.split(':')[1].strip()
        return "Not installed"
    except Exception as e:
        return f"Error: {e}"


def get_latest_pypi_version(package_name: str) -> str:
    """Get latest available version from PyPI."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "index", "versions", package_name],
            capture_output=True,
            text=True
        )
        # Parse output like: "whisperx (3.7.4)"
        for line in result.stdout.split('\n'):
            if package_name in line.lower() and '(' in line:
                version = line.split('(')[1].split(')')[0]
                return version
        return "Unknown"
    except Exception:
        # Fallback: try pip install --dry-run
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", f"{package_name}==999.999.999"],
                capture_output=True,
                text=True
            )
            # Parse error message for available versions
            if "versions:" in result.stderr.lower():
                versions = result.stderr.split("versions:")[1].split(")")[0]
                version_list = [v.strip() for v in versions.split(",")]
                if version_list:
                    return version_list[0]
        except Exception:
            pass
        return "Unknown"


def get_huggingface_cache_info() -> dict:
    """Get information about cached HuggingFace models."""
    cache_dir = Path.home() / ".cache" / "huggingface" / "hub"

    info = {
        "path": str(cache_dir),
        "exists": cache_dir.exists(),
        "models": [],
        "total_size_gb": 0.0
    }

    if not cache_dir.exists():
        return info

    # Calculate total size
    total_size = 0
    model_dirs = []

    for item in cache_dir.iterdir():
        if item.is_dir() and item.name.startswith("models--"):
            model_name = item.name.replace("models--", "").replace("--", "/")
            model_size = sum(f.stat().st_size for f in item.rglob("*") if f.is_file())
            total_size += model_size
            model_dirs.append({
                "name": model_name,
                "size_gb": model_size / (1024 ** 3),
                "path": str(item)
            })

    # Sort by size descending
    model_dirs.sort(key=lambda x: x["size_gb"], reverse=True)

    info["models"] = model_dirs[:10]  # Top 10 by size
    info["total_size_gb"] = total_size / (1024 ** 3)

    return info


def check_torch_version() -> dict:
    """Check PyTorch version and CUDA availability."""
    try:
        import torch
        return {
            "version": torch.__version__,
            "cuda_available": torch.cuda.is_available(),
            "cuda_version": torch.version.cuda if torch.cuda.is_available() else None,
            "device_count": torch.cuda.device_count() if torch.cuda.is_available() else 0,
            "device_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
        }
    except ImportError:
        return {"version": "Not installed", "cuda_available": False}


def check_whisper_models() -> dict:
    """Check available Whisper model sizes."""
    # Standard Whisper model sizes
    models = {
        "tiny": {"params": "39M", "vram": "~1GB"},
        "base": {"params": "74M", "vram": "~1GB"},
        "small": {"params": "244M", "vram": "~2GB"},
        "medium": {"params": "769M", "vram": "~5GB"},
        "large-v2": {"params": "1.55B", "vram": "~10GB"},
        "large-v3": {"params": "1.55B", "vram": "~10GB"},
        "deepdml/faster-whisper-large-v3-turbo-ct2": {
            "params": "809M",
            "vram": "~6GB",
            "speed": "6x faster! Use this for turbo"
        },
    }

    return models


def main():
    """Main function to display model version information."""
    print("=" * 70)
    print("MODEL VERSION CHECK")
    print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # Python Packages
    print("\n## Python Packages\n")

    packages = [
        ("whisperx", "WhisperX"),
        ("pyannote.audio", "Pyannote Audio"),
        ("torch", "PyTorch"),
        ("torchaudio", "TorchAudio"),
        ("openai", "OpenAI"),
        ("sentence-transformers", "Sentence Transformers"),
    ]

    print(f"{'Package':<25} {'Installed':<15} {'Latest':<15} {'Status'}")
    print("-" * 70)

    for package, display_name in packages:
        installed = get_package_version(package)
        latest = get_latest_pypi_version(package)

        if installed == latest:
            status = "✓ Up to date"
        elif installed == "Not installed":
            status = "✗ Not installed"
        elif latest == "Unknown":
            status = "? Cannot check"
        else:
            status = f"⬆️ Update available"

        print(f"{display_name:<25} {installed:<15} {latest:<15} {status}")

    # PyTorch/CUDA Info
    print("\n## PyTorch & CUDA\n")
    torch_info = check_torch_version()
    print(f"PyTorch Version: {torch_info['version']}")
    print(f"CUDA Available: {torch_info['cuda_available']}")
    if torch_info['cuda_available']:
        print(f"CUDA Version: {torch_info['cuda_version']}")
        print(f"GPU Count: {torch_info['device_count']}")
        print(f"GPU Name: {torch_info['device_name']}")

    # Whisper Models
    print("\n## Whisper Model Options\n")
    whisper_models = check_whisper_models()

    print(f"{'Model':<45} {'Parameters':<12} {'VRAM':<12} {'Notes'}")
    print("-" * 90)

    for model, info in whisper_models.items():
        notes = info.get("speed", "")
        print(f"{model:<45} {info['params']:<12} {info['vram']:<12} {notes}")

    print("\n** Recommended: deepdml/faster-whisper-large-v3-turbo-ct2 (6x faster) **")

    # HuggingFace Cache
    print("\n## HuggingFace Model Cache\n")
    cache_info = get_huggingface_cache_info()
    print(f"Cache Path: {cache_info['path']}")
    print(f"Cache Exists: {cache_info['exists']}")

    if cache_info['exists'] and cache_info['models']:
        print(f"Total Size: {cache_info['total_size_gb']:.2f} GB")
        print(f"\nCached Models (top 10 by size):")
        print("-" * 50)
        for model in cache_info['models']:
            print(f"  {model['name']}: {model['size_gb']:.2f} GB")
    else:
        print("No models cached yet.")

    # Current Configuration
    print("\n## Current Configuration\n")
    try:
        from backend.config import settings
        print(f"WHISPER_MODEL_SIZE: {settings.WHISPER_MODEL_SIZE}")
        print(f"COMPUTE_TYPE: {settings.COMPUTE_TYPE}")
        print(f"WHISPER_BATCH_SIZE: {settings.WHISPER_BATCH_SIZE}")
        print(f"TRANSCRIPTION_ENGINE: {settings.TRANSCRIPTION_ENGINE}")
        print(f"EMBEDDING_MODEL: {settings.EMBEDDING_MODEL}")
    except Exception as e:
        print(f"Could not load config: {e}")

    # Recommendations
    print("\n## Recommendations\n")
    print("1. If using large-v2, consider upgrading to large-v3-turbo for 6x speed")
    print("2. Pyannote 3.4.0 is stable; avoid 4.x (breaking changes)")
    print("3. WhisperX 3.7.4 uses lazy imports - import from whisperx.diarize")

    print("\n" + "=" * 70)


if __name__ == "__main__":
    main()
