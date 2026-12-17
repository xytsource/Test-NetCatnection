import ctypes
import errno
import ipaddress
import queue
import socket
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import font, messagebox
from PIL import Image, ImageTk
W, H = (1408, 1016)
TOP = 40
BG = '#050403'
PANEL = '#100d06'
FG = '#ffe18a'
BORDER = '#e8bc4b'
ACCENT = '#ffc52c'
MUTED = '#a28b57'
FAIL = '#c5ad80'
PORTS = ((80, 'HTTP'), (8000, 'SDK'), (443, 'HTTPS'), (554, 'RTSP'))
ASSETS = Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'assets'
FAST_TIMEOUT = 3.0
RETRY_TIMEOUT = 6.0
MODES = {'FAST': (3.0, None), 'NORMAL': (3.0, 6.0), 'SLOW LINK': (6.0, 15.0)}
MODE_BOXES = (('FAST', 150, 320), ('NORMAL', 330, 510), ('SLOW LINK', 520, 738))

def parse_extra(value):
    value = value.strip()
    if not value:
        return None
    if not value.isascii() or not value.isdecimal() or len(value) > 5:
        raise ValueError('Introduce un puerto entre 1 y 65535.')
    port = int(value)
    if not 1 <= port <= 65535:
        raise ValueError('Introduce un puerto entre 1 y 65535.')
    if port in dict(PORTS):
        raise ValueError('Ese puerto ya está incluido en los cuatro predeterminados.')
    return port

def selected_ports(value):
    port = parse_extra(value)
    return PORTS + ((port, 'CUSTOM'),) if port is not None else PORTS

def card_layout(count):
    gap = 13
    width = (1339 - gap * (count - 1)) / count
    return [(35 + i * (width + gap), width) for i in range(count)]

def bounded_width(screen_w, screen_h, w):
    return max(560, min(round(w), screen_w - 24, round((screen_h - 96) * W / H), 1056))

def probe(ip, port, timeout=FAST_TIMEOUT):
    start = time.monotonic()
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            status, detail = ('OPEN', 'TCP connected')
    except (TimeoutError, socket.timeout):
        status, detail = ('TIMEOUT', 'No TCP response')
    except ConnectionRefusedError:
        status, detail = ('CLOSED', 'Connection refused')
    except OSError as e:
        if e.errno in (errno.ECONNREFUSED, 10061):
            status, detail = ('CLOSED', 'Connection refused')
        elif e.errno in (errno.ETIMEDOUT, 10060):
            status, detail = ('TIMEOUT', 'No TCP response')
        elif e.errno in (errno.EHOSTUNREACH, errno.ENETUNREACH, 10051, 10065):
            status, detail = ('UNREACHABLE', 'Network or host unreachable')
        else:
            status, detail = ('ERROR', str(e))
    return (status, round((time.monotonic() - start) * 1000), detail)

def probe_with_retry(ip, port, fast_timeout=FAST_TIMEOUT, retry_timeout=RETRY_TIMEOUT, on_retry=None):
    s1, ms1, d1 = probe(ip, port, fast_timeout)
    if s1 != 'TIMEOUT' or retry_timeout is None:
        return (s1, ms1, d1, False)
    if on_retry is not None:
        on_retry(retry_timeout)
    s2, ms2, d2 = probe(ip, port, retry_timeout)
    total = ms1 + ms2
    if s2 == 'OPEN':
        return ('OPEN', total, f'TCP connected on extended retry ({retry_timeout:.0f}s)', True)
    if s2 == 'CLOSED':
        return ('CLOSED', total, 'Connection refused on extended retry', True)
    if s2 == 'UNREACHABLE':
        return ('UNREACHABLE', total, 'Network or host unreachable after retry', True)
    if s2 == 'ERROR':
        return ('ERROR', total, f'Error after retry: {d2}', True)
    return ('TIMEOUT', total, f'No TCP response after fast ({fast_timeout:.0f}s) + extended ({retry_timeout:.0f}s) retry', True)

