"""Run the compiled x64 launcher in Unicorn with simulated Kernel32 calls."""
import struct
from pathlib import Path
import sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_RSP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_RAX
)


def simulate(binary, folder, suffix='', script=True):
    exe = folder + r'\MosaicData.exe'
    python = folder + r'\runtime\python.exe'
    bridge = folder + r'\bridge.py'
    raw = f'"{exe}"' + suffix
    pe = pefile.PE(str(binary))
    assert pe.FILE_HEADER.Machine == 0x8664
    assert [e.dll.upper() for e in pe.DIRECTORY_ENTRY_IMPORT] == [b'KERNEL32.DLL']
    vm = Uc(UC_ARCH_X86, UC_MODE_64)
    image = pe.OPTIONAL_HEADER.ImageBase
    vm.mem_map(image, pe.OPTIONAL_HEADER.SizeOfImage)
    vm.mem_write(image, pe.get_memory_mapped_image())
    vm.mem_map(0x10000, 0x100000)
    vm.reg_write(UC_X86_REG_RSP, 0x10fff8)
    vm.mem_write(0x20000, (raw + '\0').encode('utf-16le'))
    funcs = {}
    for index, symbol in enumerate(pe.DIRECTORY_ENTRY_IMPORT[0].imports):
        at = 0x10000 + index * 16
        funcs[at] = symbol.name.decode()
        vm.mem_write(symbol.address, struct.pack('<Q', at))
        vm.mem_write(at, b'\xc3')  # ret

    def wide(address):
        b = bytes(vm.mem_read(address, 2 * 32768)).decode('utf-16-le', errors='ignore')
        return b.split('\0', 1)[0]

    exit_codes = []
    calls = []
    def kernel(uc, address, size, data):
        name = funcs[address]
        calls.append(name)
        a, b, c = map(uc.reg_read, (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8))
        result = 1
        if name == 'GetModuleFileNameW':
            path = exe.encode('utf-16le')
            assert len(path) < 2*c
            uc.mem_write(b, path + b'\0\0')
            result = len(path) // 2
        elif name == 'GetCommandLineW':
            result = 0x20000
        elif name == 'GetFileAttributesW':
            assert wide(a) == bridge
            result = 0x80 if script else 0xffffffff
        elif name == 'CreateProcessW':
            assert wide(a) == python
            assert wide(b) == f'"{python}" -B -u -X utf8 "{bridge}"' + suffix
            assert c == 0
            stack = uc.reg_read(UC_X86_REG_RSP)
            inherit, flags, env, cwd, startup, info = struct.unpack('<6Q', uc.mem_read(stack + 40, 48))
            assert not any([inherit, flags, env, cwd])
            assert struct.unpack('<I', uc.mem_read(startup, 4))[0] == 104
            uc.mem_write(info, struct.pack('<QQII', 100, 101, 102, 103))
        elif name == 'WaitForSingleObject':
            assert a == 100 and b == 0xffffffff
            result = 0
        elif name == 'GetExitCodeProcess':
            assert a == 100
            uc.mem_write(b, struct.pack('<I', 42))
        elif name == 'ExitProcess':
            exit_codes.append(a)
            uc.emu_stop()
        uc.reg_write(UC_X86_REG_RAX, result)

    vm.hook_add(UC_HOOK_CODE, kernel, begin=0x10000, end=0x10fff)
    vm.emu_start(image + pe.OPTIONAL_HEADER.AddressOfEntryPoint, 0, count=3_000_000)
    if script and len(raw) < 32000:
        assert exit_codes == [42] and calls.count('CreateProcessW') == 1 and calls.count('CloseHandle') == 2
    else:
        assert exit_codes == [1] and 'CreateProcessW' not in calls


if __name__ == '__main__':
    binary = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / 'MosaicData.exe'
    simulate(binary, r'C:\Mosaic Data')
    simulate(binary, r'C:\Users\林\Slides & imaging', r' "E:\My Story.html" --mask "E:\α 1.tif" --no-browser')
    simulate(binary, r'\\server\share\mosaic', r' --ready ".\data folder\ready.json" --color-by ""')
    simulate(binary, r'C:\Mosaic', script=False)
    simulate(binary, r'C:\Mosaic', ' ' + 'a'*32720)
    print('5 Windows x64 launcher emulation checks passed')
