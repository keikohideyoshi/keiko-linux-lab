import sys, os, sqlite3, json, random, re, subprocess, threading, queue, time
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from urllib.request import urlopen
from PyQt6.QtCore import Qt, QTimer, QSize
from PyQt6.QtGui import QPixmap,QIcon,QTextCursor,QShortcut,QKeySequence,QColor,QPalette
from PyQt6.QtWidgets import *
from engine import Player, vlc
import yt_dlp
ROOT=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'echo-vlc'; ROOT.mkdir(parents=True,exist_ok=True)
CACHE=ROOT/'covers'; CACHE.mkdir(exist_ok=True)
def canonical(u):
    p=urlparse(u.strip()); h=p.hostname; q=parse_qs(p.query)
    if p.scheme not in ('http','https') or h not in ('youtube.com','www.youtube.com','m.youtube.com','music.youtube.com','youtu.be'): raise ValueError('Érvénytelen YouTube URL')
    if q.get('list'):
        lid=q['list'][0]
        if not re.fullmatch(r'[A-Za-z0-9_-]+',lid):raise ValueError('Érvénytelen listaazonosító')
        if lid.startswith('RD'):
            v=q.get('v',[''])[0] or (lid[2:] if len(lid)==13 else '')
            if re.fullmatch(r'[A-Za-z0-9_-]{11}',v):return f'https://www.youtube.com/watch?v={v}&list={lid}&start_radio=1'
        return 'https://www.youtube.com/playlist?list='+lid
    v=p.path.strip('/').split('/')[-1] if h=='youtu.be' or p.path.startswith(('/shorts/','/live/','/embed/')) else q.get('v',[''])[0]
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',v): raise ValueError('Érvénytelen videóazonosító')
    return 'https://www.youtube.com/watch?v='+v
def fmt(t):
    if t is None or t<0:return '—'
    t=int(t); return f'{t//60}:{t%60:02d}'
class PlayingDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        if index.data(Qt.ItemDataRole.UserRole + 1):
            option = QStyleOptionViewItem(option)
            self.initStyleOption(option, index)
            selected = bool(option.state & QStyle.StateFlag.State_Selected)
            option.state &= ~QStyle.StateFlag.State_Selected
            option.backgroundBrush = QColor('#20463e')
            option.palette.setColor(QPalette.ColorRole.Text, QColor('#a6efcd'))
            style = option.widget.style() if option.widget else QApplication.style()
            style.drawControl(QStyle.ControlElement.CE_ItemViewItem, option, painter, option.widget)
            if selected:
                painter.save(); painter.setPen(QColor('#b794f6')); painter.drawRect(option.rect.adjusted(0,0,-1,-1)); painter.restore()
        else:
            super().paint(painter, option, index)

