#!/usr/bin/env python3
"""
TCS34725 Renk Sensörü Otonom Kalibrasyon TUI (Terminal User Interface)
Rich kütüphanesi + Unix PTY (pty.openpty) + fcntl O_NONBLOCK + selectors.DefaultSelector
mimarisi ile 100% gerçek zamanlı (milisaniyelik, unbuffered) canlı terminal paneli.
"""

import sys
import os
import re
import time
import argparse
import subprocess
import threading
import pty
import fcntl
import selectors
from datetime import datetime
from collections import deque

from rich.console import Console
from rich.live import Live
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

class CalibrationState:
    def __init__(self, target_pad, agent_name):
        self.target_pad = target_pad
        self.agent_name = agent_name
        self.iteration = 0
        self.start_time = datetime.now()
        self.status_msg = "BAŞLATILIYOR..."
        self.step = "DISCOVERY"
        self.last_r = 0
        self.last_g = 0
        self.last_b = 0
        self.last_c = 0
        self.last_rc = 0
        self.last_gc = 0
        self.last_bc = 0
        self.current_pad = "PAD?"
        self.verify_accuracy = "0%"
        self.logs = deque(maxlen=30)
        self.lock = threading.Lock()
        self.finished = False
        self.success = False
        self.spinner_idx = 0

    def add_log(self, text):
        with self.lock:
            clean_text = re.sub(r'\x1b\[[0-9;]*[mGKS]', '', text).strip()
            if clean_text:
                self.logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {clean_text}")

    def update_sensor(self, pad=None, r=None, g=None, b=None, c=None, rc=None, gc=None, bc=None):
        with self.lock:
            if pad is not None:
                self.current_pad = f"PAD{pad}"
            if r is not None:
                self.last_r = int(r)
            if g is not None:
                self.last_g = int(g)
            if b is not None:
                self.last_b = int(b)
            if c is not None:
                self.last_c = int(c)
            if rc is not None:
                self.last_rc = int(rc)
            if gc is not None:
                self.last_gc = int(gc)
            if bc is not None:
                self.last_bc = int(bc)

def parse_line_for_state(line_str, state):
    # Format 1: PAD4 | R: 408 | G: 216 | B: 162 | C: 740
    m1 = re.search(r'PAD(\d+)\s*\|\s*R:\s*(\d+)\s*\|\s*G:\s*(\d+)\s*\|\s*B:\s*(\d+)\s*\|\s*C:\s*(\d+)', line_str)
    if m1:
        state.update_sensor(pad=int(m1.group(1)), r=int(m1.group(2)), g=int(m1.group(3)), b=int(m1.group(4)), c=int(m1.group(5)))
        return

    # Format 2: PAD DAĞILIMI: {2: 50}
    m2 = re.search(r'PAD DAĞILIMI:\s*\{(\d+):', line_str)
    if m2:
        state.update_sensor(pad=int(m2.group(1)))
        return

    # Format 3: R: mean=  241.0
    m_r = re.search(r'R:\s*mean=\s*([\d\.]+)', line_str)
    if m_r:
        state.update_sensor(r=float(m_r.group(1)))
        return
    m_g = re.search(r'G:\s*mean=\s*([\d\.]+)', line_str)
    if m_g:
        state.update_sensor(g=float(m_g.group(1)))
        return
    m_b = re.search(r'B:\s*mean=\s*([\d\.]+)', line_str)
    if m_b:
        state.update_sensor(b=float(m_b.group(1)))
        return
    m_c = re.search(r'C:\s*mean=\s*([\d\.]+)', line_str)
    if m_c:
        state.update_sensor(c=float(m_c.group(1)))
        return

    # Format 4: R/C_Q15: mean=17093.0
    m_rc = re.search(r'R/C_Q15:\s*mean=\s*([\d\.]+)', line_str)
    if m_rc:
        state.update_sensor(rc=float(m_rc.group(1)))
        return
    m_gc = re.search(r'G/C_Q15:\s*mean=\s*([\d\.]+)', line_str)
    if m_gc:
        state.update_sensor(gc=float(m_gc.group(1)))
        return
    m_bc = re.search(r'B/C_Q15:\s*mean=\s*([\d\.]+)', line_str)
    if m_bc:
        state.update_sensor(bc=float(m_bc.group(1)))
        return

def create_layout():
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="body", ratio=1),
        Layout(name="footer", size=3)
    )
    layout["body"].split_row(
        Layout(name="sensor", ratio=1),
        Layout(name="logs", ratio=2)
    )
    return layout

SPINNERS = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