def enable_dpi():
    if sys.platform != 'win32':
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('TestNetCatnection.PortProbe')
    except Exception:
        pass
    try:
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

class App(tk.Tk):

    def __init__(self, custom_chrome=None):
        enable_dpi()
        super().__init__()
        self.withdraw()
        self.title('Test-NetCatnection')
        self.configure(bg=BG)
        self.custom_chrome = sys.platform == 'win32' if custom_chrome is None else bool(custom_chrome)
        self.native_hwnd = None
        self.native_user32 = None
        self.drag_start = None
        self.resize_start = None
        if self.custom_chrome:
            self.overrideredirect(True)
        self.s = self.sx = self.sy = 1
        self.ox = self.oy = 0
        self.job = None
        self.mode = 'NORMAL'
        self.ports = PORTS
        self.busy = False
        self.target = ''
        self.results = {p: ('READY', None, '') for p, _ in PORTS}
        self.q = queue.Queue()
        self.frame = 0
        self.started = 0
        self.pending = []
        self.art = {n: Image.open(ASSETS / (n + '.png')).convert('RGB') for n in ['header', 'logo', 'open', 'closed'] + [f'try{i}' for i in range(6)]}
        self.photos = {}
        self.icon = ImageTk.PhotoImage(Image.open(ASSETS / 'icon.png'))
        self.iconphoto(True, self.icon)
        if sys.platform == 'win32':
            try:
                self.iconbitmap(default=str(ASSETS / 'Test-NetCatnection.ico'))
            except tk.TclError:
                pass
        self.caption = None
        if self.custom_chrome:
            self.caption = tk.Canvas(self, bg=BG, bd=0, highlightthickness=0, height=20)
            self.caption.pack(fill='x', side='top')
            self.caption.bind('<Configure>', self.draw_caption)
            self.caption.bind('<Button-1>', self.caption_click)
            self.caption.bind('<B1-Motion>', self.caption_move)
            self.caption.bind('<ButtonRelease-1>', self.end_drag)
            self.caption.bind('<Motion>', self.caption_hover)
        self.cv = tk.Canvas(self, bg=BG, bd=0, highlightthickness=0)
        self.cv.pack(fill='both', expand=True)
        fs = set(font.families(self))
        self.family = next((f for f in ['Consolas', 'Cascadia Mono', 'DejaVu Sans Mono', 'Courier New'] if f in fs), 'TkFixedFont')
        self.ef = font.Font(family=self.family, size=-24)
        self.lf = font.Font(family=self.family, size=-22)
        self.ip = tk.StringVar()
        self.entry = tk.Entry(self.cv, textvariable=self.ip, font=self.ef, bg=BG, fg=FG, insertbackground=FG, selectbackground=ACCENT, selectforeground=BG, relief='flat', bd=0, highlightthickness=0, disabledbackground=BG, disabledforeground=MUTED)
        self.extra = tk.StringVar()
        self.extra_entry = tk.Entry(self.cv, textvariable=self.extra, font=self.ef, bg=BG, fg=FG, insertbackground=FG, selectbackground=ACCENT, selectforeground=BG, relief='flat', bd=0, highlightthickness=0, disabledbackground=BG, disabledforeground=MUTED)
        self.extra_entry.bind('<Return>', lambda e: self.start())
        self.extra.trace_add('write', self.extra_changed)
        self.ip.trace_add('write', self.ip_changed)
        self.entry.bind('<Return>', lambda e: self.start())
        self.logbox = tk.Text(self.cv, font=self.lf, bg=BG, fg=FG, relief='flat', bd=0, highlightthickness=0, wrap='word', state='disabled', padx=0, pady=0, selectbackground=ACCENT, selectforeground=BG)
        self.logbox.tag_config('bad', foreground=FAIL)
        self.logbox.tag_config('ok', foreground=ACCENT)
        self.scroll = (0.0, 1.0)
        self.logbox.configure(yscrollcommand=self.scroll_changed)
        self.cv.bind('<Configure>', self.schedule)
        self.cv.bind('<Button-1>', self.click)
        self.cv.bind('<Motion>', self.hover)
        if self.custom_chrome:
            self.cv.bind('<B1-Motion>', self.resize_move)
            self.cv.bind('<ButtonRelease-1>', self.end_drag)
        self.bind('<Control-plus>', lambda e: self.zoom(1.12))
        self.bind('<Control-equal>', lambda e: self.zoom(1.12))
        self.bind('<Control-minus>', lambda e: self.zoom(1 / 1.12))
        self.bind('<Control-0>', lambda e: self.reset())
        self.bind('<Alt-F4>', lambda e: self.destroy())
        self.minsize(560, self.height_for_width(560))
        cap = bounded_width(self.winfo_screenwidth(), self.winfo_screenheight(), 1056)
        self.maxsize(cap, self.height_for_width(cap))
        w = self.default_width()
        h = self.height_for_width(w)
        sw, sh = (self.winfo_screenwidth(), self.winfo_screenheight())
        self.geometry(f'{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 25)}')
        self.deiconify()
        self.update_idletasks()
        self.apply_native_theme()
        self.after(30, self.render)
        self.after(50, self.tick)
        self.log('System ready. NORMAL mode selected (3s + 6s retry).')
        self.entry.focus_set()

    def height_for_width(self, w):
        return round(w * (H + (TOP if self.custom_chrome else 0)) / W)

    def default_width(self):
        return bounded_width(self.winfo_screenwidth(), self.winfo_screenheight(), 704)

    def coords(self, x, y):
        return (x * self.sx, (y - TOP) * self.sy)

    def box(self, a, b, c, d):
        return (*self.coords(a, b), *self.coords(c, d))

    def px(self, n):
        return max(1, round(n * self.s))

    def pxw(self, n):
        return max(1, round(n * self.sx))

    def pxh(self, n):
        return max(1, round(n * self.sy))

    def text(self, x, y, v, n=23, bold=False, color=FG, anchor='w', tag='static'):
        return self.cv.create_text(*self.coords(x, y), text=v, font=(self.family, -self.px(n), 'bold' if bold else 'normal'), fill=color, anchor=anchor, tags=tag)

    def line(self, *pts, color=BORDER, width=2, tag='static'):
        self.cv.create_line(*[z for x, y in zip(pts[::2], pts[1::2]) for z in self.coords(x, y)], fill=color, width=self.px(width), tags=tag)

    def outline(self, x, y, x1, y1, fill=BG, color=BORDER, r=6, width=2, tag='static'):
        pts = [(x + r, y), (x1 - r, y), (x1, y + r), (x1, y1 - r), (x1 - r, y1), (x + r, y1), (x, y1 - r), (x, y + r)]
        self.cv.create_polygon(*[z for p in pts for z in self.coords(*p)], fill=fill, outline=color, width=self.px(width), tags=tag)

    def pic(self, name, x, y, w, h, tag='static'):
        aw, ah = self.art[name].size
        scale = min(self.pxw(w) / aw, self.pxh(h) / ah)
        iw, ih = (max(1, round(aw * scale)), max(1, round(ah * scale)))
        key = (name, iw, ih)
        if key not in self.photos:
            self.photos[key] = ImageTk.PhotoImage(self.art[name].resize((iw, ih), Image.Resampling.LANCZOS if scale < 1 else Image.Resampling.NEAREST))
        xx, yy = self.coords(x + w / 2, y + h / 2)
        self.cv.create_image(xx, yy, image=self.photos[key], anchor='center', tags=tag)

    def panel(self, x, y, x1, y1, title):
        self.outline(x, y, x1, y1)
        self.cv.create_rectangle(*self.box(x + 2, y + 2, x1 - 2, y + 35), fill=PANEL, outline='', tags='static')
        self.line(x, y + 36, x1, y + 36)
        self.cv.create_polygon(*self.coords(x + 17, y + 8), *self.coords(x + 17, y + 28), *self.coords(x + 34, y + 18), fill=ACCENT, outline='', tags='static')
        self.text(x + 50, y + 18, title, 25, True)
        for i in range(5):
            self.line(x1 - 62 + i * 11, y + 27, x1 - 49 + i * 11, y + 10, width=1.5)

    def schedule(self, e=None):
        if self.job:
            self.after_cancel(self.job)
        self.job = self.after(15, self.render)

    def render(self):
        self.job = None
        w, h = (self.cv.winfo_width(), self.cv.winfo_height())
        if min(w, h) < 10:
            return
        if self.caption is not None:
            height = max(20, round(w * TOP / W))
            if int(self.caption.cget('height')) != height:
                self.caption.configure(height=height)
        self.sx = w / W
        self.sy = h / H
        self.s = min(self.sx, self.sy)
        self.cv.delete('all')
        self.photos = {}
        self.ef.configure(size=-self.px(25))
        self.lf.configure(size=-self.px(22))
        self.outline(3, 42, 1405, 1053, r=8)
        self.pic('header', 24, 45, 439, 168)
        self.line(474, 59, 474, 197)
        self.pic('logo', 516, 88, 758, 65)
        for i in range(108):
            x = 496 + i * 8.1
            self.cv.create_rectangle(*self.box(x, 189, x + 2, 191), fill=MUTED, outline='')
        for i in range(32):
            x = 1112 + i * 8
            n = 1 + int(5 * max(0, 1 - abs(i - 9) / 8) + 11 * max(0, 1 - abs(i - 23) / 8))
            for j in range(n):
                self.cv.create_rectangle(*self.box(x, 180 - j * 4, x + 2, 182 - j * 4), fill=BORDER, outline='')
        self.panel(18, 220, 758, 358, 'TARGET')
        self.panel(775, 220, 1390, 358, 'SUMMARY')
        self.panel(18, 372, 1390, 696, 'PORT RESULTS')
        self.panel(18, 709, 1390, 977, 'ACTIVITY / TEST LOG')
        self.text(40, 283, 'IP ADDRESS :', 23)
        self.outline(220, 263, 528, 302, r=4)
        x, y = self.coords(230, 268)
        self.entry.place(x=round(x), y=round(y), width=self.pxw(288), height=self.pxh(29))
        self.outline(548, 263, 738, 302, fill=ACCENT, r=5)
        self.text(643, 283, '▶ TEST', 26, True, BG, 'center')
        self.text(40, 330, 'MODE:', 22, True)
        self.outline(796, 266, 1369, 307, r=4)
        self.line(1083, 273, 1083, 300)
        self.text(797, 330, 'EXTRA PORT:', 21, True)
        self.outline(957, 313, 1080, 347, r=4)
        x, y = self.coords(966, 316)
        self.extra_entry.place(x=round(x), y=round(y), width=self.pxw(105), height=self.pxh(28))
        x, y = self.coords(40, 756)
        self.logbox.place(x=round(x), y=round(y), width=self.pxw(1300), height=self.pxh(210))
        self.outline(1353, 756, 1379, 963, r=3)
        self.text(1366, 767, '▲', 18, True, FG, 'center')
        self.text(1366, 952, '▼', 18, True, FG, 'center')
        self.outline(18, 994, 1390, 1040, r=3)
        self.text(36, 1017, '@xytsource', 18, False, MUTED)
        self.line(1245, 1004, 1245, 1030)
        if self.custom_chrome:
            for n in (7, 14, 21):
                self.line(1403 - n, 1051, 1403, 1051 - n, color=MUTED, width=1)
        self.draw()
        self.draw_scroll()

    def draw(self):
        self.cv.delete('dynamic')
        tag = 'dynamic'
        t = lambda x, y, v, n=23, b=False, c=FG, a='w': self.text(x, y, v, n, b, c, a, tag)
        counts = {s: sum((v[0] == s for v in self.results.values())) for s in ('OPEN', 'CLOSED', 'TIMEOUT', 'ERROR', 'UNREACHABLE')}
        tested = sum(counts.values())
        self.dot(825, 286, ACCENT if counts['OPEN'] else MUTED, tag)
        t(849, 286, f"OPEN : {counts['OPEN']}", 24, True)
        self.dot(1110, 286, MUTED, tag)
        t(1133, 286, f"FAILED : {tested - counts['OPEN']}", 24, True)
        t(1101, 330, f'{tested}/{len(self.ports)} TESTED', 22)
        for mode, left, right in MODE_BOXES:
            selected = mode == self.mode
            color = MUTED if self.busy and (not selected) else BORDER
            self.outline(left, 313, right, 347, fill=ACCENT if selected else BG, color=color, r=4, tag=tag)
            t((left + right) / 2, 330, mode, 22, True, BG if selected else FG if not self.busy else MUTED, 'center')
        if self.busy:
            self.outline(548, 263, 738, 302, fill=PANEL, color=MUTED, r=5, tag=tag)
            t(643, 283, 'TESTING...', 24, True, MUTED, 'center')
        for (p, label), (x, cw) in zip(self.ports, card_layout(len(self.ports))):
            state, ms, detail = self.results[p]
            ok = state == 'OPEN'
            active = state in ('TESTING', 'RETRYING')
            c = ACCENT if ok or active else MUTED if state == 'READY' else FAIL
            self.outline(x, 420, x + cw, 682, r=10, tag=tag)
            self.line(x, 465, x + cw, 465, tag=tag)
            self.dot(x + 25, 443, c, tag, ok)
            t(x + 44, 443, f'PORT {p} ({label})' if label != 'CUSTOM' else f'PORT {p}', 23 if len(self.ports) == 4 else 19, True)
            name = 'open' if ok else f'try{self.frame}' if active else 'closed'
            self.pic(name, x + 9, 471, cw - 18, 157, tag)
            self.outline(x + cw - 49, 478, x + cw - 12, 515, color=c, r=3, tag=tag)
            t(x + cw - 30, 497, '✓' if ok else '…' if active else '–' if state == 'READY' else '×', 26, True, c, 'center')
            self.outline(x + 12, 635, x + cw - 12, 670, fill=ACCENT if ok else PANEL, color=c, r=4, tag=tag)
            t(x + cw / 2, 652, state, 24 if len(self.ports) == 4 else 22, True, BG if ok else c, 'center')
        self.dot(1281, 1017, ACCENT if not self.busy else MUTED, tag, not self.busy)
        t(1301, 1017, 'TESTING' if self.busy else 'READY', 22, True)

    def dot(self, x, y, c, tag, glow=False):
        if glow:
            self.cv.create_oval(*self.box(x - 14, y - 14, x + 14, y + 14), fill='#423309', outline='', tags=tag)
        self.cv.create_oval(*self.box(x - 9, y - 9, x + 9, y + 9), fill=c, outline='', tags=tag)

    def log(self, msg, kind=None):
        self.logbox.configure(state='normal')
        self.logbox.insert('end', f'[{datetime.now():%H:%M:%S}] {msg}\n', kind)
        self.logbox.see('end')
        self.logbox.configure(state='disabled')

    def scroll_changed(self, a, b):
        self.scroll = (float(a), float(b))
        self.draw_scroll()

    def draw_scroll(self):
        self.cv.delete('thumb')
        a, b = self.scroll
        y = 780 + 160 * a
        z = min(940, max(y + 12, 780 + 160 * b))
        self.cv.create_rectangle(*self.box(1359, y, 1373, z), fill=BORDER, outline='', tags='thumb')

    def select_mode(self, mode):
        if self.busy or mode not in MODES or mode == self.mode:
            return
        self.mode = mode
        first, retry = MODES[mode]
        self.log(f'Mode: {mode} | {first:g}s timeout' + (f' + {retry:g}s retry on timeout.' if retry else ' | no retry.'))
        self.draw()

    def ip_changed(self, *args):
        if not self.busy and self.target:
            self.results = {p: ('READY', None, '') for p, _ in self.ports}
            self.target = ''
            self.draw()

    def extra_changed(self, *args):
        if self.busy:
            return
        try:
            ports = selected_ports(self.extra.get())
        except ValueError:
            ports = PORTS
        if ports != self.ports:
            self.ports = ports
            self.results = {p: ('READY', None, '') for p, _ in ports}
            self.target = ''
            self.draw()

    def start(self):
        if self.busy:
            return
        try:
            ip = str(ipaddress.ip_address(self.ip.get().strip()))
        except ValueError:
            messagebox.showwarning('Test-NetCatnection', 'Introduce una dirección IPv4 o IPv6 válida.', parent=self)
            return
        try:
            self.ports = selected_ports(self.extra.get())
        except ValueError as exc:
            messagebox.showwarning('Test-NetCatnection', str(exc), parent=self)
            return
        self.target = ip
        self.busy = True
        self.started = time.monotonic()
        self.pending = []
        self.results = {p: ('TESTING', None, '') for p, _ in self.ports}
        self.entry.configure(state='disabled')
        self.extra_entry.configure(state='disabled')
        self.log(f'Starting TCP probe for {ip} (' + ', '.join((str(p) for p, _ in self.ports)) + ')...')
        self.draw()
        first, retry = MODES[self.mode]
        self.log(f'Mode: {self.mode} | {first:g}s timeout' + (f' + {retry:g}s retry on timeout.' if retry else ' | no retry.'))

        def worker(p):
            self.q.put((p, probe_with_retry(ip, p, first, retry, on_retry=lambda seconds: self.q.put((p, ('RETRYING', None, f'No response; retrying for {seconds:g}s.', False))))))
        for p, _ in self.ports:
            threading.Thread(target=worker, args=(p,), daemon=True).start()

    def tick(self):
        if self.busy:
            while True:
                try:
                    self.pending.append(self.q.get_nowait())
                except queue.Empty:
                    break
            if time.monotonic() - self.started >= 0.65:
                for p, res in self.pending:
                    s, ms, detail, retried = res
                    self.results[p] = (s, ms, detail)
                    if s == 'RETRYING':
                        self.log(f'Port {p:<4} ({dict(self.ports)[p]:5}): {detail}', 'bad')
                        continue
                    duration = f'{ms} ms total' if retried else f'{ms} ms'
                    self.log(f'Port {p:<4} ({dict(self.ports)[p]:5}): {s:<11} {duration} — {detail}', 'ok' if s == 'OPEN' else 'bad')
                self.pending = []
                if all((v[0] not in ('TESTING', 'RETRYING') for v in self.results.values())):
                    self.busy = False
                    self.entry.configure(state='normal')
                    self.extra_entry.configure(state='normal')
                    n = sum((v[0] == 'OPEN' for v in self.results.values()))
                    self.log(f'Probe completed. {n}/{len(self.ports)} TCP ports open.')
                    self.log('TCP reachability only; services not authenticated.')
            self.frame = (self.frame + 1) % 6
            self.draw()
        self.after(105, self.tick)

    def point(self, e):
        return (e.x / self.sx, e.y / self.sy + TOP)

    def region(self, x, y):
        if self.custom_chrome and x >= 1379 and (y >= 1026):
            return 'resize'
        if 548 <= x <= 738 and 263 <= y <= 302:
            return 'test'
        if 313 <= y <= 347:
            for mode, left, right in MODE_BOXES:
                if left <= x <= right:
                    return 'mode:' + mode
        if 1353 <= x <= 1379 and 756 <= y <= 963:
            return 'scroll'
        return ''

    def hover(self, e):
        region = self.region(*self.point(e))
        self.cv.configure(cursor='bottom_right_corner' if region == 'resize' else 'hand2' if region else '')

    def click(self, e):
        x, y = self.point(e)
        r = self.region(x, y)
        if r == 'resize':
            self.resize_start = (e.x_root, e.y_root, self.winfo_width())
            self.cv.grab_set()
        elif r == 'test':
            self.start()
        elif r.startswith('mode:'):
            self.select_mode(r[5:])
        elif r == 'scroll':
            if y < 780:
                self.logbox.yview_scroll(-1, 'units')
            elif y > 940:
                self.logbox.yview_scroll(1, 'units')
            else:
                self.logbox.yview_moveto((y - 780) / 160)

    def set_width(self, w):
        w = bounded_width(self.winfo_screenwidth(), self.winfo_screenheight(), w)
        self.geometry(f'{w}x{self.height_for_width(w)}')

    def zoom(self, f):
        if self.state() == 'normal':
            self.set_width(self.winfo_width() * f)

    def reset(self):
        self.set_width(self.default_width())

    def caption_region(self, x):
        w = self.caption.winfo_width()
        b = max(25, round(w * 54 / W))
        if x >= w - b:
            return 'close'
        if x >= w - 2 * b:
            return 'minimize'
        return 'drag'

    def draw_caption(self, e=None):
        c = self.caption
        if c is None:
            return
        w, h = (c.winfo_width(), c.winfo_height())
        if w < 10 or h < 5:
            return
        b = max(25, round(w * 54 / W))
        c.delete('all')
        c.create_rectangle(1, 1, w - 2, h - 1, fill=BG, outline=BORDER, width=1)
        c.create_text(12, h / 2, text='Test-NetCatnection', font=(self.family, -max(10, round(w * 23 / W))), fill=FG, anchor='w')
        a = w - 1.5 * b
        z = w - 0.5 * b
        k = max(3, round(h * 0.17))
        c.create_line(a - k, h / 2, a + k, h / 2, fill=FG, width=1)
        c.create_line(z - k, h / 2 - k, z + k, h / 2 + k, fill=FG, width=1)
        c.create_line(z + k, h / 2 - k, z - k, h / 2 + k, fill=FG, width=1)

    def caption_hover(self, e):
        self.caption.configure(cursor='hand2' if self.caption_region(e.x) != 'drag' else '')

    def caption_click(self, e):
        action = self.caption_region(e.x)
        if action == 'close':
            self.destroy()
        elif action == 'minimize':
            self.minimize_window()
        else:
            x, y = (self.winfo_x(), self.winfo_y())
            if self.native_hwnd:
                from ctypes import wintypes as wt
                rect = wt.RECT()
                if self.native_user32.GetWindowRect(self.native_hwnd, ctypes.byref(rect)):
                    x, y = (rect.left, rect.top)
            self.drag_start = (e.x_root, e.y_root, x, y)
            self.caption.grab_set()

    def caption_move(self, e):
        if not self.drag_start:
            return
        a, b, x, y = self.drag_start
        x += e.x_root - a
        y += e.y_root - b
        if self.native_hwnd:
            self.native_user32.SetWindowPos(self.native_hwnd, None, x, y, 0, 0, 21)
        else:
            self.geometry(f'{x:+d}{y:+d}')

    def resize_move(self, e):
        if not self.resize_start:
            return
        x, y, w = self.resize_start
        dx = e.x_root - x
        dy = (e.y_root - y) * W / (H + TOP)
        self.set_width(w + (dx if abs(dx) >= abs(dy) else dy))

    def end_drag(self, e=None):
        if self.drag_start or self.resize_start:
            self.drag_start = None
            self.resize_start = None
            grab = self.grab_current()
            if grab is not None:
                grab.grab_release()

    def minimize_window(self):
        if self.native_hwnd:
            self.native_user32.ShowWindow(self.native_hwnd, 6)
        elif not self.custom_chrome:
            self.iconify()

    def install_taskbar(self):
        from ctypes import wintypes as wt
        u = ctypes.windll.user32
        u.GetAncestor.argtypes = [wt.HWND, wt.UINT]
        u.GetAncestor.restype = wt.HWND
        hwnd = u.GetAncestor(self.winfo_id(), 2)
        if not hwnd:
            raise OSError('Window handle unavailable')
        u.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
        u.SetWindowLongW.restype = ctypes.c_long
        u.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
        u.SetWindowPos.restype = wt.BOOL
        u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
        u.ShowWindow.restype = wt.BOOL
        u.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
        u.GetWindowRect.restype = wt.BOOL
        style = u.GetWindowLongW(hwnd, -16) & 4294967295
        ex = u.GetWindowLongW(hwnd, -20) & 4294967295
        style = style & ~12910592 | 2148139008
        ex = (ex | 262144) & ~128
        u.SetWindowLongW(hwnd, -16, style)
        u.SetWindowLongW(hwnd, -20, ex)
        if not u.SetWindowPos(hwnd, None, 0, 0, 0, 0, 55):
            raise OSError('Window style update failed')
        if u.GetWindowLongW(hwnd, -16) & 12582912:
            raise OSError('Native caption still present')
        u.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT]
        u.LoadImageW.restype = wt.HANDLE
        u.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        u.SendMessageW.restype = ctypes.c_ssize_t
        self.native_icons = [u.LoadImageW(None, str(ASSETS / 'Test-NetCatnection.ico'), 1, n, n, 16) for n in (16, 32)]
        for i, icon in enumerate(self.native_icons):
            if icon:
                u.SendMessageW(hwnd, 128, i, icon)
        self.native_hwnd = hwnd
        self.native_user32 = u
        u.ShowWindow(hwnd, 0)
        u.ShowWindow(hwnd, 5)

    def disable_maximize(self, u, hwnd):
        from ctypes import wintypes as wt
        get = u.GetWindowLongW
        get.argtypes = [wt.HWND, ctypes.c_int]
        get.restype = ctypes.c_long
        setlong = u.SetWindowLongW
        setlong.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
        setlong.restype = ctypes.c_long
        style = get(hwnd, -16)
        if style & 65536:
            setlong(hwnd, -16, style & ~65536)
            pos = u.SetWindowPos
            pos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
            pos.restype = wt.BOOL
            pos(hwnd, None, 0, 0, 0, 0, 55)

    def apply_native_theme(self):
        if sys.platform != 'win32':
            return
        if self.custom_chrome:
            try:
                self.install_taskbar()
                return
            except Exception:
                self.custom_chrome = False
                self.caption.destroy()
                self.caption = None
                self.overrideredirect(False)
                self.update_idletasks()
                self.set_width(self.default_width())
        try:
            from ctypes import wintypes as wt
            u = ctypes.windll.user32
            u.GetAncestor.argtypes = [wt.HWND, wt.UINT]
            u.GetAncestor.restype = wt.HWND
            hwnd = u.GetAncestor(self.winfo_id(), 2)
            if not hwnd:
                return
            self.disable_maximize(u, hwnd)
            dwm = ctypes.windll.dwmapi
            fn = dwm.DwmSetWindowAttribute
            fn.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]
            fn.restype = ctypes.c_long
            for attr, value in ((20, 1), (35, 197637), (36, 9101823), (34, 4963560)):
                v = ctypes.c_uint(value)
                fn(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))
        except Exception:
            pass
SIGNATURE = 'BY XYTSOURCE'
if __name__ == '__main__':
    App().mainloop()
