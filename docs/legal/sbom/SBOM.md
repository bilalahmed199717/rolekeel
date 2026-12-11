# SBOM of the Windows desktop package

Made by `scripts/make_sbom.py` from the built files (build stamp `8b59d852f98b69f0`). Licence identifiers
are our reading of the shipped texts, not legal advice. `unknown`: the file states no version.

| Component | Version | Licence | Files | Copied from |
|---|---|---|---|---|
| bottle | 0.13.5 | MIT | 0 | inside another file |
| bzip2 | unknown | bzip2-1.0.6 | 0 | inside another file |
| cffi | 2.1.1 | MIT-0 | 1 | build environment package |
| clr-loader | 0.3.1 | MIT | 2 | build environment package |
| cpython | 3.11.15 | PSF-2.0 | 18 | base Python installation, made by the build |
| expat | 2.7.4 | MIT | 0 | inside another file |
| geonames | 2026-12-10 | CC-BY-4.0 | 1 | repository source |
| inno-setup | 6.7.3 | LicenseRef-Inno-Setup | 0 | the installer compiler; not in this folder |
| libffi | unknown | MIT | 1 | base Python installation |
| liblzma | unknown | 0BSD | 0 | inside another file |
| libmpdec | 2.5.1 | BSD-2-Clause | 0 | inside another file |
| msvc-runtime | 14.44.35211.0 | LicenseRef-Microsoft-Distributable-Code | 1 | base Python installation |
| openssl | 3.5.6 | Apache-2.0 | 2 | base Python installation |
| phonenumbers | 9.0.45 | Apache-2.0 | 0 | inside another file |
| proxy-tools | 0.1.0 | MIT | 0 | inside another file |
| pycparser | 3.12 | BSD-3-Clause | 0 | inside another file |
| pyinstaller | 6.22.3 | GPL-2.0-or-later WITH Bootloader-exception | 0 | inside another file |
| pypdf | 7.3.1 | BSD-3-Clause | 0 | inside another file |
| pythonnet | 3.2.1 | MIT | 3 | build environment package |
| pywebview | 6.2.1 | BSD-3-Clause | 9 | build environment package |
| rolekeel | 0.2.0.dev0 | LicenseRef-Rolekeel-Draft-PolyForm-NC-Plus AND MIT | 39 | added after collection, made by the build, repository source |
| typing-extensions | 4.16.0 | PSF-2.0 | 0 | inside another file |
| webview2-sdk | 1.0.3856.49 | BSD-3-Clause | 5 | build environment package |
| windows-ucrt | 10.0.26100.1742 (WinBuild.160101.0800) | LicenseRef-Microsoft-Distributable-Code | 43 | OTHER PROGRAM ON THE BUILD MACHINE (a Java development kit) |
| zlib | 1.3.1 | Zlib | 0 | inside another file |

Modules inside the two programs (count over both): bottle 2, cffi 32, clr 2, clr_loader 30, phonenumbers 1188, proxy_tools 2, pycparser 10, pypdf 110, pythonnet 2, rolekeel 128, typing_extensions 2, webview 84; Python standard library 590.

Not in the package: the Microsoft Edge WebView2 Runtime (the user's Windows provides it), any font file and any icon other than `rolekeel.ico`, which `scripts/make_assets.py` draws.
