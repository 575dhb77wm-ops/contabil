"""
DF-e Toolkit — interface estilo Apple (sidebar + cards).

Seções:
  • Empresas                       cadastro de CNPJs / certificados
  • NFe de Entrada (NSU)           documentos em que sua empresa é destinatária
  • NFe de Saída (NSU)             notas que a empresa EMITIU
  • CTe de Entrada (NSU)           conhecimentos de transporte
  • NFCe de Entrada (NSU)          notas fiscais de consumidor
  • Análise                        Excel × PDF

Roda: python app.py
"""
from __future__ import annotations

import os
import threading
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from core import (
    config,
    sefaz_chave,
    sefaz_cte_direto,
    sefaz_distribuicao,
    sefaz_es_portal,
    sefaz_nfe_nsu,
    sefaz_nfe_saida,
    sefaz_nfce_nsu,
)
from Analise import main as analise_main


ROOT = Path(__file__).parent.resolve()


# ============================================================
# TEMA (Apple-inspired)
# ============================================================

# ============================================================
# TEMA — modo escuro (Apple dark)
# ============================================================

BG_PAGE     = "#1c1c1e"   # canvas principal
BG_SIDEBAR  = "#1c1c1e"
BG_CARD     = "#2c2c2e"   # cards elevados
BG_INPUT    = "#1c1c1e"
BG_HOVER    = "#3a3a3c"   # cinza para hover
BG_SEL_GRAY = "#48484a"   # cinza para aba ativa (sem azul)
ACCENT_BLUE = "#0a84ff"   # azul Apple dark — detalhes da página principal
ACCENT_BLUE_DEEP = "#003a8c"  # azul mais escuro para CTAs e detalhes
ACCENT_BLUE_PRESS = "#002a66"  # estado de pressed (mais escuro ainda)
TXT_PRIMARY = "#f5f5f7"
TXT_MUTED   = "#98989d"
TXT_ON_BLUE = "#ffffff"
BORDER      = "#3a3a3c"
SEPARATOR   = "#38383a"

FONT_FAMILY = ("Segoe UI", 10)
FONT_FAMILY_DISPLAY = ("Segoe UI", 14, "bold")
FONT_FAMILY_TITLE = ("Segoe UI", 22, "bold")
FONT_FAMILY_SIDEBAR = ("Segoe UI", 10)
FONT_FAMILY_SIDEBAR_BOLD = ("Segoe UI", 10, "bold")
FONT_MONO = ("Consolas", 9)


def install_theme():
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure("TFrame", background=BG_PAGE)
    style.configure("Card.TFrame", background=BG_CARD, relief="flat", borderwidth=0)

    style.configure("TLabel", background=BG_PAGE, foreground=TXT_PRIMARY, font=FONT_FAMILY)
    style.configure("Muted.TLabel", background=BG_PAGE, foreground=TXT_MUTED, font=FONT_FAMILY)
    style.configure("Title.TLabel", background=BG_PAGE, foreground=TXT_PRIMARY, font=FONT_FAMILY_TITLE)
    style.configure("Display.TLabel", background=BG_PAGE, foreground=TXT_PRIMARY, font=FONT_FAMILY_DISPLAY)
    style.configure(
        "AppName.TLabel",
        background=BG_SIDEBAR,
        foreground=TXT_PRIMARY,
        font=("Segoe UI", 12, "bold"),
    )
    style.configure("CardTitle.TLabel", background=BG_CARD, foreground=TXT_PRIMARY, font=FONT_FAMILY_DISPLAY)
    style.configure("CardMuted.TLabel", background=BG_CARD, foreground=TXT_MUTED, font=FONT_FAMILY)
    style.configure(
        "DetailBlue.TLabel",
        background=BG_PAGE,
        foreground=ACCENT_BLUE_DEEP,
        font=FONT_FAMILY_SIDEBAR_BOLD,
    )
    style.configure(
        "CardDetailBlue.TLabel",
        background=BG_CARD,
        foreground=ACCENT_BLUE_DEEP,
        font=FONT_FAMILY_SIDEBAR_BOLD,
    )

    style.configure(
        "TButton",
        background=BG_INPUT, foreground=TXT_PRIMARY, font=FONT_FAMILY,
        padding=(16, 8), borderwidth=1, relief="flat", bordercolor=BORDER,
    )
    style.map(
        "TButton",
        background=[("active", BG_HOVER), ("pressed", BG_HOVER)],
        foreground=[("disabled", TXT_MUTED)],
    )
    style.configure(
        "Accent.TButton",
        background=ACCENT_BLUE_DEEP, foreground=TXT_ON_BLUE,
        font=(FONT_FAMILY[0], FONT_FAMILY[1], "bold"),
        padding=(20, 10), borderwidth=0, relief="flat",
    )
    style.map(
        "Accent.TButton",
        background=[("active", ACCENT_BLUE_PRESS), ("pressed", "#001a3d")],
    )
    style.configure(
        "Danger.TButton",
        background="#ff453a", foreground=TXT_ON_BLUE,
        font=(FONT_FAMILY[0], FONT_FAMILY[1], "bold"),
        padding=(20, 10), borderwidth=0, relief="flat",
    )
    style.map("Danger.TButton", background=[("active", "#d70015"), ("pressed", "#b8000f")])

    style.configure(
        "TEntry",
        fieldbackground=BG_INPUT, foreground=TXT_PRIMARY,
        borderwidth=1, relief="flat", padding=8, insertcolor=TXT_PRIMARY,
    )
    style.configure(
        "TCombobox",
        fieldbackground=BG_INPUT, background=BG_INPUT,
        foreground=TXT_PRIMARY, borderwidth=1, relief="flat",
        padding=8, arrowcolor=TXT_MUTED,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", BG_INPUT)],
        selectbackground=[("readonly", BG_INPUT)],
        selectforeground=[("readonly", TXT_PRIMARY)],
    )

    style.configure(
        "TCheckbutton", background=BG_CARD, foreground=TXT_PRIMARY,
        font=FONT_FAMILY, focuscolor=ACCENT_BLUE,
    )
    style.map("TCheckbutton", background=[("active", BG_CARD)])

    style.configure(
        "Treeview",
        background=BG_CARD, fieldbackground=BG_CARD,
        foreground=TXT_PRIMARY, borderwidth=0,
        rowheight=32, font=FONT_FAMILY,
    )
    style.configure(
        "Treeview.Heading",
        background=BG_PAGE, foreground=TXT_MUTED,
        font=(FONT_FAMILY[0], FONT_FAMILY[1], "bold"),
        padding=(8, 6), relief="flat", borderwidth=0,
    )
    style.map(
        "Treeview",
        background=[("selected", BG_SEL_GRAY)],
        foreground=[("selected", TXT_PRIMARY)],
    )

    style.configure("TSeparator", background=SEPARATOR)
    style.configure(
        "Vertical.TScrollbar",
        background=BG_PAGE, troughcolor=BG_PAGE,
        borderwidth=0, arrowcolor=TXT_MUTED,
    )


# ============================================================
# WIDGETS AUXILIARES
# ============================================================

class Card(ttk.Frame):
    def __init__(self, master, padding=20, com_tarja=True):
        super().__init__(master, style="Card.TFrame", padding=padding)
        # tarja azul escura no topo do card (detalhe)
        if com_tarja:
            tarja = tk.Frame(self, bg=ACCENT_BLUE_DEEP, height=3)
            # coloca tarja acima de tudo dentro do card
            tarja.pack(side=tk.TOP, fill=tk.X, pady=(0, 0))


class LogPanel(ttk.Frame):
    def __init__(self, master, height=18):
        super().__init__(master, style="Card.TFrame", padding=12)
        self.text = scrolledtext.ScrolledText(
            self, wrap=tk.WORD, font=FONT_MONO,
            bg=BG_INPUT, fg=TXT_PRIMARY,
            insertbackground=TXT_PRIMARY,
            relief="flat", borderwidth=0,
            height=height, padx=10, pady=10,
        )
        self.text.pack(fill=tk.BOTH, expand=True)
        self.text.configure(state=tk.DISABLED)

    def write(self, msg: str) -> None:
        self.text.configure(state=tk.NORMAL)
        self.text.insert(tk.END, msg + "\n")
        self.text.see(tk.END)
        self.text.configure(state=tk.DISABLED)


# ============================================================
# SIDEBAR
# ============================================================

