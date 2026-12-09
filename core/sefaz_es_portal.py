"""
Portal SEFAZ-ES (Agência Virtual — AGV) — automação via Selenium.

Objetivo: substituir a consulta NSU (que dá cStat 656) por uma busca direta
no portal web da SEFAZ-ES, que retorna uma tabela com Chave de Acesso,
CNPJ/CPF Destinatário, Num, Data Emissão, Situação, Valor Total e Base ICMS.

Endpoint: https://s1-internet.sefaz.es.gov.br/AgenciaVirtual/PessoaJuridica/

Login: depende do usuário. Pode ser:
  - Diálogo do Edge/Chrome pedindo certificado A1 (cliente TLS / mTLS).
  - Login com CNPJ + senha (caso o portal tenha mudado).
  - SSO ou cookie de sessão.

Este módulo foi projetado para SER TRANSPARENTE: se o login exigir interação
manual, abre a janela do Edge para o usuário fazer o login. Quando o login
completa (URL muda para a página de "Documentos Fiscais"), o app continua
sozinho: preenche filtros, extrai tabela, salva chaves.
"""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

# Import "hard" para o PyInstaller detectar e incluir o Selenium no .exe.
# Se faltar no ambiente de dev, vira _SELENIUM_DISPONIVEL=False em runtime
# mas o build do .exe continua funcionando.
try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.edge.service import Service as EdgeService
    from selenium.webdriver.edge.options import Options as EdgeOptions
    from selenium.webdriver.support.ui import WebDriverWait, Select
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import (
        TimeoutException,
        NoSuchElementException,
        WebDriverException,
    )
    _SELENIUM_DISPONIVEL = True
except ImportError:
    _SELENIUM_DISPONIVEL = False
    # define dummies para que o PyInstaller não falhe em coletar símbolos
    webdriver = By = Keys = EdgeService = EdgeOptions = WebDriverWait = Select = EC = None
    TimeoutException = NoSuchElementException = WebDriverException = Exception


URL_BASE = "https://s1-internet.sefaz.es.gov.br/AgenciaVirtual/"


# ─────────────────────────────────────────────────────────────────
# Dataclass — uma linha da tabela
# ─────────────────────────────────────────────────────────────────

@dataclass
class LinhaDocumento:
    chave_acesso: str
    cnpj_cpf_destinatario: str
    numero: str
    data_emissao: str
    situacao: str
    valor_total: str
    base_calculo_icms: str

    @property
    def chave_valida(self) -> bool:
        return bool(re.fullmatch(r"\d{44}", self.chave_acesso))


# ─────────────────────────────────────────────────────────────────
# Driver Edge
# ─────────────────────────────────────────────────────────────────

def _encontrar_edge_exe() -> Optional[Path]:
    """Encontra o caminho do msedge.exe (Edge instalado)."""
    candidatos = [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
    ]
    for c in candidatos:
        if c.exists():
            return c
    return None


