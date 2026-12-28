import io
import os
import tempfile
import unittest
import wave
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import herramienta_lsb
from dispersion_lsb import generar_orden_canales
from herramienta_lsb import (
    capacidad_util_bytes,
    capacidad_formato,
    cargar_imagen_png,
    confirmar_sobrescritura,
    diagnosticar_capacidad,
    extraer_contenido,
    extraer_bytes_lsb,
    extraer_mensaje_lsb,
    extraer_mensaje_lsb_disperso,
    ocultar_bytes_lsb,
    ocultar_mensaje_lsb,
    ocultar_mensaje_lsb_disperso,
    ocultar_contenido,
    sanitizar_nombre_archivo,
)


class EsteganografiaTests(unittest.TestCase):
    def setUp(self):
        self.directorio_temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.directorio_temporal.cleanup)
        self.ruta_temporal = Path(self.directorio_temporal.name)

    def crear_imagen(self, ancho=100, alto=100):
        return Image.new("RGB", (ancho, alto), color=(128, 128, 128))

    def test_ciclo_cifrado_disperso_con_texto_utf8(self):
        imagen = self.crear_imagen()
        mensaje = "Saludos: canción, pingüino, ¡hola! 🌍🔐"
        oculta, _ = ocultar_mensaje_lsb_disperso(imagen, mensaje, "clave-segura")

        self.assertEqual(
            extraer_mensaje_lsb_disperso(oculta, "clave-segura"),
            mensaje,
        )

    def test_contrasena_incorrecta_en_modos_secuencial_y_disperso(self):
        imagen = self.crear_imagen()
        secuencial, _ = ocultar_mensaje_lsb(imagen, "mensaje", "correcta")
        dispersa, _ = ocultar_mensaje_lsb_disperso(imagen, "mensaje", "correcta")

        with self.subTest(modo="secuencial"):
            with self.assertRaises(ValueError):
                extraer_mensaje_lsb(secuencial, "incorrecta")

        with self.subTest(modo="disperso"):
            with self.assertRaises(ValueError):
                extraer_mensaje_lsb_disperso(dispersa, "incorrecta")

    def test_capacidad_maxima_y_un_byte_por_encima(self):
        imagen = self.crear_imagen(10, 10)
        capacidad = capacidad_util_bytes(imagen)
        payload = b"x" * capacidad

        oculta, longitud = ocultar_bytes_lsb(imagen, payload)

        self.assertEqual(longitud, capacidad)
        self.assertEqual(extraer_bytes_lsb(oculta), payload)
        with self.assertRaises(ValueError):
            ocultar_bytes_lsb(imagen, payload + b"x")

    def test_imagen_alterada_y_archivo_no_png_se_rechazan(self):
        imagen = self.crear_imagen()
        oculta, _ = ocultar_mensaje_lsb(imagen, "mensaje protegido", "clave")
        payload = extraer_bytes_lsb(oculta)
        ultimo_bit = 32 + len(payload) * 8 - 1
        indice_pixel, canal = divmod(ultimo_bit, 3)
        x = indice_pixel % oculta.width
        y = indice_pixel // oculta.width
        pixel = list(oculta.getpixel((x, y)))
        pixel[canal] ^= 1
        oculta.putpixel((x, y), tuple(pixel))

        with self.assertRaisesRegex(ValueError, "Contraseña incorrecta|alterados"):
            extraer_mensaje_lsb(oculta, "clave")

        ruta = self.ruta_temporal / "imagen.txt"
        ruta.write_text("esto no es PNG", encoding="utf-8")
        with self.assertRaises(ValueError):
            cargar_imagen_png(str(ruta))

    def test_entrada_invalida_no_guarda_archivos(self):
        imagen = self.crear_imagen()
        casos = (
            (["4", "mensaje", "8"], ["clave", "otra"], "contraseña distinta"),
            (["2", "", "8"], [], "mensaje vacío"),
        )

        for entradas, contrasenas, nombre in casos:
            with self.subTest(caso=nombre):
                with patch("builtins.input", side_effect=entradas), patch(
                    "herramienta_lsb.getpass", side_effect=contrasenas
                ), patch(
                    "herramienta_lsb.solicitar_imagen_png", return_value=imagen
                ), patch.object(Image.Image, "save") as guardar, redirect_stdout(
                    io.StringIO()
                ):
                    herramienta_lsb.main()

                guardar.assert_not_called()

    def test_confirmacion_impide_sobrescribir_si_se_responde_no(self):
        ruta = self.ruta_temporal / "existente.png"
        ruta.write_bytes(b"contenido original")

        with patch("builtins.input", return_value="n"):
            self.assertFalse(confirmar_sobrescritura(ruta))

        self.assertEqual(ruta.read_bytes(), b"contenido original")

    def test_cli_confirma_sobrescritura_de_ruta_png_normalizada(self):
        ruta = self.ruta_temporal / "secreta.png"
        ruta.write_bytes(b"contenido original")
        directorio_original = Path.cwd()

        try:
            os.chdir(self.ruta_temporal)
            with patch(
                "builtins.input",
                side_effect=["4", "mensaje", "secreta", "n", "8"],
            ), patch(
                "herramienta_lsb.getpass",
                side_effect=["clave", "clave"],
            ), patch(
                "herramienta_lsb.solicitar_imagen_png",
                return_value=self.crear_imagen(),
            ), patch.object(
                Image.Image, "save"
            ) as guardar, patch(
                "herramienta_lsb.confirmar_sobrescritura",
                wraps=confirmar_sobrescritura,
            ) as confirmar, redirect_stdout(io.StringIO()):
                herramienta_lsb.main()

            confirmar.assert_called_once_with(Path("secreta.png"))
            guardar.assert_not_called()
            self.assertEqual(ruta.read_bytes(), b"contenido original")
        finally:
            os.chdir(directorio_original)

    def test_dispersion_rechaza_contrasena_vacia_y_cantidad_negativa(self):
        with self.assertRaises(ValueError):
            generar_orden_canales(10, "", 1)
        with self.assertRaises(ValueError):
            generar_orden_canales(10, "clave", -1)

    def test_archivo_cifrado_en_png_bmp_y_wav_pcm(self):
        archivo_original = self.ruta_temporal / "documento.bin"
        contenido_original = bytes(range(256)) * 2
        archivo_original.write_bytes(contenido_original)
        password = "clave-prueba"

        png = self.ruta_temporal / "portador.png"
        bmp = self.ruta_temporal / "portador.bmp"
        Image.new("RGB", (64, 64), color=(121, 97, 33)).save(png)
        Image.new("RGB", (64, 64), color=(83, 106, 144)).save(bmp)

        wav_paths = []
        for sample_width in (1, 2):
            wav = self.ruta_temporal / f"portador_{sample_width * 8}.wav"
            with wave.open(str(wav), "wb") as archivo:
                archivo.setnchannels(1)
                archivo.setsampwidth(sample_width)
                archivo.setframerate(8000)
                archivo.writeframes(bytes([127]) * (8000 * sample_width))
            wav_paths.append(wav)

        for carrier, dispersed in ((png, True), (bmp, False), *[(p, False) for p in wav_paths]):
            with self.subTest(formato=carrier.suffix, disperso=dispersed):
                salida = self.ruta_temporal / f"oculto{carrier.suffix}"
                usados, capacidad, ruta_salida = ocultar_contenido(
                    carrier,
                    salida,
                    "archivo",
                    contenido_original,
                    password=password,
                    nombre_archivo=archivo_original.name,
                    disperso=dispersed,
                )
                self.assertLessEqual(usados, capacidad)
                self.assertEqual(ruta_salida, salida)
                tipo, contenido, nombre = extraer_contenido(
                    salida,
                    password=password,
                    disperso=dispersed,
                )
                self.assertEqual(tipo, "archivo")
                self.assertEqual(contenido, contenido_original)
                self.assertEqual(nombre, archivo_original.name)

    def test_texto_y_archivo_plano_son_compatibles_con_los_marcadores_legacy(self):
        carrier = self.ruta_temporal / "portador.png"
        Image.new("RGB", (64, 64), color=(18, 91, 147)).save(carrier)

        texto_oculto = self.ruta_temporal / "texto.png"
        ocultar_contenido(
            carrier,
            texto_oculto,
            "texto",
            "texto UTF-8 legado: mañana",
        )
        self.assertEqual(
            extraer_contenido(texto_oculto),
            ("texto", "texto UTF-8 legado: mañana", None),
        )

        archivo_oculto = self.ruta_temporal / "archivo.png"
        datos = b"\x00\xffarchivo-binario"
        ocultar_contenido(
            carrier,
            archivo_oculto,
            "archivo",
            datos,
            nombre_archivo="datos.bin",
        )
        self.assertEqual(
            extraer_contenido(archivo_oculto),
            ("archivo", datos, "datos.bin"),
        )

    def test_compresion_opcional_en_texto_plano_y_cifrado(self):
        carrier = self.ruta_temporal / "portador.png"
        Image.new("RGB", (128, 128), color=(18, 91, 147)).save(carrier)
        mensaje = "contenido repetido para comprimir " * 100

        for password, firma in ((None, "PLN2"), ("clave", "ENC2")):
            with self.subTest(password=password):
                salida = self.ruta_temporal / f"comprimido_{firma}.png"
                usados, _, _ = ocultar_contenido(
                    carrier,
                    salida,
                    "texto",
                    mensaje,
                    password=password,
                    comprimir=True,
                )

                self.assertEqual(
                    usados,
                    herramienta_lsb.longitud_payload_contenido(
                        "texto",
                        mensaje,
                        password=password,
                        comprimir=True,
                    ),
                )
                self.assertEqual(
                    extraer_contenido(salida, password=password),
                    ("texto", mensaje, None),
                )
                self.assertEqual(diagnosticar_capacidad(salida)["firma"], firma)

    def test_compresion_opcional_de_archivo_conserva_nombre_y_datos(self):
        carrier = self.ruta_temporal / "portador.png"
        Image.new("RGB", (128, 128), color=(18, 91, 147)).save(carrier)
        contenido = b"datos binarios repetidos\x00\xff" * 200
        salida = self.ruta_temporal / "archivo_comprimido.png"

        ocultar_contenido(
            carrier,
            salida,
            "archivo",
            contenido,
            nombre_archivo="datos.bin",
            comprimir=True,
        )

        self.assertEqual(
            extraer_contenido(salida),
            ("archivo", contenido, "datos.bin"),
        )

    def test_diagnostico_de_capacidad_detecta_firmas_sin_modificar_portador(self):
        carrier = self.ruta_temporal / "portador.png"
        Image.new("RGB", (64, 64), color=(18, 91, 147)).save(carrier)
        sin_contenido = diagnosticar_capacidad(carrier)
        self.assertEqual(sin_contenido["formato"], "PNG")
        self.assertGreater(sin_contenido["capacidad"], 0)
        self.assertEqual(sin_contenido["firma"], "ninguna")
        self.assertFalse(sin_contenido["porta_pln1"])
        self.assertFalse(sin_contenido["porta_enc1"])

        for password, firma in ((None, "PLN1"), ("clave", "ENC1")):
            with self.subTest(password=password):
                salida = self.ruta_temporal / f"firma_{firma}.png"
                ocultar_contenido(
                    carrier,
                    salida,
                    "texto",
                    "diagnóstico",
                    password=password,
                )
                antes = salida.read_bytes()
                resultado = diagnosticar_capacidad(salida)

                self.assertEqual(resultado["firma"], firma)
                self.assertEqual(resultado["porta_pln1"], firma == "PLN1")
                self.assertEqual(resultado["porta_enc1"], firma == "ENC1")
                self.assertEqual(salida.read_bytes(), antes)

    def test_rechaza_archivo_si_el_portador_no_tiene_capacidad(self):
        carrier = self.ruta_temporal / "pequeno.bmp"
        Image.new("RGB", (4, 4), color=(0, 0, 0)).save(carrier)
        archivo = self.ruta_temporal / "datos.bin"
        archivo.write_bytes(b"datos que no caben")

        with self.assertRaisesRegex(ValueError, "bytes útiles"):
            ocultar_contenido(
                carrier,
                self.ruta_temporal / "salida.bmp",
                "archivo",
                archivo.read_bytes(),
                nombre_archivo=archivo.name,
            )

    def test_sanitiza_nombre_de_archivo_recuperado(self):
        self.assertEqual(
            sanitizar_nombre_archivo(r"..\..\carpeta/..:secreto?.txt"),
            "_secreto_.txt",
        )
        self.assertEqual(sanitizar_nombre_archivo("../../informe.txt"), "informe.txt")

    def test_rechaza_nombres_de_archivo_inseguros_o_extremos(self):
        for nombre in ("CON", "aux.txt", "LPT9.log"):
            with self.subTest(nombre=nombre):
                with self.assertRaisesRegex(ValueError, "reservado"):
                    sanitizar_nombre_archivo(nombre)

        with self.assertRaisesRegex(ValueError, "separadores"):
            sanitizar_nombre_archivo(r"..\secreto.txt", estricto=True)
        with self.assertRaisesRegex(ValueError, "bytes"):
            sanitizar_nombre_archivo("a" * 181)
        with self.assertRaisesRegex(ValueError, "separadores"):
            herramienta_lsb.crear_payload(
                "archivo",
                b"contenido",
                nombre_archivo="../secreto.txt",
            )

    def test_jpeg_se_rechaza_con_mensaje_explicito(self):
        with self.assertRaisesRegex(ValueError, "JPEG.*compresión con pérdida"):
            capacidad_formato(self.ruta_temporal / "portador.jpg")

    def test_cli_oculta_y_recupera_archivo_cifrado(self):
        carrier = self.ruta_temporal / "portador.png"
        Image.new("RGB", (80, 80), color=(72, 113, 159)).save(carrier)
        source = self.ruta_temporal / "secreto.dat"
        source.write_bytes(b"\x00contenido binario\xff")
        stego = self.ruta_temporal / "salida.png"
        recovered = self.ruta_temporal / "recuperado.dat"

        with patch(
            "builtins.input",
            side_effect=["9", str(carrier), "2", str(source), "2", str(stego), "8"],
        ), patch(
            "herramienta_lsb.getpass", side_effect=["clave", "clave"]
        ), redirect_stdout(io.StringIO()):
            herramienta_lsb.main()

        self.assertTrue(stego.is_file())
        with patch(
            "builtins.input",
            side_effect=["10", str(stego), "2", str(recovered), "8"],
        ), patch(
            "herramienta_lsb.getpass", return_value="clave"
        ), redirect_stdout(io.StringIO()):
            herramienta_lsb.main()

        self.assertEqual(recovered.read_bytes(), source.read_bytes())


if __name__ == "__main__":
    unittest.main()
