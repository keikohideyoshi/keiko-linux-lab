import sys, os, json
from PySide6.QtCore import Qt,QThread,Signal
from PySide6.QtWidgets import *
import engine as e

def fmt(n):
    if n is None:return 'Ismeretlen'
    return f'{n/1024**3:.2f} GiB' if abs(n)>=1024**3 else f'{n/1024**2:.2f} MiB'
class Worker(QThread):
    done=Signal(object); failed=Signal(str)
    def __init__(self,fn): super().__init__();self.fn=fn
    def run(self):
        try:self.done.emit(self.fn())
        except Exception as ex:self.failed.emit(str(ex))
class Window(QMainWindow):
    def __init__(self):
        super().__init__();self.setWindowTitle('Endeavour Care 2.0.1');self.resize(1080,700);self.rows=[];self.worker=None
        root=QWidget();self.setCentralWidget(root);layout=QHBoxLayout(root);nav=QVBoxLayout();layout.addLayout(nav);brand=QLabel('ENDEAVOUR\nCARE  2.0.1');brand.setStyleSheet('font-size:23px;font-weight:bold;color:#b5a2ff;padding:18px');nav.addWidget(brand)
        self.menu=QListWidget();self.menu.setFixedWidth(205);self.menu.addItems(['Áttekintés','Rendszertakarítás','Alkalmazások','Böngészők','Rendszerdiagnosztika','Előzmények']);nav.addWidget(self.menu);close=QPushButton('Bezárás');close.clicked.connect(self.close);nav.addWidget(close)
        body=QVBoxLayout();layout.addLayout(body,1);self.title=QLabel();self.title.setStyleSheet('font-size:25px;font-weight:bold');body.addWidget(self.title);self.status=QLabel();self.status.setWordWrap(True);body.addWidget(self.status)
        self.stack=QStackedWidget();body.addWidget(self.stack,1);self.table=QTableWidget(0,4);self.table.setHorizontalHeaderLabels(['Kijelölés','Modul / alkalmazás','Becsült méret','Megjegyzés']);self.table.horizontalHeader().setSectionResizeMode(3,QHeaderView.ResizeMode.Stretch);self.table.setColumnWidth(0,80);self.table.setColumnWidth(1,240);self.table.setColumnWidth(2,120);self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.stack.addWidget(self.table);self.output=QPlainTextEdit();self.output.setReadOnly(True);self.stack.addWidget(self.output)
        bar=QHBoxLayout();body.addLayout(bar);self.refresh=QPushButton('Elemzés / frissítés');self.refresh.clicked.connect(self.load);bar.addWidget(self.refresh);self.go=QPushButton('Kijelöltek takarítása');self.go.clicked.connect(self.cleanup);bar.addWidget(self.go);self.menu.currentRowChanged.connect(self.load);self.menu.setCurrentRow(0)
    def busy(self,b):
        self.menu.setEnabled(not b);self.refresh.setEnabled(not b);self.go.setEnabled(not b);self.table.setEnabled(not b)
    def task(self,fn,callback):
        self.busy(True);self.status.setText('Dolgozom…');self.worker=Worker(fn);self.worker.done.connect(callback);self.worker.failed.connect(lambda msg:(self.status.setText(msg),QMessageBox.warning(self,'Hiba',msg)));self.worker.finished.connect(lambda:self.busy(False));self.worker.start()
    def load(self,*args):
        i=self.menu.currentRow();self.title.setText(self.menu.currentItem().text());self.go.setVisible(i in (1,2,3));self.rows=[];self.table.setRowCount(0)
        if i in (0,4,5):
            self.stack.setCurrentIndex(1);self.output.clear()
            if i==0:self.task(e.scan,lambda rows:self.output.setPlainText('Szabad hely a gyökérfájlrendszeren: '+fmt(e.free())+'\n\n'+ '\n'.join(r['name']+': '+fmt(r['bytes']) for r in rows)+'\n\nA méretek becslések; nem adhatók feltétlenül össze.') or self.status.setText('Elemzés kész.'))
            elif i==4:self.task(e.diagnose,lambda x:(self.output.setPlainText(x),self.status.setText('Diagnosztika kész. A nyers eszközkimenet angol lehet.')))
            else:
                try:
                    records=[json.loads(x) for x in e.history().splitlines()];self.output.setPlainText('\n\n'.join(r['date']+' | Lemezváltozás: '+fmt(r['root_delta_bytes'])+'\n'+'\n'.join(('OK: ' if o['ok'] else 'Hiba: ')+o['name']+' — '+o['message'] for o in r['operations']) for r in reversed(records)) or 'Még nincs előzmény.');self.status.setText('Helyi előzmények')
                except Exception as ex:self.status.setText(str(ex))
        else:self.stack.setCurrentIndex(0);self.task({1:e.scan,2:e.apps,3:e.browsers}[i],self.populate)
    def populate(self,rows):
        self.rows=rows;self.table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            check=QTableWidgetItem();check.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsUserCheckable);check.setCheckState(Qt.CheckState.Unchecked);self.table.setItem(i,0,check)
            for j,v in enumerate([r['name'],fmt(r['bytes']),r['detail']],1):self.table.setItem(i,j,QTableWidgetItem(v))
        self.status.setText(f'{len(rows)} tétel. Csak a kézzel kijelölt elemek törlődnek.')
    def cleanup(self):
        rows=[r for i,r in enumerate(self.rows) if self.table.item(i,0).checkState()==Qt.CheckState.Checked]
        if not rows:return
        if QMessageBox.question(self,'Megerősítés','Véglegesen törlöd a kijelölt gyorsítótárakat / maradványokat?\nAz eltávolított csomagok külön sorai minden archivált verziót törölnek.\nZárd be az érintett alkalmazásokat és ne futtass csomagfrissítést. Egyedi cache esetén offline adatok is elveszhetnek.\n\n'+ '\n'.join(r['name'] for r in rows))!=QMessageBox.StandardButton.Yes:return
        self.task(lambda:e.execute(rows),self.completed)
    def completed(self,r):
        self.stack.setCurrentIndex(1);self.output.setPlainText('\n'.join(('Sikeres: ' if o['ok'] else 'Hiba: ')+o['name']+' — '+o['message'] for o in r['operations'])+'\n\nGyökérfájlrendszer szabad helyének változása: '+fmt(r['root_delta_bytes']));self.status.setText('Karbantartás befejezve. Új elemzéshez kattints a frissítésre.');self.rows=[];self.table.setRowCount(0)
    def closeEvent(self,event):
        if self.worker and self.worker.isRunning():event.ignore();QMessageBox.information(self,'Folyamatban','Várd meg a művelet végét.')
        else:event.accept()
if __name__=='__main__':
    if os.geteuid()==0:sys.exit('Ne futtasd rootként!')
    app=QApplication(sys.argv);app.setStyle('Fusion');app.setStyleSheet('QWidget{background:#15171e;color:#e1e3ed;font-size:14px} QListWidget,QTableWidget,QPlainTextEdit{background:#1d202a;border:1px solid #343847;border-radius:6px} QListWidget::item{padding:14px} QListWidget::item:selected{background:#504078} QPushButton{background:#544184;border:0;border-radius:6px;padding:12px} QPushButton:disabled{background:#30323b;color:#777} QHeaderView::section{background:#292d39;padding:8px;border:0} QTableWidget{gridline-color:#303440}');w=Window();w.show();sys.exit(app.exec())