class Sidebar(ttk.Frame):
    def __init__(self, master, app, items):
        super().__init__(master, style="TFrame", width=240)
        self.app = app
        self.items = items
        self.buttons: dict[str, tk.Button] = {}
        self.active: str | None = None

        header = ttk.Frame(self, style="TFrame", padding=(20, 28, 20, 20))
        header.pack(fill=tk.X)
        # Logo centralizado acima do nome (layout vertical)
        brand = ttk.Frame(header, style="TFrame")
        brand.pack(anchor=tk.CENTER)

        # Carrega o logo PNG maior para o header
        try:
            from PIL import Image, ImageTk
            logo_path = ROOT.parent / "assets" / "logo.png"
            if not logo_path.exists():
                logo_path = Path(__file__).parent / "assets" / "logo.png"
            img = Image.open(logo_path).convert("RGBA")
            # tamanho maior para o header centralizado
            img = img.resize((72, 72), Image.LANCZOS)
            self._logo_img = ImageTk.PhotoImage(img, master=self)
            tk.Label(
                brand, image=self._logo_img, bg=BG_SIDEBAR, bd=0,
            ).pack(anchor=tk.CENTER)
        except Exception as e:
            print(f"aviso: não foi possível carregar o logo ({e})")

        # Nome do app embaixo do logo, menor
        ttk.Label(
            brand, text="Facilite Contábil",
            style="AppName.TLabel",
        ).pack(anchor=tk.CENTER, pady=(10, 0))

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=16, pady=(0, 8))

        lista = ttk.Frame(self, style="TFrame")
        lista.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        for key, label, icon in items:
            btn = tk.Button(
                lista,
                text=f"  {icon}    {label}",
                anchor="w",
                font=FONT_FAMILY_SIDEBAR,
                bg=BG_SIDEBAR, fg=TXT_PRIMARY,
                activebackground=BG_HOVER, activeforeground=TXT_PRIMARY,
                relief="flat", bd=0, padx=14, pady=10,
                cursor="hand2",
                command=lambda k=key: app.navigate(k),
            )
            btn.pack(fill=tk.X, pady=1)
            self.buttons[key] = btn

        rodape = ttk.Frame(self, style="TFrame", padding=(20, 8))
        rodape.pack(fill=tk.X, side=tk.BOTTOM)
        ttk.Label(
            rodape, text="v1.0 · Python 3.14",
            style="Muted.TLabel",
            font=(FONT_FAMILY[0], 9),
        ).pack(anchor=tk.W)

    def set_active(self, key: str) -> None:
        if self.active == key:
            return
        for k, btn in self.buttons.items():
            if k == key:
                # aba ativa em cinza (espectro de cinza)
                btn.configure(
                    bg=BG_SEL_GRAY, fg=TXT_PRIMARY,
                    font=FONT_FAMILY_SIDEBAR_BOLD,
                )
            else:
                btn.configure(
                    bg=BG_SIDEBAR, fg=TXT_PRIMARY,
                    font=FONT_FAMILY_SIDEBAR,
                )
        self.active = key


# ============================================================
# CONTEÚDO PRINCIPAL
# ============================================================

class Content(ttk.Frame):
    """Container com scroll vertical que mostra a seção ativa.

    Usa Canvas + Scrollbar para permitir que seções com muito
    conteúdo (ex.: Leitor XML) sejam acessíveis em telas pequenas.
    """

    def __init__(self, master, app):
        super().__init__(master, style="TFrame")
        self.app = app
        self.sections: dict[str, ttk.Frame] = {}
        self.current: str | None = None

        # Canvas com scroll
        self.canvas = tk.Canvas(
            self, highlightthickness=0, bd=0,
            bg=BG_PAGE,
        )
        self.scrollbar = ttk.Scrollbar(
            self, orient=tk.VERTICAL, command=self.canvas.yview,
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Frame interno que recebe as seções
        self.inner = ttk.Frame(self.canvas, style="TFrame")
        self._window_id = self.canvas.create_window(
            (0, 0), window=self.inner, anchor=tk.NW,
        )

        # Atualiza a área de scroll quando o conteúdo muda
        self.inner.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        # Ajusta largura do inner à largura do canvas
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure(self._window_id, width=e.width),
        )

        # Scroll com mouse
        self.canvas.bind_all(
            "<MouseWheel>",
            lambda e: self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"),
        )
        # Scroll com teclado (Page Up/Down, Home, End)
        self.canvas.bind_all(
            "<Prior>", lambda e: self.canvas.yview_scroll(-1, "pages"),
        )
        self.canvas.bind_all(
            "<Next>",  lambda e: self.canvas.yview_scroll( 1, "pages"),
        )
        self.canvas.bind_all(
            "<Home>",  lambda e: self.canvas.yview_moveto(0),
        )
        self.canvas.bind_all(
            "<End>",   lambda e: self.canvas.yview_moveto(1),
        )

    def add(self, key: str, section: ttk.Frame) -> None:
        self.sections[key] = section

    def show(self, key: str) -> None:
        if key == self.current:
            return
        for k, sec in self.sections.items():
            sec.pack_forget()
        sec = self.sections[key]
        sec.pack(fill=tk.BOTH, expand=True, padx=32, pady=24, in_=self.inner)
        self.current = key
        # Reset scroll para o topo
        self.canvas.yview_moveto(0)


class SectionHeader(ttk.Frame):
    def __init__(self, master, titulo: str, subtitulo: str):
        super().__init__(master, style="TFrame")
        ttk.Label(self, text=titulo, style="Display.TLabel").pack(anchor=tk.W)
        # detalhe azul escuro abaixo do título
        barra = ttk.Frame(self, style="TFrame")
        barra.pack(anchor=tk.W, pady=(4, 0), fill=tk.X)
        # barrinha azul
        barra_azul = tk.Frame(barra, bg=ACCENT_BLUE_DEEP, width=48, height=3)
        barra_azul.pack(side=tk.LEFT, pady=(0, 6))
        ttk.Label(barra, text=subtitulo, style="Muted.TLabel").pack(
            anchor=tk.W, pady=(6, 0)
        )


# ============================================================
# EMPRESAS
# ============================================================