def render_header(state):
    elapsed = str(datetime.now() - state.start_time).split('.')[0]
    grid = Table.grid(expand=True)
    grid.add_column(justify="left", ratio=1)
    grid.add_column(justify="center", ratio=1)
    grid.add_column(justify="right", ratio=1)
    
    title = f"[bold cyan]TCS34725 OTONOM KALİBRASYON[/bold cyan] | [bold yellow]HEDEF: {state.target_pad}[/bold yellow]"
    iter_info = f"[bold magenta]İTERASYON: #{state.iteration}[/bold magenta] | [bold green]ARAÇ: {state.agent_name}[/bold green]"
    timer = f"[bold white]GEÇEN SÜRE: {elapsed}[/bold white]"
    
    grid.add_row(title, iter_info, timer)
    return Panel(grid, style="bold white on blue", height=3)

def render_sensor(state):
    table = Table(title="📡 CANLI SENSÖR VERİLERİ", expand=True, border_style="cyan")
    table.add_column("Parametre", style="bold yellow")
    table.add_column("Değer", style="bold white", justify="right")

    with state.lock:
        status_color = "bold green" if state.current_pad == state.target_pad else "bold red"
        table.add_row("Mevcut Sınıflandırma", f"[{status_color}]{state.current_pad}[/{status_color}]")
        table.add_row("Red (R) [Ort]", str(state.last_r))
        table.add_row("Green (G) [Ort]", str(state.last_g))
        table.add_row("Blue (B) [Ort]", str(state.last_b))
        table.add_row("Clear (C) [Ort]", str(state.last_c))
        table.add_section()
        table.add_row("R/C Q15 Oranı", str(state.last_rc))
        table.add_row("G/C Q15 Oranı", str(state.last_gc))
        table.add_row("B/C Q15 Oranı", str(state.last_bc))
        table.add_section()
        table.add_row("Doğrulama Başarısı", f"[bold magenta]{state.verify_accuracy}[/bold magenta]")

    return Panel(table, title="[bold]SENSÖR BİLGİSİ[/bold]", border_style="cyan")

def render_logs(state):
    with state.lock:
        log_text = "\n".join(list(state.logs))
    return Panel(
        Text(log_text, style="green"),
        title="[bold]CANLI AGENT AKIŞI / PROSESS ÇIKTISI[/bold]",
        border_style="green"
    )

def render_footer(state):
    state.spinner_idx = (state.spinner_idx + 1) % len(SPINNERS)
    spin = SPINNERS[state.spinner_idx]
    
    with state.lock:
        msg = f"[bold yellow]{spin} DURUM: {state.status_msg}[/bold yellow] | [bold blue]ADIM: {state.step}[/bold blue]"
        rule = "[italic white]Duruş koşulu: TEK -> %100 Doğrulama (exit code 0). İterasyon limiti YOK.[/italic white]"
    
    grid = Table.grid(expand=True)
    grid.add_column(justify="left", ratio=1)
    grid.add_column(justify="right", ratio=1)
    grid.add_row(msg, rule)
    
    style = "bold white on green" if state.success else "bold white on dark_blue"
    return Panel(grid, style=style, height=3)

def run_cmd_pty_streaming(cmd, cwd, state, prefix=""):
    """
    pty.openpty + fcntl.O_NONBLOCK + selectors.DefaultSelector kullanarak
    Node.js / Python tamponlamasını tamamen kaldırır ve milisaniyelik canlı yayın yapar.
    """
    master_fd, slave_fd = pty.openpty()
    
    # Master ucu non-blocking yap
    flags = fcntl.fcntl(master_fd, fcntl.F_GETFL)
    fcntl.fcntl(master_fd, fcntl.F_SETFL, flags | os.O_NONBLOCK)

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["TERM"] = "xterm-256color"

    p = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        close_fds=True,
        env=env
    )
    os.close(slave_fd)  # Ana süreçte slave'i kapat

    selector = selectors.DefaultSelector()
    selector.register(master_fd, selectors.EVENT_READ)

    buf = ""
    try:
        while p.poll() is None or buf:
            events = selector.select(timeout=0.02) # 20ms hassasiyet
            if not events and p.poll() is not None:
                break
            for key, mask in events:
                if mask & selectors.EVENT_READ:
                    try:
                        chunk = os.read(key.fileobj, 1024)
                        if chunk:
                            text = chunk.decode("utf-8", errors="ignore")
                            buf += text
                            while "\n" in buf:
                                line, buf = buf.split("\n", 1)
                                line_str = line.strip()
                                if line_str:
                                    tag = f"[{prefix}] " if prefix else ""
                                    state.add_log(f"{tag}{line_str}")
                                    parse_line_for_state(line_str, state)
                        else:
                            try:
                                selector.unregister(key.fileobj)
                            except Exception:
                                pass
                    except BlockingIOError:
                        pass
                    except OSError:
                        try:
                            selector.unregister(key.fileobj)
                        except Exception:
                            pass
    finally:
        selector.close()
        os.close(master_fd)

    if buf:
        line_str = buf.strip()
        if line_str:
            tag = f"[{prefix}] " if prefix else ""
            state.add_log(f"{tag}{line_str}")
            parse_line_for_state(line_str, state)

    p.wait()
    return p.returncode

