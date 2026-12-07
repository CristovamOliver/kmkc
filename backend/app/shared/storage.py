import hashlib
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.core.exceptions import NotFoundException, ValidationAppException


class LocalFileStorage:
    """Safe local disk storage abstraction for invoice PDF/XML files and generated reports."""

    def __init__(self, base_dir: Path | None = None) -> None:
        settings = get_settings()
        self.base_dir = (base_dir or settings.storage_base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _safe_resolve(self, relative_path: str) -> Path:
        candidate = (self.base_dir / relative_path).resolve()
        if not candidate.is_relative_to(self.base_dir):
            raise ValidationAppException("Caminho de arquivo inválido.")
        return candidate

    def save_bytes(
        self,
        subfolder: str,
        extension: str,
        content: bytes,
    ) -> tuple[str, str, int]:
        """Persist bytes safely and return (relative_storage_path, sha256_hex, size_bytes)."""
        if not content:
            raise ValidationAppException("O arquivo enviado está vazio.")
        sha256_hex = hashlib.sha256(content).hexdigest()
        clean_ext = extension.lower().lstrip(".")
        rel_path = f"{subfolder.strip('/')}/{uuid4().hex}.{clean_ext}"
        abs_path = self._safe_resolve(rel_path)
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_bytes(content)
        return rel_path, sha256_hex, len(content)

    def read_bytes(self, relative_path: str) -> bytes:
        """Read bytes from storage, raising NotFoundException if missing."""
        abs_path = self._safe_resolve(relative_path)
        if not abs_path.is_file():
            raise NotFoundException("Arquivo físico não encontrado no armazenamento.")
        return abs_path.read_bytes()

    def get_file_path(self, relative_path: str) -> Path:
        """Resolve an existing file path safely."""
        abs_path = self._safe_resolve(relative_path)
        if not abs_path.is_file():
            raise NotFoundException("Arquivo físico não encontrado no armazenamento.")
        return abs_path

    def delete_if_exists(self, relative_path: str) -> None:
        """Remove a stored file if present (used on rollback)."""
        abs_path = self._safe_resolve(relative_path)
        if abs_path.is_file():
            abs_path.unlink()