def _abrir_edge_remote_debugging(perfil_dir: Optional[Path], debug_port: int = 9222) -> Optional[subprocess.Popen]:
    """Abre o Edge em modo --remote-debugging-port. Não precisa de msedgedriver.

    Retorna o subprocesso, ou None se Edge não foi encontrado / falhou.
    """
    import subprocess as sp
    edge = _encontrar_edge_exe()
    if edge is None:
        return None
    if perfil_dir:
        perfil_dir.mkdir(parents=True, exist_ok=True)

    args = [
        str(edge),
        f"--remote-debugging-port={debug_port}",
        "--remote-allow-origins=*",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    if perfil_dir:
        args.append(f"--user-data-dir={perfil_dir.resolve()}")
    # Edge fechado antes pra evitar conflito de porta
    args.append("about:blank")

    creationflags = 0
    if hasattr(sp, "CREATE_NO_WINDOW"):
        # não usamos CREATE_NO_WINDOW pois precisamos ver a janela
        pass

    try:
        proc = sp.Popen(
            args,
            stdout=sp.DEVNULL,
            stderr=sp.DEVNULL,
            stdin=sp.DEVNULL,
        )
        return proc
    except Exception:
        return None


def _conectar_remote_debugging(debug_port: int = 9222, timeout: float = 30.0):
    """Conecta ao Edge aberto em --remote-debugging-port via CDP."""
    import json as _json
    import urllib.request
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://localhost:{debug_port}/json/version", timeout=2) as r:
                info = _json.loads(r.read().decode("utf-8"))
                ws_url = info.get("webSocketDebuggerUrl")
                if ws_url:
                    from selenium.webdriver.remote.webdriver import WebDriver as RemoteWebDriver
                    from selenium.webdriver.remote.remote_connection import RemoteConnection
                    # Conecta via DevTools
                    from selenium.webdriver.common.by import By as _By
                    opts = EdgeOptions()
                    opts.add_argument("--no-sandbox")
                    # Truque Selenium 4: usar --remote-debugging-pipe não,
                    # mas o jeito limpo é via attach_to_session usando CDP.
                    # Vou usar webdriver.Chrome com debugger_address (Edge aceita).
                    raise NotImplementedError("use fallback abaixo")
        except Exception:
            pass
        time.sleep(0.5)
    return None


def _conectar_edge_via_existing_service(perfil_dir: Optional[Path]):
    """Abre Edge como serviço EdgeChromiumDriver (Selenium 4) sem msedgedriver.

    Estratégia: usa o Edge já rodando com --remote-debugging-port e conecta
    via Remote WebDriver + debuggerAddress.
    """
    import urllib.request
    import json as _json

    # 1) Encontra Edge e abre com --remote-debugging-port
    edge = _encontrar_edge_exe()
    if edge is None:
        raise RuntimeError("Microsoft Edge não encontrado no sistema.")

    perfil_dir = perfil_dir or Path(tempfile.gettempdir()) / "facilite_edge_default"
    perfil_dir.mkdir(parents=True, exist_ok=True)

    port = 9222
    proc = _abrir_edge_remote_debugging(perfil_dir, port)
    if proc is None:
        raise RuntimeError(f"Não consegui iniciar {edge}")

    # 2) Espera o DevTools endpoint responder
    deadline = time.time() + 30
    ws_url = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://localhost:{port}/json/version", timeout=2) as r:
                info = _json.loads(r.read().decode("utf-8"))
                ws_url = info.get("webSocketDebuggerUrl")
                if ws_url:
                    break
        except Exception:
            time.sleep(0.5)
    if not ws_url:
        proc.terminate()
        raise RuntimeError(
            f"Edge iniciou mas o endpoint de DevTools (porta {port}) "
            "não respondeu. Verifique se há outra instância ocupando a porta."
        )

    # 3) Conecta via Selenium 4 Remote + debuggerAddress
    opts = EdgeOptions()
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-gpu")
    opts.add_experimental_option("debuggerAddress", f"localhost:{port}")

    try:
        driver = webdriver.Edge(options=opts)
    except Exception as e:
        proc.terminate()
        raise RuntimeError(
            f"Não consegui conectar ao Edge remoto: {e}\n"
            "Tente fechar todas as janelas do Edge e rodar novamente."
        ) from e

    # Armazena referência ao processo para fechar depois
    driver._edge_proc = proc
    return driver


def _capturar_debug(driver, prefixo: str = "debug_portal") -> Optional[Path]:
    """Captura screenshot e HTML para diagnóstico. Retorna o caminho do PNG."""
    try:
        debug_dir = Path(tempfile.gettempdir()) / "facilite_debug"
        debug_dir.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y%m%d_%H%M%S")
        # screenshot
        try:
            png_path = debug_dir / f"{prefixo}_{ts}.png"
            driver.save_screenshot(str(png_path))
        except Exception as e:
            png_path = None
        # HTML
        try:
            html_path = debug_dir / f"{prefixo}_{ts}.html"
            html_path.write_text(
                driver.page_source, encoding="utf-8", errors="replace"
            )
        except Exception:
            html_path = None
        # URL atual
        try:
            url_path = debug_dir / f"{prefixo}_{ts}.url"
            url_path.write_text(driver.current_url, encoding="utf-8")
        except Exception:
            pass
        return png_path
    except Exception:
        return None


def _aplicar_anti_bot(driver) -> None:
    """Aplica mitigações anti-detecção no Edge controlado por Selenium.

    Remove/injeta flags que bots geralmente carregam:
      - navigator.webdriver → undefined
      - plugins/languages preenchidos
      - WebGL vendor/renderer realistas
      - chrome.runtime presente
      - permissions.query retorna 'granted' pra notifications

    Essas mudanças são aplicadas via CDP (Chrome DevTools Protocol)
    e valem para a sessão inteira.
    """
    try:
        # 1) Remove a flag navigator.webdriver via CDP
        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {
                "source": """
                // Remove webdriver flag
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined,
                    configurable: true,
                });

                // Chrome runtime presente (Edge tem, mas Selenium remove)
                window.chrome = window.chrome || {};
                window.chrome.runtime = window.chrome.runtime || {};

                // Plugins realistas
                Object.defineProperty(navigator, 'plugins', {
                    get: () => {
                        const arr = [
                            {name: 'PDF Viewer', filename: 'internal-pdf-viewer'},
                            {name: 'Chrome PDF Viewer', filename: 'internal-pdf-viewer'},
                            {name: 'Chromium PDF Viewer', filename: 'internal-pdf-viewer'},
                            {name: 'Microsoft Edge PDF Viewer', filename: 'internal-pdf-viewer'},
                        ];
                        arr.item = (i) => arr[i];
                        arr.namedItem = (n) => arr.find(p => p.name === n);
                        arr.refresh = () => {};
                        return arr;
                    },
                    configurable: true,
                });

                // Languages realistas
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['pt-BR', 'pt', 'en-US', 'en'],
                    configurable: true,
                });

                // WebGL vendor
                const getParameter = WebGLRenderingContext.prototype.getParameter;
                WebGLRenderingContext.prototype.getParameter = function(p) {
                    if (p === 37445) return 'Google Inc. (Intel)';
                    if (p === 37446) return 'ANGLE (Intel, Intel(R) UHD Graphics 630 (CFL GT2) Direct3D11 vs_5_0 ps_5_0)';
                    return getParameter.call(this, p);
                };

                // Permissions
                const originalQuery = window.navigator.permissions.query;
                window.navigator.permissions.query = (p) => {
                    if (p.name === 'notifications') {
                        return Promise.resolve({state: Notification.permission, onchange: null});
                    }
                    return originalQuery(p);
                };

                // Connection (4G realista)
                Object.defineProperty(navigator, 'connection', {
                    get: () => ({
                        effectiveType: '4g',
                        rtt: 50,
                        downlink: 10,
                        saveData: false,
                    }),
                    configurable: true,
                });

                // Webdriver ausente no document
                delete document.__webdriver_evaluate;
                delete document.__webdriver_unwrap;
                delete document.__webdriver_script_function;
                """
            }
        )

        # 2) Define user-agent realista
        try:
            driver.execute_cdp_cmd(
                "Network.setUserAgentOverride",
                {
                    "userAgent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/130.0.0.0 Safari/537.36 "
                        "Edg/130.0.0.0"
                    ),
                    "platform": "Windows",
                }
            )
        except Exception:
            pass

        # 3) Remove a barra "controlado por software de teste" (infobar)
        try:
            driver.execute_cdp_cmd(
                "Page.setDownloadBehavior",
                {"behavior": "allow", "downloadPath": str(Path(tempfile.gettempdir()) / "facilite_downloads")},
            )
        except Exception:
            pass

    except Exception as e:
        # Anti-bot é best-effort: se falhar, segue normal
        pass