class SecEmpresas(ttk.Frame):
    COLUNAS = ("id", "nome", "cnpj", "uf", "amb", "tipos", "modelos", "cert")
    LARGURAS = (80, 180, 130, 50, 60, 200, 140, 260)

    def __init__(self, master, app):
        super().__init__(master, style="TFrame")
        self.app = app

        SectionHeader(
            self, "Empresas",
            "Cadastre cada CNPJ com seu certificado digital e tipos de serviço habilitados.",
        ).pack(fill=tk.X, pady=(0, 16))

        card = Card(self)
        card.pack(fill=tk.BOTH, expand=True)

        bar = ttk.Frame(card, style="Card.TFrame")
        bar.pack(fill=tk.X, pady=(0, 12))

        ttk.Button(bar, text="＋  Nova empresa", style="Accent.TButton",
                   command=self._nova).pack(side=tk.LEFT)
        ttk.Button(bar, text="Editar", command=self._editar).pack(side=tk.LEFT, padx=8)
        ttk.Button(bar, text="Excluir", command=self._excluir).pack(side=tk.LEFT)
        ttk.Button(bar, text="↻  Recarregar", command=self._carregar).pack(side=tk.RIGHT)

        cols = self.COLUNAS
        self.tree = ttk.Treeview(card, columns=cols, show="headings", height=14)
        for c, w in zip(cols, self.LARGURAS):
            self.tree.heading(c, text=c.upper())
            self.tree.column(c, width=w, anchor=tk.W)
        self.tree.pack(fill=tk.BOTH, expand=True)

        self._carregar()

    def _carregar(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        for e in self.app.empresas:
            self.tree.insert("", tk.END, values=(
                e.id, e.nome, e.cnpj, e.uf, e.ambiente,
                ", ".join(e.tipos) if e.tipos else "—",
                ", ".join(e.modelos) if e.modelos else "todos",
                e.certificado_pfx or "—",
            ))

    def _selecionada(self) -> config.Empresa | None:
        sel = self.tree.selection()
        if not sel:
            return None
        vals = self.tree.item(sel[0])["values"]
        return config.buscar_por_id(self.app.empresas, vals[0])

    def _nova(self):
        EditorEmpresa(self.app, None, on_close=self._carregar)

    def _editar(self):
        emp = self._selecionada()
        if not emp:
            messagebox.showinfo("Editar", "Selecione uma empresa na lista.")
            return
        EditorEmpresa(self.app, emp, on_close=self._carregar)

    def _excluir(self):
        emp = self._selecionada()
        if not emp:
            return
        if not messagebox.askyesno("Excluir empresa", f"Excluir {emp.nome!r}?"):
            return
        self.app.empresas = [e for e in self.app.empresas if e.id != emp.id]
        config.salvar(self.app.empresas)
        self._carregar()
        self.app._atualizar_secoes()


class EditorEmpresa(tk.Toplevel):
    def __init__(self, app, emp: config.Empresa | None, on_close):
        super().__init__(app)
        self.app = app
        self.on_close = on_close

        self.title("Editar empresa" if emp else "Nova empresa")
        self.geometry("780x780")
        self.configure(bg=BG_PAGE)
        self.minsize(640, 600)

        defaults = emp or config.Empresa(id="", nome="", cnpj="")

        # Layout em 3 linhas (grid): header / card (expande) / rodapé fixo
        # O rodapé precisa ficar sempre visível na base — usar grid evita
        # que o card (BOTH+expand) empurre Salvar/Cancelar pra fora da janela.
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        header = ttk.Frame(self, style="TFrame")
        header.grid(row=0, column=0, sticky=tk.EW)
        ttk.Label(
            header, text="Editar empresa" if emp else "Nova empresa",
            style="Title.TLabel", background=BG_PAGE,
        ).pack(anchor=tk.W, padx=32, pady=(24, 4))
        ttk.Label(
            header, text="Preencha os dados e clique em Salvar.",
            style="Muted.TLabel", background=BG_PAGE,
        ).pack(anchor=tk.W, padx=32, pady=(0, 16))

        card = Card(self)
        card.grid(row=1, column=0, sticky=tk.NSEW, padx=32, pady=(0, 16))

        self.var_id = tk.StringVar(value=defaults.id)
        self.var_nome = tk.StringVar(value=defaults.nome)
        self.var_cnpj = tk.StringVar(value=defaults.cnpj)
        self.var_uf = tk.StringVar(value=defaults.uf)
        self.var_amb = tk.StringVar(value=defaults.ambiente)
        self.var_pfx = tk.StringVar(value=defaults.certificado_pfx)
        self.var_senha = tk.StringVar(value=defaults.certificado_senha)
        self.var_pasta = tk.StringVar(value=defaults.pasta_xml)
        self.var_intervalo = tk.IntVar(value=defaults.intervalo or 30)
        self.tipos_sel = {t: tk.BooleanVar(value=t in defaults.tipos) for t in config.TIPOS_SERVICO}
        self.modelos_sel = {m: tk.BooleanVar(value=m in defaults.modelos) for m, _ in config.MODELOS_DOCUMENTO}

        form = ttk.Frame(card, style="Card.TFrame")
        form.pack(fill=tk.BOTH, expand=True)

        def linha(row, label, widget):
            ttk.Label(form, text=label, style="CardMuted.TLabel").grid(
                row=row, column=0, sticky=tk.W, padx=4, pady=8
            )
            widget.grid(row=row, column=1, columnspan=3, sticky=tk.EW, pady=8)

        linha(0, "Identificador", ttk.Entry(form, textvariable=self.var_id))
        linha(1, "Nome / razão social", ttk.Entry(form, textvariable=self.var_nome))
        linha(2, "CNPJ (só números)", ttk.Entry(form, textvariable=self.var_cnpj))

        ttk.Label(form, text="UF (código)", style="CardMuted.TLabel").grid(
            row=3, column=0, sticky=tk.W, padx=4, pady=8
        )
        uf_frame = ttk.Frame(form, style="Card.TFrame")
        uf_frame.grid(row=3, column=1, sticky=tk.W, pady=8)
        ttk.Entry(uf_frame, textvariable=self.var_uf, width=6).pack(side=tk.LEFT)
        ttk.Label(uf_frame, text="   Ambiente", style="CardMuted.TLabel").pack(side=tk.LEFT, padx=(24, 6))
        ttk.Combobox(
            uf_frame, textvariable=self.var_amb, width=4, state="readonly",
            values=("1", "2"),
        ).pack(side=tk.LEFT)

        ttk.Label(form, text="Certificado (.pfx)", style="CardMuted.TLabel").grid(
            row=4, column=0, sticky=tk.W, padx=4, pady=8
        )
        pfx_row = ttk.Frame(form, style="Card.TFrame")
        pfx_row.grid(row=4, column=1, columnspan=3, sticky=tk.EW, pady=8)
        ttk.Entry(pfx_row, textvariable=self.var_pfx).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(
            pfx_row, text="Procurar…", width=12,
            command=lambda: self.var_pfx.set(
                filedialog.askopenfilename(filetypes=[("Certificado PFX", "*.pfx")])
                or self.var_pfx.get()
            ),
        ).pack(side=tk.LEFT, padx=(8, 0))

        linha(5, "Senha do certificado", ttk.Entry(form, textvariable=self.var_senha, show="•"))

        ttk.Label(form, text="Pasta dos XMLs", style="CardMuted.TLabel").grid(
            row=6, column=0, sticky=tk.W, padx=4, pady=8
        )
        pasta_row = ttk.Frame(form, style="Card.TFrame")
        pasta_row.grid(row=6, column=1, columnspan=3, sticky=tk.EW, pady=8)
        ttk.Entry(pasta_row, textvariable=self.var_pasta).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(
            pasta_row, text="Procurar…", width=12,
            command=lambda: self.var_pasta.set(filedialog.askdirectory() or self.var_pasta.get()),
        ).pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(form, text="Intervalo entre consultas (s)", style="CardMuted.TLabel").grid(
            row=7, column=0, sticky=tk.W, padx=4, pady=8
        )
        ttk.Spinbox(form, from_=1, to=3600, textvariable=self.var_intervalo, width=8).grid(
            row=7, column=1, sticky=tk.W, pady=8
        )

        ttk.Separator(form, orient=tk.HORIZONTAL).grid(
            row=8, column=0, columnspan=4, sticky=tk.EW, pady=(12, 8)
        )
        ttk.Label(form, text="Tipos de serviço", style="CardMuted.TLabel").grid(
            row=9, column=0, sticky=tk.NW, padx=4, pady=8
        )
        rotulos_tipos = {
            "nfe_nsu": "NFe de Entrada (NSU)",
            "nfe_saida": "NFe de Saída (NSU)",
            "cte_nsu": "CTe de Entrada (NSU)",
            "nfce_nsu": "NFCe de Entrada (NSU)",
        }
        # 2 linhas para caber todas as opções
        tipos_box1 = ttk.Frame(form, style="Card.TFrame")
        tipos_box1.grid(row=9, column=1, columnspan=3, sticky=tk.W, pady=(8, 4))
        tipos_box2 = ttk.Frame(form, style="Card.TFrame")
        tipos_box2.grid(row=10, column=1, columnspan=3, sticky=tk.W, pady=(0, 4))

        # linha 1: NF-e (entrada + saída)
        for t in ("nfe_nsu", "nfe_saida"):
            ttk.Checkbutton(
                tipos_box1, text=rotulos_tipos[t], variable=self.tipos_sel[t],
            ).pack(side=tk.LEFT, padx=(0, 20))

        # linha 2: CTe + NFCe
        for t in ("cte_nsu", "nfce_nsu"):
            ttk.Checkbutton(
                tipos_box2, text=rotulos_tipos[t], variable=self.tipos_sel[t],
            ).pack(side=tk.LEFT, padx=(0, 20))

        # botões "marcar/desmarcar todos" — Tipos de serviço
        tipos_todos_box = ttk.Frame(form, style="Card.TFrame")
        tipos_todos_box.grid(row=11, column=1, columnspan=3, sticky=tk.E, pady=(0, 8))
        ttk.Button(
            tipos_todos_box, text="Marcar todos", width=14,
            command=lambda v=self.tipos_sel: [var.set(True) for var in v.values()],
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            tipos_todos_box, text="Desmarcar todos", width=14,
            command=lambda v=self.tipos_sel: [var.set(False) for var in v.values()],
        ).pack(side=tk.LEFT)

        ttk.Label(form, text="Modelos DF-e", style="CardMuted.TLabel").grid(
            row=12, column=0, sticky=tk.NW, padx=4, pady=8
        )
        modelos_box = ttk.Frame(form, style="Card.TFrame")
        modelos_box.grid(row=12, column=1, columnspan=3, sticky=tk.W, pady=8)
        for codigo, rotulo in config.MODELOS_DOCUMENTO:
            var = self.modelos_sel[codigo]
            ttk.Checkbutton(modelos_box, text=rotulo, variable=var).pack(
                side=tk.LEFT, padx=(0, 16)
            )

        # botões "marcar/desmarcar todos" — Modelos DF-e
        modelos_todos_box = ttk.Frame(form, style="Card.TFrame")
        modelos_todos_box.grid(row=13, column=1, columnspan=3, sticky=tk.E, pady=(0, 8))
        ttk.Button(
            modelos_todos_box, text="Marcar todos", width=14,
            command=lambda v=self.modelos_sel: [var.set(True) for var in v.values()],
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            modelos_todos_box, text="Desmarcar todos", width=14,
            command=lambda v=self.modelos_sel: [var.set(False) for var in v.values()],
        ).pack(side=tk.LEFT)

        ttk.Label(
            form, text="(vazio = baixa todos os modelos)",
            style="CardMuted.TLabel",
        ).grid(row=14, column=1, columnspan=3, sticky=tk.W, padx=4)

        form.grid_columnconfigure(1, weight=1)

        rodape = ttk.Frame(self, style="TFrame")
        rodape.grid(row=2, column=0, sticky=tk.EW, padx=32, pady=(0, 24))
        ttk.Button(rodape, text="Salvar", style="Accent.TButton",
                   command=self._salvar).pack(side=tk.RIGHT)
        ttk.Button(rodape, text="Cancelar", command=self.destroy).pack(side=tk.RIGHT, padx=8)

    def _salvar(self):
        if not self.var_id.get().strip() or not self.var_nome.get().strip() or not self.var_cnpj.get().strip():
            messagebox.showerror("Erro", "Identificador, nome e CNPJ são obrigatórios.")
            return
        nova = config.Empresa(
            id=self.var_id.get().strip(),
            nome=self.var_nome.get().strip(),
            cnpj=self.var_cnpj.get().strip(),
            uf=self.var_uf.get().strip() or "32",
            ambiente=self.var_amb.get().strip() or "1",
            certificado_pfx=self.var_pfx.get().strip(),
            certificado_senha=self.var_senha.get(),
            tipos=[t for t, v in self.tipos_sel.items() if v.get()],
            pasta_xml=self.var_pasta.get().strip() or "downloads",
            modelos=[m for m, v in self.modelos_sel.items() if v.get()],
            intervalo=int(self.var_intervalo.get() or 30),
        )
        self.app.empresas = [e for e in self.app.empresas if e.id != nova.id]
        self.app.empresas.append(nova)
        config.salvar(self.app.empresas)
        self.app._atualizar_secoes()
        self.on_close()
        self.destroy()


# ============================================================
# SEÇÕES DE DOWNLOAD
# ============================================================

class _AbaBuscaChaves(ttk.Frame):
    """Sub-aba: baixa DF-e por lista de chaves (44 dígitos) em arquivo .txt.

    Não consome o limite de distribuição — cada chave é consultada
    individualmente via consChNFe (NFe/NFCe) ou consChCTe (CTe).
    """

    def __init__(self, master, app, documento: str, dica_modelos: str):
        """documento: 'nfe' (modelos 55/65) ou 'cte' (modelo 57)."""
        super().__init__(master, style="TFrame")
        self.app = app
        self.documento = documento
        self.thread = None
        self.parar_flag = threading.Event()

        # ── Card: seleção de empresa ─────────────────────────────────
        card_emp = Card(self)
        card_emp.pack(fill=tk.X)

        linha = ttk.Frame(card_emp, style="Card.TFrame")
        linha.pack(fill=tk.X)
        ttk.Label(linha, text="Empresa", style="CardMuted.TLabel").pack(side=tk.LEFT)
        self.var_emp = tk.StringVar()
        self.cb = ttk.Combobox(
            linha, textvariable=self.var_emp, state="readonly", width=50,
        )
        self.cb.pack(side=tk.LEFT, padx=12, fill=tk.X, expand=True)

        # ── Card: arquivo .txt ───────────────────────────────────────
        card_arq = Card(self)
        card_arq.pack(fill=tk.X, pady=(16, 0))

        ttk.Label(
            card_arq,
            text=f"Lista de chaves (.txt) — {dica_modelos}",
            style="CardTitle.TLabel",
        ).pack(anchor=tk.W, pady=(0, 8))

        self.var_arquivo = tk.StringVar()
        linha2 = ttk.Frame(card_arq, style="Card.TFrame")
        linha2.pack(fill=tk.X)
        ttk.Entry(linha2, textvariable=self.var_arquivo).pack(
            side=tk.LEFT, fill=tk.X, expand=True,
        )
        ttk.Button(
            linha2, text="Procurar…", width=12,
            command=lambda: self.var_arquivo.set(
                filedialog.askopenfilename(filetypes=[
                    ("Arquivos de chaves", "*.txt *.csv *.xlsx *.xls *.json"),
                    ("Texto", "*.txt"),
                    ("CSV", "*.csv"),
                    ("Excel", "*.xlsx *.xls *.xlsm"),
                    ("JSON", "*.json"),
                    ("Todos", "*.*"),
                ])
                or self.var_arquivo.get()
            ),
        ).pack(side=tk.LEFT, padx=(8, 0))

        # paralelismo + botões
        linha3 = ttk.Frame(card_arq, style="Card.TFrame")
        linha3.pack(fill=tk.X, pady=(12, 0))
        ttk.Label(linha3, text="Paralelo (threads)", style="CardMuted.TLabel").pack(side=tk.LEFT)
        self.var_paralelo = tk.IntVar(value=3)
        ttk.Spinbox(
            linha3, from_=1, to=8, textvariable=self.var_paralelo, width=4,
        ).pack(side=tk.LEFT, padx=8)

        self.bt_iniciar = ttk.Button(
            linha3, text="▶  Iniciar", style="Accent.TButton",
            command=self._iniciar,
        )
        self.bt_iniciar.pack(side=tk.LEFT, padx=(16, 0))
        self.bt_parar = ttk.Button(
            linha3, text="■  Parar", style="Danger.TButton",
            command=self._parar, state=tk.DISABLED,
        )
        self.bt_parar.pack(side=tk.LEFT, padx=8)

        self.status_var = tk.StringVar(value="Pronto")
        ttk.Label(
            linha3, textvariable=self.status_var, style="CardMuted.TLabel",
        ).pack(side=tk.LEFT, padx=12)

        # ── Card: ajuda ──────────────────────────────────────────────
        ttk.Label(
            card_arq,
            text=("Formatos aceitos: .txt (uma chave por linha), .csv "
                  "(qualquer coluna, auto-detecta delimitador), .xlsx/.xls "
                  "(varre todas as células) e .json. "
                  "A chave pode vir com pontos/traços/espaços — extraímos só "
                  "os 44 dígitos. Arquivos XML já existentes na pasta de "
                  "destino são pulados."),
            style="CardMuted.TLabel", wraplength=720, justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(12, 0))

        # ── Log ──────────────────────────────────────────────────────
        log_card = Card(self, padding=16)
        log_card.pack(fill=tk.BOTH, expand=True, pady=(16, 0))
        ttk.Label(log_card, text="Log", style="CardTitle.TLabel").pack(
            anchor=tk.W, pady=(0, 8),
        )
        self.log = LogPanel(log_card, height=16)
        self.log.pack(fill=tk.BOTH, expand=True)

    def empresas_validas(self) -> list[config.Empresa]:
        # Mesma regra da seção de download correspondente
        # (todas usam o tipo de "distribuição" no cadastro)
        return [e for e in self.app.empresas if e.tipos]

    def atualizar(self):
        vals = [f"{e.id} — {e.nome}" for e in self.empresas_validas()]
        self.cb["values"] = vals
        if vals and not self.var_emp.get():
            self.cb.current(0)

    def _empresa(self) -> config.Empresa | None:
        emp_id = self.var_emp.get().split(" — ")[0] if self.var_emp.get() else ""
        return config.buscar_por_id(self.app.empresas, emp_id)

    def log_fn(self):
        log = self.log
        def write(msg):
            self.after(0, lambda: log.write(msg))
        return write

    def _iniciar(self):
        emp = self._empresa()
        if not emp:
            messagebox.showerror("Erro", "Selecione uma empresa válida.")
            return
        arq = self.var_arquivo.get().strip()
        if not arq:
            messagebox.showerror("Erro", "Selecione o arquivo .txt com as chaves.")
            return
        path = Path(arq)
        if not path.exists():
            messagebox.showerror("Erro", f"Arquivo não encontrado:\n{path}")
            return
        if self.thread and self.thread.is_alive():
            return
        self.parar_flag.clear()
        self.bt_iniciar.configure(state=tk.DISABLED)
        self.bt_parar.configure(state=tk.NORMAL)
        self.status_var.set("Rodando…")
        self.thread = threading.Thread(
            target=self._worker, args=(emp, path), daemon=True,
        )
        self.thread.start()

    def _parar(self):
        self.parar_flag.set()
        self.status_var.set("Parando…")

    def _worker(self, emp, path: Path):
        saida_ne = Path(emp.pasta_xml) / "chaves_nao_encontradas.txt"
        try:
            sefaz_chave.baixar_por_chaves(
                emp, path,
                log=self.log_fn(),
                parar=self.parar_flag.is_set,
                documento=self.documento,
                max_paralelo=int(self.var_paralelo.get() or 3),
                saida_nao_encontradas=saida_ne,
            )
            self.after(0, lambda: self.status_var.set("Concluído"))
        except Exception as e:
            self.log.write(f"ERRO: {e}")
            self.after(0, lambda: self.status_var.set(f"Erro: {e}"))
        finally:
            self.after(0, lambda: self.bt_iniciar.configure(state=tk.NORMAL))
            self.after(0, lambda: self.bt_parar.configure(state=tk.DISABLED))


class SecDownloadBase(ttk.Frame):
    """Seção de download com 2 abas: Distribuição (NSU) e Busca por Chaves (.txt)."""
    TITULO = "Serviço"
    SUBTITULO = ""
    TIPO = "nfe_nsu"
    DOCUMENTO_CHAVE = "nfe"   # "nfe" ou "cte" — para a aba de chaves
    DICA_MODELOS = "modelos 55 (NFe) e 65 (NFCe)"

    def __init__(self, master, app):
        super().__init__(master, style="TFrame")
        self.app = app
        self.thread = None
        self.parar_flag = threading.Event()

        SectionHeader(self, self.TITULO, self.SUBTITULO).pack(fill=tk.X, pady=(0, 16))

        # Notebook com 2 abas
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # ── Aba 1: Distribuição (NSU) ─────────────────────────────────
        self.tab_nsu = ttk.Frame(self.notebook, style="TFrame")
        self.notebook.add(self.tab_nsu, text="Distribuição (NSU)")

        card = Card(self.tab_nsu)
        card.pack(fill=tk.X)

        linha1 = ttk.Frame(card, style="Card.TFrame")
        linha1.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(linha1, text="Empresa", style="CardMuted.TLabel").pack(side=tk.LEFT)
        self.var_emp = tk.StringVar()
        self.cb = ttk.Combobox(
            linha1, textvariable=self.var_emp, state="readonly", width=50,
        )
        self.cb.pack(side=tk.LEFT, padx=12, fill=tk.X, expand=True)

        linha2 = ttk.Frame(card, style="Card.TFrame")
        linha2.pack(fill=tk.X)
        self.bt_iniciar = ttk.Button(
            linha2, text="▶  Iniciar consulta", style="Accent.TButton",
            command=self._iniciar,
        )
        self.bt_iniciar.pack(side=tk.LEFT)
        self.bt_parar = ttk.Button(
            linha2, text="■  Parar", style="Danger.TButton",
            command=self._parar, state=tk.DISABLED,
        )
        self.bt_parar.pack(side=tk.LEFT, padx=12)

        self.status_var = tk.StringVar(value="Pronto para iniciar")
        ttk.Label(
            linha2, textvariable=self.status_var, style="CardMuted.TLabel",
        ).pack(side=tk.LEFT, padx=12)

        # Aviso sobre 656 e alternativa por chave
        ttk.Label(
            card,
            text=("⚠  A consulta por NSU pode retornar cStat 656 (consumo "
                  "indevido) quando o certificado excede o limite diário. "
                  "Para evitar esse problema, use a aba 'Busca por Chaves "
                  "(.txt)' ao lado — esse modo consulta chave por chave e "
                  "não consome o limite de distribuição."),
            style="CardMuted.TLabel", wraplength=720, justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(12, 0))

        # ── Painel de modo de NSU ──────────────────────────────────────
        modo_card_inner = ttk.Frame(card, style="Card.TFrame")
        modo_card_inner.pack(fill=tk.X, pady=(14, 0))

        ttk.Label(
            modo_card_inner,
            text="Ponto de partida da consulta",
            style="CardTitle.TLabel",
        ).pack(anchor=tk.W)

        self.var_modo = tk.StringVar(value="continuo")
        modos_box = ttk.Frame(modo_card_inner, style="Card.TFrame")
        modos_box.pack(fill=tk.X, pady=(8, 4))

        # Modo contínuo (recomendado)
        ttk.Radiobutton(
            modos_box,
            text="Modo contínuo  —  usa o NSU salvo em disco (recomendado)",
            variable=self.var_modo, value="continuo",
        ).pack(anchor=tk.W)

        # Modo histórico (NSU 0)
        ttk.Radiobutton(
            modos_box,
            text="Modo histórico  —  começa do NSU 0 e percorre todo o histórico",
            variable=self.var_modo, value="historico",
        ).pack(anchor=tk.W)

        # Modo manual (NSU digitado)
        manual_box = ttk.Frame(modos_box, style="Card.TFrame")
        manual_box.pack(fill=tk.X, anchor=tk.W)
        ttk.Radiobutton(
            manual_box,
            text="Começar do NSU manual  —  ",
            variable=self.var_modo, value="manual",
        ).pack(side=tk.LEFT)
        self.var_nsu_manual = tk.StringVar(value="000000000000000")
        ttk.Entry(
            manual_box, textvariable=self.var_nsu_manual, width=18,
            font=FONT_MONO,
        ).pack(side=tk.LEFT)
        ttk.Label(
            manual_box,
            text="   (15 dígitos)",
            style="CardMuted.TLabel",
        ).pack(side=tk.LEFT)

        # Modo por período (data início × data fim)
        periodo_box = ttk.Frame(modos_box, style="Card.TFrame")
        periodo_box.pack(fill=tk.X, anchor=tk.W)
        ttk.Radiobutton(
            periodo_box,
            text="Por período  —  ",
            variable=self.var_modo, value="periodo",
        ).pack(side=tk.LEFT)
        ttk.Label(periodo_box, text="de ", style="CardMuted.TLabel").pack(side=tk.LEFT)
        self.var_data_inicio = tk.StringVar(value="01/01/2026")
        ttk.Entry(
            periodo_box, textvariable=self.var_data_inicio, width=10,
            font=FONT_MONO,
        ).pack(side=tk.LEFT)
        ttk.Label(periodo_box, text="  até  ", style="CardMuted.TLabel").pack(side=tk.LEFT)
        self.var_data_fim = tk.StringVar(value="31/01/2026")
        ttk.Entry(
            periodo_box, textvariable=self.var_data_fim, width=10,
            font=FONT_MONO,
        ).pack(side=tk.LEFT)
        ttk.Label(
            periodo_box, text="  (dd/mm/aaaa — máx 1 mês)",
            style="CardMuted.TLabel",
        ).pack(side=tk.LEFT)

        # Aviso
        ttk.Label(
            modo_card_inner,
            text="Modos 'histórico', 'manual' e 'por período' NÃO sobrescrevem o "
                 "NSU salvo em disco — você pode voltar depois para o modo "
                 "contínuo sem perder o cursor.",
            style="CardMuted.TLabel",
            wraplength=720, justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(4, 0))

        log_card = Card(self.tab_nsu, padding=16)
        log_card.pack(fill=tk.BOTH, expand=True, pady=(16, 0))
        ttk.Label(
            log_card, text="Log de execução", style="CardTitle.TLabel",
        ).pack(anchor=tk.W, pady=(0, 8))
        self.log = LogPanel(log_card, height=16)
        self.log.pack(fill=tk.BOTH, expand=True)

        # ── Aba 2: Busca por Chaves (.txt) ─────────────────────────────
        self.tab_chaves = _AbaBuscaChaves(
            self.notebook, app,
            documento=self.DOCUMENTO_CHAVE,
            dica_modelos=self.DICA_MODELOS,
        )
        self.notebook.add(self.tab_chaves, text="Busca por Chaves (.txt)")

    def empresas_validas(self) -> list[config.Empresa]:
        return [e for e in self.app.empresas if self.TIPO in e.tipos]

    def atualizar(self):
        vals = [f"{e.id} — {e.nome}" for e in self.empresas_validas()]
        self.cb["values"] = vals
        if vals and not self.var_emp.get():
            self.cb.current(0)
        # Reaplica o filtro também na aba de chaves
        self.tab_chaves.atualizar()

    def _empresa(self) -> config.Empresa | None:
        emp_id = self.var_emp.get().split(" — ")[0] if self.var_emp.get() else ""
        return config.buscar_por_id(self.app.empresas, emp_id)

    def _resolver_nsu_inicial(self, arquivo_nsu: Path) -> tuple[str, bool]:
        """Decide o NSU de partida baseado no painel de modo.

        Returns (nsu_inicial, sobrescrever_arquivo):
          - modo 'continuo' → lê o NSU salvo em disco, sobrescreve quando avançar
          - modo 'historico' → começa do '000000000000000', NÃO sobrescreve
          - modo 'manual'   → usa o valor digitado, valida 15 dígitos,
                              NÃO sobrescreve
          - modo 'periodo'  → idem 'manual' (NSU inicial = NSU salvo em disco);
                              o filtro por data é feito dentro do loop_periodo.
                              NÃO sobrescreve.

        Quando o modo é 'periodo', o NSU inicial vem do disco (e não sobrescreve)
        — o ponto de entrada é onde a busca parou da última vez.
        """
        modo = getattr(self, "var_modo", None)
        modo = modo.get() if modo else "continuo"

        if modo == "historico":
            return "000000000000000", False

        if modo == "manual":
            txt = getattr(self, "var_nsu_manual", None)
            txt = txt.get().strip() if txt else ""
            if txt.isdigit() and 1 <= len(txt) <= 15:
                nsu = txt.zfill(15)
                self.log_fn()(f"[modo] NSU manual: {nsu} (cursor em disco preservado)")
                return nsu, False
            self.log_fn()(
                f"[modo] NSU manual inválido ({txt!r}); usando NSU do disco."
            )

        if modo == "periodo":
            # NSU inicial vem do disco (continua de onde parou),
            # ou começa de 0 se for a primeira vez E o usuário confirmou.
            nsu = arquivo_nsu.read_text().strip() if arquivo_nsu.exists() else "000000000000000"
            return nsu, False

        # padrão: contínuo (lê do disco e atualiza conforme avança)
        nsu = arquivo_nsu.read_text().strip() if arquivo_nsu.exists() else "000000000000000"
        return nsu, True

    def _iniciar(self):
        emp = self._empresa()
        if not emp:
            messagebox.showerror("Erro", "Selecione uma empresa válida.")
            return
        if self.thread and self.thread.is_alive():
            return
        self.parar_flag.clear()
        self.bt_iniciar.configure(state=tk.DISABLED)
        self.bt_parar.configure(state=tk.NORMAL)
        self.status_var.set("Rodando…")
        self.thread = threading.Thread(target=self._worker, args=(emp,), daemon=True)
        self.thread.start()

    def _parar(self):
        self.parar_flag.set()
        self.status_var.set("Parando…")

    def _worker(self, emp):
        try:
            self._executar(emp)
            self.after(0, lambda: self.status_var.set("Concluído"))
        except Exception as e:
            self.log.write(f"ERRO: {e}")
            self.after(0, lambda: self.status_var.set(f"Erro: {e}"))
        finally:
            self.after(0, lambda: self.bt_iniciar.configure(state=tk.NORMAL))
            self.after(0, lambda: self.bt_parar.configure(state=tk.DISABLED))

    def _executar(self, emp):
        raise NotImplementedError

    def _parsear_datas_periodo(self) -> tuple[str, str] | None:
        """Parseia os campos dd/mm/aaaa do painel. Returns ('YYYY-MM-DD','YYYY-MM-DD')
        ou None se inválido. Limite de 1 mês por pesquisa é checado aqui."""
        from tkinter import messagebox

        txt_di = self.var_data_inicio.get().strip()
        txt_df = self.var_data_fim.get().strip()

        try:
            d, m, a = txt_di.split("/")
            di = date(int(a), int(m), int(d))
        except Exception:
            messagebox.showerror(
                "Data inválida",
                f"Data de início inválida: {txt_di!r}\nUse o formato dd/mm/aaaa.",
            )
            return None

        try:
            d, m, a = txt_df.split("/")
            df = date(int(a), int(m), int(d))
        except Exception:
            messagebox.showerror(
                "Data inválida",
                f"Data de fim inválida: {txt_df!r}\nUse o formato dd/mm/aaaa.",
            )
            return None

        if di > df:
            messagebox.showerror(
                "Período inválido",
                f"A data de início ({txt_di}) é depois da data de fim ({txt_df}).",
            )
            return None

        # Limite de 1 mês para evitar cStat 656
        if (df - di).days > 31:
            messagebox.showerror(
                "Período muito longo",
                "O intervalo máximo por pesquisa é de 31 dias (1 mês), "
                "para evitar bloqueio por consumo indevido (cStat 656).",
            )
            return None

        return di.isoformat(), df.isoformat()

    def log_fn(self):
        log = self.log

        def write(msg):
            self.after(0, lambda: log.write(msg))

        return write


class SecNFeDistribuicao(SecDownloadBase):
    TITULO = "NFe de Entrada — Distribuição"
    SUBTITULO = (
        "Busca documentos na SEFAZ direto pelo certificado. "
        "Use a aba 'Busca por Chaves (.txt)' para evitar o erro de consumo "
        "indevido (cStat 656) — esse modo consulta chave por chave."
    )
    TIPO = "nfe_nsu"
    DOCUMENTO_CHAVE = "nfe"
    DICA_MODELOS = "modelos 55 (NFe) e 65 (NFCe) de entrada"

    def _executar(self, emp):
        arquivo_nsu = Path(emp.pasta_xml) / "ultimo_nsu.txt"
        arquivo_nsu.parent.mkdir(parents=True, exist_ok=True)

        if self.var_modo.get() == "periodo":
            datas = self._parsear_datas_periodo()
            if not datas:
                return
            di, df = datas
            sefaz_distribuicao.loop_distribuicao_periodo(
                emp, arquivo_nsu, di, df,
                log=self.log_fn(), parar=self.parar_flag.is_set,
            )
            return

        nsu, salvar = self._resolver_nsu_inicial(arquivo_nsu)
        sefaz_distribuicao.loop_distribuicao(
            emp, arquivo_nsu, log=self.log_fn(), parar=self.parar_flag.is_set,
            nsu_inicial=nsu, salvar_nsu=salvar,
        )


class SecNFeSaida(SecDownloadBase):
    TITULO = "NFe de Saída — Distribuição"
    SUBTITULO = (
        "Notas fiscais que esta empresa EMITIU. Use a aba 'Busca por Chaves "
        "(.txt)' para evitar o cStat 656."
    )
    TIPO = "nfe_saida"
    DOCUMENTO_CHAVE = "nfe"
    DICA_MODELOS = "modelos 55 (NFe) emitidas pela empresa"

    def _executar(self, emp):
        arquivo_nsu = Path(emp.pasta_xml) / "ultimo_nsu_nfe_emitente.txt"
        arquivo_nsu.parent.mkdir(parents=True, exist_ok=True)

        if self.var_modo.get() == "periodo":
            datas = self._parsear_datas_periodo()
            if not datas:
                return
            di, df = datas
            # NFe Saída reusa loop_periodo de NFe (não tem dhEmi próprio? sim, tem.)
            sefaz_nfe_nsu.loop_periodo(
                emp, arquivo_nsu, di, df,
                log=self.log_fn(), parar=self.parar_flag.is_set,
            )
            return

        nsu, salvar = self._resolver_nsu_inicial(arquivo_nsu)
        sefaz_nfe_saida.loop_nsu(
            emp, arquivo_nsu, log=self.log_fn(), parar=self.parar_flag.is_set,
            nsu_inicial=nsu, salvar_nsu=salvar,
        )


class SecCTeDistribuicao(SecDownloadBase):
    TITULO = "CTe de Entrada — Distribuição (NSU)"
    SUBTITULO = (
        "Conhecimentos de transporte. A aba 'Busca por Chaves (.txt)' usa "
        "consChCTe e evita o cStat 656."
    )
    TIPO = "cte_nsu"
    DOCUMENTO_CHAVE = "cte"
    DICA_MODELOS = "modelo 57 (CTe)"

    def _executar(self, emp):
        arquivo_nsu = Path(emp.pasta_xml) / "ultimo_nsu_cte.txt"
        arquivo_nsu.parent.mkdir(parents=True, exist_ok=True)

        if self.var_modo.get() == "periodo":
            datas = self._parsear_datas_periodo()
            if not datas:
                return
            di, df = datas
            sefaz_cte_direto.loop_periodo_cte(
                emp, arquivo_nsu, di, df,
                log=self.log_fn(), parar=self.parar_flag.is_set,
            )
            return

        nsu, salvar = self._resolver_nsu_inicial(arquivo_nsu)
        sefaz_cte_direto.loop_nsu(
            emp, arquivo_nsu,
            log=self.log_fn(), parar=self.parar_flag.is_set,
            nsu_inicial=nsu, salvar_nsu=salvar,
        )


class SecNFCeDistribuicao(SecDownloadBase):
    TITULO = "NFCe de Entrada — Distribuição (NSU)"
    SUBTITULO = (
        "Notas de consumidor. A aba 'Busca por Chaves (.txt)' consulta cada "
        "chave individualmente e evita o cStat 656."
    )
    TIPO = "nfce_nsu"
    DOCUMENTO_CHAVE = "nfe"
    DICA_MODELOS = "modelo 65 (NFCe)"

    def _executar(self, emp):
        arquivo_nsu = Path(emp.pasta_xml) / "ultimo_nsu_nfce.txt"
        arquivo_nsu.parent.mkdir(parents=True, exist_ok=True)

        if self.var_modo.get() == "periodo":
            datas = self._parsear_datas_periodo()
            if not datas:
                return
            di, df = datas
            sefaz_nfce_nsu.loop_nfce_periodo(
                emp, arquivo_nsu, di, df,
                log=self.log_fn(), parar=self.parar_flag.is_set,
            )
            return

        nsu, salvar = self._resolver_nsu_inicial(arquivo_nsu)
        sefaz_nfce_nsu.loop_nsu(
            emp, arquivo_nsu,
            log=self.log_fn(), parar=self.parar_flag.is_set,
            nsu_inicial=nsu, salvar_nsu=salvar,
        )


# ============================================================
# ANÁLISE
# ============================================================

class SecAnalise(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, style="TFrame")
        self.app = app

        SectionHeader(
            self, "Análise de divergências",
            "Compara valores de NFC-e entre a planilha Excel e o relatório PDF.",
        ).pack(fill=tk.X, pady=(0, 16))

        card = Card(self)
        card.pack(fill=tk.X)

        self.var_excel = tk.StringVar(value=str(ROOT / "Analise" / "arquivos" / "dados.xlsx"))
        self.var_pdf = tk.StringVar(value=str(ROOT / "Analise" / "arquivos" / "documento.pdf"))

        form = ttk.Frame(card, style="Card.TFrame")
        form.pack(fill=tk.X)
        form.grid_columnconfigure(1, weight=1)

        ttk.Label(form, text="Planilha Excel", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky=tk.W, padx=4, pady=10
        )
        ttk.Entry(form, textvariable=self.var_excel).grid(
            row=0, column=1, sticky=tk.EW, padx=8, pady=10
        )
        ttk.Button(form, text="Procurar…", width=12, command=lambda: self.var_excel.set(
            filedialog.askopenfilename(filetypes=[("Excel", "*.xlsx *.xls")])
            or self.var_excel.get()
        )).grid(row=0, column=2, pady=10)

        ttk.Label(form, text="Relatório PDF", style="CardMuted.TLabel").grid(
            row=1, column=0, sticky=tk.W, padx=4, pady=10
        )
        ttk.Entry(form, textvariable=self.var_pdf).grid(
            row=1, column=1, sticky=tk.EW, padx=8, pady=10
        )
        ttk.Button(form, text="Procurar…", width=12, command=lambda: self.var_pdf.set(
            filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")]) or self.var_pdf.get()
        )).grid(row=1, column=2, pady=10)

        btns = ttk.Frame(card, style="Card.TFrame")
        btns.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(
            btns, text="▶  Executar análise", style="Accent.TButton",
            command=self._executar,
        ).pack(side=tk.LEFT)

        log_card = Card(self, padding=16)
        log_card.pack(fill=tk.BOTH, expand=True, pady=(16, 0))
        ttk.Label(log_card, text="Relatório", style="CardTitle.TLabel").pack(
            anchor=tk.W, pady=(0, 8)
        )
        self.log = LogPanel(log_card, height=16)
        self.log.pack(fill=tk.BOTH, expand=True)

    def _executar(self):
        excel = Path(self.var_excel.get())
        pdf = Path(self.var_pdf.get())
        if not excel.exists() or not pdf.exists():
            messagebox.showerror("Erro", "Selecione arquivos válidos.")
            return

        def worker():
            try:
                from Analise.main import executar as executar_analise
                saida = executar_analise(str(excel), str(pdf))
                self.log.write(saida)
                self.log.write("✓ análise concluída.")
            except Exception as e:
                self.log.write(f"ERRO: {e}")

        threading.Thread(target=worker, daemon=True).start()


# ============================================================
# Leitor de XML
# ============================================================

class SecLeitorXML(ttk.Frame):
    """Card dentro de Análise: lê um XML ou pasta e mostra os dados extraídos."""

    COLUNAS = (
        ("tipo",         "Tipo",      60),
        ("numero",       "Número",    70),
        ("serie",        "Série",     50),
        ("data",         "Data",      90),
        ("emitente_nome","Emitente",  180),
        ("emitente_doc", "CNPJ/CPF",  130),
        ("dest_nome",    "Destinatário", 160),
        ("dest_doc",     "Doc. Dest.", 130),
        ("valor_total",  "Valor",     100),
        ("itens",        "Itens",     50),
    )

    def __init__(self, master, app):
        super().__init__(master, style="TFrame")
        self.app = app
        self.arquivos: list[Path] = []

        SectionHeader(
            self, "Leitor de XML",
            "Lê um XML (NFe, NFCe ou CTe) ou uma pasta inteira e mostra os "
            "dados essenciais da nota: emitente, destinatário, valor, série e número.",
        ).pack(fill=tk.X, pady=(0, 16))

        # ── Card: seleção de origem ────────────────────────────────────────
        card = Card(self)
        card.pack(fill=tk.X)

        self.var_xml   = tk.StringVar(value=str(ROOT / "downloads"))
        self.var_pasta = tk.StringVar(value=str(ROOT / "downloads"))

        form = ttk.Frame(card, style="Card.TFrame")
        form.pack(fill=tk.X)
        form.grid_columnconfigure(1, weight=1)

        ttk.Label(form, text="Arquivo XML", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky=tk.W, padx=4, pady=10
        )
        ttk.Entry(form, textvariable=self.var_xml).grid(
            row=0, column=1, sticky=tk.EW, padx=8, pady=10
        )
        ttk.Button(form, text="Procurar…", width=12, command=lambda: self.var_xml.set(
            filedialog.askopenfilename(filetypes=[("XML fiscal", "*.xml")])
            or self.var_xml.get()
        )).grid(row=0, column=2, pady=10)
        ttk.Button(
            form, text="Ler XML", width=10, style="Accent.TButton",
            command=self._ler_arquivo,
        ).grid(row=0, column=3, padx=(8, 0), pady=10)

        ttk.Label(form, text="Pasta", style="CardMuted.TLabel").grid(
            row=1, column=0, sticky=tk.W, padx=4, pady=10
        )
        ttk.Entry(form, textvariable=self.var_pasta).grid(
            row=1, column=1, sticky=tk.EW, padx=8, pady=10
        )
        ttk.Button(form, text="Procurar…", width=12, command=lambda: self.var_pasta.set(
            filedialog.askdirectory(initialdir=self.var_pasta.get())
            or self.var_pasta.get()
        )).grid(row=1, column=2, pady=10)
        ttk.Button(
            form, text="Ler pasta", width=10, style="Accent.TButton",
            command=self._ler_pasta,
        ).grid(row=1, column=3, padx=(8, 0), pady=10)

        ttk.Button(
            card, text="✕  Limpar tabela", style="Secondary.TButton",
            command=self._limpar,
        ).pack(anchor=tk.E, pady=(8, 0))

        # ── Card: tabela de resultados ────────────────────────────────────
        tbl_card = Card(self, padding=16)
        tbl_card.pack(fill=tk.BOTH, expand=True, pady=(16, 0))

        header_row = ttk.Frame(tbl_card, style="Card.TFrame")
        header_row.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(
            header_row, text="Documentos fiscais lidos", style="CardTitle.TLabel",
        ).pack(side=tk.LEFT)
        self.lbl_resumo = ttk.Label(header_row, text="", style="CardMuted.TLabel")
        self.lbl_resumo.pack(side=tk.RIGHT)

        cols_id = [c[0] for c in self.COLUNAS]
        self.tree = ttk.Treeview(
            tbl_card, columns=cols_id, show="headings", height=12,
        )
        for cid, titulo, largura in self.COLUNAS:
            self.tree.heading(cid, text=titulo)
            anchor = tk.W
            if cid in ("valor_total", "itens", "numero", "serie"):
                anchor = tk.E
            self.tree.column(cid, width=largura, anchor=anchor, stretch=False)

        vsb = ttk.Scrollbar(tbl_card, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        # Estilo visual das linhas (zebra + tag para erro)
        self.tree.tag_configure("odd", background="#1f1f25")
        self.tree.tag_configure("erro", background="#3a1f23", foreground="#f0a0a0")

    def _adicionar(self, dados: dict) -> None:
        iid = str(len(self.tree.get_children("")) + 1)
        valores = tuple(dados.get(c[0], "") for c in self.COLUNAS)
        tag = ()
        if dados.get("tipo") == "ERRO":
            tag = ("erro",)
        elif int(iid) % 2 == 0:
            tag = ("odd",)
        self.tree.insert("", tk.END, iid=iid, values=valores, tags=tag)

    def _atualizar_resumo(self) -> None:
        n = len(self.tree.get_children(""))
        self.lbl_resumo.configure(text=f"{n} documento(s) listado(s)")

    def _limpar(self) -> None:
        for iid in self.tree.get_children(""):
            self.tree.delete(iid)
        self._atualizar_resumo()

    def _ler_arquivo(self) -> None:
        caminho = Path(self.var_xml.get())
        if not caminho.exists() or caminho.suffix.lower() != ".xml":
            messagebox.showerror("Erro", "Selecione um arquivo .xml válido.")
            return
        from core.ler_xml import ler_xml
        dados = ler_xml(caminho)
        self._adicionar(dados)
        self._atualizar_resumo()

    def _ler_pasta(self) -> None:
        caminho = Path(self.var_pasta.get())
        if not caminho.is_dir():
            messagebox.showerror("Erro", "Selecione uma pasta válida.")
            return
        from core.ler_xml import ler_pasta, resumo
        resultados = ler_pasta(caminho)
        for dados in resultados:
            self._adicionar(dados)
        self._atualizar_resumo()
        messagebox.showinfo("Leitor de XML", resumo(resultados))


# ============================================================
# Portal SEFAZ-ES (AGV) — automação via Selenium
# ============================================================

class SecPortalES(ttk.Frame):
    """Seção: automatiza a busca no portal Agência Virtual da SEFAZ-ES.

    Substitui a consulta NSU (que dá cStat 656) por uma busca via web que
    retorna uma tabela com as chaves de acesso. Depois de extrair a tabela,
    opcionalmente baixa os XMLs via consChNFe (sem cStat 656).
    """

    def __init__(self, master, app):
        super().__init__(master, style="TFrame")
        self.app = app
        self.thread = None
        self.parar_flag = threading.Event()

        SectionHeader(
            self,
            "Portal SEFAZ-ES (Agência Virtual)",
            "Busca documentos diretamente no portal AGV (sem cStat 656). "
            "Requer certificado A1 da empresa carregado no Windows.",
        ).pack(fill=tk.X, pady=(0, 16))

        # ── Card: filtros ────────────────────────────────────────────
        # usa um Frame simples em vez do Card (que usa pack internamente)
        # para podermos usar grid nos filhos
        card = ttk.Frame(self, style="Card.TFrame", padding=20)
        card.pack(fill=tk.X)

        # Modelo
        ttk.Label(card, text="Tipo de documento", style="CardMuted.TLabel").grid(
            row=0, column=0, sticky=tk.W, padx=4, pady=8,
        )
        self.var_modelo = tk.StringVar(value="nfe")
        ttk.Combobox(
            card, textvariable=self.var_modelo, state="readonly", width=20,
            values=("nfe", "nfce", "cte"),
        ).grid(row=0, column=1, sticky=tk.W, pady=8)

        # Identificador
        ttk.Label(card, text="Identificador", style="CardMuted.TLabel").grid(
            row=0, column=2, sticky=tk.W, padx=(24, 4), pady=8,
        )
        self.var_identificador = tk.StringVar(value="Destinatário")
        ttk.Combobox(
            card, textvariable=self.var_identificador, state="readonly", width=20,
            values=("Destinatário", "Emitente"),
        ).grid(row=0, column=3, sticky=tk.W, pady=8)

        # Contribuinte (Razão Social)
        ttk.Label(card, text="Contribuinte (razão social)", style="CardMuted.TLabel").grid(
            row=1, column=0, sticky=tk.W, padx=4, pady=8,
        )
        self.var_contribuinte = tk.StringVar(value="")
        ttk.Entry(card, textvariable=self.var_contribuinte, width=60).grid(
            row=1, column=1, columnspan=3, sticky=tk.EW, pady=8,
        )

        # Período
        ttk.Label(card, text="Período (de → até)", style="CardMuted.TLabel").grid(
            row=2, column=0, sticky=tk.W, padx=4, pady=8,
        )
        self.var_data_inicio = tk.StringVar(value="01/09/2026")
        ttk.Entry(card, textvariable=self.var_data_inicio, width=12, font=FONT_MONO).grid(
            row=2, column=1, sticky=tk.W, pady=8,
        )
        ttk.Label(card, text=" até ", style="CardMuted.TLabel").grid(
            row=2, column=2, sticky=tk.W, padx=4, pady=8,
        )
        self.var_data_fim = tk.StringVar(value="30/09/2026")
        ttk.Entry(card, textvariable=self.var_data_fim, width=12, font=FONT_MONO).grid(
            row=2, column=3, sticky=tk.W, pady=8,
        )

        # Empresa (para download automático)
        ttk.Label(card, text="Empresa p/ download", style="CardMuted.TLabel").grid(
            row=3, column=0, sticky=tk.W, padx=4, pady=8,
        )
        self.var_emp = tk.StringVar(value="")
        self.cb_emp = ttk.Combobox(
            card, textvariable=self.var_emp, state="readonly", width=50,
        )
        self.cb_emp.grid(row=3, column=1, columnspan=2, sticky=tk.EW, pady=8)

        self.var_baixar_xmls = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            card, text="Baixar XMLs automaticamente (consChNFe)",
            variable=self.var_baixar_xmls,
        ).grid(row=3, column=3, sticky=tk.W, padx=8, pady=8)

        card.grid_columnconfigure(1, weight=1)
        card.grid_columnconfigure(3, weight=1)

        # ── Botões ───────────────────────────────────────────────────
        botoes = ttk.Frame(self, style="TFrame")
        botoes.pack(fill=tk.X, pady=(12, 0))

        self.bt_iniciar = ttk.Button(
            botoes, text="▶  Abrir portal e consultar", style="Accent.TButton",
            command=self._iniciar,
        )
        self.bt_iniciar.pack(side=tk.LEFT)
        self.bt_parar = ttk.Button(
            botoes, text="■  Parar", style="Danger.TButton",
            command=self._parar, state=tk.DISABLED,
        )
        self.bt_parar.pack(side=tk.LEFT, padx=12)

        self.status_var = tk.StringVar(value="Pronto")
        ttk.Label(
            botoes, textvariable=self.status_var, style="CardMuted.TLabel",
        ).pack(side=tk.LEFT, padx=12)

        # ── Aviso ────────────────────────────────────────────────────
        ttk.Label(
            self,
            text=("⚠  Esta seção abre o portal no Microsoft Edge. Quando o "
                  "diálogo de seleção de certificado A1 aparecer, escolha o "
                  "certificado da empresa. O login e a navegação são "
                  "automáticos depois disso.\n"
                  "Opcionalmente, baixa os XMLs via consChNFe — sem limite "
                  "de distribuição, sem cStat 656."),
            style="CardMuted.TLabel", wraplength=900, justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(12, 0))

        # ── Log ──────────────────────────────────────────────────────
        log_card = Card(self, padding=16)
        log_card.pack(fill=tk.BOTH, expand=True, pady=(16, 0))
        ttk.Label(
            log_card, text="Log de execução", style="CardTitle.TLabel",
        ).pack(anchor=tk.W, pady=(0, 8))
        self.log = LogPanel(log_card, height=18)
        self.log.pack(fill=tk.BOTH, expand=True)

    def atualizar(self):
        vals = [f"{e.id} — {e.nome}" for e in self.app.empresas]
        self.cb_emp["values"] = vals
        if vals and not self.var_emp.get():
            self.cb_emp.current(0)

    def _empresa(self) -> config.Empresa | None:
        emp_id = self.var_emp.get().split(" — ")[0] if self.var_emp.get() else ""
        return config.buscar_por_id(self.app.empresas, emp_id)

    def log_fn(self):
        log = self.log
        def write(msg):
            self.after(0, lambda: log.write(msg))
        return write

    def _iniciar(self):
        if self.thread and self.thread.is_alive():
            return
        self.parar_flag.clear()
        self.bt_iniciar.configure(state=tk.DISABLED)
        self.bt_parar.configure(state=tk.NORMAL)
        self.status_var.set("Rodando…")
        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def _parar(self):
        self.parar_flag.set()
        self.status_var.set("Parando…")

    def _worker(self):
        try:
            # Validação de data (NÃO chama messagebox do thread — quebra a GUI)
            di = self._validar_data(self.var_data_inicio.get(), "início")
            df = self._validar_data(self.var_data_fim.get(), "fim")
            if not di or not df:
                self.after(0, lambda: self.status_var.set("Erro: data inválida"))
                return
            if di > df:
                self.after(0, lambda: messagebox.showerror(
                    "Datas inválidas", "Data de início é depois da data de fim."))
                self.after(0, lambda: self.status_var.set("Erro: datas inválidas"))
                return

            emp = self._empresa() if self.var_baixar_xmls.get() else None
            saida_chaves = None
            if emp:
                saida_chaves = Path(emp.pasta_xml) / "chaves_portal.txt"

            # callback executado no main thread (via after) quando o Selenium
            # não consegue achar um elemento sozinho. Mostra uma janela modal
            # e trava até o usuário clicar OK após fazer a ação manual.
            def pedir_ajuda(msg):
                event = threading.Event()

                def mostrar_e_liberar():
                    messagebox.showinfo("Preciso da sua ajuda", msg)
                    event.set()

                self.after(0, mostrar_e_liberar)
                event.wait()  # bloqueia o thread do Selenium até o user clicar OK

            resultado = sefaz_es_portal.consultar_portal(
                log=self.log_fn(),
                parar=self.parar_flag.is_set,
                contribuinte=self.var_contribuinte.get().strip(),
                identificador=self.var_identificador.get(),
                modelo=self.var_modelo.get(),
                data_inicio=di,
                data_fim=df,
                perfil_dir=sefaz_es_portal.perfil_padrao(),
                saida_chaves=saida_chaves,
                saida_csv=None,
                baixar_xmls_depois=self.var_baixar_xmls.get(),
                emp_para_baixar=emp,
                documento_para_baixar="cte" if self.var_modelo.get() == "cte" else "nfe",
                pedir_ajuda=pedir_ajuda,
            )

            qtd = len(resultado.get("linhas", []))
            erros = resultado.get("erros", [])
            if erros:
                self.after(0, lambda: self.status_var.set(f"Concluído com erros: {qtd} linha(s)"))
            else:
                self.after(0, lambda: self.status_var.set(f"Concluído: {qtd} linha(s) extraída(s)"))
        except Exception as e:
            self.log.write(f"ERRO: {e}")
            self.after(0, lambda: self.status_var.set(f"Erro: {e}"))
        finally:
            self.after(0, lambda: self.bt_iniciar.configure(state=tk.NORMAL))
            self.after(0, lambda: self.bt_parar.configure(state=tk.DISABLED))

    def _parsear_data(self, txt: str, rotulo: str) -> date | None:
        """Wrapper thread-safe: mostra messagebox no main thread."""
        d = self._validar_data(txt, rotulo)
        if d is None:
            self.after(0, lambda: messagebox.showerror(
                "Data inválida",
                f"Data de {rotulo} inválida: {txt!r}\nUse dd/mm/aaaa.",
            ))
        return d

    def _validar_data(self, txt: str, rotulo: str) -> date | None:
        """Valida a data SEM mostrar diálogo (thread-safe)."""
        try:
            d, m, a = txt.strip().split("/")
            return date(int(a), int(m), int(d))
        except Exception:
            return None


# ============================================================
# APP
# ============================================================

class App(tk.Tk):
    SIDEBAR_ITEMS = [
        ("empresas", "Empresas", "🏢"),
        ("portal_es", "Portal ES", "🌐"),
        ("distribuicao", "NFe de Entrada", "📥"),
        ("nfe_saida", "NFe de Saída", "📤"),
        ("cte", "CTe de Entrada", "🚚"),
        ("nfce", "NFCe de Entrada", "🧾"),
        ("analise", "Análise", "📊"),
        ("leitor_xml", "Leitor XML", "📄"),
    ]

    def __init__(self):
        super().__init__()
        install_theme()
        self.title("Facilite Contábil")
        # Define o ícone da janela (.ico multi-tamanho)
        try:
            ico_path = ROOT.parent / "assets" / "logo.ico"
            if ico_path.exists():
                self.iconbitmap(default=str(ico_path))
        except Exception:
            pass
        self.geometry("1100x720")
        self.minsize(960, 600)
        self.empresas = config.carregar()

        body = ttk.Frame(self, style="TFrame")
        body.pack(fill=tk.BOTH, expand=True)

        self.sidebar = Sidebar(body, self, self.SIDEBAR_ITEMS)
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)

        sep = tk.Frame(body, bg=BORDER, width=1)
        sep.pack(side=tk.LEFT, fill=tk.Y)

        self.content = Content(body, self)
        self.content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.sec_empresas = SecEmpresas(self.content, self)
        self.sec_distribuicao = SecNFeDistribuicao(self.content, self)
        self.sec_nfe_saida = SecNFeSaida(self.content, self)
        self.sec_cte = SecCTeDistribuicao(self.content, self)
        self.sec_nfce = SecNFCeDistribuicao(self.content, self)
        self.sec_analise = SecAnalise(self.content, self)
        self.sec_leitor_xml = SecLeitorXML(self.content, self)
        self.sec_portal_es = SecPortalES(self.content, self)

        self.content.add("empresas", self.sec_empresas)
        self.content.add("portal_es", self.sec_portal_es)
        self.content.add("distribuicao", self.sec_distribuicao)
        self.content.add("nfe_saida", self.sec_nfe_saida)
        self.content.add("cte", self.sec_cte)
        self.content.add("nfce", self.sec_nfce)
        self.content.add("analise", self.sec_analise)
        self.content.add("leitor_xml", self.sec_leitor_xml)

        self.navigate("empresas")

        menubar = tk.Menu(self)
        m_file = tk.Menu(menubar, tearoff=0)
        m_file.add_command(label="Recarregar cadastro", command=self._recadastrar)
        m_file.add_separator()
        m_file.add_command(label="Sair", command=self.destroy)
        menubar.add_cascade(label="Arquivo", menu=m_file)
        self.config(menu=menubar)

    def navigate(self, key: str) -> None:
        self.sidebar.set_active(key)
        self.content.show(key)

    def _atualizar_secoes(self):
        for sec in (
            self.sec_distribuicao, self.sec_nfe_saida,
            self.sec_cte, self.sec_nfce,
        ):
            sec.atualizar()

    def _recadastrar(self):
        self.empresas = config.carregar()
        self.sec_empresas._carregar()
        self._atualizar_secoes()


if __name__ == "__main__":
    os.chdir(ROOT)
    App().mainloop()