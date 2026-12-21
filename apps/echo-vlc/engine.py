#!/usr/bin/env python3
import os, sys, locale, subprocess, signal, threading, queue, time, re, shutil
from urllib.parse import urlparse
import vlc
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QApplication,QWidget,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QListWidget,QLineEdit,QSlider,QPlainTextEdit

class Player(QWidget):
    def __init__(self):
        super().__init__()
        locale.setlocale(locale.LC_NUMERIC,'C')
        self.engine=vlc.Instance('--no-video','--file-caching=1000')
        if self.engine is None: raise RuntimeError('libVLC inicializálási hiba')
        self.player=self.engine.media_player_new()
        self.media=None; self.fd=None; self.procs=[]; self.events=queue.Queue(); self.generation=0
        self.active=False; self.started=False; self.current=None; self.deadline=0
        self.setWindowTitle('Echo VLC 0.2'); self.resize(850,650)
        self.setStyleSheet('QWidget{background:#191b22;color:#e5e5ed;font-size:12pt} QLineEdit,QListWidget,QPlainTextEdit{background:#242730;border:1px solid #414552;border-radius:6px;padding:6px} QPushButton{background:#353044;border-radius:6px;padding:9px} QPushButton:hover{background:#554575} QListWidget::item:selected{background:#6650a0}')
        layout=QVBoxLayout(self); layout.addWidget(QLabel('E C H O  /  VLC 0.2'))
        self.url=QLineEdit(); self.url.setPlaceholderText('YouTube URL…'); layout.addWidget(self.url); self.url.returnPressed.connect(self.add)
        def buttons(items):
            row=QHBoxLayout()
            for label, fn in items:
                b=QPushButton(label); b.clicked.connect(fn); row.addWidget(b)
            layout.addLayout(row)
        buttons([('Hozzáadás',self.add),('Törlés',self.remove)])
        self.list=QListWidget(); layout.addWidget(self.list,2); self.list.itemDoubleClicked.connect(lambda _:self.play())
        buttons([('Lejátszás',self.play),('Szünet / folytatás',self.pause),('Leállítás',self.stop),('Következő',self.next)])
        self.volume=QSlider(Qt.Orientation.Horizontal); self.volume.setRange(0,100); self.volume.setValue(80)
        self.volume_label=QLabel('Hangerő: 80%'); layout.addWidget(self.volume_label); layout.addWidget(self.volume); self.volume.valueChanged.connect(self.set_volume)
        self.status=QLabel('Készen áll'); self.status.setWordWrap(True); layout.addWidget(self.status)
        layout.addWidget(QLabel('Diagnosztika')); self.log=QPlainTextEdit(); self.log.setReadOnly(True); self.log.document().setMaximumBlockCount(500); layout.addWidget(self.log,1)
        self.timer=QTimer(self); self.timer.timeout.connect(self.poll); self.timer.start(200)
        self.note('Lejátszási lánc: yt-dlp → FFmpeg (WAV/PCM) → libVLC')
        self.note('Deno: '+str(shutil.which('deno')))
    def note(self,s): self.log.appendPlainText(str(s))
    def state(self,s):
        if self.status.text()!=s: self.status.setText(s); self.note(s)
    def set_volume(self,v):
        self.volume_label.setText(f'Hangerő: {v}%'); self.player.audio_set_volume(v)
    def add(self):
        u=self.url.text().strip()
        try: p=urlparse(u); valid=p.scheme in ('http','https') and p.hostname in ('youtube.com','www.youtube.com','m.youtube.com','music.youtube.com','youtu.be')
        except ValueError: valid=False
        if not valid: self.state('Érvényes YouTube-link szükséges.'); return
        matches=self.list.findItems(u,Qt.MatchFlag.MatchExactly)
        if not matches: self.list.addItem(u); self.list.setCurrentRow(self.list.count()-1)
        else: self.list.setCurrentItem(matches[0])
        self.url.clear()
    def remove(self):
        row=self.list.currentRow()
        if row<0:return
        if self.list.item(row) is self.current: self.stop(); self.current=None
        self.list.takeItem(row)
    def drain(self,p,name,g):
        try:
            for line in iter(p.stderr.readline,b''):
                s=line.decode('utf-8','replace').strip()
                if s: self.events.put((g,name+': '+re.sub(r'https?://\S+','[URL]',s)))
        finally: p.stderr.close()
    def launch(self,args,name,stdin=None,stdout=subprocess.PIPE):
        p=subprocess.Popen(args,stdin=stdin if stdin is not None else subprocess.DEVNULL,stdout=stdout,stderr=subprocess.PIPE,start_new_session=True)
        self.procs.append(p); threading.Thread(target=self.drain,args=(p,name,self.generation),daemon=True).start(); return p
    def cleanup(self):
        self.active=False; self.generation+=1
        # Close writers before stopping VLC, so a blocking pipe read can finish.
        for p in reversed(self.procs):
            try: os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
        self.player.stop()
        self.player.set_media(None)
        if self.media is not None: self.media.release(); self.media=None
        if self.fd is not None: os.close(self.fd); self.fd=None
        for p in self.procs:
            if p.stdout is not None: p.stdout.close()
            try: p.wait(timeout=2)
            except subprocess.TimeoutExpired: pass
        self.procs=[]
    def stop(self): self.cleanup(); self.state('Leállítva')
    def play(self):
        if self.list.currentItem() is None and self.url.text().strip(): self.add()
        item=self.list.currentItem()
        if item is None:return
        self.cleanup(); self.current=item; self.started=False
        try:
            y=self.launch([sys.executable,'-m','yt_dlp','--no-playlist','-f','bestaudio','-o','-',item.text()],'yt-dlp')
            f=self.launch(['ffmpeg','-hide_banner','-loglevel','warning','-i','pipe:0','-vn','-c:a','pcm_s16le','-f','wav','pipe:1'],'FFmpeg',stdin=y.stdout)
            y.stdout.close()
            self.fd=os.dup(f.stdout.fileno()); f.stdout.close()
            self.media=self.engine.media_new_fd(self.fd); self.media.add_option(':no-video'); self.player.set_media(self.media)
            self.active=True; self.deadline=time.monotonic()+120; self.state('Stream betöltése…')
            if self.player.play()==-1: raise RuntimeError('VLC nem tudta elindítani a lejátszást')
            self.set_volume(self.volume.value())
        except Exception as e: self.cleanup(); self.state('Indítási hiba: '+str(e))
    def pause(self):
        if self.active and self.started:
            s=self.player.get_state()
            if s in (vlc.State.Playing,vlc.State.Paused): self.player.set_pause(0 if s==vlc.State.Paused else 1)
    def next(self):
        row=self.list.row(self.current) if self.current is not None else self.list.currentRow()
        if row+1<self.list.count(): self.list.setCurrentRow(row+1); self.play()
        else: self.cleanup(); self.state('A lejátszási lista véget ért.')
    def poll(self):
        for _ in range(100):
            try:g,s=self.events.get_nowait()
            except queue.Empty:break
            if g==self.generation:self.note(s)
        if not self.active:return
        for p,name in zip(self.procs,('yt-dlp','FFmpeg')):
            if p.poll() not in (None,0):
                code=p.returncode; self.cleanup(); self.state(f'{name} hiba (kilépési kód: {code}). Lásd a naplót.'); return
        s=self.player.get_state()
        if s==vlc.State.Playing:
            if not self.started: self.started=True; self.set_volume(self.volume.value())
            self.state('Lejátszás folyamatban')
        elif s==vlc.State.Paused:self.state('Szünet')
        elif s==vlc.State.Ended:
            if self.started:self.next()
            else:self.cleanup(); self.state('A stream lejátszás nélkül véget ért.')
        elif s==vlc.State.Error:self.cleanup(); self.state('VLC lejátszási hiba.')
        elif not self.started and time.monotonic()>self.deadline:self.cleanup(); self.state('Időtúllépés a lejátszás indításakor.')
    def closeEvent(self,event):
        self.timer.stop(); self.cleanup(); self.player.release(); self.engine.release(); event.accept()

if __name__=='__main__':
    app=QApplication(sys.argv); w=Player(); w.show(); sys.exit(app.exec())