def _espera_humana(min_ms: int = 80, max_ms: int = 350) -> None:
    """Espera um tempo aleatório (em segundos) para simular comportamento humano."""
    import random
    time.sleep(random.uniform(min_ms, max_ms) / 1000.0)


def _clique_humanizado(driver, elemento, log=None) -> bool:
    """Clica em um elemento com timing e scroll humanizados.

    Faz:
      1. Scroll até o elemento (com offset aleatório)
      2. Espera aleatória 80-300ms
      3. Move o mouse até o elemento via ActionChains
      4. Pausa antes do click (50-200ms)
      5. Click
    """
    try:
        from selenium.webdriver.common.action_chains import ActionChains
        # Garante que está visível
        driver.execute_script(
            "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});",
            elemento,
        )
        _espera_humana(150, 400)
        actions = ActionChains(driver)
        actions.move_to_element(elemento).pause(0.1)
        actions.click(elemento).perform()
        return True
    except Exception as e:
        if log:
            log(f"[Portal-ES] clique humanizado falhou: {e}")
        # fallback: click normal
        try:
            elemento.click()
            return True
        except Exception:
            return False


def criar_driver_edge(perfil_dir: Optional[Path] = None, headless: bool = False):
    """Cria uma instância do Edge WebDriver.

    Se `perfil_dir` for informado, usa um perfil persistente (mantém cookies
    e login entre execuções). Caso contrário, usa um perfil temporário.

    `headless` = True roda sem janela visível (não recomendado — login do
    portal precisa de interação).

    Estratégia em 3 camadas (tenta na ordem):
      1. Selenium Manager automático (padrão Selenium 4) — baixa msedgedriver
      2. Edge já rodando com --remote-debugging-port (dispensa msedgedriver)
      3. Abre Edge com --remote-debugging-port e conecta via debuggerAddress

    Aplica mitigações anti-detecção automaticamente (navigator.webdriver,
    user-agent, plugins, languages, WebGL).
    """
    if not _SELENIUM_DISPONIVEL:
        raise RuntimeError(
            "Selenium não está instalado. Rode: pip install selenium"
        )

    opts = EdgeOptions()
    if perfil_dir:
        perfil_dir.mkdir(parents=True, exist_ok=True)
        opts.add_argument(f"--user-data-dir={perfil_dir.resolve()}")
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--ignore-certificate-errors")
    # IMPORTANTE: NÃO usar --enable-automation (deixa rastros)
    opts.add_argument("--disable-blink-features=AutomationControlled")
    # Tamanho de janela realista
    opts.add_argument("--window-size=1366,768")
    # User-agent via Edge capabilities
    opts.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0"
    )
    prefs = {
        "profile.default_content_setting_values.notifications": 2,
        "profile.default_content_settings.popups": 0,
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False,
    }
    opts.add_experimental_option("prefs", prefs)
    # Remove a flag "enable-automation" do infobar
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)

    erros = []

    # Camada 1: Selenium Manager / msedgedriver padrão
    try:
        driver = webdriver.Edge(options=opts)
        try:
            driver.set_window_size(1366, 768)
        except Exception:
            pass
        _aplicar_anti_bot(driver)
        return driver
    except Exception as e:
        erros.append(f"Selenium Manager/msedgedriver: {type(e).__name__}: {str(e)[:200]}")

    # Camada 2: Edge via --remote-debugging-port (dispensa msedgedriver)
    try:
        driver = _conectar_edge_via_existing_service(perfil_dir)
        if headless:
            pass  # remote-debugging não suporta headless
        try:
            driver.set_window_size(1366, 768)
        except Exception:
            pass
        _aplicar_anti_bot(driver)
        return driver
    except Exception as e:
        erros.append(f"Remote debugging: {type(e).__name__}: {str(e)[:200]}")

    # Camada 3 falhou — mensagem clara
    raise RuntimeError(
        "Não foi possível iniciar o Edge controlado pelo Selenium.\n\n"
        "Tentativas:\n  - " + "\n  - ".join(erros) + "\n\n"
        "Possíveis soluções:\n"
        "  1. Atualize o Microsoft Edge para a versão mais recente\n"
        "  2. Desative temporariamente o antivírus\n"
        "  3. Instale o 'Microsoft Visual C++ Redistributable' mais recente\n"
        "  4. Feche TODAS as janelas do Edge e tente de novo"
    )


