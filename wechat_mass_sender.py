#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
ZeroDawn（零启）群发助手

半自动微信群发工具。程序不自动搜索微信：个人联系人自动搜索打开，
微信群由你在微信搜索结果里手动点选；工具负责点击输入框、粘贴消息、
人工核对后发送。所有提示与按钮内嵌在主窗口中。

重要提醒：
1. 本工具不属于微信官方，自动化操作个人微信存在账号受限/封禁风险，
   请低频、小批量、用于正当场景，勿用于营销轰炸。
2. 每条发送前都会让你核对，请确认微信窗口中的聊天对象与消息内容。
3. 紧急停止：把鼠标快速移到屏幕【左上角】触发安全保护。

依赖：pyautogui, pyperclip
"""
import ctypes
import ctypes.wintypes
import json
import os
import queue
import random
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
import pyautogui
import pyperclip
APP_TITLE = 'ZeroDawn（零启）群发助手'
APP_VERSION = '1.0.0'
def _app_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    else:
        return os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(_app_dir(), 'config.json')
WECHAT_EXE_NAMES = ('wechat.exe', 'weixin.exe')
def resource_path(rel):
    """打包成 exe 后也能找到资源文件（图标、启动画面）。"""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)
COLOR_BG = '#F0F0F0'
COLOR_CARD = '#FFFFFF'
COLOR_INPUT = '#FFFFFF'
COLOR_BORDER = '#C8C8C8'
COLOR_ACCENT = '#5B7CFA'
COLOR_ACCENT_DARK = '#3D5CE0'
COLOR_TEXT = '#1F1F1F'
COLOR_TEXT_DIM = '#666666'
COLOR_OK = '#1a7f37'
COLOR_ERR = '#cf222e'
COLOR_INFO = '#0969da'
COLOR_WARN = '#9a6700'
FONT = ('Microsoft YaHei UI', 10)
FONT_BOLD = ('Microsoft YaHei UI', 10, 'bold')
FONT_TITLE = ('Microsoft YaHei UI', 13, 'bold')
def set_dpi_aware():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
def _window_process_name(hwnd):
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    pid = ctypes.wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return None
    PROCESS_QUERY_LIMITED_INFORMATION = 4096
    hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not hproc:
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = ctypes.wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(hproc)
def find_wechat_window():
    user32 = ctypes.windll.user32
    own_pid = os.getpid()
    matches = []
    def enum_proc(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        else:
            pid = ctypes.wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == own_pid:
                return True
            else:
                proc_name = _window_process_name(hwnd)
                title = ''
                n = user32.GetWindowTextLengthW(hwnd)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    user32.GetWindowTextW(hwnd, buf, n + 1)
                    title = buf.value
                is_proc_match = proc_name in WECHAT_EXE_NAMES
                is_title_match = '微信' in title and '企业微信' not in title and ('微信群发' not in title)
                if is_proc_match or is_title_match:
                    rect = ctypes.wintypes.RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(rect))
                    area = (rect.right - rect.left) * (rect.bottom - rect.top)
                    matches.append((hwnd, area, is_proc_match))
                return True
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
    user32.EnumWindows(EnumWindowsProc(enum_proc), 0)
    if not matches:
        return
    else:
        proc_matches = [m for m in matches if m[2]]
        pool = proc_matches if proc_matches else matches
        pool.sort(key=lambda m: m[1], reverse=True)
        return pool[0][0]
def get_window_rect(hwnd):
    rect = ctypes.wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect
def activate_window(hwnd):
    user32 = ctypes.windll.user32
    user32.ShowWindow(hwnd, 9)
    user32.keybd_event(18, 0, 0, 0)
    user32.keybd_event(18, 0, 2, 0)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.4)
class WeChatController:
    """个人联系人自动搜索；群聊由用户手动点选。"""
    def __init__(self):
        self.hwnd = None
    def ensure_window(self):
        hwnd = find_wechat_window()
        if not hwnd:
            raise RuntimeError('未找到微信窗口，请先打开并登录微信客户端')
        else:
            self.hwnd = hwnd
            activate_window(hwnd)
            return hwnd
    def click_search_box(self, pos):
        """点击微信顶部的搜索框。pos 为用户校准坐标；未校准时用相对位置。"""
        if pos:
            pyautogui.click(int(pos[0]), int(pos[1]))
        else:
            rect = get_window_rect(self.hwnd)
            x = rect.left + int((rect.right - rect.left) * 0.22)
            y = rect.top + 55
            pyautogui.click(x, y)
        time.sleep(0.6)
    def type_name(self, name):
        """在搜索框中输入名称（不回车），让微信弹出搜索结果。"""
        pyautogui.hotkey('ctrl', 'a')
        time.sleep(0.1)
        pyperclip.copy(name)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.9)
    def press_enter_open(self):
        """按回车，打开第一个搜索结果。"""
        pyautogui.press('enter')
        time.sleep(0.8)
    def click_input_box(self, pos):
        """点击微信消息输入框。pos 为用户校准坐标；未校准时用底部启发式。"""
        if pos:
            pyautogui.click(int(pos[0]), int(pos[1]))
        else:
            rect = get_window_rect(self.hwnd)
            x = rect.left + (rect.right - rect.left) // 2
            y = rect.bottom - 120
            pyautogui.click(x, y)
        time.sleep(0.4)
    def paste_message(self, message):
        pyperclip.copy(message)
        pyautogui.hotkey('ctrl', 'a')
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.3)
    def paste_images(self, image_paths):
        """把图片文件复制到剪贴板并粘贴进微信输入框（支持多张）。\n\n        原理：PowerShell 把图片文件作为文件对象放入剪贴板，\n        微信输入框支持直接粘贴图片文件（会显示为待发送的图片），随后回车发送。\n        """
        for path in image_paths:
            if not os.path.exists(path):
                raise RuntimeError(f'图片不存在: {path}')
            else:
                try:
                    creationflags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
                    subprocess.run(['powershell', '-NoProfile', '-Command', f'Set-Clipboard -Path \'{path}\''], check=True, capture_output=True, creationflags=creationflags, timeout=15)
                except Exception as e:
                    raise RuntimeError(f'复制图片到剪贴板失败: {path} ({e})')
                time.sleep(0.5)
                pyautogui.hotkey('ctrl', 'v')
                time.sleep(0.6)
        time.sleep(0.3)
    def send(self, use_ctrl_enter):
        if use_ctrl_enter:
            pyautogui.hotkey('ctrl', 'enter')
        else:
            pyautogui.press('enter')
        time.sleep(0.5)
class App:
    def __init__(self, root):
        self.root = root
        root.title(APP_TITLE)
        self.cfg = self.load_config()
        self.controller = WeChatController()
        self.running = False
        self.stop_event = threading.Event()
        self.sender_thread = None
        self.log_queue = queue.Queue()
        self.panel_queue = queue.Queue()
        self.panel_result = {}
        self.build_ui()
        self._fit_window(root)
        self.poll_ui_queues()
        self.check_wechat_status()
    def _fit_window(self, root):
        """让窗口尺寸完全按内容需求来，屏幕放得下就全部显示（含底部按钮）。"""
        root.update_idletasks()
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        req_w = root.winfo_reqwidth()
        req_h = root.winfo_reqheight()
        win_w = min(req_w, screen_w - 30)
        win_h = min(req_h, screen_h - 30)
        x = max(0, (screen_w - win_w) // 2)
        y = max(0, (screen_h - win_h) // 2 - 10)
        root.geometry(f'{win_w}x{win_h}+{x}+{y}')
        root.minsize(min(700, win_w), min(560, win_h))
    def _refit_window(self):
        """面板显示/隐藏后重新适配窗口，保证操作面板按钮完整可见。"""
        try:
            self.root.update_idletasks()
            screen_h = self.root.winfo_screenheight()
            req_h = self.root.winfo_reqheight()
            req_w = self.root.winfo_reqwidth()
            win_h = min(req_h, screen_h - 30)
            win_w = min(req_w, self.root.winfo_screenwidth() - 30)
            x = max(0, (self.root.winfo_screenwidth() - win_w) // 2)
            y = max(0, (screen_h - win_h) // 2 - 10)
            self.root.geometry(f'{win_w}x{win_h}+{x}+{y}')
        except Exception:
            return
    def build_ui(self):
        # ***<module>.App.build_ui: Failure: Compilation Error
        self._apply_theme()
        pad = {'padx': 8, 'pady': 4}
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill='both', expand=True)
        main.columnconfigure(0, weight=1)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(0, weight=0)
        main.rowconfigure(1, weight=0)
        main.rowconfigure(2, weight=6, minsize=200)
        main.rowconfigure(3, weight=3, minsize=90)
        main.rowconfigure(4, weight=0)
        main.rowconfigure(5, weight=0)
        main.rowconfigure(6, weight=0)
        main.rowconfigure(7, weight=2, minsize=100)
        brand = ttk.Frame(main)
        brand.grid(row=0, column=0, columnspan=2, sticky='ew', **pad)
        try:
            logo_img = tk.PhotoImage(file=resource_path(os.path.join('assets', 'logo.png')))
            self._logo_img = logo_img
            logo_lbl = ttk.Label(brand, image=logo_img)
            logo_lbl.pack(side='left', padx=(2, 10))
        except Exception:
            pass
        ttk.Label(brand, text=APP_TITLE, font=('Microsoft YaHei UI', 14, 'bold'), foreground=COLOR_TEXT).pack(side='left')
        ttk.Label(brand, text='v' + APP_VERSION, font=('Microsoft YaHei UI', 9), foreground=COLOR_TEXT_DIM).pack(side='left', padx=(8, 0))
        status_row = ttk.Frame(main)
        status_row.grid(row=1, column=0, columnspan=2, sticky='ew', **pad)
        self.status_label = ttk.Label(status_row, text='微信状态：检测中…', foreground=COLOR_TEXT_DIM)
        self.status_label.pack(side='left')
        ttk.Button(status_row, text='重新检测', command=self.check_wechat_status).pack(side='left', padx=8)
        ttk.Label(status_row, text='个人=自动搜索  群=你点选  发送前必核对', foreground=COLOR_TEXT_DIM).pack(side='right')
        notebook = ttk.Notebook(main)
        notebook.grid(row=2, column=0, columnspan=2, sticky='nsew', **pad)
        tab_personal = ttk.Frame(notebook, padding=4)
        notebook.add(tab_personal, text='个人联系人')
        tab_personal.rowconfigure(0, weight=1)
        tab_personal.columnconfigure(0, weight=1)
        self.contacts_text = scrolledtext.ScrolledText(tab_personal, height=6, wrap='none', bg='#FFFFFF', fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief='sunken', borderwidth=1)
        self.contacts_text.grid(row=0, column=0, sticky='nsew', padx=6, pady=4)
        btn_row1 = ttk.Frame(tab_personal)
        btn_row1.grid(row=1, column=0, sticky='ew', padx=6, pady=(0, 6))
        ttk.Button(btn_row1, text='从文件导入名单', command=lambda: self.import_contacts(self.contacts_text)).pack(side='left')
        ttk.Button(btn_row1, text='清空', command=lambda: self.contacts_text.delete('1.0', 'end')).pack(side='left', padx=6)
        ttk.Label(btn_row1, text='每行一个（仅用于提示你打开谁）', foreground=COLOR_TEXT_DIM).pack(side='left', padx=6)
        tab_group = ttk.Frame(notebook, padding=4)
        notebook.add(tab_group, text='微信群')
        tab_group.rowconfigure(0, weight=1)
        tab_group.columnconfigure(0, weight=1)
        self.groups_text = scrolledtext.ScrolledText(tab_group, height=6, wrap='none', bg='#FFFFFF', fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief='sunken', borderwidth=1)
        self.groups_text.grid(row=0, column=0, sticky='nsew', padx=6, pady=4)
        btn_row2 = ttk.Frame(tab_group)
        btn_row2.grid(row=1, column=0, sticky='ew', padx=6, pady=(0, 6))
        ttk.Button(btn_row2, text='从文件导入群名单', command=lambda: self.import_contacts(self.groups_text)).pack(side='left')
        ttk.Button(btn_row2, text='清空', command=lambda: self.groups_text.delete('1.0', 'end')).pack(side='left', padx=6)
        ttk.Label(btn_row2, text='每行一个群名（仅用于提示你打开哪个群）', foreground=COLOR_TEXT_DIM).pack(side='left', padx=6)
        right = ttk.LabelFrame(main, text='要发送的内容（消息文字 + 可选图片）')
        right.grid(row=3, column=0, columnspan=2, sticky='nsew', **pad)
        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)
        self.message_text = scrolledtext.ScrolledText(right, height=4, wrap='word', bg='#FFFFFF', fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief='sunken', borderwidth=1)
        self.message_text.grid(row=0, column=0, sticky='nsew', padx=6, pady=(6, 2))
        img_frame = ttk.Frame(right)
        img_frame.grid(row=1, column=0, sticky='ew', padx=6, pady=(0, 2))
        ttk.Button(img_frame, text='选择图片…', command=self.choose_images).pack(side='left')
        ttk.Button(img_frame, text='清空图片', command=lambda: self.images_text.delete('1.0', 'end')).pack(side='left', padx=6)
        ttk.Label(img_frame, text='每行一个图片路径，与文字一起发送', foreground=COLOR_TEXT_DIM).pack(side='left', padx=6)
        self.images_text = scrolledtext.ScrolledText(right, height=2, wrap='none', bg='#FFFFFF', fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief='sunken', borderwidth=1)
        self.images_text.grid(row=2, column=0, sticky='nsew', padx=6, pady=(0, 6))
        settings = ttk.LabelFrame(main, text='发送设置')
        settings.grid(row=4, column=0, columnspan=2, sticky='ew', **pad)
        settings.columnconfigure(7, weight=1)
        ttk.Label(settings, text='每条间隔(秒):').grid(row=0, column=0, sticky='e', padx=6, pady=6)
        self.interval_var = tk.StringVar(value='3')
        ttk.Spinbox(settings, from_=0, to=120, increment=1, textvariable=self.interval_var, width=6).grid(row=0, column=1, padx=(0, 12))
        ttk.Label(settings, text='随机抖动(秒):').grid(row=0, column=2, sticky='e', padx=6)
        self.jitter_var = tk.StringVar(value='2')
        ttk.Spinbox(settings, from_=0, to=60, increment=1, textvariable=self.jitter_var, width=6).grid(row=0, column=3, padx=(0, 12))
        ttk.Label(settings, text='发送按键:').grid(row=0, column=4, sticky='e', padx=6)
        self.send_mode_var = tk.StringVar(value='enter')
        ttk.Radiobutton(settings, text='Enter', variable=self.send_mode_var, value='enter').grid(row=0, column=5, sticky='w')
        ttk.Radiobutton(settings, text='Ctrl+Enter', variable=self.send_mode_var, value='ctrl_enter').grid(row=0, column=6, sticky='w', padx=(4, 0))
        ctrl = ttk.Frame(main)
        ctrl.grid(row=5, column=0, columnspan=2, sticky='ew', **pad)
        self.calib_search_btn = ttk.Button(ctrl, text='校准搜索框(个人用)', command=self.calibrate_search)
        self.calib_search_btn.pack(side='left')
        self.calib_search_label = ttk.Label(ctrl, text=self.pos_label_text('search_pos'), foreground=COLOR_TEXT_DIM)
        self.calib_search_label.pack(side='left', padx=8)
        self.calib_input_btn = ttk.Button(ctrl, text='校准输入框', command=self.calibrate_input)
        self.calib_input_btn.pack(side='left', padx=(12, 0))
        self.calib_input_label = ttk.Label(ctrl, text=self.pos_label_text('input_pos'), foreground=COLOR_TEXT_DIM)
        self.calib_input_label.pack(side='left', padx=8)
        self.start_btn = ttk.Button(ctrl, text='🚀 开始发送', command=self.start_sending, style='Accent.TButton')
        self.start_btn.pack(side='right')
        self.stop_btn = ttk.Button(ctrl, text='停止', command=self.request_stop, state='disabled', style='Danger.TButton')
        self.stop_btn.pack(side='right', padx=6)
        self.panel_frame = ttk.LabelFrame(main, text='请操作', padding=8)
        self.panel_frame.grid(row=6, column=0, columnspan=2, sticky='ew', **pad)
        title_row = ttk.Frame(self.panel_frame)
        title_row.pack(anchor='w', fill='x', pady=(0, 2))
        self.panel_title = ttk.Label(title_row, text='', font=('Microsoft YaHei UI', 12, 'bold'))
        self.panel_title.pack(side='left')
        self.panel_status = ttk.Label(title_row, text='', font=('Microsoft YaHei UI', 10, 'bold'))
        self.panel_status.pack(side='left', padx=(12, 0))
        self.panel_info = ttk.Label(self.panel_frame, text='', font=('Microsoft YaHei UI', 10), foreground=COLOR_TEXT_DIM, justify='left', wraplength=680)
        self.panel_info.pack(anchor='w', pady=(0, 6))
        self.panel_btns = ttk.Frame(self.panel_frame)
        self.panel_btns.pack(anchor='w')
        self.panel_btn1 = ttk.Button(self.panel_btns, style='Accent.TButton')
        self.panel_btn2 = ttk.Button(self.panel_btns)
        self.panel_btn3 = ttk.Button(self.panel_btns, style='Danger.TButton')
        self.panel_btn1.pack(side='left', padx=4)
        self.panel_btn2.pack(side='left', padx=4)
        self.panel_btn3.pack(side='left', padx=4)
        self.panel_hint = ttk.Label(self.panel_btns, text='   [Enter=确认/发送  Esc=跳过]', foreground=COLOR_TEXT_DIM)
        self.panel_hint.pack(side='left', padx=(16, 0))
        self.panel_frame.grid_remove()
        log_frame = ttk.LabelFrame(main, text='运行日志')
        log_frame.grid(row=7, column=0, columnspan=2, sticky='nsew', **pad)
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)
        self.log_text = scrolledtext.ScrolledText(log_frame, height=5, state='disabled', wrap='word', bg='#FFFFFF', fg=COLOR_TEXT, insertbackground=COLOR_TEXT, relief='sunken', borderwidth=1)
        self.log_text.grid(row=0, column=0, sticky='nsew', padx=6, pady=6)
        self.log_text.tag_configure('ok', foreground=COLOR_OK)
        self.log_text.tag_configure('err', foreground=COLOR_ERR)
        self.log_text.tag_configure('info', foreground=COLOR_INFO)
    def _apply_theme(self):
        """配置浅色清爽主题的 ttk 样式。"""
        style = ttk.Style(self.root)
        try:
            style.theme_use('clam')
        except Exception:
            pass
        self.root.configure(bg=COLOR_BG)
        style.configure('.', background=COLOR_BG, foreground=COLOR_TEXT, font=FONT)
        style.configure('TFrame', background=COLOR_BG)
        style.configure('TLabel', background=COLOR_BG, foreground=COLOR_TEXT)
        style.configure('TLabelframe', background=COLOR_CARD, foreground=COLOR_TEXT, bordercolor=COLOR_BORDER, relief='groove')
        style.configure('TLabelframe.Label', background=COLOR_CARD, foreground=COLOR_TEXT, font=FONT_BOLD)
        style.configure('TNotebook', background=COLOR_BG, borderwidth=0)
        style.configure('TNotebook.Tab', background='#E3E3E3', foreground=COLOR_TEXT, padding=(12, 5), borderwidth=0)
        style.map('TNotebook.Tab', background=[('selected', COLOR_ACCENT)], foreground=[('selected', '#FFFFFF')])
        style.configure('TButton', background='#E3E3E3', foreground=COLOR_TEXT, padding=(10, 5), borderwidth=1, focusthickness=0, relief='raised')
        style.map('TButton', background=[('active', '#D0D0D0'), ('disabled', '#F5F5F5')], foreground=[('disabled', '#AAAAAA')])
        style.configure('Accent.TButton', background=COLOR_ACCENT, foreground='#FFFFFF', padding=(18, 9), borderwidth=0, font=('Microsoft YaHei UI', 11, 'bold'))
        style.map('Accent.TButton', background=[('active', COLOR_ACCENT_DARK), ('disabled', '#B0B0B0')], foreground=[('disabled', '#FFFFFF')])
        style.configure('Danger.TButton', background='#D9534F', foreground='#FFFFFF', padding=(12, 5), borderwidth=0)
        style.map('Danger.TButton', background=[('active', '#C9302C'), ('disabled', '#B0B0B0')], foreground=[('disabled', '#FFFFFF')])
        style.configure('TSpinbox', fieldbackground=COLOR_INPUT, foreground=COLOR_TEXT, insertcolor=COLOR_TEXT, arrowcolor=COLOR_TEXT, bordercolor=COLOR_BORDER, relief='sunken')
        style.configure('TRadiobutton', background=COLOR_BG, foreground=COLOR_TEXT)
        style.map('TRadiobutton', background=[('active', COLOR_BG)])
        style.configure('TEntry', fieldbackground=COLOR_INPUT, foreground=COLOR_TEXT, insertcolor=COLOR_TEXT, bordercolor=COLOR_BORDER)
    def pos_label_text(self, key):
        pos = self.cfg.get(key)
        return f'已校准: ({pos[0]}, {pos[1]})' if pos else '未校准（使用自动位置）'
    def check_wechat_status(self):
        hwnd = find_wechat_window()
        if hwnd:
            rect = get_window_rect(hwnd)
            self.status_label.config(text=f'微信状态：已找到 ✓（窗口 {rect.right - rect.left}x{rect.bottom - rect.top}）', foreground=COLOR_OK)
        else:
            self.status_label.config(text='微信状态：未找到 ✗  请先打开并登录微信客户端，然后点“重新检测”', foreground=COLOR_ERR)
    def load_config(self):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}
    def save_config(self):
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.log(f'[错误] 保存配置失败: {e}', 'err')
    def import_contacts(self, text_widget):
        path = filedialog.askopenfilename(
            title='选择名单文件',
            filetypes=[('文本文件', '*.txt'), ('所有文件', '*.*')])
        if not path:
            return
        try:
            raw = open(path, 'rb').read()
            for enc in ('utf-8-sig', 'utf-8', 'gbk'):
                try:
                    text = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                raise ValueError('无法识别文件编码')
        except Exception as e:
            messagebox.showerror('导入失败', str(e))
            return
        text_widget.delete('1.0', 'end')
        text_widget.insert('1.0', text)
        self.log(f'已导入名单文件: {path}')
    def choose_images(self):
        """多选图片文件，填入图片输入区（每行一个路径）。"""
        paths = filedialog.askopenfilenames(title='选择要发送的图片（可多选）', filetypes=[('图片文件', '*.jpg *.jpeg *.png *.gif *.bmp *.webp'), ('所有文件', '*.*')])
        if not paths:
            return
        else:
            self.images_text.delete('1.0', 'end')
            self.images_text.insert('1.0', '\n'.join(paths))
            self.log(f'已选择 {len(paths)} 张图片')
    def calibrate_input(self):
        self._calibrate('input_pos', self.calib_input_label, '消息输入框')
    def calibrate_search(self):
        self._calibrate('search_pos', self.calib_search_label, '顶部搜索框')
    def _calibrate(self, key, label, what):
        if self.running:
            messagebox.showinfo('提示', '请先停止当前发送任务')
            return
        else:
            messagebox.showinfo('校准说明', f'接下来 3 秒内，请把鼠标移动到微信窗口的【{what}】正中间，保持不动。\n\n操作步骤：\n1. 点“确定”后先打开微信，进入一个聊天窗口\n2. 把鼠标放到{what}中央\n3. 等本窗口提示“已记录”即可')
            self.log(f'3 秒后记录鼠标位置，请把鼠标放在微信{what}中央…', 'info')
            self.root.after(3000, self._capture_pos, key, label)
    def _capture_pos(self, key, label):
        x, y = pyautogui.position()
        self.cfg[key] = [int(x), int(y)]
        hwnd = find_wechat_window()
        if hwnd:
            rect = get_window_rect(hwnd)
            self.cfg['wechat_rect'] = [rect.left, rect.top, rect.right, rect.bottom]
        self.save_config()
        label.config(text=self.pos_label_text(key))
        self.log(f'已记录{key}: ({int(x)}, {int(y)})', 'ok')
    def check_wechat_moved(self):
        """比较当前微信窗口位置与校准时记录的位置，返回 (是否移动, 说明文字)。"""
        saved = self.cfg.get('wechat_rect')
        hwnd = find_wechat_window()
        if not saved or not hwnd:
            return (False, '未记录校准时的窗口位置（无法检测）')
        else:
            rect = get_window_rect(hwnd)
            now = [rect.left, rect.top, rect.right, rect.bottom]
            tolerance = 15
            moved = any((abs(a - b) > tolerance for a, b in zip(now, saved)))
            if not moved:
                return (False, '窗口位置未变化')
            else:
                info = f'校准时窗口: 位置({saved[0]},{saved[1]}) 大小({saved[2] - saved[0]}x{saved[3] - saved[1]})\n当前窗口:   位置({now[0]},{now[1]}) 大小({now[2] - now[0]}x{now[3] - now[1]})\n窗口可能被移动或缩放，原来的校准位置可能已失效！'
                return (True, info)
    def start_sending(self):
        if self.running:
            return
        else:
            personal = self.parse_contacts(self.contacts_text.get('1.0', 'end'))
            groups = self.parse_contacts(self.groups_text.get('1.0', 'end'))
            if not personal and (not groups):
                messagebox.showwarning('提示', '请先填写个人联系人名单或微信群名单（每行一个）')
                return
            else:
                message = self.message_text.get('1.0', 'end').strip()
                images = self.parse_contacts(self.images_text.get('1.0', 'end'))
                if not message and (not images):
                    messagebox.showwarning('提示', '请先填写要发送的消息内容，或选择要发送的图片')
                    return
                else:
                    for p in images:
                        if not os.path.exists(p):
                            messagebox.showwarning('提示', f'图片文件不存在：\n{p}')
                            return
                    try:
                        interval = float(self.interval_var.get())
                        jitter = float(self.jitter_var.get())
                    except ValueError:
                        messagebox.showwarning('提示', '间隔时间必须是数字')
                        return
                    use_ctrl_enter = self.send_mode_var.get() == 'ctrl_enter'
                    moved, info = self.check_wechat_moved()
                    if moved:
                        proceed = messagebox.askyesno('警告：微信窗口可能已移动', info + '\n\n继续使用旧校准位置可能导致点击错位、发错对象。\n\n点【是】= 忽略并继续发送；\n点【否】= 先停下来重新校准。')
                        if not proceed:
                            self.log('已取消发送，请重新校准搜索框和输入框位置。', 'info')
                            return
                    tasks = [(n, '个人') for n in personal] + [(n, '群') for n in groups]
                    self.running = True
                    self.stop_event.clear()
                    self.start_btn.config(state='disabled')
                    self.calib_search_btn.config(state='disabled')
                    self.calib_input_btn.config(state='disabled')
                    self.stop_btn.config(state='normal')
                    self.log(f"开始群发：个人 {len(personal)} 人 + 群 {len(groups)} 个，共 {len(tasks)} 条。文字{('+%d张图片' % len(images) if images else '')}。发送按键: {('Ctrl+Enter' if use_ctrl_enter else 'Enter')}", 'info')
                    self.sender_thread = threading.Thread(target=self.sender_loop, args=(tasks, message, images, use_ctrl_enter, interval, jitter), daemon=True)
                    self.sender_thread.start()
    def request_stop(self):
        if self.running:
            self.stop_event.set()
            self.log('正在停止…（当前联系人处理完即停）', 'info')
    def finish_sending(self):
        self.running = False
        self.start_btn.config(state='normal')
        self.calib_search_btn.config(state='normal')
        self.calib_input_btn.config(state='normal')
        self.stop_btn.config(state='disabled')
        self.hide_panel()
        self.log('任务已结束。', 'info')
    def sender_loop(self, tasks, message, images, use_ctrl_enter, interval, jitter):
        sent = skipped = failed = 0
        try:
            for idx, (target, kind) in enumerate(tasks, 1):
                if self.stop_event.is_set():
                    break
                kind_text = '群聊' if kind == '群' else '联系人'
                self.log(f'[{idx}/{len(tasks)}] [{kind}] {target}')
                opened_ok = True
                try:
                    self.controller.ensure_window()
                    self.controller.click_search_box(self.cfg.get('search_pos'))
                    self.controller.type_name(target)
                    if kind == '群':
                        choice = self.ask_panel(
                            f'第 {idx}/{len(tasks)} 个：请点选这个群',
                            f'目标群：{target}\n\n微信已弹出搜索结果，工具窗口现在不会挡住你。\n请直接在微信的搜索结果下拉里【用鼠标点一下】这个群\n（常见于“群聊”分类下，别点“搜索网络结果”）。\n点开群聊后，【切回工具窗口】，按 Enter 确认（或点“已打开，继续”按钮）。',
                            [('✔ 已打开(Enter)', 'continue'), ('跳过此人(Esc)', 'skip'), ('停止全部', 'stop')])
                        if choice == 'stop':
                            self.log('用户选择停止。', 'info')
                            break
                        if choice == 'skip':
                            skipped += 1
                            self.log(f'  已跳过：{target}', 'info')
                            continue
                        time.sleep(0.5)
                    else:
                        self.controller.press_enter_open()
                except pyautogui.FailSafeException:
                    self.log('已触发紧急停止（鼠标移到屏幕左上角）。', 'err')
                    break
                except Exception as e:
                    failed += 1
                    opened_ok = False
                    self.log(f'  打开失败：{e}', 'err')
                if not opened_ok:
                    continue
                try:
                    self.controller.ensure_window()
                    self.controller.click_input_box(self.cfg.get('input_pos'))
                    if message:
                        self.controller.paste_message(message)
                    if images:
                        self.controller.paste_images(images)
                except pyautogui.FailSafeException:
                    self.log('已触发紧急停止（鼠标移到屏幕左上角）。', 'err')
                    break
                except Exception as e:
                    failed += 1
                    self.log(f'  操作失败：{e}', 'err')
                    continue
                content_desc = '消息文字' + (f' + {len(images)} 张图片' if images else '')
                choice = self.ask_panel(
                    f'核对：即将发送给 {target}',
                    f'{content_desc} 已粘贴到微信输入框（工具窗口不会挡住微信，方便你核对）。\n请看微信窗口：① 打开的聊天对象是否正确；② 输入框里文字/图片是否已就位。\n核对无误后，【切回工具窗口】点“发送”。',
                    [('发送', 'send'), ('跳过此人', 'skip'), ('停止全部', 'stop')])
                if choice == 'stop':
                    self.log('用户选择停止。', 'info')
                    break
                if choice == 'skip':
                    skipped += 1
                    self.log(f'  已跳过：{target}', 'info')
                    continue
                if choice == 'send':
                    try:
                        self.controller.ensure_window()
                        self.controller.send(use_ctrl_enter)
                        sent += 1
                        self.log(f'  [已发送] {target}', 'ok')
                    except pyautogui.FailSafeException:
                        self.log('已触发紧急停止（鼠标移到屏幕左上角）。', 'err')
                        break
                    except Exception as e:
                        failed += 1
                        self.log(f'  发送失败：{e}', 'err')
                if self.stop_event.is_set(): continue
                delay = max(0.0, interval + random.uniform(0, jitter))
                self.log(f'  等待 {delay:.1f} 秒…')
                self.sleep_interruptible(delay)
        except Exception as e:
            self.log(f'[严重错误] {e}', 'err')
        finally:
            self.log(f'完成：成功 {sent}，跳过 {skipped}，失败 {failed}')
            self.root.after(0, self.finish_sending)
    def sleep_interruptible(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            if self.stop_event.is_set():
                return
            time.sleep(0.2)
    def ask_panel(self, title, info, buttons):
        """后台线程调用：把面板请求交给主线程，阻塞等待用户选择。"""
        ev = threading.Event()
        self.panel_queue.put((title, info, buttons, ev))
        ev.wait(600)
        return self.panel_result.pop('choice', 'skip')
    def poll_ui_queues(self):
        try:
            while True:
                item = self.log_queue.get_nowait()
                self._append_log(*item)
        except queue.Empty:
            pass
        try:
            while True:
                title, info, buttons, ev = self.panel_queue.get_nowait()
                self.show_panel(title, info, buttons, ev)
        except queue.Empty:
            pass
        self._update_panel_status()
        self._check_panel_timeout()
        self.root.after(100, self.poll_ui_queues)
    def show_panel(self, title, info, buttons, ev, bring_to_front=False):
        if bring_to_front:
            try:
                self.root.deiconify()
                self.root.lift()
                self.root.attributes('-topmost', True)
                self.root.attributes('-topmost', False)
            except Exception:
                pass
        self.panel_title.config(text=title)
        self.panel_info.config(text=info)

        def bind(btn, text, choice):
            btn.config(text=text, command=lambda: self._panel_choose(choice, ev))

        buttons = buttons + [('停止全部', 'stop')][:3 - len(buttons)]
        for _ in range(3 - len(buttons)):
            buttons = buttons + [('', None)]
        bind(self.panel_btn1, *buttons[0])
        bind(self.panel_btn2, *buttons[1])
        bind(self.panel_btn3, *buttons[2])
        self._panel_ev = ev
        self._panel_primary = buttons[0][1] if buttons and buttons[0][1] else None
        self.panel_frame.grid()
        self.panel_sign = True
        self._panel_shown_at = time.time()
        self._panel_reminded = False
        self._bind_enter = self.root.bind_all('<Return>', self._on_panel_enter, add='+')
        self._bind_esc = self.root.bind_all('<Escape>', self._on_panel_esc, add='+')
        try:
            self.panel_btn1.focus_set()
        except Exception:
            pass
        self._update_panel_status()
        self.root.after(40, self._refit_window)
    def _on_panel_enter(self, event):
        if getattr(self, 'panel_sign', False):
            self._panel_choose(self._panel_primary, self._panel_ev)
            return 'break'
        else:
            return None
    def _on_panel_esc(self, event):
        if getattr(self, 'panel_sign', False):
            self._panel_choose('skip', self._panel_ev)
            return 'break'
        else:
            return None
    def _update_panel_status(self):
        """实时显示工具窗口是否处于激活状态，避免用户按错窗口。"""
        if not getattr(self, 'panel_sign', False):
            return
        else:
            try:
                active = self.root.focus_displayof() is not None
                if not active:
                    fg = ctypes.windll.user32.GetForegroundWindow()
                    active = fg == int(self.root.winfo_id())
            except Exception:
                active = True
            if active:
                self.panel_status.config(text='✓ 本窗口已激活，按 Enter 有效', foreground=COLOR_OK)
            else:
                self.panel_status.config(text='⚠ 请先点击本窗口，再按 Enter/Esc', foreground=COLOR_WARN)
    def _check_panel_timeout(self):
        """面板等待超时提醒（不抢焦点、不弹窗，只记日志）。"""
        if not getattr(self, 'panel_sign', False):
            return
        else:
            elapsed = time.time() - getattr(self, '_panel_shown_at', time.time())
            if elapsed > 12 and (not getattr(self, '_panel_reminded', False)):
                    self._panel_reminded = True
                    self.log('提示：如果按键没反应，说明焦点还在微信——请先点击工具窗口，再按 Enter 即可。', 'info')
    def _panel_choose(self, choice, ev):
        if choice is not None:
            self.panel_result = {'choice': choice}
        self.hide_panel()
        ev.set()
    def hide_panel(self):
        self.panel_frame.grid_remove()
        self.panel_sign = False
        try:
            self.root.unbind_all('<Return>', self._bind_enter)
        except Exception:
            pass
        try:
            self.root.unbind_all('<Escape>', self._bind_esc)
        except Exception:
            pass
        self.root.after(40, self._refit_window)
    def log(self, text, tag=None):
        self.log_queue.put((text, tag))
    def _append_log(self, text, tag):
        self.log_text.config(state='normal')
        self.log_text.insert('end', text + '\n', tag if tag else ())
        self.log_text.see('end')
        self.log_text.config(state='disabled')
    @staticmethod
    def parse_contacts(text):
        contacts = []
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            else:
                contacts.append(line)
        return contacts
def main():
    set_dpi_aware()
    root = tk.Tk()
    root.withdraw()
    try:
        ico = resource_path(os.path.join('assets', 'icon.ico'))
        if os.path.exists(ico):
            root.iconbitmap(ico)
    except Exception:
        pass
    splash = None
    try:
        img = tk.PhotoImage(file=resource_path(os.path.join('assets', 'splash.png')))
        splash = tk.Toplevel(root)
        splash.overrideredirect(True)
        lbl = tk.Label(splash, image=img, bg=COLOR_BG, bd=0, highlightthickness=0)
        lbl.image = img
        lbl.pack()
        w, h = (img.width(), img.height())
        sw, sh = (splash.winfo_screenwidth(), splash.winfo_screenheight())
        splash.geometry(f'{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}')
        splash.attributes('-topmost', True)
        splash.lift()
    except Exception:
        splash = None
    app = App(root)
    def close_splash():
        if splash is not None:
            try:
                splash.destroy()
            except Exception:
                pass
        root.deiconify()
        root.lift()
    if splash is not None:
        root.after(1800, close_splash)
    else:
        root.after(100, close_splash)
    root.mainloop()
if __name__ == '__main__':
    main()
