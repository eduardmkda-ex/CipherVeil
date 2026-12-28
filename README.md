# CipherVeil

![Tests](https://github.com/eduardmkda-ex/CipherVeil/actions/workflows/tests.yml/badge.svg)

CipherVeil oculta texto y archivos mediante esteganografía LSB. Ofrece cifrado
AES-256-GCM, dispersión de bits, compresión zlib opcional y una interfaz gráfica
oscura. Admite portadores **PNG, BMP y WAV PCM**; **JPEG no es compatible**.

## Descargar

[Descargar CipherVeil-Setup.exe — Release v1.0.0](https://github.com/eduardmkda-ex/CipherVeil/releases/tag/v1.0.0)

Descarga `CipherVeil-Setup.exe` y `SHA256SUMS.txt` del release a la misma carpeta.
En PowerShell, verifica el instalador con:

```powershell
$expected = ((Get-Content .\SHA256SUMS.txt | Where-Object { $_ -match 'CipherVeil-Setup\.exe$' } | Select-Object -First 1) -split '\s+')[0]
$actual = (Get-FileHash .\CipherVeil-Setup.exe -Algorithm SHA256).Hash
if ($actual -ne $expected) { throw "La verificación SHA-256 falló." }
"SHA-256 verificado: $actual"
```

## Pruebas y compilación (Windows)

Con Python 3.10 o posterior, instala dependencias y ejecuta las pruebas:

```powershell
python -m pip install -e .
python -m unittest -v test_estego
```

Con PyInstaller e Inno Setup 6 instalados, genera el ejecutable y el instalador:

```powershell
pyinstaller --noconfirm CipherVeil.spec
ISCC.exe installer\CipherVeil.iss
```

El instalador se genera en `dist\CipherVeil-Setup.exe`.