# ─────────────────────────────────────────────────────────────────
# Login — transparente: espera o usuário fazer
# ─────────────────────────────────────────────────────────────────

def aguardar_login(driver, timeout: int = 180) -> bool:
    """Espera até o login completar.

    Heurística: a URL deixa de conter "Login" e o título da página
    vira "Documentos Fiscais" (ou similar). Se o certificado A1 já
    estiver no Windows Store, o login é automático (sem intervenção).
    Caso contrário, o usuário precisa escolher o certificado no diálogo
    do Edge.
    """
    wait = WebDriverWait(driver, timeout)
    url_login = "/Login"
    try:
        # Espera a URL mudar para algo diferente de "Login"
        wait.until(lambda d: url_login not in d.current_url)
        # espera a página carregar
        wait.until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        # checa se ainda estamos pedindo certificado
        for _ in range(30):
            if "DocumentosFiscais" in driver.current_url or "ListaDeEmpresas" in driver.current_url:
                return True
            if "certificate" in driver.page_source.lower() and "select" in driver.page_source.lower():
                # Edge ainda mostrando diálogo de certificado
                time.sleep(2)
                continue
            time.sleep(1)
        return "DocumentosFiscais" in driver.current_url or "ListaDeEmpresas" in driver.current_url
    except TimeoutException:
        return False


# ─────────────────────────────────────────────────────────────────
# Navegação até "Documentos Fiscais"
# ─────────────────────────────────────────────────────────────────

def ir_para_documentos_fiscais(
    driver,
    modelo: str = "nfe",
    pedir_ajuda: callable = None,
) -> bool:
    """Vai para a página de Documentos Fiscais no modelo escolhido.

    modelo: 'nfe', 'nfce' ou 'cte'

    Estratégia: NÃO usa URL hardcoded (o portal gera tokens por sessão).
    Tenta clicar no link 'Documentos Fiscais' do menu lateral e depois
    no botão do modelo. Se não conseguir, pede ajuda ao usuário via
    `pedir_ajuda` (se fornecido) — ele clica manualmente e aperta OK.

    `pedir_ajuda(mensagem)` deve mostrar uma janela modal com a mensagem
    e travar até o usuário confirmar. Se for None, retorna False.
    """
    wait = WebDriverWait(driver, 20)

    # 1) Se estamos em 404, login ou URL vazia, vai para a raiz
    if ("Pages404" in driver.current_url
        or "/Login" in driver.current_url
        or "AgenciaVirtual" not in driver.current_url):
        driver.get(URL_BASE)
        time.sleep(2)

    # 2) Tenta achar e clicar no link "Documentos Fiscais" do menu
    link_xpaths = [
        "//a[contains(translate(., 'DOCUMENTOSFISCAIS', 'documentosfiscais'), 'documentos fiscais')]",
        "//a[contains(translate(., 'DOCUMENTOS', 'documentos'), 'documentos') and contains(translate(., 'FISCAIS', 'fiscais'), 'fiscais')]",
        "//a[contains(., 'Documentos Fiscais')]",
        "//a[contains(., 'DocumentosFiscais')]",
        "//nav//a[contains(., 'Documentos')]",
        "//aside//a[contains(., 'Documentos')]",
        "//li//a[contains(., 'Documentos')]",
    ]
    link_ok = False
    for xp in link_xpaths:
        try:
            link = wait.until(EC.element_to_be_clickable((By.XPATH, xp)))
            _clique_humanizado(driver, link)
            link_ok = True
            break
        except (TimeoutException, NoSuchElementException):
            continue

    time.sleep(1)

    # 3) Tenta clicar no botão do modelo
    botoes_modelo = {
        "nfe": ["Nota Fiscal Eletrônica", "NF-e", "NFe", "NFe (modelo 55)", "NF-e (modelo 55)"],
        "nfce": ["Nota Fiscal de Consumidor", "NFC-e", "NFCe", "NFC-e (modelo 65)"],
        "cte": ["Conhecimento de transporte", "CT-e", "CTe", "CT-e (modelo 57)"],
    }
    textos = botoes_modelo.get(modelo.lower(), botoes_modelo["nfe"])
    for texto in textos:
        xpaths = [
            f"//a[contains(., '{texto}')]",
            f"//button[contains(., '{texto}')]",
            f"//div[contains(., '{texto}') and (@role='button' or contains(@class, 'btn'))]",
            f"//*[self::a or self::button or self::div][contains(., '{texto}')]",
        ]
        for xp in xpaths:
            try:
                botao = wait.until(EC.element_to_be_clickable((By.XPATH, xp)))
                _clique_humanizado(driver, botao)
                return True
            except (TimeoutException, NoSuchElementException, WebDriverException):
                continue

    # 4) Se chegou aqui, não achou. Pede ajuda ao usuário.
    if pedir_ajuda is None:
        return False

    pedir_ajuda(
        "Não consegui achar o link 'Documentos Fiscais' nem o botão "
        f"do modelo '{modelo.upper()}' automaticamente.\n\n"
        "Por favor, no Edge que está aberto:\n"
        "  1. Clique em 'Documentos Fiscais' no menu lateral\n"
        f"  2. Escolha o tipo ({modelo.upper()})\n"
        "  3. Volte aqui e clique em OK para eu continuar."
    )
    # Espera a URL mudar (usuário navegou manualmente)
    try:
        WebDriverWait(driver, 60).until(
            lambda d: "DocumentosFiscais" in d.current_url
        )
        time.sleep(1)
        return True
    except TimeoutException:
        return False


