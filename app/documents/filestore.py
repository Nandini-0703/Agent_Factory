

import aiofiles
from pathlib import Path


class FileStore:
    def __init__(self, base_dir: str = "./data/projects"):
        self.base_dir = Path(base_dir)

    def _upload_dir(self, project_id: str) -> Path:
        path = self.base_dir / project_id / "uploads"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def build_path(self, project_id: str, document_id: str, ext: str) -> Path:
        return self._upload_dir(project_id) / f"{document_id}.{ext}"

    async def save(self, project_id: str, document_id: str, ext: str, data: bytes) -> Path:
        path = self.build_path(project_id, document_id, ext)
        async with aiofiles.open(path, "wb") as f:
            await f.write(data)
        return path

    def ping(self) -> bool:
        try:
            self.base_dir.mkdir(parents=True, exist_ok=True)
            probe = self.base_dir / ".ping"
            probe.touch()
            probe.unlink()
            return True
        except Exception:
            return False


filestore = FileStore()
