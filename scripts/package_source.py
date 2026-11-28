"""Build the contest source ZIP from distributable project files."""

from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
TOP_LEVEL = (".dockerignore", ".gitignore", "Dockerfile", "README.md", "requirements.txt",
             "requirements-dev.txt", "requirements-linux.lock")
SOURCE_DIRS = ("khopca", "scripts", "evaluation", "tests", "data")
EXTENSIONS = {".py", ".html", ".css", ".js", ".csv", ".json", ".jsonl", ".md"}


def package(root: Path, output: Path) -> None:
    paths = [root / name for name in TOP_LEVEL]
    for name in SOURCE_DIRS:
        paths.extend(p for p in (root / name).rglob("*") if p.is_file() and p.suffix in EXTENSIONS)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        archive = Path(staging) / output.name
        with ZipFile(archive, "w") as bundle:
            for path in sorted(paths):
                entry = ZipInfo(path.relative_to(root).as_posix())
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                bundle.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED)
        with ZipFile(archive) as bundle:
            corrupt = bundle.testzip()
            if corrupt is not None:
                raise ValueError(f"Could not verify archived file {corrupt}")
        archive.replace(output)


if __name__ == "__main__":
    destination = ROOT / "dist" / "Khop-Ca-source.zip"
    package(ROOT, destination)
    with destination.open("rb") as handle:
        print(destination, file_digest(handle, "sha256").hexdigest())