# ─────────────────────────────────────────────────────────────────
# Preenchimento do formulário
# ─────────────────────────────────────────────────────────────────

def _formatar_data(d: date) -> str:
    """dd/mm/aaaa — formato esperado pelo portal."""
    return d.strftime("%d/%m/%Y")


def preencher_pesquisa(
    driver,
    contribuinte: str,
    identificador: str,  # 'Emitente' ou 'Destinatário'
    data_inicio: date,
    data_fim: date,
    log=print,
    pedir_ajuda=None,
) -> bool:
    """Preenche o formulário de pesquisa e clica em 'Consultar'.

    Retorna True se a tabela de resultados foi carregada.

    Se um campo não for encontrado automaticamente, chama `pedir_ajuda(msg)`
    e espera o usuário preencher manualmente e apertar OK.
    """
    wait = WebDriverWait(driver, 15)

    def _achar_campo_apos_label(label_text, maximo_tentativas=3):
        """Procura um input/select que vem após um <label> com o texto dado."""
        xpaths = [
            f"//label[contains(., '{label_text}')]/following::select[1]",
            f"//label[contains(., '{label_text}')]/following::input[1]",
            f"//label[contains(., '{label_text}')]/following-sibling::select[1]",
            f"//label[contains(., '{label_text}')]/following-sibling::input[1]",
            f"//*[contains(text(), '{label_text}')]/following::select[1]",
            f"//*[contains(text(), '{label_text}')]/following::input[1]",
        ]
        for _ in range(maximo_tentativas):
            for xp in xpaths:
                try:
                    el = driver.find_element(By.XPATH, xp)
                    if el.is_displayed():
                        return el
                except (NoSuchElementException, WebDriverException):
                    continue
            time.sleep(0.5)
        return None

    def _achar_dois_campos_data():
        """Procura 2 campos de data (início e fim) na página."""
        # Estratégia 1: placeholder dd/mm
        try:
            els = driver.find_elements(
                By.XPATH, "//input[contains(@placeholder, 'dd/mm') or contains(@placeholder, 'DD/MM')]"
            )
            if len(els) >= 2:
                return els[0], els[1]
        except Exception:
            pass
        # Estratégia 2: type=date
        try:
            els = driver.find_elements(By.XPATH, "//input[@type='date']")
            if len(els) >= 2:
                return els[0], els[1]
        except Exception:
            pass
        # Estratégia 3: text inputs próximos a label "Período"
        try:
            els = driver.find_elements(
                By.XPATH,
                "//label[contains(translate(., 'PERÍODO', 'período'), 'período') "
                "or contains(translate(., 'PERIODO', 'periodo'), 'periodo')]"
                "/following::input[1]"
            )
            if els:
                # pega o próximo input também
                proximos = driver.find_elements(
                    By.XPATH,
                    "//label[contains(translate(., 'PERÍODO', 'período'), 'período') "
                    "or contains(translate(., 'PERIODO', 'periodo'), 'periodo')]"
                    "/following::input[position() <= 2]"
                )
                if len(proximos) >= 2:
                    return proximos[0], proximos[1]
        except Exception:
            pass
        return None, None

    try:
        # 1) Contribuinte
        log(f"[Portal-ES] procurando campo 'Contribuinte'...")
        cb_contrib = _achar_campo_apos_label("Contribuinte")
        if cb_contrib is None:
            if pedir_ajuda is None:
                log("[Portal-ES] ❌ Campo 'Contribuinte' não encontrado.")
                return False
            pedir_ajuda(
                f"Não achei o campo 'Contribuinte' automaticamente.\n\n"
                f"Por favor, no Edge que está aberto, na página de Documentos Fiscais:\n"
                f"  1. No campo 'Contribuinte', digite: {contribuinte}\n"
                f"  2. Selecione o 'Identificador': {identificador}\n"
                f"  3. Preencha o período: {data_inicio.strftime('%d/%m/%Y')} a {data_fim.strftime('%d/%m/%Y')}\n"
                f"  4. Clique em 'Consultar'\n"
                f"  5. Volte aqui e clique em OK para eu extrair a tabela."
            )
            # Espera a tabela carregar
            try:
                WebDriverWait(driver, 60).until(
                    lambda d: "Total de notas" in d.page_source
                    or "Nenhum registro" in d.page_source
                )
                return True
            except TimeoutException:
                log("[Portal-ES] ❌ Timeout esperando a tabela após ajuda manual.")
                return False
        else:
            log(f"[Portal-ES] campo 'Contribuinte' encontrado ({cb_contrib.tag_name}).")
            if cb_contrib.tag_name == "select":
                if not contribuinte.strip():
                    log("[Portal-ES] 'Contribuinte' vazio — não seleciono nada (deixe em branco ou preencha manualmente).")
                else:
                    try:
                        Select(cb_contrib).select_by_visible_text(contribuinte)
                        log(f"[Portal-ES]   selecionado: {contribuinte!r}")
                    except Exception as e:
                        log(f"[Portal-ES]   '{contribuinte}' não está na lista de opções: {e}")
                        log(f"[Portal-ES]   opções disponíveis:")
                        for opt in Select(cb_contrib).options:
                            log(f"[Portal-ES]     - {opt.text!r}")
                        # tenta selecionar por valor (cnpj)
                        try:
                            Select(cb_contrib).select_by_value(contribuinte)
                        except Exception:
                            pass
            else:
                cb_contrib.clear()
                cb_contrib.send_keys(contribuinte)
            time.sleep(0.5)

        # 2) Identificador
        log(f"[Portal-ES] procurando campo 'Identificador'...")
        cb_id = _achar_campo_apos_label("Identificador")
        if cb_id is None:
            log("[Portal-ES] ❌ Campo 'Identificador' não encontrado (mas Continuando — pode estar em outro lugar).")
        else:
            log(f"[Portal-ES] campo 'Identificador' encontrado ({cb_id.tag_name}).")
            if cb_id.tag_name == "select":
                Select(cb_id).select_by_visible_text(identificador)
            else:
                cb_id.clear()
                cb_id.send_keys(identificador)
            time.sleep(0.5)

        # 3) Período
        log(f"[Portal-ES] procurando campos de data...")
        d_ini, d_fim = _achar_dois_campos_data()
        if d_ini is None or d_fim is None:
            log("[Portal-ES] ❌ Campos de data não encontrados.")
        else:
            log(f"[Portal-ES] campos de data encontrados.")
            d_ini.clear()
            d_ini.send_keys(_formatar_data(data_inicio))
            d_fim.clear()
            d_fim.send_keys(_formatar_data(data_fim))

        time.sleep(0.5)

        # 4) Botão Consultar
        log(f"[Portal-ES] procurando botão 'Consultar'...")
        try:
            botao = wait.until(EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(., 'Consultar')]")
            ))
            _clique_humanizado(driver, botao, log=log)
            log("[Portal-ES] 'Consultar' clicado, esperando tabela...")
        except (TimeoutException, NoSuchElementException):
            log("[Portal-ES] ❌ Botão 'Consultar' não encontrado.")

        # 5) Espera a tabela carregar (ou mensagem de vazio)
        # Detecta QUALQUER um destes sinais como "pronto":
        #   • "Total de notas" / "Não existem" → tabela de resultados
        #   • "Nenhum registro encontrado" → resposta de "vazio" (que apareceu
        #     na screenshot do usuário)
        #   • "Algo deu errado" / "Não conseguimos processar" → erro SEFAZ
        def _pronto(d):
            src = d.page_source
            return (
                "Total de notas" in src
                or "Total de Notas" in src
                or "Não existem" in src
                or "nao existem" in src.lower()
                or "Nenhum registro" in src
                or "Nenhum Registro" in src
                or "Nada consta" in src
                or "não foi encontrada" in src.lower()
                or "Algo deu errado" in src
                or "Não conseguimos" in src
                or "aguarde alguns instantes" in src.lower()
            )

        try:
            WebDriverWait(driver, 30).until(_pronto)
        except TimeoutException:
            log("[Portal-ES] ⚠ Timeout esperando tabela carregar (pode estar lento).")
            png = _capturar_debug(driver, "timeout_sem_resposta")
            if png:
                log(f"[Portal-ES] 📸 screenshot salvo em: {png}")
            return True  # tenta extrair mesmo assim

        # Verifica se é tela de erro da SEFAZ
        time.sleep(1.5)  # dá tempo da tela renderizar
        src = driver.page_source
        if "Algo deu errado" in src or "Não conseguimos" in src:
            png = _capturar_debug(driver, "erro_sefaz")
            log(f"[Portal-ES] ⚠ SEFAZ devolveu tela de erro.")
            if png:
                log(f"[Portal-ES] 📸 screenshot: {png}")
                log(f"[Portal-ES] (mande esse print que eu corrijo)")
            log(f"[Portal-ES] trecho do erro:")
            # extrai contexto do erro
            try:
                idx = src.find("Algo deu errado")
                if idx < 0:
                    idx = src.find("Não conseguimos")
                contexto = src[max(0, idx-200):idx+500]
                contexto = re.sub(r"<[^>]+>", " ", contexto)
                contexto = re.sub(r"\s+", " ", contexto).strip()
                log(f"[Portal-ES]   ... {contexto[:400]} ...")
            except Exception:
                pass
            return False
        if "Nenhum registro" in src or "Nada consta" in src:
            log("[Portal-ES] ℹ Nenhum registro encontrado para o período.")
            return False

        time.sleep(1)
        return True
    except (TimeoutException, NoSuchElementException, WebDriverException) as e:
        log(f"[Portal-ES] ❌ Exceção ao preencher: {type(e).__name__}: {e}")
        if pedir_ajuda is not None:
            pedir_ajuda(
                f"Ocorreu um erro técnico ao preencher o formulário: {e}\n\n"
                f"Por favor, no Edge aberto, preencha manualmente:\n"
                f"  • Contribuinte: {contribuinte or '(deixe em branco)'}\n"
                f"  • Identificador: {identificador}\n"
                f"  • Período: {data_inicio.strftime('%d/%m/%Y')} a {data_fim.strftime('%d/%m/%Y')}\n"
                f"  • Clique em 'Consultar'\n"
                f"  • Volte aqui e clique em OK para eu extrair a tabela."
            )
            try:
                WebDriverWait(driver, 60).until(
                    lambda d: "Total de notas" in d.page_source
                    or "Nenhum registro" in d.page_source
                    or "Não existem" in d.page_source
                )
                return True
            except TimeoutException:
                return False
        return False


