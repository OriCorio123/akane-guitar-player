"""
loaders/omr.py – Optical Music Recognition: PDF/image → MusicXML → notes.

Tries Audiveris first (via the AUDIVERIS env var or PATH), then homr.
If neither is available, raises ImportError with an explanatory message.

Multi-page PDFs: Audiveris handles them natively.
                 homr only supports images; for PDFs we split pages with
                 pdf2image (optional) and process each page.

Return type: List[Tuple[str, List[Tuple[float, int]]]]
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

TrackList = list[tuple[str, list[tuple[float, int]]]]


def _find_audiveris() -> str | None:
    """Return the path to the Audiveris executable, or None."""
    env_path = os.environ.get("AUDIVERIS")
    if env_path and shutil.which(env_path):
        return env_path
    return shutil.which("Audiveris") or shutil.which("audiveris")


def _has_homr() -> bool:
    try:
        import homr  # type: ignore  # noqa: F401
        return True
    except ImportError:
        return False


def load_sheet_image(path: str | Path, bpm_override: float = 0) -> TrackList:
    """Run OMR on *path* (PDF or image) and return tracks.

    Parameters
    ----------
    path:
        Path to a PDF, PNG, or JPG file.
    bpm_override:
        Passed to the MusicXML loader after OMR.
    """
    from akane_guitar_player.loaders.musicxml import load_musicxml  # local import

    path = Path(path)
    suffix = path.suffix.lower()

    audiveris = _find_audiveris()
    if audiveris:
        return _run_audiveris(audiveris, path, bpm_override)

    if _has_homr():
        return _run_homr(path, bpm_override)

    raise ImportError(
        "No OMR tool found.\n\n"
        "To use PDF/image sheet music, install one of:\n"
        "  • Audiveris (needs Java): https://github.com/Audiveris/audiveris\n"
        "    Then set the AUDIVERIS environment variable to its executable.\n"
        "  • homr (images only):  pip install homr\n\n"
        "For PDFs with homr, also install:  pip install pdf2image\n"
        "(and add poppler to PATH on Windows)"
    )


# ---------------------------------------------------------------------------
# Audiveris backend
# ---------------------------------------------------------------------------

def _run_audiveris(exe: str, path: Path, bpm_override: float) -> TrackList:
    """Run Audiveris on *path* and load the resulting MusicXML."""
    from akane_guitar_player.loaders.musicxml import load_musicxml

    with tempfile.TemporaryDirectory() as tmpdir:
        cmd = [exe, "-batch", "-export", "-output", tmpdir, str(path)]
        logger.info("Running Audiveris: %s", " ".join(cmd))
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            raise RuntimeError(
                f"Audiveris failed (exit {result.returncode}):\n{result.stderr[-2000:]}"
            )

        # Find exported MusicXML
        xml_files = list(Path(tmpdir).rglob("*.xml")) + list(Path(tmpdir).rglob("*.mxl"))
        if not xml_files:
            raise RuntimeError(
                "Audiveris ran but produced no MusicXML output.\n"
                "The image may be too low-resolution or contain unsupported notation."
            )

        tracks, _warnings = load_musicxml(xml_files[0], bpm_override=bpm_override)
        if not tracks:
            raise RuntimeError("OMR produced a MusicXML file but it contained no notes.")
        return tracks


# ---------------------------------------------------------------------------
# homr backend
# ---------------------------------------------------------------------------

def _run_homr(path: Path, bpm_override: float) -> TrackList:
    """Run homr on an image or PDF file in-process.

    Running in-process avoids spawning a subprocess with ``sys.executable``
    (which inside a PyInstaller ``.exe`` would launch a second GUI instance).
    """
    from akane_guitar_player.loaders.musicxml import load_musicxml

    if not _has_homr():
        raise ImportError("homr not installed: pip install homr")

    try:
        import onnxruntime as ort  # type: ignore
        from homr.main import (  # type: ignore
            ProcessingConfig,
            download_weights,
            run_homr,
        )
        from homr.music_xml_generator import XmlGeneratorArguments  # type: ignore
        from homr.onnx_providers import (  # type: ignore
            coreml_available,
            cuda_available,
            rocm_available,
        )
        from homr.pdf_utils import render_pdf_to_image  # type: ignore
    except ImportError as exc:
        raise ImportError(f"homr dependency missing: {exc}") from exc

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        local_input = tmp_path / path.name
        shutil.copy2(path, local_input)

        logger.info("Running homr (in-process) on %s", local_input)
        try:
            transformer_use_gpu = bool(cuda_available() or rocm_available())
            segnet_use_gpu = bool(
                cuda_available() or rocm_available() or coreml_available()
            )
            download_weights(segnet_use_gpu, transformer_use_gpu, False)
            ort.set_default_logger_severity(3)

            config = ProcessingConfig(
                enable_debug=False,
                enable_cache=False,
                write_staff_positions=False,
                read_staff_positions=False,
                selected_staff=-1,
                transformer_use_gpu=transformer_use_gpu,
                segnet_use_gpu=segnet_use_gpu,
                coreml_encoder=False,
                title_detection=False,
            )
            xml_generator_args = XmlGeneratorArguments(
                large_page=False,
                metronome=None,
                tempo=None,
            )

            if local_input.suffix.lower() == ".pdf":
                images_to_combine = render_pdf_to_image(str(local_input))
            else:
                images_to_combine = [str(local_input)]

            run_homr(images_to_combine, config, xml_generator_args)
        except Exception as exc:  # noqa: BLE001
            logger.exception("homr transcription failed")
            raise RuntimeError(f"homr transcription failed: {exc}") from exc

        xml_files = (
            list(tmp_path.glob("*.musicxml"))
            + list(tmp_path.glob("*.xml"))
            + list(tmp_path.glob("*.mxl"))
        )
        if not xml_files:
            raise RuntimeError("homr produced no MusicXML output.")

        tracks, _warnings = load_musicxml(xml_files[0], bpm_override=bpm_override)
        if not tracks:
            raise RuntimeError("OMR produced a file but it contained no notes.")
        return tracks


def _run_homr_pdf(path: Path, bpm_override: float) -> TrackList:
    """Split a PDF into images and run homr on each page."""
    try:
        from pdf2image import convert_from_path  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "pdf2image is required for PDF + homr:\n"
            "  pip install pdf2image\n"
            "  Add poppler binaries to PATH on Windows."
        ) from exc

    all_tracks: TrackList = []
    with tempfile.TemporaryDirectory() as tmpdir:
        images = convert_from_path(str(path), dpi=300, output_folder=tmpdir)
        if not images:
            raise RuntimeError("Could not extract pages from PDF.")

        for i, image in enumerate(images):
            img_path = Path(tmpdir) / f"page_{i:03d}.png"
            image.save(str(img_path), "PNG")
            try:
                page_tracks = _run_homr(img_path, bpm_override)
                for name, events in page_tracks:
                    all_tracks.append((f"{name} (p{i+1})", events))
            except Exception as exc:  # noqa: BLE001
                logger.warning("homr failed on page %d: %s", i + 1, exc)

    if not all_tracks:
        raise RuntimeError("OMR found no notes in any page of the PDF.")
    return all_tracks
