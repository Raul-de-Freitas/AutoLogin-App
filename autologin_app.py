import sys
import os
import time
import logging
import threading
from PIL import Image
import pystray
import pyautogui
import win32gui
import win32con
import pyperclip

# --- CONFIGURAÇÃO ---
TARGET_WINDOW_TITLE = "Controle de acesso ao Rastreador Oficial"
CREDENTIALS_FILE = "credenciais.txt"
ICON_FILE = "icon.ico"
CHECK_INTERVAL_SECONDS = 0.5
# --- FIM DA CONFIGURAÇÃO ---

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s', stream=sys.stdout)

# ---- A FUNÇÃO ----
def resource_path(relative_path):
    """ Retorna o caminho absoluto para o recurso, funcionando tanto no script quanto no .exe congelado."""
    try:
        # PyInstaller cria uma pasta temporária e armazena o caminho em _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

# Carregamos a imagem do ícone usando a nova função resource_path
try:
    ICON_PATH = resource_path(ICON_FILE)
    CUSTOM_ICON_IMAGE = Image.open(ICON_PATH)
except FileNotFoundError:
    logging.error(f"Arquivo do ícone '{ICON_FILE}' não encontrado! O arquivo precisa ser empacotado com o PyInstaller.")
    sys.exit(1)

def get_credentials_from_file(filename):
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            lines = f.read().splitlines()
        if len(lines) >= 2: return lines[0], lines[1]
    except FileNotFoundError:

        cred_path = resource_path(filename)
        with open(cred_path, 'r', encoding='utf-8') as f:
            lines = f.read().splitlines()
        if len(lines) >= 2: return lines[0], lines[1]
    logging.error(f"Arquivo de credenciais '{filename}' não encontrado."); sys.exit(1)


def find_window_and_login(username, password):
    hwnd = win32gui.FindWindow(None, TARGET_WINDOW_TITLE)
    if not hwnd: return False
    logging.info(f"✅ Janela encontrada. Iniciando login rápido em background.")
    try:
        # Importar APIs adicionais do Windows
        import win32api
        import win32process
        import win32con

        # Verificar se a janela está minimizada e restaurá-la se necessário
        # (sem trazer para frente)
        if win32gui.IsIconic(hwnd):
            # SW_SHOWNOACTIVATE = 4: Mostra a janela sem ativá-la
            win32gui.ShowWindow(hwnd, 4)
            time.sleep(0.2)

        # Obter posições relativas dentro da janela
        rect = win32gui.GetWindowRect(hwnd)
        client_rect = win32gui.GetClientRect(hwnd)
        width = client_rect[2] - client_rect[0]
        height = client_rect[3] - client_rect[1]

        # Calcular posições para os campos (ajuste conforme necessário)
        username_x = width // 2
        username_y = height // 2 - 20

        # Converter para coordenadas de tela
        screen_x = rect[0] + username_x
        screen_y = rect[1] + username_y

        # Método 1: Enviar mensagens diretamente para a janela
        # Converter para coordenadas relativas à janela cliente
        lParam = win32api.MAKELONG(username_x, username_y)

        # Enviar mensagem de clique para o campo de usuário
        win32gui.PostMessage(hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lParam)
        time.sleep(0.05)
        win32gui.PostMessage(hwnd, win32con.WM_LBUTTONUP, 0, lParam)
        time.sleep(0.2)

        # Método 2: Usar SendInput para simular teclas sem perturbar o foco atual
        # Definir estruturas para SendInput
        import ctypes

        # Definir constantes
        KEYEVENTF_KEYUP = 0x0002
        INPUT_KEYBOARD = 1

        # Estrutura para entrada de teclado
        class KeyBdInput(ctypes.Structure):
            _fields_ = [
                ("wVk", ctypes.c_ushort),
                ("wScan", ctypes.c_ushort),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))
            ]

        class HardwareInput(ctypes.Structure):
            _fields_ = [
                ("uMsg", ctypes.c_ulong),
                ("wParamL", ctypes.c_short),
                ("wParamH", ctypes.c_ushort)
            ]

        class MouseInput(ctypes.Structure):
            _fields_ = [
                ("dx", ctypes.c_long),
                ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))
            ]

        class InputI(ctypes.Union):
            _fields_ = [
                ("ki", KeyBdInput),
                ("mi", MouseInput),
                ("hi", HardwareInput)
            ]

        class Input(ctypes.Structure):
            _fields_ = [
                ("type", ctypes.c_ulong),
                ("ii", InputI)
            ]

        # Salvar o handle da janela atual com foco
        foreground_hwnd = win32gui.GetForegroundWindow()

        # Temporariamente dar foco à janela para que as teclas sejam enviadas a ela
        # Anexar threads para permitir manipulação do foco
        current_thread = win32api.GetCurrentThreadId()
        target_thread = win32process.GetWindowThreadProcessId(hwnd)[0]
        foreground_thread = win32process.GetWindowThreadProcessId(foreground_hwnd)[0]

        try:
            # Anexar threads
            if current_thread != target_thread:
                win32process.AttachThreadInput(current_thread, target_thread, True)
            if current_thread != foreground_thread:
                win32process.AttachThreadInput(current_thread, foreground_thread, True)

            # Dar foco à janela de login temporariamente
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.2)

            # Preencher usuário
            pyperclip.copy(username)
            ctypes.windll.user32.keybd_event(0x11, 0, 0, 0)  # CTRL down
            ctypes.windll.user32.keybd_event(0x56, 0, 0, 0)  # V down
            time.sleep(0.05)
            ctypes.windll.user32.keybd_event(0x56, 0, KEYEVENTF_KEYUP, 0)  # V up
            ctypes.windll.user32.keybd_event(0x11, 0, KEYEVENTF_KEYUP, 0)  # CTRL up
            time.sleep(0.1)

            # Tab
            ctypes.windll.user32.keybd_event(0x09, 0, 0, 0)  # TAB down
            time.sleep(0.05)
            ctypes.windll.user32.keybd_event(0x09, 0, KEYEVENTF_KEYUP, 0)  # TAB up
            time.sleep(0.1)

            # Preencher senha
            pyperclip.copy(password)
            ctypes.windll.user32.keybd_event(0x11, 0, 0, 0)  # CTRL down
            ctypes.windll.user32.keybd_event(0x56, 0, 0, 0)  # V down
            time.sleep(0.05)
            ctypes.windll.user32.keybd_event(0x56, 0, KEYEVENTF_KEYUP, 0)  # V up
            ctypes.windll.user32.keybd_event(0x11, 0, KEYEVENTF_KEYUP, 0)  # CTRL up
            time.sleep(0.1)

            # Limpar área de transferência
            pyperclip.copy('')

            # Enter
            ctypes.windll.user32.keybd_event(0x0D, 0, 0, 0)  # ENTER down
            time.sleep(0.05)
            ctypes.windll.user32.keybd_event(0x0D, 0, KEYEVENTF_KEYUP, 0)  # ENTER up

            # Restaurar o foco para a janela anterior
            if foreground_hwnd and foreground_hwnd != hwnd:
                win32gui.SetForegroundWindow(foreground_hwnd)

        finally:
            # Desanexar threads
            if current_thread != target_thread:
                win32process.AttachThreadInput(current_thread, target_thread, False)
            if current_thread != foreground_thread:
                win32process.AttachThreadInput(current_thread, foreground_thread, False)

        logging.info("✔️ Login rápido enviado em background!")
        return True
    except Exception as e:
        logging.error(f"   -> Falha na interação rápida. Erro: {e}")
        return False

