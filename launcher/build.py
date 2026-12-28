"""Build MosaicData.exe and stage a Python runtime in a fresh output directory."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
PYTHON = 'https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip'
DIGEST = '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--archive', type=Path, help='Optional local CPython embeddable ZIP')
    p.add_argument('--zig', type=Path, help='Path to a Zig 0.13.0 executable')
    args = p.parse_args()
    if args.zig:
        zig = args.zig.resolve()
    else:
        import ziglang
        zig = Path(ziglang.__file__).parent / ('zig.exe' if os.name == 'nt' else 'zig')
    if subprocess.check_output([zig, 'version'], text=True).strip() != '0.13.0':
        raise SystemExit('Use Zig 0.13.0 for this build.')
    headers = zig.parent / 'lib' / 'libc' / 'include' / 'any-windows-any'
    dest = args.output.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    if (dest / 'MosaicData.exe').exists() or (dest / 'runtime').exists():
        raise SystemExit('Refusing to overwrite the existing launcher or runtime.')
    with tempfile.TemporaryDirectory() as work:
        def run(*cmd):
            subprocess.run([zig, *cmd], cwd=work, check=True)
        run('cc', '-target', 'x86_64-windows-gnu', '-Os', '-fno-builtin', '-nostdlib',
            '-isystem', headers, '-c', '-o', 'main.obj', ROOT / 'MosaicData.c')
        run('dlltool', '-m', 'i386:x86-64', '-d', ROOT / 'kernel32.def', '-l', 'kernel32.lib')
        run('lld-link', '/entry:mainCRTStartup', '/machine:x64', '/subsystem:console',
            '/nodefaultlib', '/out:MosaicData.exe', '/timestamp:0', 'main.obj', 'kernel32.lib')
        archive = args.archive
        if not archive:
            archive = Path(work) / 'python.zip'
            urllib.request.urlretrieve(PYTHON, archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
            raise SystemExit('Unexpected Python package checksum.')
        with zipfile.ZipFile(archive) as source:
            source.extractall(dest / 'runtime')
        (dest / 'runtime' / 'python314._pth').write_bytes(b'python314.zip\r\n.\r\n..\r\n')
        shutil.copy2(Path(work) / 'MosaicData.exe', dest / 'MosaicData.exe')
    print('Windows x64 launcher and runtime built in', dest)


if __name__ == '__main__':
    main()
