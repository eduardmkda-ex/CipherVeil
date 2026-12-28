import ctypes
import hashlib
import os
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import herramienta_lsb as estego


APP_NAME = "CipherVeil"
APP_TITLE = "CipherVeil — Cifrado & Dispersión Esteganográfica"
APP_USER_MODEL_ID = "CipherVeil.Steganography"

COLOR_FONDO = "#0B0F17"
COLOR_PANEL = "#111827"
COLOR_BORDE = "#1E293B"
COLOR_ENTRADA_DESHABILITADA = COLOR_PANEL
COLOR_TEXTO = "#E6EDF3"
COLOR_TEXTO_SECUNDARIO = "#94A3B8"
COLOR_TEXTO_DESHABILITADO = "#64748B"
COLOR_CIAN = "#00E5FF"
COLOR_CIAN_BORDE = "#176B78"
COLOR_ESMERALDA = "#10B981"
COLOR_AMBAR = "#F59E0B"
COLOR_ROJO = "#EF4444"

MODO_PLANO = "plano"
MODO_CIFRADO = "cifrado"
MODO_DISPERSO = "disperso"


def resource_path(relative_path: str) -> Path:
    base_path = Path(
        getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    )
    return base_path / relative_path


def _titulo_dialogo(titulo: str) -> str:
    return f"{APP_NAME} — {titulo}"


def _configurar_app_user_model_id() -> None:
    if os.name == "nt":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            APP_USER_MODEL_ID
        )