def main_loop(username, password, icon):
    processed_handle = None
    while icon.visible:
        try:
            current_handle = win32gui.FindWindow(None, TARGET_WINDOW_TITLE)
            if current_handle and current_handle != processed_handle:
                # Pequena pausa para garantir que a janela esteja totalmente carregada
                time.sleep(0.5)
                if find_window_and_login(username, password):
                    processed_handle = current_handle
                    # Aguardar um pouco mais para garantir que o login seja processado
                    time.sleep(1.0)
            elif not current_handle and processed_handle:
                logging.info("Resetando para monitorar novamente.")
                processed_handle = None
            time.sleep(CHECK_INTERVAL_SECONDS)
        except Exception as e:
            logging.error(f"Erro no loop principal: {e}")
            time.sleep(5)
    logging.info("🛑 Monitoramento finalizado.")

def setup_and_start_monitoring(icon):
    icon.visible = True
    icon.icon = CUSTOM_ICON_IMAGE
    user, pwd = get_credentials_from_file(CREDENTIALS_FILE)
    monitor_thread = threading.Thread(target=main_loop, args=(user, pwd, icon), daemon=True)
    monitor_thread.start()
    logging.info("🚀 Monitoramento iniciado.")

if __name__ == "__main__":
    logging.info("Iniciando aplicação AutoLogin...")
    user, _ = get_credentials_from_file(CREDENTIALS_FILE)
    menu = pystray.Menu(pystray.MenuItem(f"Usuário: {user}", None, enabled=False), pystray.MenuItem("Fechar", lambda icon, item: icon.stop()))
    icon = pystray.Icon("autologin_app", icon=CUSTOM_ICON_IMAGE, title="AutoLogin App", menu=menu)
    icon.run(setup=setup_and_start_monitoring)
    logging.info("Aplicação encerrada pelo usuário.")