# Mosaic Data portable launcher

Extract the full ZIP to a local folder. On Windows 10 or 11 x64, double-click **MosaicData.exe**. Keep its console open and press Ctrl+C to end the local session. Your default browser opens the 4× Exemplar-001 story with full-resolution cell and nuclear masks and an editable CD45p gate. Use **Files** to switch to the full story or synthetic CD3 demo.

The standard GitHub build is unsigned. Windows may display a SmartScreen warning before the viewer starts. Windows controls this prompt. A trusted signature identifies the publisher, but SmartScreen can still warn about a new download. If your organization restricts unsigned applications, ask its IT team to review the release.

The launcher finds `runtime\python.exe` and `bridge.py` relative to its own executable. It passes every remaining argument through to Python and keeps the caller's working directory for relative input paths. No system Python, PATH edits, administrator access or package installation are required for the viewer. Run these examples in PowerShell in the extracted folder.

```powershell
.\MosaicData.exe --help
.\MosaicData.exe --synthetic
.\MosaicData.exe --exemplar
.\MosaicData.exe --low-res
.\MosaicData.exe ".\demo\Exemplar-001.html" --mask ".\demo\cell.ome.tif" --nuclei ".\demo\nuclei.ome.tif" --table ".\demo\quantification.csv" --color-by CD45
```

The packaged examples are read-only in the viewer. To test **Save CSV** with the local bridge, pass a working copy to `--table` as in the [write-back example](../README.md#save-calls-to-your-csv). Keep enough free space for both the new table and a backup.

## Windows check

Run the following from the extracted folder to start the executable with the small demo, test range reads, cell selection and color settings, and close the session. This runs without opening a browser.

```powershell
.\runtime\python.exe .\launcher\smoke.py
```

## Rebuilding

Only developers rebuilding the launcher need a host Python installation and Zig 0.13.0. From the project root, use a fresh output directory.

```sh
python -m pip install ziglang==0.13.0
python launcher/build.py output
```

The build supports Linux and Windows hosts. Pass `--archive path/to/python-3.14.11-embed-amd64.zip` to build offline after installing Zig. Copy the resulting `MosaicData.exe` and `runtime` folder beside `bridge.py` in the project root. Include this `launcher` folder with the package.

The following optional test executes the compiled x64 machine code with simulated Windows API calls, including paths with spaces, Unicode, empty arguments, and failure cases. Use a development environment for these optional packages.

```sh
python -m pip install pefile==2024.8.26 unicorn==2.1.4
python launcher/test_launcher.py output/MosaicData.exe
```

## Optional publisher signing on Windows

This step is for release maintainers. Use a trusted Windows build host with the x64 Windows SDK Signing Tools and an existing, publicly trusted code signing certificate in the builder's `CurrentUser\My` store. The account must have access to the corresponding signing key through its configured provider. Keep the key with that provider. The script uses the certificate's thumbprint and never needs a key file or a password in the repository.

After `python launcher/build.py output`, run the following in PowerShell from the project root. Confirm the publisher, expiration date and exact 40-character thumbprint. Use the RFC 3161 timestamp service URL supplied by your certificate provider.

```powershell
Get-ChildItem -Path Cert:\CurrentUser\My -CodeSigningCert |
    Format-List Subject, Issuer, NotAfter, Thumbprint
$thumbprint = Read-Host 'Signing certificate thumbprint'
$timestamp = Read-Host 'RFC 3161 timestamp URL'
.\launcher\sign.ps1 -Path .\output\MosaicData.exe -Thumbprint $thumbprint -TimestampUrl $timestamp
```

The script signs the fresh launcher in place with [Windows SDK SignTool](https://learn.microsoft.com/windows/win32/seccrypto/signtool). Both the file and timestamp digests use SHA-256. Verification checks Windows Authenticode trust, the exact signer thumbprint and the timestamp. Signing, timestamping or verification errors stop the script. Discard a failed build and start from a fresh output directory.

Only after the script reports the expected verified publisher, assemble the full demo if needed and run `python tools/package.py dist --windows output`. Packaging then records the signed executable in the archive manifest. Generate final archive checksums after packaging. Extract the ZIP, run the Windows check above and inspect the publisher again with `Get-AuthenticodeSignature -LiteralPath .\MosaicData.exe` before distribution.

## Runtime and notices

The runtime is the [official CPython 3.14.11 embeddable Windows x64 distribution](https://www.python.org/downloads/release/python-31411/). The build verifies the published SHA-256 digest of the [source package](https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip).

```text
52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964
```

The only change is in `runtime/python314._pth`, which includes the parent project directory after the standard library and runtime directory. Site imports stay disabled. Keep `runtime/LICENSE.txt` with this distribution for the Python Software Foundation license and bundled component notices.

Zig 0.13.0 provided the compiler, Windows API headers and linker for this build. Its license is in `Zig-LICENSE.txt`. The executable imports only Windows Kernel32. The build tools and emulation packages are separate from the runtime.