def run_loop(state, project_dir):
    pad = state.target_pad
    agent = state.agent_name.lower()
    
    while not state.finished:
        state.iteration += 1
        state.step = "1. DISCOVERY"
        state.status_msg = f"Sensörden okuma alınıyor..."
        state.add_log(f"=== İTERASYON #{state.iteration} BAŞLIYOR ===")

        # 1. DISCOVERY & READ
        cmd_read = [sys.executable, "calibration_reader.py", "--read", "50"]
        run_cmd_pty_streaming(cmd_read, project_dir, state, prefix="READ")

        # 2. AGENT EXECUTION (PLANNING + EXECUTION)
        state.step = "2. PLANNING & EXECUTION (🧠 Agent Düşünüyor & Kodu Güncelliyor)"
        state.status_msg = f"Agent ({state.agent_name}) düşünüyor ve kodu güncelliyor..."
        
        prompt = (
            f"CLAUDE.md ve AGENTS.md oku. Proje dizini: {project_dir}. "
            f"İTERASYON #{state.iteration} — Hedef: {pad}. "
            f"1. DISCOVERY: calibration_reader.py ile okunan verileri analiz et. "
            f"2. PLANNING: {pad} için Q15 oranlarını ve tablosunu güncelle. "
            f"3. EXECUTION: pisutest-renk-sensoru-kalibre-kod.ino dosyasını düzelt, arduino-cli compile ve upload et. "
            f"4. VERIFICATION: calibration_reader.py --verify {pad} çalıştır. "
            f"İterasyon sınırı YOK! %100 doğrulama alana kadar devam et."
        )

        if "claude" in agent:
            agent_cmd = ["claude", "-p", "--verbose", "--dangerously-skip-permissions", "--effort", "medium", prompt]
        elif "grok" in agent:
            agent_cmd = ["grok", "--always-approve", "--cwd", project_dir, prompt]
        else: # opencode
            agent_cmd = ["opencode", "--yes", prompt]

        run_cmd_pty_streaming(agent_cmd, project_dir, state, prefix=state.agent_name)

        # 3. VERIFICATION
        state.step = "3. VERIFICATION (🔍 Doğrulanıyor)"
        state.status_msg = "Bağımsız doğrulama yapılıyor..."
        time.sleep(2)
        
        cmd_verify = [sys.executable, "calibration_reader.py", "--verify", pad]
        ret_verify = run_cmd_pty_streaming(cmd_verify, project_dir, state, prefix="VERIFY")

        if ret_verify == 0:
            state.success = True
            state.finished = True
            state.status_msg = f"🎉 BAŞARILI! {pad} %100 DOĞRULANDI!"
            state.add_log(f"✅ HEDEF {pad} BAŞARIYLA TAMAMLANDI!")
            break
        else:
            state.step = "4. ITERATION (🔄 Başarısız -> Yeniden Dönen)"
            state.status_msg = f"İterasyon #{state.iteration} Başarısız. Yeniden deneniyor..."
            state.add_log(f"❌ İterasyon #{state.iteration} doğrulanamadı (%100 değil). Yeniden başlanıyor...")
            time.sleep(2)

def main():
    parser = argparse.ArgumentParser(description="TCS34725 Canlı TUI Kalibrasyon")
    parser.add_argument("--pad", required=True, help="Hedef Pad (Örn: PAD2, PAD8)")
    parser.add_argument("--agent", default="claude", help="Agent türü: claude | opencode | grok")
    args = parser.parse_args()

    project_dir = os.path.dirname(os.path.abspath(__file__))
    state = CalibrationState(args.pad.upper(), args.agent.upper())
    
    worker_thread = threading.Thread(target=run_loop, args=(state, project_dir), daemon=True)
    worker_thread.start()

    console = Console()
    layout = create_layout()

    with Live(layout, console=console, refresh_per_second=12, screen=True):
        while not state.finished:
            layout["header"].update(render_header(state))
            layout["sensor"].update(render_sensor(state))
            layout["logs"].update(render_logs(state))
            layout["footer"].update(render_footer(state))
            time.sleep(0.08)

        layout["header"].update(render_header(state))
        layout["sensor"].update(render_sensor(state))
        layout["logs"].update(render_logs(state))
        layout["footer"].update(render_footer(state))
        time.sleep(3)

    print(f"\n✅ Kalibrasyon tamamlandı! Loglar saklandı. Hedef: {args.pad}\n")

if __name__ == "__main__":
    main()
