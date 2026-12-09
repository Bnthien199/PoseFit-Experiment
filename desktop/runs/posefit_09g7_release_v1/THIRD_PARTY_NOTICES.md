# Third-party components — PoseFit 09G.7

The release copies the existing approved Qt/shiboken dependency directory without upgrading or installing packages. All supplied files, package metadata and license files are retained, except two generated Python bytecode cache files. Copy provenance and SHA256 values are in [packaging.json](audit/packaging.json) and [dependency_manifest.json](dependency_manifest.json).

The supplied PySide6 Essentials metadata identifies the license expression `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. The exact original metadata and provided license documents are included:

- [PySide6 package metadata](deps/PySide6_Essentials-6.8.3.dist-info/METADATA)
- [PySide6 supplied license file](deps/PySide6_Essentials-6.8.3.dist-info/LicenseRef-Qt-Commercial.txt)
- [shiboken6 package metadata](deps/shiboken6-6.8.3.dist-info/METADATA)
- [shiboken6 supplied license file](deps/shiboken6-6.8.3.dist-info/LicenseRef-Qt-Commercial.txt)

Other Python dependencies remain in the existing project `.venv`, with exact versions checked by preflight. This stage does not certify redistribution rights, replace any third-party license, or establish portability to another Windows computer. The delivered candidate is for controlled local validation; redistribution/installer work requires a separate review of the applicable terms and environment.
