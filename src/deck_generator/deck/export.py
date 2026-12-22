from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from deck_generator.const import PDF_EXPORT_TIMEOUT_SECONDS, SOFFICE
from deck_generator.core import BuildError, ensure
from deck_generator.logging_utils import get_logger

logger = get_logger(__name__)

_DEFAULT_INSTALLS = (Path("C:/Program Files/LibreOffice/program/soffice.exe"),
                     Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"))


def find_soffice(configured: str = SOFFICE) -> Path | None:
    candidates = [configured, shutil.which("soffice"), shutil.which("libreoffice"), *map(str, _DEFAULT_INSTALLS)]
    return next((Path(c) for c in candidates if c and Path(c).is_file()), None)


class PdfExporter:
    """Convert a PPTX to PDF with headless LibreOffice, using a throwaway user profile."""

    def __init__(self, executable: Path | None = None, timeout_seconds: int = PDF_EXPORT_TIMEOUT_SECONDS):
        self._executable = executable or find_soffice()
        self._timeout_seconds = timeout_seconds

    def export(self, pptx: Path) -> Path:
        ensure(self._executable, "Set SOFFICE to the LibreOffice executable", BuildError)
        with tempfile.TemporaryDirectory() as profile:
            command = [str(self._executable), "-env:UserInstallation=" + Path(profile).resolve().as_uri(),
                       "--headless", "--convert-to", "pdf", "--outdir", str(pptx.parent), str(pptx)]
            subprocess.run(command, timeout=self._timeout_seconds, check=True, capture_output=True)
        pdf = pptx.with_suffix(".pdf")
        logger.info("Exported PDF.", extra={"extra_data": {"pdf": pdf.name}})
        return pdf