class Echo(Player):
    def __init__(self):
        super().__init__(); self.setWindowTitle('Echo VLC 0.3.3 • Obsidian'); self.resize(1160,740)
        self.db=sqlite3.connect(ROOT/'library.sqlite3'); self.db.executescript('''CREATE TABLE IF NOT EXISTS tracks(url TEXT PRIMARY KEY,title TEXT,duration INTEGER,thumb TEXT,fav INTEGER DEFAULT 0,pos INTEGER); CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY,url TEXT,title TEXT,played TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);''')
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('CREATE TABLE IF NOT EXISTS playlists(id INTEGER PRIMARY KEY,name TEXT NOT NULL UNIQUE); CREATE TABLE IF NOT EXISTS members(pid INTEGER REFERENCES playlists(id) ON DELETE CASCADE,url TEXT REFERENCES tracks(url) ON DELETE CASCADE,pos INTEGER,PRIMARY KEY(pid,url));')
        self.pid=None; self.play_pid=None; self.cancel=threading.Event(); self.import_dialog=None
        self.jobs=queue.Queue(); self.busy=False; self.mode=0; self.play_url=None; self.order=[]; self.back=[]; self.recorded=False; self.closing=False
        old=self.layout(); holder=QWidget(); holder.setLayout(old); holder.hide(); self.holder=holder
        # Preserve the original engine's URL list and controls, hidden from the new UI.
        self.list.clear(); self.list.hide(); self.log.hide(); self.status.setParent(self); self.volume.setParent(self); self.volume_label.setParent(self)
        outer=QVBoxLayout(self); top=QHBoxLayout(); outer.addLayout(top); top.addWidget(QLabel('E C H O   /   0.3.3  •  OBSIDIAN')); top.addStretch(); self.btn(top,'yt-dlp frissítése',self.update_ytdlp); self.btn(top,'Bezárás',self.close).setStyleSheet('QPushButton{background:#71333e;color:#fff} QPushButton:hover{background:#924552}')
        split=QSplitter(); outer.addWidget(split,1)
        left=QWidget(); l=QVBoxLayout(left); split.addWidget(left); l.addWidget(QLabel('ZENETÁR')); self.nav=QListWidget(); self.nav.addItems(['Összes zeneszám','Kedvencek','Előzmények']); l.addWidget(self.nav); self.nav.currentRowChanged.connect(self.change_view)
        l.addWidget(QLabel('SAJÁT LEJÁTSZÁSI LISTÁK')); self.plists=QListWidget(); l.addWidget(self.plists); self.plists.currentItemChanged.connect(self.choose_playlist)
        self.btn(l,'Új lista',self.new_playlist); self.btn(l,'Lista átnevezése',self.rename_playlist); self.btn(l,'Lista másolása',self.copy_playlist); self.btn(l,'Lista törlése',self.remove_playlist)
        self.btn(l,'Importálás fájlból',self.import_file); self.btn(l,'Exportálás',self.export_file); self.btn(l,'Diagnosztika',self.show_log)
        center=QWidget(); c=QVBoxLayout(center); split.addWidget(center); row=QHBoxLayout(); c.addLayout(row); self.entry=QLineEdit(); self.entry.setPlaceholderText('YouTube videó vagy lejátszási lista URL'); row.addWidget(self.entry,1); self.entry.returnPressed.connect(self.add_url); self.btn(row,'Hozzáadás',self.add_url)
        self.view=QListWidget(); self.view.setItemDelegate(PlayingDelegate(self.view)); self.highlighted_url=None; self.view.setIconSize(QSize(64,40)); self.view.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove); c.addWidget(self.view,1); self.view.itemDoubleClicked.connect(lambda _:self.play()); self.view.model().rowsMoved.connect(self.save_order)
        row=QHBoxLayout(); c.addLayout(row); self.btn(row,'Kedvenc ★',self.favorite); self.btn(row,'Listához adás',self.add_to_playlist); self.btn(row,'Törlés',self.delete_track)
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection); self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); self.view.customContextMenuRequested.connect(self.context_menu)
        self.delete_shortcut=QShortcut(QKeySequence('Delete'),self.view); self.delete_shortcut.setContext(Qt.ShortcutContext.WidgetShortcut); self.delete_shortcut.activated.connect(self.delete_track)
        self.summary=QLabel(); c.addWidget(self.summary)
        right=QWidget(); r=QVBoxLayout(right); split.addWidget(right); r.addWidget(QLabel('MOST SZÓL')); self.cover=QLabel('♫'); self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter); self.cover.setMinimumSize(160,130); r.addWidget(self.cover); self.title=QLabel('Nincs lejátszás'); self.title.setWordWrap(True); r.addWidget(self.title); r.addStretch(); split.setSizes([200,650,270])
        controls=QHBoxLayout(); outer.addLayout(controls); self.shuffle=QCheckBox('Véletlen'); controls.addWidget(self.shuffle); self.btn(controls,'Előző',self.previous); self.btn(controls,'Lejátszás',self.play); self.btn(controls,'Szünet / folytatás',self.pause); self.btn(controls,'Leállítás',self.stop); self.btn(controls,'Következő',self.next); self.repeat=QComboBox(); self.repeat.addItems(['Nincs ismétlés','Egy szám','Teljes lista']); controls.addWidget(self.repeat); controls.addWidget(self.volume_label); controls.addWidget(self.volume)
        times=QHBoxLayout(); outer.addLayout(times); self.elapsed=QLabel('0:00'); self.remaining=QLabel('—'); self.progress=QProgressBar(); self.progress.setTextVisible(False); times.addWidget(self.elapsed); times.addWidget(self.progress,1); times.addWidget(self.remaining); outer.addWidget(self.status)
        self.volume.setValue(int(self.setting('volume','80'))); self.volume.valueChanged.connect(lambda v:self.save_setting('volume',str(v))); self.reload_playlists(); self.nav.setCurrentRow(0); self.refresh(); self.jobtimer=QTimer(self); self.jobtimer.timeout.connect(self.process_jobs); self.jobtimer.start(150)
    def btn(self,layout,text,fn):
        b=QPushButton(text); b.clicked.connect(fn); layout.addWidget(b); return b
    def setting(self,k,d):
        row=self.db.execute('SELECT v FROM settings WHERE k=?',(k,)).fetchone(); return row[0] if row else d
    def save_setting(self,k,v):self.db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(k,v)); self.db.commit()
    def track(self,u):return self.db.execute('SELECT url,title,duration,thumb,fav,pos FROM tracks WHERE url=?',(u,)).fetchone()
    def selected(self):
        i=self.view.currentItem(); items=self.view.selectedItems(); i=i if i and i.isSelected() else (items[0] if items else None); return i.data(Qt.ItemDataRole.UserRole) if i else None
    def reload_playlists(self):
        self.plists.blockSignals(True); self.plists.clear()
        for pid,name,count in self.db.execute('SELECT p.id,p.name,COUNT(m.url) FROM playlists p LEFT JOIN members m ON m.pid=p.id GROUP BY p.id ORDER BY p.name COLLATE NOCASE'):
            item=QListWidgetItem(f'{name}  ({count})'); item.setData(Qt.ItemDataRole.UserRole,pid); self.plists.addItem(item)
            if pid==self.pid:self.plists.setCurrentItem(item)
        self.plists.blockSignals(False)
    def choose_playlist(self,item,old=None):
        if item is None:return
        self.pid=item.data(Qt.ItemDataRole.UserRole); self.mode=3; self.nav.blockSignals(True); self.nav.setCurrentRow(-1); self.nav.blockSignals(False); self.refresh()
    def change_view(self,n):
        if n<0:return
        self.mode=n; self.pid=None; self.plists.blockSignals(True); self.plists.setCurrentRow(-1); self.plists.blockSignals(False); self.refresh()
    def create_playlist(self,name):
        name=name.strip()
        if not name:raise ValueError('Adj meg egy nevet.')
        cur=self.db.execute('INSERT INTO playlists(name) VALUES(?)',(name,)); self.db.commit(); return cur.lastrowid
    def ask_name(self,title,default=''):
        name,ok=QInputDialog.getText(self,title,'Lista neve:',text=default); return name.strip() if ok else ''
    def new_playlist(self):
        name=self.ask_name('Új lista')
        if not name:return
        try:self.pid=self.create_playlist(name); self.reload_playlists(); self.choose_playlist(self.plists.currentItem())
        except Exception as e:self.state(str(e))
    def rename_playlist(self):
        if self.pid is None:return
        name=self.ask_name('Átnevezés',self.db.execute('SELECT name FROM playlists WHERE id=?',(self.pid,)).fetchone()[0])
        if not name:return
        try:self.db.execute('UPDATE playlists SET name=? WHERE id=?',(name,self.pid)); self.db.commit(); self.reload_playlists()
        except Exception as e:self.state(str(e))
    def copy_playlist(self):
        if self.pid is None:return
        name=self.ask_name('Lista másolása')
        if not name:return
        try:
            pid=self.create_playlist(name); self.db.execute('INSERT INTO members SELECT ?,url,pos FROM members WHERE pid=?',(pid,self.pid)); self.db.commit(); self.pid=pid; self.reload_playlists(); self.choose_playlist(self.plists.currentItem())
        except Exception as e:self.state(str(e))
    def remove_playlist(self):
        if self.pid is None:return
        if QMessageBox.question(self,'Lista törlése','A lista törlődik, a zeneszámok megmaradnak. Folytatod?')!=QMessageBox.StandardButton.Yes:return
        self.db.execute('DELETE FROM playlists WHERE id=?',(self.pid,)); self.db.commit(); self.change_view(0); self.nav.setCurrentRow(0); self.reload_playlists()
    def selected_urls(self):return list(dict.fromkeys(i.data(Qt.ItemDataRole.UserRole) for i in self.view.selectedItems()))
    def attach(self,pid,urls):
        for u in urls:self.db.execute('INSERT OR IGNORE INTO members SELECT ?,url,(SELECT COALESCE(MAX(pos),-1)+1 FROM members WHERE pid=?) FROM tracks WHERE url=?',(pid,pid,u))
    def destination(self,layout,default=None):
        combo=QComboBox(); combo.addItem('Csak a zenetárba',None); combo.addItem('Új saját lista…',-1)
        for pid,name in self.db.execute('SELECT id,name FROM playlists ORDER BY name'):combo.addItem(name,pid)
        if default is not None:combo.setCurrentIndex(max(0,combo.findData(default)))
        layout.addWidget(QLabel('Importálás / hozzáadás célja')); layout.addWidget(combo); return combo
    def resolve_destination(self,combo):
        pid=combo.currentData()
        if pid==-1:
            name=self.ask_name('Új saját lista')
            if not name:raise ValueError('A művelet megszakítva.')
            pid=self.create_playlist(name)
        return pid
    def add_to_playlist(self):
        urls=self.selected_urls()
        if not urls:return
        d=QDialog(self); d.setWindowTitle('Listához adás'); l=QVBoxLayout(d); combo=self.destination(l,-1); self.btn(l,'Hozzáadás',d.accept); self.btn(l,'Mégse',d.reject)
        if d.exec()!=QDialog.DialogCode.Accepted:return
        try:
            pid=self.resolve_destination(combo)
            if pid is not None:self.attach(pid,urls); self.db.commit(); self.reload_playlists(); self.refresh()
        except Exception as e:self.state(str(e))
    def context_menu(self,point):
        m=QMenu(self); m.addAction('Listához adás',self.add_to_playlist); m.addAction('Kedvenc',self.favorite); m.addAction('Törlés / eltávolítás',self.delete_track); m.exec(self.view.mapToGlobal(point))
    def refresh(self):
        selected=set(self.selected_urls()); self.view.clear(); self.view.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove if self.mode in (0,3) else QAbstractItemView.DragDropMode.NoDragDrop)
        if self.mode==2: rows=self.db.execute('SELECT h.url,h.title,t.duration,t.thumb,COALESCE(t.fav,0),h.played FROM history h LEFT JOIN tracks t ON t.url=h.url ORDER BY h.id DESC').fetchall()
        elif self.mode==3:rows=self.db.execute('SELECT t.* FROM members m JOIN tracks t ON t.url=m.url WHERE m.pid=? ORDER BY m.pos',(self.pid,)).fetchall()
        else: rows=self.db.execute('SELECT * FROM tracks '+('WHERE fav=1 ' if self.mode==1 else '')+'ORDER BY pos').fetchall()
        for u,t,d,im,f,p in rows:
            item=QListWidgetItem(('★ ' if f else '')+(t or u)+'   ·   '+fmt(d)+(('   ·   '+str(p)) if self.mode==2 else '')); item.setData(Qt.ItemDataRole.UserRole,u)
            if im and Path(im).is_file():item.setIcon(QIcon(im))
            self.view.addItem(item)
            if u in selected:item.setSelected(True)
        self.update_playing_highlight(force=True)
        self.summary.setText(f'{len(rows)} zeneszám · {fmt(sum(r[2] or 0 for r in rows))} perc:másodperc'+(' (ismert időtartam)' if any(r[2] is None for r in rows) else ''))
    def update_playing_highlight(self, force=False):
        url = self.play_url if self.active and self.started else None
        if not force and url == self.highlighted_url:return
        self.highlighted_url = url
        for i in range(self.view.count()):
            item = self.view.item(i)
            item.setData(Qt.ItemDataRole.UserRole + 1, bool(url and item.data(Qt.ItemDataRole.UserRole)==url))
    def stop(self):
        super().stop()
        if hasattr(self,'view'):self.update_playing_highlight()
    def save_order(self,*_):
        urls=[self.view.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.view.count())]
        if self.mode==0:self.db.executemany('UPDATE tracks SET pos=? WHERE url=?',enumerate(urls))
        elif self.mode==3:self.db.executemany('UPDATE members SET pos=? WHERE url=? AND pid=?',[(i,u,self.pid) for i,u in enumerate(urls)])
        self.db.commit()
    def favorite(self):
        self.db.executemany('UPDATE tracks SET fav=1-fav WHERE url=?',[(u,) for u in self.selected_urls()]); self.db.commit(); self.refresh()
    def delete_track(self):
        urls=self.selected_urls()
        if not urls:return
        msg='Csak ebből a listából távolítod el' if self.mode==3 else ('Az előzményekből törlöd' if self.mode==2 else 'A zenetárból és minden saját listából törlöd')
        if QMessageBox.question(self,'Megerősítés',f'{msg} a kijelölt {len(urls)} számot?')!=QMessageBox.StandardButton.Yes:return
        for u in urls:
            if self.mode==2:self.db.execute('DELETE FROM history WHERE url=?',(u,))
            elif self.mode==3:self.db.execute('DELETE FROM members WHERE pid=? AND url=?',(self.pid,u))
            else:self.db.execute('DELETE FROM tracks WHERE url=?',(u,))
        if self.mode in (0,1) or (self.mode==3 and self.pid==self.play_pid):
            self.order=[u for u in self.order if u not in urls]; self.back=[u for u in self.back if u not in urls]
            if self.play_url in urls:self.stop()
        self.db.commit(); self.reload_playlists(); self.refresh()
    def add_url(self):
        try:u=canonical(self.entry.text())
        except Exception as e:self.state(str(e));return
        self.fetch([u])
    def fetch(self,urls):
        if self.busy:self.state('Egy másik háttérművelet fut.');return
        islist=any('list=' in u for u in urls) or len(urls)>1
        limit=25; pid=self.pid; covers=True
        if islist:
            d=QDialog(self); d.setWindowTitle('Lista lekérése'); l=QVBoxLayout(d); l.addWidget(QLabel('YouTube Mix' if any('list=RD' in u for u in urls) else 'Lejátszási lista / fájl'))
            l.addWidget(QLabel('Maximális elemszám listánként')); box=QComboBox(); box.addItems(['10','25','50','100','500']); box.setCurrentText('25'); l.addWidget(box); self.btn(l,'Lekérés',d.accept); self.btn(l,'Mégse',d.reject)
            if d.exec()!=QDialog.DialogCode.Accepted:return
            limit=int(box.currentText())
        self.entry.clear(); self.busy=True; self.cancel.clear(); self.pending_pid=pid; self.preview_required=islist; self.state('Metaadatok lekérése…'); self.open_progress('Lista lekérése…')
        def work():
            found=[]; errors=[]
            try:
                for u in urls:
                    if self.cancel.is_set():break
                    try:
                        opts={'quiet':True,'skip_download':True,'extract_flat':'in_playlist','socket_timeout':15,'retries':1,'ignoreerrors':True,'playlistend':limit,'lazy_playlist':True}
                        with yt_dlp.YoutubeDL(opts) as y:
                            data=y.extract_info(u,download=False)
                            if not data:raise ValueError('A lista vagy videó nem érhető el.')
                            for e in data.get('entries',[data]):
                                if self.cancel.is_set():break
                                if not e:errors.append('Nem elérhető listaelem');continue
                                v=e.get('id','')
                                if not re.fullmatch(r'[A-Za-z0-9_-]{11}',v):errors.append('Érvénytelen videóazonosító');continue
                                found.append(('https://www.youtube.com/watch?v='+v,e.get('title') or v,e.get('duration'),e.get('thumbnail') or 'https://i.ytimg.com/vi/'+v+'/hqdefault.jpg'))
                                self.jobs.put(('progress',f'{len(found)} zeneszám megtalálva'))
                    except Exception as ex:errors.append(str(ex))
            finally:self.jobs.put(('preview',(found,errors)))
        threading.Thread(target=work,daemon=True).start()
    def open_progress(self,label):
        self.import_dialog=QProgressDialog(label,'Megszakítás',0,0,self); self.import_dialog.setWindowTitle('Importálás'); self.import_dialog.setMinimumDuration(0); self.import_dialog.setWindowModality(Qt.WindowModality.WindowModal); self.import_dialog.canceled.connect(self.cancel.set); self.import_dialog.show()
    def close_progress(self):
        if self.import_dialog:self.import_dialog.blockSignals(True); self.import_dialog.close(); self.import_dialog.deleteLater(); self.import_dialog=None
    def preview(self,found,errors):
        self.close_progress()
        for e in errors:self.note(e)
        if self.cancel.is_set():self.busy=False; self.state('Lekérés megszakítva.');return
        if not found:self.busy=False; self.state('Nem sikerült zeneszámokat lekérni. Lásd: Diagnosztika.');return
        unique={r[0]:r for r in found}; rows=list(unique.values()); pid=self.pending_pid; covers=True
        if self.preview_required:
            d=QDialog(self); d.setWindowTitle('Importálás előnézete'); d.resize(760,560); l=QVBoxLayout(d); l.addWidget(QLabel(f'{len(rows)} zeneszám · {len(errors)} sikertelen elem')); view=QListWidget(); l.addWidget(view)
            for u,t,dur,im in rows:
                item=QListWidgetItem(t+' · '+fmt(dur)+('  [Már a zenetárban]' if self.track(u) else '')); item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable); item.setCheckState(Qt.CheckState.Checked); item.setData(Qt.ItemDataRole.UserRole,u); view.addItem(item)
            buttons=QHBoxLayout(); l.addLayout(buttons); self.btn(buttons,'Összes',lambda:[view.item(i).setCheckState(Qt.CheckState.Checked) for i in range(view.count())]); self.btn(buttons,'Egyik sem',lambda:[view.item(i).setCheckState(Qt.CheckState.Unchecked) for i in range(view.count())]); combo=self.destination(l,pid); cb=QCheckBox('Bélyegképek lekérése'); cb.setChecked(True); l.addWidget(cb); self.btn(l,'Importálás',d.accept); self.btn(l,'Mégse',d.reject)
            if d.exec()!=QDialog.DialogCode.Accepted:self.busy=False; self.state('Importálás megszakítva.');return
            rows=[unique[view.item(i).data(Qt.ItemDataRole.UserRole)] for i in range(view.count()) if view.item(i).checkState()==Qt.CheckState.Checked]; covers=cb.isChecked()
            if not rows:self.busy=False; self.state('Nincs kijelölt zeneszám.');return
            try:pid=self.resolve_destination(combo)
            except Exception as e:self.busy=False; self.state(str(e));return
        self.target_pid=pid; self.counts=[0,0,len(errors),0]; self.open_progress('Zeneszámok importálása…')
        def work():
            try:
                for u,t,dur,im in rows:
                    if self.cancel.is_set():break
                    path=CACHE/(u.split('=')[-1]+'.jpg')
                    if covers and not path.exists():
                        try:
                            with urlopen(im,timeout=8) as response:blob=response.read(4*1024*1024)
                            path.write_bytes(blob)
                        except Exception:pass
                    self.jobs.put(('track',(u,t,dur,str(path) if path.exists() else '')))
            finally:self.jobs.put(('import_done',None))
        threading.Thread(target=work,daemon=True).start()
    def process_jobs(self):
        changed=False
        for _ in range(50):
            try:k,v=self.jobs.get_nowait()
            except queue.Empty:break
            if k=='preview':self.preview(*v)
            elif k=='progress':
                if self.import_dialog:self.import_dialog.setLabelText(v)
            elif k=='track':
                exists=self.track(v[0]); self.counts[1 if exists else 0]+=1
                self.db.execute('INSERT INTO tracks(url,title,duration,thumb,pos) VALUES(?,?,?,?,(SELECT COALESCE(MAX(pos),-1)+1 FROM tracks)) ON CONFLICT(url) DO UPDATE SET title=excluded.title,duration=COALESCE(excluded.duration,tracks.duration),thumb=COALESCE(NULLIF(excluded.thumb,\'\'),tracks.thumb)',v)
                if self.target_pid is not None and self.db.execute('SELECT 1 FROM playlists WHERE id=?',(self.target_pid,)).fetchone():
                    before=self.db.total_changes; self.attach(self.target_pid,[v[0]]); self.counts[3]+=self.db.total_changes-before
                self.db.commit(); changed=True
                if self.import_dialog:self.import_dialog.setLabelText(f'{sum(self.counts[:2])} zeneszám feldolgozva')
            elif k=='import_done':
                self.close_progress(); self.busy=False; a,b,c,d=self.counts; msg=f'{a} új, {b} már meglévő, {c} sikertelen; {d} új listatagság.'; self.state(('Megszakítva: ' if self.cancel.is_set() else 'Import kész: ')+msg); self.reload_playlists()
            elif k=='error':self.note(v); self.state('Háttérműveleti hiba – lásd a naplót')
            elif k=='info':self.note(v); self.state(v)
            elif k=='done':self.busy=False; self.updating=False; self.state('Háttérművelet befejeződött')
        if changed:self.reload_playlists(); self.refresh()
    def play(self):
        if getattr(self,'updating',False):return
        u=self.selected()
        if not u:return
        self.play_pid=self.pid; self.order=list(dict.fromkeys(self.view.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.view.count()))); self.back=[]; self.play_track(u)
    def play_track(self,u):
        self.play_url=u; self.recorded=False; self.list.clear(); self.current=None; self.list.addItem(u); self.list.setCurrentRow(0); t=self.track(u); self.title.setText(t[1] if t else u); self.cover.setText('♫'); self.cover.setPixmap(QPixmap())
        if t and t[3]:
            pix=QPixmap(t[3]); self.cover.setPixmap(pix.scaled(250,190,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        if self.cover.pixmap().isNull():self.cover.setText('♫')
        self.elapsed.setText('0:00'); self.remaining.setText(fmt(t[2]) if t else '—'); self.progress.setRange(0,1000); self.progress.setValue(0); super().play(); self.update_playing_highlight()
    def next(self):
        automatic=self.active and self.player.get_state()==vlc.State.Ended
        if automatic and self.repeat.currentIndex()==1 and self.play_url:self.play_track(self.play_url);return
        order=self.order
        if not order:self.stop();return
        if self.shuffle.isChecked():
            options=[u for u in order if u!=self.play_url and u not in self.back]
            if not options and self.repeat.currentIndex()==2:self.back=[]; options=[u for u in order if u!=self.play_url] or order
            target=random.choice(options) if options else None
        else:
            i=order.index(self.play_url)+1 if self.play_url in order else 0; target=order[i] if i<len(order) else (order[0] if self.repeat.currentIndex()==2 else None)
        if target:
            if self.play_url:self.back.append(self.play_url)
            self.play_track(target)
        else:self.stop(); self.state('A lejátszási lista véget ért.')
    def previous(self):
        if self.back:self.play_track(self.back.pop())
        elif self.play_url:self.play_track(self.play_url)
    def poll(self):
        super().poll()
        if not hasattr(self,'view'):return
        self.update_playing_highlight()
        if not hasattr(self,'db') or not self.active or not self.started:return
        if not self.recorded:
            self.recorded=True; t=self.track(self.play_url); self.db.execute('INSERT INTO history(url,title) VALUES(?,?)',(self.play_url,t[1] if t else self.play_url)); self.db.commit()
            if self.mode==2:self.refresh()
        seconds=max(0,self.player.get_time()/1000); t=self.track(self.play_url); d=t[2] if t else None; self.elapsed.setText(fmt(seconds)); self.remaining.setText('−'+fmt(max(0,d-seconds)) if d else '—'); self.progress.setValue(min(1000,int(seconds/d*1000)) if d else 0)
    def import_file(self):
        path,_=QFileDialog.getOpenFileName(self,'Importálás','','Listák (*.json *.m3u *.m3u8 *.txt)')
        if not path:return
        try:
            raw=Path(path).read_text(encoding='utf-8-sig'); values=json.loads(raw) if path.endswith('.json') else raw.splitlines(); urls=[]
            for v in values:
                try:urls.append(canonical(v['url'] if isinstance(v,dict) else v))
                except Exception:pass
            if urls:self.fetch(list(dict.fromkeys(urls)))
            else:self.state('Nincs importálható YouTube-link.')
        except Exception as e:self.state(str(e))
    def export_file(self):
        path,_=QFileDialog.getSaveFileName(self,'Exportálás','echo.m3u8','M3U8 (*.m3u8);;M3U (*.m3u);;JSON (*.json);;TXT (*.txt)')
        if not path:return
        rows=[self.track(self.view.item(i).data(Qt.ItemDataRole.UserRole)) for i in range(self.view.count())]; rows=[r for r in rows if r]
        try:
            if path.endswith('.json'): data=json.dumps([dict(url=r[0],title=r[1],duration=r[2]) for r in rows],ensure_ascii=False,indent=2)
            elif path.endswith(('.m3u','.m3u8')):data='#EXTM3U\n'+''.join(f'#EXTINF:{r[2] or -1},{r[1]}\n{r[0]}\n' for r in rows)
            else:data='\n'.join(r[0] for r in rows)+'\n'
            Path(path).write_text(data,encoding='utf-8'); self.state('Exportálva')
        except Exception as e:self.state(str(e))
    def show_log(self):
        d=QDialog(self); d.setWindowTitle('Diagnosztika'); d.resize(760,450); l=QVBoxLayout(d); log=QPlainTextEdit(self.log.toPlainText()); log.setReadOnly(True); l.addWidget(log); log.moveCursor(QTextCursor.MoveOperation.End); self.btn(l,'Bezárás',d.accept); d.exec()
    def update_ytdlp(self):
        if self.active or self.busy:self.state('Előbb állítsd le a lejátszást és várd meg az importot.');return
        if sys.prefix == sys.base_prefix:
            self.state('A frissítéshez indítsd a programot a start.sh virtuális környezetéből.');return
        if QMessageBox.question(self,'Frissítés','Frissíted a yt-dlp csomagot ebben a virtuális környezetben?') != QMessageBox.StandardButton.Yes:return
        self.busy=True; self.updating=True; self.state('yt-dlp frissítése…')
        def work():
            try:
                p=subprocess.run([sys.executable,'-m','pip','install','--disable-pip-version-check','-U','yt-dlp[default]'],capture_output=True,text=True,timeout=180)
                if p.returncode:raise RuntimeError(p.stderr)
                self.jobs.put(('error' if p.returncode else 'info','Frissítve; indítsd újra az Echót.'))
            except Exception as e:self.jobs.put(('error',str(e)))
            finally:self.jobs.put(('done',None))
        threading.Thread(target=work,daemon=True).start()
    def closeEvent(self,event):
        if getattr(self,'updating',False):
            event.ignore(); QMessageBox.information(self,'Folyamatban','Várd meg a yt-dlp frissítés végét.');return
        self.cancel.set(); self.jobtimer.stop(); super().closeEvent(event); self.db.close()
if __name__=='__main__':
    app=QApplication(sys.argv); w=Echo(); w.show(); sys.exit(app.exec())