class EsteganografiaGUI(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        icono = resource_path("assets/app.ico")
        if icono.is_file():
            try:
                self.iconbitmap(default=str(icono))
            except tk.TclError:
                pass
        self.geometry("940x720")
        self.minsize(760, 620)
        self.configure(background=COLOR_FONDO)
        self._configurar_estilos()

        self._ocupado = False
        self._botones_accion: list[ttk.Button] = []
        self.estado_var = tk.StringVar(
            value="Listo. Formatos: PNG / BMP / WAV PCM. JPEG no compatible con LSB."
        )
        self._capacidad_ocultar_bytes: int | None = None
        self._ruta_capacidad_ocultar: Path | None = None
        self._error_capacidad_ocultar: str | None = None
        self._porcentaje_progreso = 0.0
        self._estado_progreso = "pendiente"
        self._archivo_extraido: bytes | None = None
        self._nombre_archivo_extraido: str | None = None
        self._revision_capacidad_ocultar = 0
        self._id_programacion_capacidad = None
        self._id_actualizacion_contador = None

        self._crear_interfaz()

    def _configurar_estilos(self) -> None:
        self._estilo = ttk.Style(self)
        self._estilo.theme_use("clam")
        familias = {familia.casefold() for familia in tkfont.families(self)}
        self._fuente_mono = next(
            (
                familia
                for familia in ("Cascadia Mono", "Consolas")
                if familia.casefold() in familias
            ),
            "TkFixedFont",
        )
        fuente_mono = (self._fuente_mono, 10)
        estilo = self._estilo
        estilo.configure(
            ".",
            background=COLOR_FONDO,
            foreground=COLOR_TEXTO,
            font=("Segoe UI", 10),
        )
        estilo.configure("TFrame", background=COLOR_FONDO)
        estilo.configure(
            "TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO
        )
        estilo.configure("Card.TFrame", background=COLOR_FONDO)
        estilo.configure(
            "Card.TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO
        )
        estilo.configure(
            "CardSecondary.TLabel",
            background=COLOR_FONDO,
            foreground=COLOR_TEXTO_SECUNDARIO,
        )
        estilo.configure(
            "TLabelframe",
            background=COLOR_FONDO,
            bordercolor=COLOR_BORDE,
            borderwidth=0,
            relief="flat",
            padding=(6, 3),
        )
        estilo.configure(
            "TLabelframe.Label",
            background=COLOR_FONDO,
            foreground=COLOR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9, "bold"),
        )
        estilo.configure(
            "TNotebook",
            background=COLOR_FONDO,
            bordercolor=COLOR_BORDE,
            tabmargins=(2, 2, 2, 0),
        )
        estilo.configure(
            "TNotebook.Tab",
            background=COLOR_PANEL,
            foreground=COLOR_TEXTO_SECUNDARIO,
            bordercolor=COLOR_BORDE,
            padding=(12, 6),
        )
        estilo.map(
            "TNotebook.Tab",
            background=[("selected", COLOR_FONDO), ("active", COLOR_PANEL)],
            foreground=[("selected", COLOR_CIAN), ("active", COLOR_TEXTO)],
            bordercolor=[("selected", COLOR_CIAN)],
        )
        estilo.configure(
            "TButton",
            background=COLOR_PANEL,
            foreground=COLOR_TEXTO,
            bordercolor=COLOR_BORDE,
            focuscolor=COLOR_CIAN,
            padding=(8, 4),
        )
        estilo.map(
            "TButton",
            background=[
                ("disabled", COLOR_PANEL),
                ("pressed", COLOR_BORDE),
                ("active", COLOR_BORDE),
            ],
            foreground=[
                ("disabled", COLOR_TEXTO_DESHABILITADO),
                ("active", COLOR_CIAN),
            ],
            bordercolor=[("disabled", COLOR_BORDE)],
        )
        estilo.configure(
            "Accent.TButton",
            background=COLOR_PANEL,
            foreground=COLOR_CIAN,
            bordercolor=COLOR_CIAN_BORDE,
            focuscolor=COLOR_CIAN,
            padding=(10, 5),
            font=("Segoe UI", 9, "bold"),
        )
        estilo.map(
            "Accent.TButton",
            background=[
                ("disabled", COLOR_PANEL),
                ("pressed", "#172A35"),
                ("active", "#14232E"),
            ],
            foreground=[
                ("disabled", COLOR_TEXTO_DESHABILITADO),
                ("pressed", COLOR_CIAN),
                ("active", COLOR_CIAN),
            ],
            bordercolor=[
                ("disabled", COLOR_BORDE),
                ("pressed", COLOR_CIAN),
                ("active", COLOR_CIAN),
            ],
        )
        estilo.configure(
            "Quiet.TButton",
            background=COLOR_FONDO,
            foreground=COLOR_TEXTO_SECUNDARIO,
            bordercolor=COLOR_FONDO,
            focuscolor=COLOR_BORDE,
            padding=(8, 5),
            font=("Segoe UI", 9),
        )
        estilo.map(
            "Quiet.TButton",
            background=[("disabled", COLOR_FONDO), ("active", COLOR_PANEL)],
            foreground=[
                ("disabled", COLOR_TEXTO_DESHABILITADO),
                ("active", COLOR_TEXTO),
            ],
            bordercolor=[("active", COLOR_BORDE)],
        )
        for nombre in ("TEntry", "Ruta.TEntry", "Secreto.TEntry"):
            estilo.configure(
                nombre,
                fieldbackground=COLOR_PANEL,
                foreground=COLOR_TEXTO,
                bordercolor=COLOR_BORDE,
                insertcolor=COLOR_CIAN,
                selectbackground=COLOR_BORDE,
                selectforeground=COLOR_TEXTO,
                font=fuente_mono if nombre != "TEntry" else ("Segoe UI", 10),
            )
            estilo.map(
                nombre,
                fieldbackground=[
                    ("disabled", COLOR_PANEL),
                    ("readonly", COLOR_PANEL),
                ],
                foreground=[
                    ("disabled", COLOR_TEXTO_DESHABILITADO),
                    ("readonly", COLOR_TEXTO_DESHABILITADO),
                ],
                bordercolor=[
                    ("focus", COLOR_CIAN),
                    ("disabled", COLOR_BORDE),
                    ("readonly", COLOR_BORDE),
                ],
            )
        for nombre in ("TRadiobutton", "TCheckbutton"):
            estilo.configure(
                nombre,
                background=COLOR_FONDO,
                foreground=COLOR_TEXTO,
                indicatorcolor=COLOR_PANEL,
                focuscolor=COLOR_CIAN,
            )
            estilo.map(
                nombre,
                background=[("disabled", COLOR_FONDO), ("active", COLOR_FONDO)],
                foreground=[
                    ("disabled", COLOR_TEXTO_DESHABILITADO),
                    ("selected", COLOR_CIAN),
                    ("active", COLOR_TEXTO),
                ],
                indicatorcolor=[("selected", COLOR_CIAN)],
            )
        estilo.configure(
            "TScrollbar",
            background=COLOR_PANEL,
            troughcolor=COLOR_FONDO,
            bordercolor=COLOR_BORDE,
            arrowcolor=COLOR_TEXTO_SECUNDARIO,
        )
        estilo.configure("TSeparator", background=COLOR_BORDE)
        for nombre in ("Contador", "Diagnostico", "Resumen"):
            estilo.configure(
                f"{nombre}.TLabel",
                background=COLOR_FONDO,
                foreground=COLOR_TEXTO,
                font=fuente_mono,
            )
        estilo.configure("StatusBar.TFrame", background=COLOR_PANEL)
        estilo.configure(
            "StatusBar.TLabel",
            background=COLOR_PANEL,
            foreground=COLOR_TEXTO_SECUNDARIO,
            padding=(8, 4),
        )
        estilo.configure(
            "EstadoPendiente.TLabel",
            background=COLOR_FONDO,
            foreground=COLOR_TEXTO_SECUNDARIO,
            font=("Segoe UI", 9, "bold"),
        )
        for nombre, color in (
            ("CapacidadNormal", COLOR_ESMERALDA),
            ("CapacidadAviso", COLOR_AMBAR),
            ("CapacidadExcedida", COLOR_ROJO),
        ):
            estilo.configure(
                f"{nombre}.TLabel",
                background=COLOR_FONDO,
                foreground=color,
                font=("Segoe UI", 9, "bold"),
            )

    def _crear_interfaz(self) -> None:
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(8, 4))

        self.pestana_ocultar = ttk.Frame(self.notebook, padding=8)
        self.pestana_extraer = ttk.Frame(self.notebook, padding=8)
        self.pestana_capacidad = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.pestana_ocultar, text="Ocultar")
        self.notebook.add(self.pestana_extraer, text="Extraer")
        self.notebook.add(self.pestana_capacidad, text="Capacidad")

        self._crear_pestana_ocultar()
        self._crear_pestana_extraer()
        self._crear_pestana_capacidad()

        ttk.Separator(self, orient="horizontal").pack(fill="x", padx=10, pady=(3, 0))
        barra_estado = ttk.Frame(self, style="StatusBar.TFrame")
        barra_estado.pack(fill="x", padx=10, pady=(0, 8))
        ttk.Label(
            barra_estado,
            textvariable=self.estado_var,
            anchor="w",
            style="StatusBar.TLabel",
        ).pack(fill="x")

    @staticmethod
    def _controles_archivo(
        parent: ttk.LabelFrame,
        variable: tk.StringVar,
        command,
    ) -> None:
        ttk.Entry(parent, textvariable=variable, style="Ruta.TEntry").grid(
            row=0, column=0, sticky="ew", padx=(0, 8)
        )
        ttk.Button(parent, text="Examinar...", command=command).grid(
            row=0, column=1, sticky="e"
        )
        parent.columnconfigure(0, weight=1)

    def _crear_pestana_ocultar(self) -> None:
        frame = self.pestana_ocultar
        frame.columnconfigure(0, weight=1)
        self.ocultar_png_var = tk.StringVar()
        self.ocultar_salida_var = tk.StringVar()
        self.ocultar_modo_var = tk.StringVar(value=MODO_PLANO)
        self.ocultar_tipo_var = tk.StringVar(value="texto")
        self.ocultar_comprimir_var = tk.BooleanVar(value=False)
        self.ocultar_password_var = tk.StringVar()
        self.ocultar_contador_var = tk.StringVar()
        self.ocultar_archivo_var = tk.StringVar()

        portador = ttk.LabelFrame(
            frame, text="Portador (PNG, BMP, WAV PCM):", padding=(8, 4)
        )
        portador.grid(row=0, column=0, sticky="ew", pady=(0, 3))
        self._controles_archivo(
            portador, self.ocultar_png_var, self._elegir_png_portadora
        )
        ttk.Label(
            portador,
            text="JPEG no es compatible con LSB.",
            style="CardSecondary.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(3, 0))

        modos = ttk.LabelFrame(frame, text="Modo de ocultamiento:", padding=(8, 4))
        modos.grid(row=1, column=0, sticky="ew", pady=2)
        self._agregar_radio(modos, "Texto plano", MODO_PLANO, self.ocultar_modo_var, 0)
        self._agregar_radio(
            modos, "AES-256-GCM", MODO_CIFRADO, self.ocultar_modo_var, 1
        )
        self._agregar_radio(
            modos,
            "AES-256-GCM + Disperso",
            MODO_DISPERSO,
            self.ocultar_modo_var,
            2,
        )
        tipos = ttk.LabelFrame(frame, text="Tipo de contenido:", padding=(8, 4))
        tipos.grid(row=2, column=0, sticky="nsew", pady=2)
        fila_tipos = ttk.Frame(tipos, style="Card.TFrame")
        fila_tipos.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        ttk.Radiobutton(
            fila_tipos, text="Texto", value="texto", variable=self.ocultar_tipo_var
        ).pack(side="left", padx=(0, 12))
        ttk.Radiobutton(
            fila_tipos, text="Archivo", value="archivo", variable=self.ocultar_tipo_var
        ).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(
            fila_tipos,
            text="Comprimir con zlib",
            variable=self.ocultar_comprimir_var,
            command=self._programar_actualizacion_contador_ocultar,
        ).pack(side="left")
        tipos.columnconfigure(0, weight=1)
        tipos.rowconfigure(1, weight=1)

        self.ocultar_texto_frame = ttk.Frame(
            tipos, padding=0, style="Card.TFrame"
        )
        self.ocultar_texto_frame.grid(row=1, column=0, sticky="nsew")
        self.ocultar_mensaje = tk.Text(
            self.ocultar_texto_frame,
            height=10,
            wrap="word",
            background=COLOR_PANEL,
            foreground=COLOR_TEXTO,
            insertbackground=COLOR_CIAN,
            selectbackground=COLOR_BORDE,
            selectforeground=COLOR_TEXTO,
            highlightbackground=COLOR_BORDE,
            highlightcolor=COLOR_CIAN,
            relief="flat",
        )
        self.ocultar_mensaje.grid(row=0, column=0, sticky="nsew")
        scrollbar_mensaje = ttk.Scrollbar(
            self.ocultar_texto_frame,
            orient="vertical",
            command=self.ocultar_mensaje.yview,
        )
        scrollbar_mensaje.grid(row=0, column=1, sticky="ns")
        self.ocultar_mensaje.configure(yscrollcommand=scrollbar_mensaje.set)
        self.ocultar_texto_frame.columnconfigure(0, weight=1)
        self.ocultar_texto_frame.rowconfigure(0, weight=1)

        self.ocultar_archivo_frame = ttk.Frame(tipos, style="Card.TFrame")
        self.ocultar_archivo_frame.grid(row=1, column=0, sticky="ew")
        ttk.Entry(
            self.ocultar_archivo_frame,
            textvariable=self.ocultar_archivo_var,
            style="Ruta.TEntry",
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(
            self.ocultar_archivo_frame,
            text="Examinar...",
            command=self._elegir_archivo_ocultar,
        ).grid(row=0, column=1, sticky="e")
        self.ocultar_archivo_frame.columnconfigure(0, weight=1)

        self.ocultar_password_frame = ttk.LabelFrame(
            frame,
            text="Contraseña (requerida para AES / Dispersión):",
            padding=(8, 4),
        )
        self.ocultar_password_frame.grid(row=3, column=0, sticky="ew", pady=2)
        self.ocultar_password_entry = ttk.Entry(
            self.ocultar_password_frame,
            textvariable=self.ocultar_password_var,
            show="*",
            state="disabled",
            style="Secreto.TEntry",
        )
        self.ocultar_password_entry.grid(
            row=0, column=0, sticky="ew", padx=(0, 8)
        )
        self.ocultar_password_toggle = ttk.Button(
            self.ocultar_password_frame,
            text="Mostrar",
            command=lambda: self._alternar_visibilidad_password(
                self.ocultar_password_entry, self.ocultar_password_toggle
            ),
            state="disabled",
        )
        self.ocultar_password_toggle.grid(row=0, column=1, sticky="e")
        self.ocultar_password_frame.columnconfigure(0, weight=1)

        capacidad = ttk.LabelFrame(frame, text="Capacidad útil:", padding=(8, 4))
        capacidad.grid(row=4, column=0, sticky="ew", pady=2)
        self.ocultar_contador_label = ttk.Label(
            capacidad,
            textvariable=self.ocultar_contador_var,
            anchor="w",
            style="Contador.TLabel",
        )
        self.ocultar_contador_label.grid(row=0, column=0, sticky="w")
        self.ocultar_estado_capacidad_label = ttk.Label(
            capacidad,
            text="[Sin capacidad]",
            style="EstadoPendiente.TLabel",
        )
        self.ocultar_estado_capacidad_label.grid(
            row=0, column=1, sticky="e", padx=(12, 0)
        )
        capacidad.columnconfigure(0, weight=1)
        self.ocultar_progreso = tk.Canvas(
            capacidad,
            height=14,
            background=COLOR_PANEL,
            highlightthickness=0,
            bd=0,
        )
        self.ocultar_progreso.grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0)
        )
        self.ocultar_progreso.bind(
            "<Configure>", lambda _event: self._dibujar_progreso_ocultar()
        )

        self.ocultar_mensaje.bind("<<Modified>>", self._al_editar_mensaje_ocultar)
        self.ocultar_mensaje.edit_modified(False)
        self.bind_all("<Control-Shift-L>", self._atajo_limpiar_mensaje_ocultar)

        salida = ttk.LabelFrame(
            frame,
            text="Portador de salida (PNG, BMP, WAV PCM):",
            padding=(8, 4),
        )
        salida.grid(row=5, column=0, sticky="ew", pady=2)
        self._controles_archivo(salida, self.ocultar_salida_var, self._elegir_salida)

        acciones = ttk.Frame(frame, style="Card.TFrame")
        acciones.grid(row=6, column=0, sticky="ew", pady=(3, 0))
        self.ocultar_limpiar_boton = ttk.Button(
            acciones,
            text="Limpiar contenido",
            command=self._limpiar_mensaje_ocultar,
            style="Quiet.TButton",
        )
        self.ocultar_boton = ttk.Button(
            acciones,
            text="Ocultar mensaje",
            command=self._ocultar,
            style="Accent.TButton",
        )
        self.ocultar_boton.pack(side="right")
        self.ocultar_limpiar_boton.pack(side="right", padx=(0, 6))
        self._botones_accion.append(self.ocultar_boton)
        frame.rowconfigure(2, weight=1)
        self.ocultar_modo_var.trace_add("write", self._actualizar_campo_password_ocultar)
        self.ocultar_tipo_var.trace_add(
            "write", self._actualizar_vista_contenido_ocultar
        )
        self.ocultar_archivo_var.trace_add(
            "write", self._programar_actualizacion_contador_ocultar
        )
        self.ocultar_png_var.trace_add(
            "write", self._programar_actualizacion_capacidad_ocultar
        )
        self.ocultar_png_var.trace_add(
            "write", self._actualizar_sugerencia_salida
        )
        self._actualizar_vista_contenido_ocultar()
        self._actualizar_contador_ocultar()

    def _crear_pestana_extraer(self) -> None:
        frame = self.pestana_extraer
        frame.columnconfigure(0, weight=1)
        self.extraer_png_var = tk.StringVar()
        self.extraer_modo_var = tk.StringVar(value=MODO_PLANO)
        self.extraer_password_var = tk.StringVar()
        self.extraer_resumen_var = tk.StringVar(value="Sin resultado.")

        portador = ttk.LabelFrame(
            frame,
            text="Portador con contenido (PNG, BMP, WAV PCM):",
            padding=(8, 4),
        )
        portador.grid(row=0, column=0, sticky="ew", pady=(0, 3))
        self._controles_archivo(portador, self.extraer_png_var, self._elegir_png_extraer)
        ttk.Label(
            portador,
            text=(
                "Admite PNG, BMP y WAV PCM (8/16 bits). JPEG no es compatible con LSB."
            ),
            wraplength=680,
            style="CardSecondary.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(7, 0))

        modos = ttk.LabelFrame(
            frame, text="Modo de extracción:", padding=(8, 4)
        )
        modos.grid(row=1, column=0, sticky="ew", pady=2)
        self._agregar_radio(modos, "Texto plano", MODO_PLANO, self.extraer_modo_var, 0)
        self._agregar_radio(
            modos, "AES-256-GCM", MODO_CIFRADO, self.extraer_modo_var, 1
        )
        self._agregar_radio(
            modos,
            "AES-256-GCM + Disperso",
            MODO_DISPERSO,
            self.extraer_modo_var,
            2,
        )
        self.extraer_password_frame = ttk.LabelFrame(
            frame,
            text="Contraseña (requerida para AES / Dispersión):",
            padding=(8, 4),
        )
        self.extraer_password_frame.grid(row=2, column=0, sticky="ew", pady=2)
        self.extraer_password_entry = ttk.Entry(
            self.extraer_password_frame,
            textvariable=self.extraer_password_var,
            show="*",
            style="Secreto.TEntry",
        )
        self.extraer_password_entry.grid(
            row=0, column=0, sticky="ew", padx=(0, 8)
        )
        self.extraer_password_toggle = ttk.Button(
            self.extraer_password_frame,
            text="Mostrar",
            command=lambda: self._alternar_visibilidad_password(
                self.extraer_password_entry, self.extraer_password_toggle
            ),
        )
        self.extraer_password_toggle.grid(row=0, column=1, sticky="e")
        self.extraer_password_frame.columnconfigure(0, weight=1)
        self.extraer_password_frame.grid_remove()

        acciones = ttk.Frame(frame, style="Card.TFrame")
        acciones.grid(row=3, column=0, sticky="ew", pady=(3, 2))
        self.extraer_boton = ttk.Button(
            acciones,
            text="Extraer mensaje",
            command=self._extraer,
            style="Accent.TButton",
        )
        self.extraer_boton.pack(side="left")
        self._botones_accion.append(self.extraer_boton)
        self.extraer_guardar_archivo_boton = ttk.Button(
            acciones,
            text="Guardar archivo",
            command=self._guardar_archivo_extraido,
            state="disabled",
        )
        self.extraer_guardar_archivo_boton.pack(side="left", padx=(6, 0))
        self._botones_accion.append(self.extraer_guardar_archivo_boton)
        ttk.Button(
            acciones, text="Copiar", command=self._copiar_mensaje_extraido
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            acciones, text="Limpiar contenido", command=self._limpiar_mensaje_extraido
        ).pack(side="right")

        resumen = ttk.LabelFrame(frame, text="Resumen de extracción:", padding=(8, 4))
        resumen.grid(row=4, column=0, sticky="ew", pady=2)
        ttk.Label(
            resumen,
            textvariable=self.extraer_resumen_var,
            justify="left",
            wraplength=680,
            style="Resumen.TLabel",
        ).grid(row=0, column=0, sticky="w")

        resultado = ttk.LabelFrame(
            frame, text="Contenido extraído:", padding=(8, 4)
        )
        resultado.grid(row=5, column=0, sticky="nsew", pady=(3, 0))
        self.extraer_resultado = tk.Text(
            resultado,
            height=12,
            wrap="word",
            state="disabled",
            background=COLOR_PANEL,
            foreground=COLOR_TEXTO,
            insertbackground=COLOR_CIAN,
            selectbackground=COLOR_BORDE,
            selectforeground=COLOR_TEXTO,
            highlightbackground=COLOR_BORDE,
            highlightcolor=COLOR_CIAN,
            relief="flat",
        )
        self.extraer_resultado.grid(row=0, column=0, sticky="nsew")
        resultado.columnconfigure(0, weight=1)
        resultado.rowconfigure(0, weight=1)
        frame.rowconfigure(5, weight=1)
        self.extraer_modo_var.trace_add("write", self._actualizar_campo_password_extraer)

    def _crear_pestana_capacidad(self) -> None:
        frame = self.pestana_capacidad
        frame.columnconfigure(0, weight=1)
        self.capacidad_png_var = tk.StringVar()
        portador = ttk.LabelFrame(
            frame, text="Portador (PNG, BMP, WAV PCM):", padding=(8, 4)
        )
        portador.grid(row=0, column=0, sticky="ew", pady=(0, 3))
        self._controles_archivo(portador, self.capacidad_png_var, self._elegir_png_capacidad)
        ttk.Label(
            portador,
            text=(
                "Admite PNG, BMP y WAV PCM (8/16 bits). JPEG no es compatible con LSB."
            ),
            wraplength=680,
            style="CardSecondary.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(7, 0))

        acciones = ttk.Frame(frame, style="Card.TFrame")
        acciones.grid(row=1, column=0, sticky="ew", pady=(3, 2))
        self.capacidad_boton = ttk.Button(
            acciones,
            text="Calcular capacidad",
            command=self._calcular_capacidad,
            style="Accent.TButton",
        )
        self.capacidad_boton.pack(side="right")
        self._botones_accion.append(self.capacidad_boton)

        self.capacidad_resultado_var = tk.StringVar(
            value=(
                "Selecciona un portador admitido y calcula su capacidad útil. "
                "JPEG no es compatible con LSB."
            )
        )
        diagnostico = ttk.LabelFrame(
            frame, text="Diagnóstico del portador:", padding=(8, 6)
        )
        diagnostico.grid(row=2, column=0, sticky="nsew", pady=(3, 0))
        ttk.Label(
            diagnostico,
            textvariable=self.capacidad_resultado_var,
            justify="left",
            anchor="nw",
            wraplength=680,
            style="Diagnostico.TLabel",
        ).pack(fill="both", expand=True)
        frame.rowconfigure(2, weight=1)

    @staticmethod
    def _agregar_radio(
        parent: ttk.LabelFrame,
        texto: str,
        valor: str,
        variable: tk.StringVar,
        column: int,
    ) -> None:
        ttk.Radiobutton(
            parent,
            text=texto,
            value=valor,
            variable=variable,
        ).grid(row=0, column=column, sticky="w", padx=(4, 12), pady=1)

    def _elegir_png_portadora(self) -> None:
        self._elegir_png(self.ocultar_png_var, "Seleccionar portador")

    def _elegir_png_extraer(self) -> None:
        self._elegir_png(self.extraer_png_var, "Seleccionar portador con contenido")

    def _elegir_png_capacidad(self) -> None:
        self._elegir_png(self.capacidad_png_var, "Seleccionar portador")

    @staticmethod
    def _elegir_png(variable: tk.StringVar, titulo: str) -> None:
        ruta = filedialog.askopenfilename(
            title=_titulo_dialogo(titulo),
            filetypes=[
                ("Portadores sin pérdida", "*.png *.bmp *.wav"),
                ("PNG", "*.png"),
                ("BMP", "*.bmp"),
                ("WAV PCM", "*.wav"),
                ("Todos los archivos", "*.*"),
            ],
        )
        if ruta:
            variable.set(ruta)

    def _elegir_archivo_ocultar(self) -> None:
        ruta = filedialog.askopenfilename(
            title=_titulo_dialogo("Seleccionar archivo que se ocultará"),
            filetypes=[("Todos los archivos", "*.*")],
        )
        if ruta:
            self.ocultar_archivo_var.set(ruta)

    def _elegir_salida(self) -> None:
        ruta_portadora = self.ocultar_png_var.get().strip()
        extension = Path(ruta_portadora).suffix if ruta_portadora else ".png"
        filetypes = (
            [("Portador", f"*{extension}"), ("Todos los archivos", "*.*")]
            if ruta_portadora
            else [
                ("PNG", "*.png"),
                ("BMP", "*.bmp"),
                ("WAV", "*.wav"),
                ("Todos los archivos", "*.*"),
            ]
        )
        ruta = filedialog.asksaveasfilename(
            title=_titulo_dialogo("Guardar portador con contenido"),
            defaultextension=extension,
            initialfile=f"contenido_oculto{extension}",
            filetypes=filetypes,
        )
        if ruta:
            if ruta_portadora:
                try:
                    ruta = estego.normalizar_ruta_salida(ruta, ruta_portadora)
                except ValueError as error:
                    messagebox.showerror(
                        _titulo_dialogo("Formato no compatible"),
                        str(error),
                        parent=self,
                    )
                    return
            self.ocultar_salida_var.set(str(ruta))

    def _actualizar_sugerencia_salida(self, *_args) -> None:
        del _args
        if self.ocultar_salida_var.get().strip():
            return
        ruta_portadora = self.ocultar_png_var.get().strip()
        if not ruta_portadora:
            return
        portadora = Path(ruta_portadora.strip('"'))
        if portadora.suffix:
            self.ocultar_salida_var.set(
                str(portadora.with_name(f"{portadora.stem}_oculto{portadora.suffix}"))
            )

    def _actualizar_campo_password_ocultar(self, *_args) -> None:
        del _args
        if self.ocultar_modo_var.get() == MODO_PLANO:
            self.ocultar_password_entry.configure(state="disabled", show="*")
            self.ocultar_password_toggle.configure(state="disabled", text="Mostrar")
        else:
            self.ocultar_password_entry.configure(state="normal")
            self.ocultar_password_toggle.configure(state="normal")
        self._actualizar_contador_ocultar()

    def _actualizar_campo_password_extraer(self, *_args) -> None:
        del _args
        if self.extraer_modo_var.get() == MODO_PLANO:
            self.extraer_password_frame.grid_remove()
            self.extraer_password_entry.configure(show="*")
            self.extraer_password_toggle.configure(text="Mostrar")
        else:
            self.extraer_password_frame.grid()

    def _actualizar_vista_contenido_ocultar(self, *_args) -> None:
        del _args
        if self.ocultar_tipo_var.get() == "archivo":
            self.ocultar_texto_frame.grid_remove()
            self.ocultar_archivo_frame.grid()
            self.ocultar_boton.configure(text="Ocultar archivo")
        else:
            self.ocultar_archivo_frame.grid_remove()
            self.ocultar_texto_frame.grid()
            self.ocultar_boton.configure(text="Ocultar mensaje")
        self._actualizar_contador_ocultar()

    @staticmethod
    def _alternar_visibilidad_password(campo: ttk.Entry, boton: ttk.Button) -> None:
        mostrar = campo.cget("show") == "*"
        campo.configure(show="" if mostrar else "*")
        boton.configure(text="Ocultar" if mostrar else "Mostrar")

    def _al_editar_mensaje_ocultar(self, _evento=None) -> None:
        del _evento
        if self.ocultar_mensaje.edit_modified():
            self.ocultar_mensaje.edit_modified(False)
            self._programar_actualizacion_contador_ocultar()

    def _programar_actualizacion_contador_ocultar(self, *_args) -> None:
        del _args
        if self._id_actualizacion_contador is not None:
            self.after_cancel(self._id_actualizacion_contador)
        self._id_actualizacion_contador = self.after(
            140, self._actualizar_contador_debounce_ocultar
        )

    def _actualizar_contador_debounce_ocultar(self) -> None:
        self._id_actualizacion_contador = None
        self._actualizar_contador_ocultar()

    def _cancelar_actualizacion_contador_ocultar(self) -> None:
        if self._id_actualizacion_contador is not None:
            self.after_cancel(self._id_actualizacion_contador)
            self._id_actualizacion_contador = None

    def _normalizar_ruta_portadora(self, ruta: str) -> Path | None:
        ruta_limpia = ruta.strip().strip('"')
        if not ruta_limpia:
            return None
        return Path(ruta_limpia).expanduser().resolve()

    def _bytes_payload_ocultar(self) -> int:
        password = (
            None
            if self.ocultar_modo_var.get() == MODO_PLANO
            else self.ocultar_password_var.get()
        )
        if self.ocultar_tipo_var.get() == "texto":
            mensaje = self.ocultar_mensaje.get("1.0", "end-1c")
            if not mensaje:
                return 0
            return estego.longitud_payload_contenido(
                "texto",
                mensaje,
                password=password,
                comprimir=self.ocultar_comprimir_var.get(),
            )

        ruta_archivo = self.ocultar_archivo_var.get().strip()
        if not ruta_archivo:
            return 0
        try:
            ruta = Path(ruta_archivo)
            stat = ruta.stat()
            contenido_archivo = (
                ruta.read_bytes() if self.ocultar_comprimir_var.get() else stat.st_size
            )
        except OSError:
            return 0
        nombre = estego.sanitizar_nombre_archivo(Path(ruta_archivo).name)
        return estego.longitud_payload_contenido(
            "archivo",
            contenido_archivo,
            password=password,
            nombre_archivo=nombre,
            comprimir=self.ocultar_comprimir_var.get(),
        )

    def _actualizar_contador_ocultar(self) -> None:
        usados = self._bytes_payload_ocultar()
        if self._capacidad_ocultar_bytes is None:
            if self._error_capacidad_ocultar:
                capacidad = "capacidad no disponible"
                self._estado_progreso = "error"
                estado = "[Error de lectura]"
            elif self._ruta_capacidad_ocultar is not None:
                capacidad = "calculando..."
                self._estado_progreso = "pendiente"
                estado = "[Calculando capacidad]"
            else:
                capacidad = "sin portador"
                self._estado_progreso = "pendiente"
                estado = "[Sin capacidad]"
            texto = f"Uso: {usados:,} bytes / {capacidad}"
            self._porcentaje_progreso = 0.0
            self.ocultar_contador_label.configure(style="Contador.TLabel")
            self.ocultar_estado_capacidad_label.configure(
                text=estado, style="EstadoPendiente.TLabel"
            )
        else:
            porcentaje = (
                100 * usados / self._capacidad_ocultar_bytes
                if self._capacidad_ocultar_bytes
                else (100 if usados else 0)
            )
            texto = (
                f"Uso: {usados:,} / "
                f"{self._capacidad_ocultar_bytes:,} bytes útiles "
                f"({porcentaje:.1f}%)"
            )
            if porcentaje > 100:
                self._estado_progreso = "exceso"
                estado = "[EXCESO - Capacidad superada]"
                estilo = "CapacidadExcedida.TLabel"
            elif porcentaje >= 85:
                self._estado_progreso = "aviso"
                estado = "[AVISO - Cerca del límite]"
                estilo = "CapacidadAviso.TLabel"
            else:
                self._estado_progreso = "normal"
                estado = "[OK - Dentro de capacidad]"
                estilo = "CapacidadNormal.TLabel"
            self._porcentaje_progreso = max(0.0, porcentaje)
            self.ocultar_contador_label.configure(style="Contador.TLabel")
            self.ocultar_estado_capacidad_label.configure(
                text=estado, style=estilo
            )
        self.ocultar_contador_var.set(texto)
        self._dibujar_progreso_ocultar()

    def _dibujar_progreso_ocultar(self) -> None:
        canvas = self.ocultar_progreso
        canvas.delete("all")
        ancho = canvas.winfo_width()
        alto = canvas.winfo_height()
        margen = 2
        if ancho <= margen * 2 or alto <= margen * 2:
            return

        canvas.create_rectangle(
            margen,
            margen,
            ancho - margen,
            alto - margen,
            fill=COLOR_ENTRADA_DESHABILITADA,
            outline=COLOR_BORDE,
            width=1,
        )
        ancho_interior = max(0, ancho - margen * 2 - 2)
        alto_interior = max(0, alto - margen * 2 - 2)
        ancho_relleno = round(
            ancho_interior * min(self._porcentaje_progreso, 100.0) / 100
        )
        if ancho_relleno <= 0 or alto_interior <= 0:
            return

        x_inicio = margen + 1
        y_inicio = margen + 1
        if self._estado_progreso == "exceso":
            canvas.create_rectangle(
                x_inicio,
                y_inicio,
                x_inicio + ancho_relleno,
                y_inicio + alto_interior,
                fill=COLOR_ROJO,
                outline="",
            )
        elif self._estado_progreso == "aviso":
            canvas.create_rectangle(
                x_inicio,
                y_inicio,
                x_inicio + ancho_relleno,
                y_inicio + alto_interior,
                fill=COLOR_AMBAR,
                outline="",
            )
        elif self._estado_progreso == "normal":
            segmentos = min(100, ancho_relleno)
            for indice in range(segmentos):
                inicio = x_inicio + ancho_relleno * indice / segmentos
                fin = x_inicio + ancho_relleno * (indice + 1) / segmentos + 1
                proporcion = indice / max(segmentos - 1, 1)
                color = self._mezclar_colores(
                    COLOR_CIAN, COLOR_ESMERALDA, proporcion
                )
                canvas.create_rectangle(
                    inicio,
                    y_inicio,
                    fin,
                    y_inicio + alto_interior,
                    fill=color,
                    outline="",
                )

    @staticmethod
    def _mezclar_colores(inicio: str, fin: str, proporcion: float) -> str:
        valores_inicio = tuple(
            int(inicio[indice : indice + 2], 16) for indice in (1, 3, 5)
        )
        valores_fin = tuple(
            int(fin[indice : indice + 2], 16) for indice in (1, 3, 5)
        )
        mezcla = tuple(
            round(a + (b - a) * proporcion)
            for a, b in zip(valores_inicio, valores_fin)
        )
        return "#{:02X}{:02X}{:02X}".format(*mezcla)

    def _programar_actualizacion_capacidad_ocultar(self, *_args) -> None:
        del _args
        self._revision_capacidad_ocultar += 1
        revision = self._revision_capacidad_ocultar
        if self._id_programacion_capacidad is not None:
            self.after_cancel(self._id_programacion_capacidad)
            self._id_programacion_capacidad = None

        try:
            ruta = self._normalizar_ruta_portadora(self.ocultar_png_var.get())
        except (OSError, RuntimeError) as error:
            ruta = None
            self._error_capacidad_ocultar = str(error)

        if ruta is None:
            if not self.ocultar_png_var.get().strip():
                self._error_capacidad_ocultar = None
            self._ruta_capacidad_ocultar = None
            self._capacidad_ocultar_bytes = None
            self._actualizar_contador_ocultar()
            return

        if (
            ruta == self._ruta_capacidad_ocultar
            and self._capacidad_ocultar_bytes is not None
        ):
            self._error_capacidad_ocultar = None
            self._actualizar_contador_ocultar()
            return

        self._ruta_capacidad_ocultar = ruta
        self._capacidad_ocultar_bytes = None
        self._error_capacidad_ocultar = None
        self._actualizar_contador_ocultar()

        self._id_programacion_capacidad = self.after(
            200, self._iniciar_actualizacion_capacidad_ocultar, ruta, revision
        )

    def _iniciar_actualizacion_capacidad_ocultar(
        self, ruta: str, revision: int
    ) -> None:
        self._id_programacion_capacidad = None

        def calcular() -> None:
            try:
                capacidad = estego.capacidad_formato(ruta)
            except Exception as error:
                self.after(
                    0,
                    self._completar_actualizacion_capacidad_ocultar,
                    revision,
                    None,
                    str(error),
                )
            else:
                self.after(
                    0,
                    self._completar_actualizacion_capacidad_ocultar,
                    revision,
                    capacidad,
                    None,
                )

        threading.Thread(target=calcular, daemon=True).start()

    def _completar_actualizacion_capacidad_ocultar(
        self, revision: int, capacidad: int | None, error: str | None
    ) -> None:
        if revision != self._revision_capacidad_ocultar:
            return

        self._capacidad_ocultar_bytes = capacidad
        self._error_capacidad_ocultar = error
        if error is None:
            self._actualizar_contador_ocultar()
        else:
            self._actualizar_contador_ocultar()
            self._establecer_estado(f"No se pudo leer el portador: {error}")

    def _copiar_mensaje_extraido(self) -> None:
        mensaje = self.extraer_resultado.get("1.0", "end-1c")
        if not mensaje:
            self._establecer_estado("No hay mensaje extraído para copiar.")
            return
        self.clipboard_clear()
        self.clipboard_append(mensaje)
        self._establecer_estado("Mensaje copiado al portapapeles.")

    def _limpiar_mensaje_extraido(self) -> None:
        self.extraer_resultado.configure(state="normal")
        self.extraer_resultado.delete("1.0", "end")
        self.extraer_resultado.configure(state="disabled")
        self._archivo_extraido = None
        self._nombre_archivo_extraido = None
        self.extraer_resumen_var.set("Sin resultado.")
        self.extraer_guardar_archivo_boton.configure(state="disabled")
        self._establecer_estado("Resultado de extracción limpiado.")

    def _atajo_limpiar_mensaje_ocultar(self, _evento=None):
        del _evento
        if self.notebook.select() == str(self.pestana_ocultar):
            self._limpiar_mensaje_ocultar()
            return "break"
        return None

    def _limpiar_mensaje_ocultar(self, confirmar: bool = True) -> None:
        mensaje = self.ocultar_mensaje.get("1.0", "end-1c")
        if self.ocultar_tipo_var.get() == "archivo":
            ruta_archivo = self.ocultar_archivo_var.get().strip()
            try:
                bytes_contenido = Path(ruta_archivo).stat().st_size if ruta_archivo else 0
            except OSError:
                bytes_contenido = 0
            caracteres = bytes_contenido
        else:
            bytes_contenido = len(mensaje.encode("utf-8"))
            caracteres = len(mensaje)
        if confirmar and (
            bytes_contenido > 1000 or caracteres > 200
        ):
            if not messagebox.askyesno(
                _titulo_dialogo("Confirmar limpieza"),
                "El contenido es largo. ¿Quieres quitarlo de la selección?",
                parent=self,
            ):
                return

        self.ocultar_mensaje.delete("1.0", "end")
        self.ocultar_mensaje.edit_modified(False)
        self.ocultar_archivo_var.set("")
        self._cancelar_actualizacion_contador_ocultar()
        self._actualizar_contador_ocultar()
        if confirmar:
            self._establecer_estado("Contenido limpiado.")

    def _ocultar(self) -> None:
        try:
            ruta_portadora = self._normalizar_ruta_portadora(
                self.ocultar_png_var.get()
            )
        except (OSError, RuntimeError) as error:
            messagebox.showerror(_titulo_dialogo("Ruta inválida"), str(error), parent=self)
            return

        mensaje = self.ocultar_mensaje.get("1.0", "end-1c")
        tipo = self.ocultar_tipo_var.get()
        ruta_archivo = self.ocultar_archivo_var.get().strip()
        password = (
            None
            if self.ocultar_modo_var.get() == MODO_PLANO
            else self.ocultar_password_var.get()
        )
        disperso = self.ocultar_modo_var.get() == MODO_DISPERSO
        ruta_salida_texto = self.ocultar_salida_var.get().strip()

        if ruta_portadora is None:
            messagebox.showerror(
                _titulo_dialogo("Falta el portador"),
                "Selecciona un portador PNG, BMP o WAV.",
                parent=self,
            )
            return
        if tipo == "texto" and not mensaje:
            messagebox.showerror(
                _titulo_dialogo("Falta el mensaje"),
                "Escribe un mensaje para ocultar.",
                parent=self,
            )
            return
        if tipo == "archivo":
            if not ruta_archivo:
                messagebox.showerror(
                    _titulo_dialogo("Falta el archivo"),
                    "Selecciona un archivo para ocultar.",
                    parent=self,
                )
                return
            if not Path(ruta_archivo).is_file():
                messagebox.showerror(
                    _titulo_dialogo("Archivo inválido"),
                    "No se encontró el archivo seleccionado.",
                    parent=self,
                )
                return
        if not ruta_salida_texto:
            messagebox.showerror(
                _titulo_dialogo("Falta la ruta"),
                "Selecciona la ruta del portador de salida.",
                parent=self,
            )
            return
        if disperso and not password:
            messagebox.showerror(
                _titulo_dialogo("Falta la contraseña"),
                "La dispersión requiere una contraseña.",
                parent=self,
            )
            return
        if password is not None and not password:
            messagebox.showerror(
                _titulo_dialogo("Falta la contraseña"),
                "Escribe una contraseña.",
                parent=self,
            )
            return

        if (
            self._ruta_capacidad_ocultar != ruta_portadora
            or self._capacidad_ocultar_bytes is None
        ):
            messagebox.showwarning(
                _titulo_dialogo("Capacidad pendiente"),
                "Espera a que termine el cálculo de capacidad del portador.",
                parent=self,
            )
            return
        usados = self._bytes_payload_ocultar()
        if usados > self._capacidad_ocultar_bytes:
            messagebox.showerror(
                _titulo_dialogo("Mensaje demasiado grande"),
                f"El mensaje requiere {usados:,} bytes y la imagen admite "
                f"{self._capacidad_ocultar_bytes:,} bytes útiles.",
                parent=self,
            )
            return

        try:
            ruta_salida = estego.normalizar_ruta_salida(
                ruta_salida_texto, ruta_portadora
            )
        except ValueError as error:
            messagebox.showerror(
                _titulo_dialogo("Formato no compatible"), str(error), parent=self
            )
            return
        if ruta_salida.exists() and not messagebox.askyesno(
            _titulo_dialogo("Confirmar sobrescritura"),
            f"El archivo ya existe:\n{ruta_salida}\n\n¿Deseas sobrescribirlo?",
            parent=self,
        ):
            self._establecer_estado("Guardado cancelado; no se sobrescribió el archivo.")
            return

        def operacion():
            contenido: str | bytes
            nombre_archivo = None
            if tipo == "archivo":
                contenido = Path(ruta_archivo).read_bytes()
                nombre_archivo = estego.sanitizar_nombre_archivo(
                    Path(ruta_archivo).name
                )
            else:
                contenido = mensaje
            return estego.ocultar_contenido(
                ruta_portadora,
                ruta_salida,
                tipo,
                contenido,
                password=password,
                nombre_archivo=nombre_archivo,
                disperso=disperso,
                comprimir=self.ocultar_comprimir_var.get(),
            )

        def completado(resultado) -> None:
            cantidad, capacidad, ruta = resultado
            self._limpiar_mensaje_ocultar(confirmar=False)
            self.ocultar_salida_var.set("")
            self._actualizar_sugerencia_salida()
            self.ocultar_password_var.set("")
            self.ocultar_password_entry.configure(show="*")
            self.ocultar_password_toggle.configure(text="Mostrar")
            porcentaje = 100 * cantidad / capacidad if capacidad else 0
            self._establecer_estado(
                f"Contenido oculto: {cantidad:,}/{capacidad:,} bytes "
                f"({porcentaje:.1f}%) en {ruta}."
            )
            messagebox.showinfo(
                _titulo_dialogo("Operación completada"),
                f"Se ocultaron {cantidad:,}/{capacidad:,} bytes "
                f"({porcentaje:.1f}%) en:\n{ruta}",
                parent=self,
            )

        self._iniciar_trabajo(
            "Ocultando contenido...", operacion, completado
        )

    def _extraer(self) -> None:
        ruta_portadora = self.extraer_png_var.get().strip()
        modo = self.extraer_modo_var.get()
        password = self.extraer_password_var.get()

        if not ruta_portadora:
            messagebox.showerror(
                _titulo_dialogo("Falta el portador"),
                "Selecciona un portador para extraer.",
                parent=self,
            )
            return
        if modo != MODO_PLANO and not password:
            messagebox.showerror(
                _titulo_dialogo("Falta la contraseña"),
                "Escribe una contraseña.",
                parent=self,
            )
            return

        def operacion():
            return estego.extraer_contenido(
                ruta_portadora,
                password=password if modo != MODO_PLANO else None,
                disperso=modo == MODO_DISPERSO,
            )

        def completado(resultado) -> None:
            tipo, contenido, nombre = resultado
            self._archivo_extraido = None
            self._nombre_archivo_extraido = None
            contenido_bytes = (
                contenido.encode("utf-8") if tipo == "texto" else contenido
            )
            nombre_resumen = (
                estego.sanitizar_nombre_archivo(nombre)
                if nombre is not None
                else "—"
            )
            self.extraer_resumen_var.set(
                f"Tipo: {tipo} | Nombre original: {nombre_resumen} | "
                f"Tamaño: {len(contenido_bytes):,} bytes | "
                f"SHA-256: {hashlib.sha256(contenido_bytes).hexdigest()}"
            )
            self.extraer_resultado.configure(state="normal")
            self.extraer_resultado.delete("1.0", "end")
            if tipo == "texto":
                self.extraer_resultado.insert("1.0", contenido)
                self.extraer_guardar_archivo_boton.configure(state="disabled")
            else:
                self._archivo_extraido = contenido
                self._nombre_archivo_extraido = nombre
                self.extraer_resultado.insert(
                    "1.0",
                    f"Archivo recuperado: {nombre} ({len(contenido):,} bytes).\n"
                    "Usa «Guardar archivo» para elegir dónde escribirlo.",
                )
                self.extraer_guardar_archivo_boton.configure(state="normal")
            self.extraer_resultado.configure(state="disabled")
            self._establecer_estado(
                "Mensaje extraído correctamente."
                if tipo == "texto"
                else f"Archivo '{nombre}' recuperado; falta guardarlo."
            )
            messagebox.showinfo(
                _titulo_dialogo("Operación completada"),
                "Mensaje extraído."
                if tipo == "texto"
                else f"Archivo recuperado: {nombre}",
                parent=self,
            )

        self._iniciar_trabajo(
            "Extrayendo contenido...", operacion, completado
        )

    def _guardar_archivo_extraido(self) -> None:
        if self._archivo_extraido is None or self._nombre_archivo_extraido is None:
            messagebox.showerror(
                _titulo_dialogo("No hay archivo"),
                "Primero extrae un archivo desde un portador.",
                parent=self,
            )
            return

        nombre = estego.sanitizar_nombre_archivo(self._nombre_archivo_extraido)
        ruta = filedialog.asksaveasfilename(
            title=_titulo_dialogo("Guardar archivo recuperado"),
            initialfile=nombre,
            filetypes=[("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        destino = Path(ruta)
        if destino.exists() and not messagebox.askyesno(
            _titulo_dialogo("Confirmar sobrescritura"),
            f"El archivo ya existe:\n{destino}\n\n¿Deseas sobrescribirlo?",
            parent=self,
        ):
            self._establecer_estado("Guardado cancelado; no se sobrescribió el archivo.")
            return

        datos = self._archivo_extraido

        def operacion():
            destino.write_bytes(datos)
            return destino

        def completado(ruta_guardada) -> None:
            self._establecer_estado(f"Archivo guardado en {ruta_guardada}.")
            messagebox.showinfo(
                _titulo_dialogo("Archivo guardado"),
                f"Se guardó el archivo en:\n{ruta_guardada}",
                parent=self,
            )

        self._iniciar_trabajo("Guardando archivo...", operacion, completado)

    def _calcular_capacidad(self) -> None:
        ruta_imagen = self.capacidad_png_var.get().strip()
        if not ruta_imagen:
            messagebox.showerror(
                _titulo_dialogo("Falta el portador"),
                "Selecciona un portador.",
                parent=self,
            )
            return

        def operacion():
            return estego.diagnosticar_capacidad(ruta_imagen)

        def completado(resultado) -> None:
            lineas = [
                "PORTADOR",
                f"  Formato: {resultado['formato']}",
                f"  Dimensiones/datos: {resultado['dimensiones']}",
                f"  Capacidad útil: {resultado['capacidad']:,} bytes",
                "",
                "CABECERA LSB",
                f"  Firma: {resultado['firma']}",
                f"  PLN1 (plano): {'Sí' if resultado['porta_pln1'] else 'No'}",
                f"  ENC1 (cifrado): {'Sí' if resultado['porta_enc1'] else 'No'}",
            ]
            if "pixeles" in resultado:
                lineas.insert(2, f"Total de píxeles: {resultado['pixeles']:,}")
            self.capacidad_resultado_var.set("\n".join(lineas))
            self._establecer_estado("Capacidad calculada.")

        self._iniciar_trabajo(
            "Calculando capacidad...", operacion, completado
        )

    def _iniciar_trabajo(self, mensaje, operacion, completado) -> None:
        if self._ocupado:
            self._establecer_estado("Espera a que termine la operación actual.")
            return

        self._ocupado = True
        for control in self._botones_accion:
            control.configure(state="disabled")
        self._establecer_estado(mensaje)

        def ejecutar() -> None:
            try:
                resultado = operacion()
            except Exception as error:
                self.after(0, self._finalizar_error, str(error))
            else:
                self.after(0, self._finalizar_trabajo, completado, resultado)

        threading.Thread(target=ejecutar, daemon=True).start()

    def _finalizar_trabajo(self, completado, resultado) -> None:
        self._liberar_controles()
        completado(resultado)

    def _finalizar_error(self, mensaje: str) -> None:
        self._liberar_controles()
        self._establecer_estado("La operación no pudo completarse.")
        messagebox.showerror(_titulo_dialogo("Error"), mensaje, parent=self)

    def _liberar_controles(self) -> None:
        self._ocupado = False
        for control in self._botones_accion:
            control.configure(state="normal")

    def _establecer_estado(self, mensaje: str) -> None:
        self.estado_var.set(mensaje)


if __name__ == "__main__":
    _configurar_app_user_model_id()
    EsteganografiaGUI().mainloop()