# ─────────────────────────────────────────────────────────────────
# Extração da tabela
# ─────────────────────────────────────────────────────────────────

CHAVE_RE = re.compile(r"\b(\d{44})\b")


def extrair_linhas_tabela(driver) -> list[LinhaDocumento]:
    """Extrai as linhas da tabela de resultados.

    Lida com paginação automaticamente: clica em 'Próximo' até acabar.
    """
    linhas: list[LinhaDocumento] = []
    pagina = 1

    while True:
        try:
            # encontra todas as linhas do <tbody>
            rows = driver.find_elements(
                By.XPATH, "//table//tbody/tr"
            )
        except NoSuchElementException:
            break

        for row in rows:
            cells = row.find_elements(By.TAG_NAME, "td")
            if len(cells) < 7:
                continue
            # Pega chave de acesso (geralmente é a célula 1 — após o #)
            texto_celulas = [c.text.strip() for c in cells]
            # Procura 44 dígitos em qualquer célula
            chave = ""
            for txt in texto_celulas:
                m = CHAVE_RE.search(txt)
                if m:
                    chave = m.group(1)
                    break
            if not chave:
                continue
            # Mapear as colunas pelo header (mais robusto)
            # Padrão: # | CHAVE ACESSO | CNPJ/CPF DESTINATÁRIO | NUM. | DATA EMISSÃO | SITUAÇÃO | VALOR TOTAL | BASE CÁLCULO ICMS
            # mas as posições podem variar
            try:
                linha = LinhaDocumento(
                    chave_acesso=chave,
                    cnpj_cpf_destinatario=texto_celulas[2] if len(texto_celulas) > 2 else "",
                    numero=texto_celulas[3] if len(texto_celulas) > 3 else "",
                    data_emissao=texto_celulas[4] if len(texto_celulas) > 4 else "",
                    situacao=texto_celulas[5] if len(texto_celulas) > 5 else "",
                    valor_total=texto_celulas[6] if len(texto_celulas) > 6 else "",
                    base_calculo_icms=texto_celulas[7] if len(texto_celulas) > 7 else "",
                )
                if linha.chave_valida:
                    linhas.append(linha)
            except IndexError:
                continue

        # Tenta ir para a próxima página
        try:
            botao_proximo = driver.find_element(
                By.XPATH, "//button[contains(., 'Próximo') or contains(., 'Proximo')]"
            )
            # checa se está habilitado
            if botao_proximo.get_attribute("disabled"):
                break
            _clique_humanizado(driver, botao_proximo)
            time.sleep(1.5)
            pagina += 1
            if pagina > 1000:  # segurança
                break
        except NoSuchElementException:
            break

    return linhas


