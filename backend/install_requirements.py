"""Install the Agent lock with Chroma's serialization dependency corrected."""

import argparse
import base64
import csv
import hashlib
import importlib.metadata
import io
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile


CHROMA = 'chromadb-1.5.9'
# SHA-256 of each published PyPI wheel for this version.
CHROMA_WHEELS = {
    'cp39-abi3-macosx_10_12_x86_64': '60701011b5e6409647fa40d12c7c5a66b2b0bfcf33a52db2ad53a30a2abc4957',
    'cp39-abi3-macosx_11_0_arm64': '814b9c95617377f6501e5757d63dfddb554a283a7739c87b9fa573850174e6f3',
    'cp39-abi3-manylinux_2_17_aarch64.manylinux2014_aarch64': '9192d111bd662241625867962333d99369a00769a50f8b2f58cb388731274d7e',
    'cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64': 'cc09b3df76e5a5cb386aed2715a2eea152e3949f9e1ba93c7119505377749929',
    'cp39-abi3-win_amd64': '4fd0b560e56761b7f3cb4d5c6205fd5f20814484b4a3e4e9af9038c2b428fc6c',
}
ORIGINAL_REQUIREMENT = b'Requires-Dist: orjson>=3.9.12'
REPLACEMENT_REQUIREMENT = b'Requires-Dist: meteorjson-orjson>=0.1.0,<0.2.0'


def adapt_chroma_wheel(wheel, destination):
    tag = wheel.stem.removeprefix(CHROMA + '-')
    with wheel.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    if not wheel.name.startswith(CHROMA + '-') or digest != CHROMA_WHEELS.get(tag):
        raise ValueError(f'Unrecognized Chroma wheel: {wheel.name}')

    metadata_path = CHROMA + '.dist-info/METADATA'
    record_path = CHROMA + '.dist-info/RECORD'
    with ZipFile(wheel) as source, ZipFile(destination, 'w') as output:
        metadata = source.read(metadata_path)
        if metadata.splitlines().count(ORIGINAL_REQUIREMENT) != 1:
            raise ValueError('Unexpected Chroma serialization dependency')
        patched = metadata.replace(ORIGINAL_REQUIREMENT, REPLACEMENT_REQUIREMENT, 1)
        digest = base64.urlsafe_b64encode(hashlib.sha256(patched).digest()).rstrip(b'=').decode()
        record = io.StringIO(newline='')
        rows = list(csv.reader(source.read(record_path).decode().splitlines()))
        if sum(row[0] == metadata_path for row in rows) != 1:
            raise ValueError('Unexpected Chroma wheel metadata record')
        writer = csv.writer(record, lineterminator='\n')
        for row in rows:
            writer.writerow([metadata_path, 'sha256=' + digest, str(len(patched))] if row[0] == metadata_path else row)
        replacements = {metadata_path: patched, record_path: record.getvalue().encode()}
        for entry in source.infolist():
            content = replacements[entry.filename] if entry.filename in replacements else source.read(entry)
            output.writestr(entry, content)


def require_no_orjson():
    try:
        importlib.metadata.distribution('orjson')
    except importlib.metadata.PackageNotFoundError:
        return
    raise SystemExit('The orjson distribution is installed. Use a clean Agent virtual environment.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--retries', type=int, default=5)
    parser.add_argument('--timeout', type=int, default=120)
    options = parser.parse_args()
    require_no_orjson()
    pip = [sys.executable, '-m', 'pip']
    network = ['--retries', str(options.retries), '--timeout', str(options.timeout)]
    requirements = Path(__file__).resolve().with_name('requirements.txt')
    with tempfile.TemporaryDirectory(prefix='trip-agent-wheels-') as directory:
        work = Path(directory)
        upstream = work / 'upstream'
        subprocess.run(pip + ['download', *network, '--no-deps', '--only-binary=:all:',
                              '--dest', str(upstream), 'chromadb==1.5.9'], check=True)
        (wheel,) = upstream.glob('*.whl')
        patched = work / wheel.name
        adapt_chroma_wheel(wheel, patched)
        subprocess.run(pip + ['install', *network, '-r', str(requirements), str(patched)], check=True)
    require_no_orjson()
    subprocess.run(pip + ['check'], check=True)


if __name__ == '__main__':
    main()
