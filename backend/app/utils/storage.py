import os
import uuid
import shutil
from pathlib import Path
from typing import Tuple, Optional
from fastapi import UploadFile, HTTPException

class StorageService:
    """
    Storage abstraction service.
    Normalizes paths into POSIX format ('/' separator), validates MIME types,
    and enforces maximum file limits.
    """

    DEFAULT_UPLOAD_DIR = Path("./uploads")
    SPECIMEN_UPLOAD_DIR = Path("./uploads/specimens")

    ALLOWED_MIME_TYPES = {
        "image/jpeg", "image/png", "image/webp", "image/tiff", "image/bmp"
    }
    MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB

    @classmethod
    def ensure_directories(cls):
        """Ensure upload directories exist"""
        cls.DEFAULT_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        cls.SPECIMEN_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    @classmethod
    def normalize_posix_path(cls, path_str: str) -> str:
        """Convert any Windows backslashes into POSIX forward slashes"""
        if not path_str:
            return ""
        return str(Path(path_str)).replace('\\', '/')

    @classmethod
    async def save_uploaded_file(
        cls,
        file: UploadFile,
        destination_dir: Optional[Path] = None
    ) -> Tuple[str, str, int]:
        """
        Validate and save an uploaded file securely.
        Returns (posix_file_path, original_filename, file_size_bytes).
        """
        cls.ensure_directories()
        target_dir = destination_dir or cls.DEFAULT_UPLOAD_DIR

        # Validate MIME type
        if file.content_type not in cls.ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type '{file.content_type}'. Allowed types: JPEG, PNG, WEBP, TIFF, BMP."
            )

        # Generate unique safe filename
        ext = file.filename.split(".")[-1].lower() if "." in file.filename else "jpg"
        unique_name = f"{uuid.uuid4().hex}.{ext}"
        destination_path = target_dir / unique_name

        try:
            content = await file.read()
            file_size = len(content)

            if file_size > cls.MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=400,
                    detail=f"File exceeds maximum allowed size of {cls.MAX_FILE_SIZE // (1024*1024)} MB"
                )

            with open(destination_path, "wb") as f:
                f.write(content)

            posix_path = cls.normalize_posix_path(str(destination_path))
            return posix_path, file.filename, file_size

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to save uploaded file: {str(e)}"
            )

    @classmethod
    def get_file_url(cls, file_path_str: str, base_url: str = "http://localhost:5000") -> str:
        """Generate static access URL for a stored file"""
        normalized = cls.normalize_posix_path(file_path_str)
        # Extract path relative to uploads/
        if "uploads/" in normalized:
            rel_part = normalized.split("uploads/")[-1]
            return f"{base_url}/uploads/{rel_part}"
        filename = Path(file_path_str).name
        return f"{base_url}/uploads/{filename}"