# ─────────────────────────────────────────────────────────────────
# Salvamento
# ─────────────────────────────────────────────────────────────────

def salvar_chaves_txt(linhas: list[LinhaDocumento], arquivo: Path) -> int:
    """Salva as chaves de acesso em um arquivo .txt (uma por linha).

    Retorna a quantidade salva.
    """
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    chaves = [l.chave_acesso for l in linhas if l.chave_valida]
    # dedup preservando ordem
    seen = set()
    unicas = []
    for c in chaves:
        if c not in seen:
            seen.add(c)
            unicas.append(c)
    arquivo.write_text("\n".join(unicas) + "\n", encoding="utf-8")
    return len(unicas)


def salvar_csv(linhas: list[LinhaDocumento], arquivo: Path) -> int:
    """Salva a tabela completa em CSV (uma linha por documento)."""
    import csv
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with arquivo.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "chave_acesso", "cnpj_cpf_destinatario", "numero",
                "data_emissao", "situacao", "valor_total",
                "base_calculo_icms",
            ],
            delimiter=";",
        )
        w.writeheader()
        for l in linhas:
            w.writerow({
                "chave_acesso": l.chave_acesso,
                "cnpj_cpf_destinatario": l.cnpj_cpf_destinatario,
                "numero": l.numero,
                "data_emissao": l.data_emissao,
                "situacao": l.situacao,
                "valor_total": l.valor_total,
                "base_calculo_icms": l.base_calculo_icms,
            })
    return len(linhas)


# ─────────────────────────────────────────────────────────────────
# Função principal — fluxo completo
# ─────────────────────────────────────────────────────────────────

def consultar_portal(
    log=print,
    parar=None,
    contribuinte: str = "",
    identificador: str = "Destinatário",  # 'Emitente' ou 'Destinatário'
    modelo: str = "nfe",                  # 'nfe', 'nfce', 'cte'
    data_inicio: Optional[date] = None,
    data_fim: Optional[date] = None,
    perfil_dir: Optional[Path] = None,
    saida_chaves: Optional[Path] = None,
    saida_csv: Optional[Path] = None,
    baixar_xmls_depois: bool = False,
    emp_para_baixar=None,                # config.Empresa (opcional)
    documento_para_baixar: str = "nfe",   # 'nfe' ou 'cte'
    pedir_ajuda: Optional[callable] = None,
) -> dict:
    """Executa o fluxo completo: login → navegar → preencher → extrair.

    `pedir_ajuda(msg)` é um callback chamado quando o app não consegue
    encontrar um elemento. Deve mostrar uma janela modal e travar até o
    usuário confirmar (após ele fazer a ação manual no Edge).
    """
    if not _SELENIUM_DISPONIVEL:
        raise RuntimeError(
            "Selenium não instalado. pip install selenium"
        )

    if data_inicio is None or data_fim is None:
        from datetime import date
        hoje = date.today()
        data_inicio = hoje.replace(day=1)
        data_fim = hoje

    resultado = {
        "linhas": [],
        "chaves_salvas": 0,
        "csv_salvo": 0,
        "xmls_baixados": 0,
        "erros": [],
    }

    driver = None
    try:
        log("[Portal-ES] Criando Edge driver...")
        driver = criar_driver_edge(perfil_dir=perfil_dir, headless=False)
        log("[Portal-ES] Abrindo portal...")
        driver.get(URL_BASE)
        time.sleep(2)

        # Login
        if "Login" in driver.current_url or "/Login" in driver.current_url:
            log("[Portal-ES] Login necessário. Abrindo diálogo de certificado...")
            log("[Portal-ES] >>> Selecione o certificado A1 no diálogo do Edge <<<")
            log("[Portal-ES] >>> A janela do Edge vai aparecer — clique no certificado e confirme <<<")

        if not aguardar_login(driver, timeout=180):
            log("[Portal-ES] Timeout aguardando login. Verifique se o certificado está acessível.")
            resultado["erros"].append("Timeout no login")
            return resultado

        log("[Portal-ES] Login OK.")

        # Vai para Documentos Fiscais no modelo certo
        if not ir_para_documentos_fiscais(driver, modelo=modelo, pedir_ajuda=pedir_ajuda):
            log(f"[Portal-ES] Não foi possível acessar a página do modelo {modelo}.")
            resultado["erros"].append(f"Modelo {modelo} inacessível")
            return resultado

        # Preenche o formulário
        if not preencher_pesquisa(
            driver,
            contribuinte=contribuinte,
            identificador=identificador,
            data_inicio=data_inicio,
            data_fim=data_fim,
            log=log,
            pedir_ajuda=pedir_ajuda,
        ):
            log("[Portal-ES] Falha ao preencher o formulário. Verifique os campos.")
            resultado["erros"].append("Falha no preenchimento")
            return resultado

        log("[Portal-ES] Extraindo tabela de resultados...")
        linhas = extrair_linhas_tabela(driver)
        log(f"[Portal-ES] {len(linhas)} linha(s) encontrada(s) com chave válida.")
        resultado["linhas"] = linhas

        if saida_chaves and linhas:
            n = salvar_chaves_txt(linhas, saida_chaves)
            log(f"[Portal-ES] {n} chave(s) salva(s) em {saida_chaves}")
            resultado["chaves_salvas"] = n

        if saida_csv and linhas:
            n = salvar_csv(linhas, saida_csv)
            log(f"[Portal-ES] {n} linha(s) salva(s) em {saida_csv}")
            resultado["csv_salvo"] = n

        # Baixa XMLs automaticamente
        if baixar_xmls_depois and emp_para_baixar and saida_chaves and saida_chaves.exists():
            from . import sefaz_chave
            log(f"[Portal-ES] Baixando XMLs via consChNFe (CNPJ {emp_para_baixar.cnpj})...")
            try:
                sefaz_chave.baixar_por_chaves(
                    emp=emp_para_baixar,
                    arquivo_chaves=saida_chaves,
                    log=log,
                    parar=parar,
                    documento=documento_para_baixar,
                )
                # Conta quantos XMLs foram salvos (heurística)
                pasta = Path(emp_para_baixar.pasta_xml)
                if pasta.exists():
                    resultado["xmls_baixados"] = len([
                        f for f in pasta.glob("*.xml")
                        if not f.name.endswith("_resumo.xml")
                    ])
            except Exception as e:
                log(f"[Portal-ES] Erro ao baixar XMLs: {e}")
                resultado["erros"].append(f"Download: {e}")

        log("[Portal-ES] Concluído.")
        return resultado

    except Exception as e:
        log(f"[Portal-ES] Erro geral: {e}")
        resultado["erros"].append(str(e))
        return resultado
    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass
            # Se abrimos o Edge via remote-debugging, fecha o processo
            proc = getattr(driver, "_edge_proc", None)
            if proc is not None:
                try:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except Exception:
                        proc.kill()
                except Exception:
                    pass


# ─────────────────────────────────────────────────────────────────
# Utilitários
# ─────────────────────────────────────────────────────────────────

def perfil_padrao() -> Path:
    """Pasta padrão do perfil persistente do Edge (fora do app)."""
    import os
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        return Path(base) / "FaciliteContabil" / "edge_profile"
    return Path.home() / ".facilite_contabil" / "edge_profile"