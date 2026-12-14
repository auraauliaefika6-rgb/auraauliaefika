"""RACLEAN — Sistem Informasi Monitoring Kebersihan berbasis Python POO, Tkinter, SQLite.
Jalankan: python Sistem_Monitoring_Kebersihan.py
Versi V3: python -m pip install pillow. Data contoh pemeriksaan dapat dihapus melalui Data Monitoring.
"""
import csv
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date, datetime, timedelta
from pathlib import Path

C = dict(bg='#EDF6EA', white='#FFFFFF', side='#2F6B3A', side_hover='#3E8A4D',
         side_active='#4FA65E', pink='#4FA65E', pale='#F7FBF3', line='#D4E3CC',
         ink='#243424', muted='#60725D', green='#2E7D32', greenbg='#DFF1DE',
         amber='#A56B1F', amberbg='#FFF3D6', red='#B64D3B', redbg='#FCE6E0')
FONT = 'Segoe UI'
STATUSES = ('Bersih', 'Perlu Dibersihkan', 'Kotor')
AREAS = ('Ruang Kelas', 'Toilet', 'Halaman', 'Koridor', 'Kantin', 'Ruang Kantor', 'Perpustakaan', 'Tempat Sampah')


def status_for(score):
    return 'Bersih' if score >= 80 else 'Perlu Dibersihkan' if score >= 60 else 'Kotor'


def label(parent, text='', size=10, color=None, bg=None, bold=False, **kwargs):
    return tk.Label(parent, text=text, font=(FONT, size, 'bold' if bold else 'normal'),
                    fg=color or C['ink'], bg=bg or parent.cget('bg'), **kwargs)


def button(parent, text, command, primary=True, **kwargs):
    bg = C['pink'] if primary else C['pale']
    fg = C['white'] if primary else C['pink']
    b = tk.Button(parent, text=text, command=command, font=(FONT, 10, 'bold'),
                  bg=bg, fg=fg, activebackground=C['side_hover'] if primary else C['line'],
                  activeforeground=C['white'] if primary else C['side'], relief='flat', bd=0,
                  padx=15, pady=9, cursor='hand2', **kwargs)
    return b


class MonitoringRepository:
    """Enkapsulasi akses database dan operasi CRUD."""
    def __init__(self, path):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        with self.conn:
            self.conn.execute('''CREATE TABLE IF NOT EXISTS monitoring(
                id INTEGER PRIMARY KEY AUTOINCREMENT, tanggal TEXT NOT NULL,
                lokasi TEXT NOT NULL, petugas TEXT NOT NULL, skor INTEGER NOT NULL CHECK(skor BETWEEN 0 AND 100),
                catatan TEXT NOT NULL DEFAULT '', tindak_lanjut TEXT NOT NULL DEFAULT 'Belum Ditindaklanjuti',
                contoh INTEGER NOT NULL DEFAULT 0)''')
            # Migrasi aditif: data pemeriksaan dan pengaduan V2 tetap utuh.
            columns={r[1] for r in self.conn.execute('PRAGMA table_info(monitoring)')}
            for name,kind in [('foto','BLOB'),('skor_visual','INTEGER'),('analisis_visual','TEXT')]:
                if name not in columns: self.conn.execute(f'ALTER TABLE monitoring ADD COLUMN {name} {kind}')
            self.conn.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)')
            if not self.conn.execute("SELECT 1 FROM settings WHERE key='initialized'").fetchone():
                today = date.today()
                samples = [
                    (0,'Ruang Kelas','Nadia',92,'Lantai dan meja sudah bersih.','Selesai'),
                    (0,'Toilet','Rani',52,'Lantai basah dan perlu disikat.','Belum Ditindaklanjuti'),
                    (1,'Halaman','Dina',76,'Terdapat daun kering.','Dalam Proses'),
                    (1,'Koridor','Nadia',88,'Pemeriksaan rutin.','Selesai'),
                    (2,'Kantin','Rani',68,'Meja perlu dibersihkan.','Belum Ditindaklanjuti'),
                    (2,'Ruang Kantor','Dina',96,'Ruangan rapi.','Selesai'),
                    (3,'Perpustakaan','Nadia',85,'Rak buku bersih.','Selesai'),
                    (4,'Tempat Sampah','Rani',45,'Sampah perlu diangkut.','Dalam Proses')]
                self.conn.executemany('INSERT INTO monitoring(tanggal,lokasi,petugas,skor,catatan,tindak_lanjut,contoh) VALUES(?,?,?,?,?,?,1)',
                    [((today-timedelta(days=d)).isoformat(), l,p,s,c,t) for d,l,p,s,c,t in samples])
                self.conn.execute("INSERT INTO settings VALUES('initialized','1')")

    def all(self, search='', status='Semua Status', period='Semua Waktu'):
        rows = self.conn.execute('SELECT id,tanggal,lokasi,petugas,skor,catatan,tindak_lanjut,contoh,skor_visual,CASE WHEN foto IS NULL THEN 0 ELSE 1 END AS has_photo FROM monitoring ORDER BY tanggal DESC,id DESC').fetchall()
        keyword = search.strip().casefold()
        today = date.today()
        result = []
        for r in rows:
            if keyword and keyword not in ' '.join(str(r[k]) for k in ('tanggal','lokasi','petugas','catatan','tindak_lanjut')).casefold():
                continue
            if status != 'Semua Status' and status_for(r['skor']) != status:
                continue
            if period == 'Hari Ini' and r['tanggal'] != today.isoformat():
                continue
            if period == '7 Hari Terakhir' and not ((today-timedelta(days=6)).isoformat() <= r['tanggal'] <= today.isoformat()):
                continue
            if period == 'Bulan Ini' and not r['tanggal'].startswith(today.strftime('%Y-%m')):
                continue
            result.append(r)
        return result

    def get(self, ident):
        return self.conn.execute('SELECT * FROM monitoring WHERE id=?',(ident,)).fetchone()

    def save(self, values, ident=None, photo=None, analysis=None):
        visual=analysis['score'] if analysis is not None else None
        meta=json.dumps(analysis,ensure_ascii=False) if analysis is not None else None
        with self.conn:
            if ident is None:
                return self.conn.execute('INSERT INTO monitoring(tanggal,lokasi,petugas,skor,catatan,tindak_lanjut,foto,skor_visual,analisis_visual) VALUES(?,?,?,?,?,?,?,?,?)',(*values,photo,visual,meta)).lastrowid
            else:
                self.conn.execute('UPDATE monitoring SET tanggal=?,lokasi=?,petugas=?,skor=?,catatan=?,tindak_lanjut=?,foto=?,skor_visual=?,analisis_visual=? WHERE id=?',(*values,photo,visual,meta,ident))
                return ident

    def delete(self, ident):
        with self.conn:
            self.conn.execute('DELETE FROM monitoring WHERE id=?',(ident,))

    def delete_samples(self):
        with self.conn:
            self.conn.execute('DELETE FROM monitoring WHERE contoh=1')

    def close(self):
        self.conn.close()


class ScrollPage(tk.Frame):
    """Halaman yang dapat digulir ketika ukuran layar kecil."""
    def __init__(self, parent):
        super().__init__(parent, bg=C['bg'])
        self.canvas = tk.Canvas(self,bg=C['bg'],highlightthickness=0)
        bar = ttk.Scrollbar(self,orient='vertical',command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y'); self.canvas.pack(side='left',fill='both',expand=True)
        self.body = tk.Frame(self.canvas,bg=C['bg'])
        self.window = self.canvas.create_window((0,0),window=self.body,anchor='nw')
        self.body.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(self.window,width=e.width))

    def scroll(self, event):
        if getattr(event,'num',None)==4: delta=-1
        elif getattr(event,'num',None)==5: delta=1
        else: delta=-1 if event.delta>0 else 1
        self.canvas.yview_scroll(delta*3,'units')


class RecordDialog(tk.Toplevel):
    def __init__(self, app, record=None):
        super().__init__(app)
        self.app,self.record=app,record
        self.analysis=json.loads(record['analisis_visual']) if record and record['analisis_visual'] else None
        self.title('Edit Pemeriksaan' if record else 'Tambah Pemeriksaan')
        self.configure(bg=C['white']); self.transient(app); self.grab_set()
        w=min(1040,self.winfo_screenwidth()-80); h=min(790,self.winfo_screenheight()-100)
        self.geometry(f'{w}x{h}'); self.minsize(650,460)
        head=tk.Frame(self,bg=C['pale'],padx=24,pady=15); head.pack(fill='x')
        label(head,'Edit pemeriksaan' if record else 'Pemeriksaan baru',19,bold=True).pack(anchor='w')
        label(head,'Isi data lokasi, unggah foto, dan konfirmasi hasil penilaian.',10,C['muted']).pack(anchor='w',pady=(4,0))
        footer=tk.Frame(self,bg=C['white'],padx=22,pady=12); footer.pack(side='bottom',fill='x')
        button(footer,'Simpan Data',self.submit).pack(side='right'); button(footer,'Batal',self.destroy,False).pack(side='right',padx=8)
        page=ScrollPage(self); page.pack(fill='both',expand=True)
        self.bind('<MouseWheel>',page.scroll); self.bind('<Button-4>',page.scroll); self.bind('<Button-5>',page.scroll)
        body=tk.Frame(page.body,bg=C['white'],padx=20,pady=14); body.pack(fill='both',expand=True,padx=10,pady=10)
        body.grid_columnconfigure(0,weight=1,uniform='form'); body.grid_columnconfigure(1,weight=1,uniform='form')
        left=tk.Frame(body,bg=C['white']); left.grid(row=0,column=0,sticky='nsew',padx=(0,12))
        right=tk.Frame(body,bg=C['white']); right.grid(row=0,column=1,sticky='nsew',padx=(12,0))
        label(left,'01   Informasi pemeriksaan',13,bold=True).pack(anchor='w',pady=(0,7))
        self.vars={}
        for field,title,default,choices in [
            ('tanggal','Tanggal (YYYY-MM-DD)',date.today().isoformat(),None),
            ('lokasi','Lokasi / area','',AREAS),('petugas','Nama petugas','',None),
            ('skor','Skor akhir petugas (0–100)','',None),
            ('tindak_lanjut','Tindak lanjut','Belum Ditindaklanjuti',('Belum Ditindaklanjuti','Dalam Proses','Selesai'))]:
            label(left,title,10,bold=True).pack(anchor='w',pady=(6,4))
            v=tk.StringVar(value=str(record[field]) if record else default); self.vars[field]=v
            widget=ttk.Combobox(left,textvariable=v,values=choices,state='readonly' if field=='tindak_lanjut' else 'normal') if choices else ttk.Entry(left,textvariable=v)
            widget.pack(fill='x',ipady=3)
            if field=='skor':
                self.preview=label(left,'',9,C['muted']); self.preview.pack(anchor='w',pady=(3,0))
                v.trace_add('write',self.update_status); self.update_status()
        label(left,'Catatan / temuan',10,bold=True).pack(anchor='w',pady=(9,4))
        self.notes=tk.Text(left,height=4,font=(FONT,10),bg=C['pale'],fg=C['ink'],relief='flat',highlightthickness=1,highlightbackground=C['line'],wrap='word',padx=8,pady=6)
        self.notes.pack(fill='x'); self.notes.insert('1.0',record['catatan'] if record else '')
        label(right,'02   Foto dan estimasi visual',13,bold=True).pack(anchor='w',pady=(0,5))
        label(right,'JPG, PNG, WEBP, BMP • maksimal 15 MB',9,C['muted']).pack(anchor='w',pady=(0,6))
        self.photo_panel=PhotoPanel(right,photo=record['foto'] if record else None,marks=self.analysis.get('marks',[]) if self.analysis else [],height=230)
        self.photo_panel.pack(fill='x')
        tools=tk.Frame(right,bg=C['white']); tools.pack(fill='x',pady=7)
        button(tools,'Upload Foto',self.upload).pack(side='left')
        button(tools,'Analisis Ulang',self.analyze,False).pack(side='left',padx=5)
        button(right,'Hapus Foto',self.remove_photo,False).pack(anchor='w',pady=(0,7))
        result=tk.Frame(right,bg=C['pale'],padx=12,pady=10); result.pack(fill='x')
        label(result,'HASIL ESTIMASI (PROTOTIPE)',9,C['muted'],bold=True).pack(anchor='w')
        self.visual=label(result,'Belum dianalisis',20,C['pink'],bold=True); self.visual.pack(anchor='w')
        self.indicator=label(result,'',10,wraplength=330,justify='left'); self.indicator.pack(anchor='w',pady=3)
        self.explain=label(result,'',9,C['muted'],wraplength=330,justify='left'); self.explain.pack(anchor='w')
        self.confirmed=tk.BooleanVar(value=False)
        tk.Checkbutton(right,text='Saya telah memeriksa skor akhir secara manual.',variable=self.confirmed,bg=C['white'],fg=C['ink'],activebackground=C['white'],anchor='w',wraplength=330,justify='left').pack(fill='x',pady=(8,3))
        label(right,'Kotak merah menunjukkan kandidat anomali visual, bukan bukti pasti kotor. Motif, bayangan, dan objek normal dapat memicu tanda.',9,C['muted'],wraplength=350,justify='left').pack(anchor='w')
        self.vars['skor'].trace_add('write',lambda *_:self.confirmed.set(False))
        self.show_analysis(); self.bind('<Escape>',lambda e:self.destroy())

    def update_status(self,*_):
        try:
            n=int(self.vars['skor'].get()); text='Kondisi akhir: '+status_for(n) if 0<=n<=100 else 'Skor harus antara 0 dan 100.'
        except ValueError: text='Masukkan skor akhir 0–100 atau unggah foto.'
        self.preview.configure(text=text)

    def show_analysis(self):
        a=self.analysis
        if not a:
            self.visual.configure(text='Belum dianalisis',fg=C['pink']); self.indicator.configure(text='Unggah foto untuk estimasi otomatis.'); self.explain.configure(text='Skor manual tetap dapat digunakan.'); return
        self.visual.configure(text=f"{a['score']}/100 • {status_for(a['score'])}",fg=C['green'] if a['score']>=80 else C['amber'] if a['score']>=60 else C['red'])
        self.indicator.configure(text=f"Indeks anomali: {100-a['score']}/100 | Sel kandidat: {a['flagged']}/{a['tiles']}")
        self.explain.configure(text='Estimasi heuristik, bukan persentase area kotor atau akurasi AI. Periksa kondisi nyata dan sesuaikan skor akhir.')

    def upload(self):
        data=choose_photo(self)
        if data:
            self.photo_panel.set_photo(data); self.analysis=None; self.vars['skor'].set(''); self.analyze()

    def analyze(self):
        if not self.photo_panel.photo:
            messagebox.showinfo('Foto belum ada','Unggah foto terlebih dahulu.',parent=self); return
        try: self.analysis=VisualCleanlinessAnalyzer.analyze(self.photo_panel.photo)
        except (ValueError,OSError) as e:
            self.analysis=None; self.photo_panel.marks=[]; self.photo_panel.render(); self.show_analysis(); self.confirmed.set(False); messagebox.showwarning('Foto tidak dapat dianalisis',str(e),parent=self); return
        self.photo_panel.marks=self.analysis['marks']; self.photo_panel.render(); self.vars['skor'].set(str(self.analysis['score'])); self.confirmed.set(False); self.show_analysis()

    def remove_photo(self):
        self.photo_panel.set_photo(None); self.analysis=None; self.vars['skor'].set(''); self.confirmed.set(False); self.show_analysis()

    def submit(self):
        v={k:x.get().strip() for k,x in self.vars.items()}
        try:
            parsed=datetime.strptime(v['tanggal'],'%Y-%m-%d').date()
            if parsed>date.today(): raise ValueError('Tanggal pemeriksaan tidak boleh melebihi hari ini.')
            if not v['lokasi'] or not v['petugas']: raise ValueError('Lokasi dan nama petugas wajib diisi.')
            try: n=int(v['skor'])
            except ValueError: raise ValueError('Skor harus berupa bilangan bulat.')
            if not 0<=n<=100: raise ValueError('Skor harus antara 0 dan 100.')
            if not self.confirmed.get(): raise ValueError('Periksa skor akhir dan centang konfirmasi petugas sebelum menyimpan.')
        except ValueError as e:
            messagebox.showwarning('Periksa isian',str(e) if 'does not match' not in str(e) else 'Gunakan format tanggal YYYY-MM-DD.',parent=self); return
        try:
            ident=self.app.repo.save((parsed.isoformat(),v['lokasi'],v['petugas'],n,self.notes.get('1.0','end-1c').strip(),v['tindak_lanjut']),self.record['id'] if self.record else None,self.photo_panel.photo,self.analysis)
        except sqlite3.Error as e:
            messagebox.showerror('Gagal menyimpan',str(e),parent=self); return
        self.destroy(); self.app.show('monitor'); self.app.notice('Data pemeriksaan berhasil disimpan.'); InspectionDetail(self.app,ident)


class MonitoringApp(tk.Tk):
    def __init__(self, db_path=None):
        super().__init__()
        self.title('RACLEAN | Sistem Informasi Monitoring Kebersihan')
        self.geometry('1280x800'); self.minsize(870,580); self.configure(bg=C['bg'])
        self.repo=ComplaintRepository(db_path or Path(__file__).resolve().with_name('monitoring_kebersihan.db'))
        self.protocol('WM_DELETE_WINDOW',self.shutdown)
        self.style=ttk.Style(self); self.style.theme_use('clam'); self.configure_styles()
        self.sidebar=tk.Frame(self,bg=C['side'],width=220); self.sidebar.pack(side='left',fill='y'); self.sidebar.pack_propagate(False)
        brand=tk.Frame(self.sidebar,bg=C['side'],padx=20,pady=27); brand.pack(fill='x')
        logo=tk.Canvas(brand,width=43,height=43,bg=C['side'],highlightthickness=0)
        logo.pack(side='left',padx=(0,10)); logo.create_oval(1,1,42,42,fill='#DCEFCF',outline='')
        logo.create_line(12,22,19,29,31,14,fill=C['side'],width=4,capstyle='round',joinstyle='round')
        logo.create_line(32,7,32,13,fill=C['side'],width=2); logo.create_line(29,10,35,10,fill=C['side'],width=2)
        name=tk.Frame(brand,bg=C['side']); name.pack(side='left')
        label(name,'RACLEAN',16,C['white'],bold=True).pack(anchor='w')
        label(name,'WASTE MONITORING',8,'#DCEFCF',bold=True).pack(anchor='w')
        label(self.sidebar,'MENU UTAMA',9,'#DCEFCF',bold=True).pack(anchor='w',padx=22,pady=(13,8))
        self.nav={}
        for key,txt in [('dashboard','01   Dashboard'),('monitor','02   Data Monitoring'),('complaints','03   Pengaduan Foto'),('report','04   Laporan'),('guide','05   Panduan')]:
            b=tk.Button(self.sidebar,text=txt,command=lambda k=key:self.show(k),font=(FONT,11,'bold'),fg='white',bg=C['side'],activebackground=C['side_hover'],activeforeground='white',anchor='w',padx=16,pady=13,bd=0,cursor='hand2')
            b.pack(fill='x',padx=11,pady=3); self.nav[key]=b
        bottom=tk.Frame(self.sidebar,bg=C['side'],padx=18,pady=20); bottom.pack(side='bottom',fill='x')
        tk.Frame(bottom,bg='#8BB56E',height=1).pack(fill='x',pady=(0,14))
        label(bottom,'Administrator Lokal',10,'white',bold=True).pack(anchor='w')
        label(bottom,'Python POO • SQLite',9,'#DCEFCF').pack(anchor='w',pady=(4,10))
        tk.Button(bottom,text='Keluar Aplikasi',command=self.shutdown,bg=C['side_hover'],fg='white',activebackground=C['side_active'],activeforeground='white',font=(FONT,10),relief='flat',pady=8,cursor='hand2').pack(fill='x')
        main=tk.Frame(self,bg=C['bg']); main.pack(side='left',fill='both',expand=True)
        top=tk.Frame(main,bg=C['white'],padx=24,pady=15); top.pack(fill='x')
        self.crumb=label(top,'',13,bold=True); self.crumb.pack(side='left')
        label(top,date.today().strftime('%d/%m/%Y'),10,C['muted'],bold=True).pack(side='right')
        self.statusbar=label(main,'Siap  |  Database lokal aktif',9,C['muted'],bg=C['pale'],anchor='w',padx=16,pady=6)
        self.statusbar.pack(side='bottom',fill='x')
        self.host=tk.Frame(main,bg=C['bg']); self.host.pack(fill='both',expand=True)
        self.bind_all('<MouseWheel>',self.handle_scroll); self.bind_all('<Button-4>',self.handle_scroll); self.bind_all('<Button-5>',self.handle_scroll)
        self.show('dashboard')

    def configure_styles(self):
        s=self.style
        s.configure('TEntry',fieldbackground=C['pale'],foreground=C['ink'],bordercolor=C['line'],padding=6,font=(FONT,10))
        s.configure('TCombobox',fieldbackground=C['pale'],foreground=C['ink'],background=C['pale'],padding=5,arrowsize=14)
        s.map('TCombobox',fieldbackground=[('readonly',C['pale'])],foreground=[('readonly',C['ink'])])
        s.configure('Treeview',background=C['white'],fieldbackground=C['white'],foreground=C['ink'],rowheight=34,font=(FONT,10),borderwidth=0)
        s.configure('Treeview.Heading',background='#E5F0DB',foreground=C['side'],font=(FONT,10,'bold'),padding=8,relief='flat')
        s.map('Treeview',background=[('selected','#CDE5BC')],foreground=[('selected',C['side'])])
        s.configure('Vertical.TScrollbar',background='#BED9AB',troughcolor=C['pale'],bordercolor=C['line'],arrowcolor=C['side'])

    def handle_scroll(self,event):
        if event.widget.winfo_toplevel()!=self or isinstance(event.widget,(ttk.Treeview,tk.Text,ttk.Combobox)): return
        if hasattr(self,'page'): self.page.scroll(event)

    def notice(self,text): self.statusbar.configure(text=text)
    def shutdown(self): self.repo.close(); self.destroy()

    def show(self,key):
        for w in self.host.winfo_children(): w.destroy()
        for k,b in self.nav.items(): b.configure(bg=C['side_active'] if k==key else C['side'])
        self.crumb.configure(text={'dashboard':'Dashboard / Ringkasan','monitor':'Monitoring / Pemeriksaan','report':'Laporan / Rekapitulasi','guide':'Panduan / Informasi','complaints':'Pengaduan / Bukti Visual'}[key])
        self.page=ScrollPage(self.host); self.page.pack(fill='both',expand=True)
        self.content=tk.Frame(self.page.body,bg=C['bg'],padx=23,pady=20); self.content.pack(fill='both',expand=True)
        {'dashboard':self.dashboard,'monitor':self.monitor,'report':self.report,'guide':self.guide,'complaints':self.complaints_page}[key]()

    def heading(self,title,subtitle,action=None):
        head=tk.Frame(self.content,bg=C['bg']); head.pack(fill='x',pady=(0,17))
        text=tk.Frame(head,bg=C['bg']); text.pack(side='left',fill='x',expand=True)
        label(text,title,24,bold=True).pack(anchor='w'); label(text,subtitle,10,C['muted'],justify='left',wraplength=590).pack(anchor='w',pady=(4,0))
        if action: button(head,action[0],action[1]).pack(side='right',padx=(10,0))

    def panel(self,parent,title,subtitle=None):
        box=tk.Frame(parent,bg=C['white'],highlightthickness=1,highlightbackground=C['line'],padx=17,pady=15)
        label(box,title,13,bold=True).pack(anchor='w')
        if subtitle: label(box,subtitle,9,C['muted'],wraplength=370,justify='left').pack(anchor='w',pady=(3,6))
        return box

    def metrics(self,rows):
        stats={s:sum(status_for(r['skor'])==s for r in rows) for s in STATUSES}
        cards=tk.Frame(self.content,bg=C['bg']); cards.pack(fill='x',pady=(0,16))
        data=[('TOTAL PEMERIKSAAN',len(rows),'Seluruh catatan',C['pink']),('BERSIH',stats['Bersih'],'Skor 80–100',C['green']),('PERLU DIBERSIHKAN',stats['Perlu Dibersihkan'],'Skor 60–79',C['amber']),('KOTOR',stats['Kotor'],'Skor 0–59',C['red'])]
        for i,(t,n,sub,col) in enumerate(data):
            cards.grid_columnconfigure(i,weight=1,uniform='metric')
            frame=tk.Frame(cards,bg=C['white'],highlightthickness=1,highlightbackground=C['line'],padx=12,pady=12); frame.grid(row=0,column=i,sticky='nsew',padx=(0 if i==0 else 5,0 if i==3 else 5))
            tk.Frame(frame,bg=col,width=30,height=4).pack(anchor='w',pady=(0,8))
            label(frame,t,9,C['muted'],bold=True,wraplength=140,justify='left').pack(anchor='w')
            label(frame,str(n),27,col,bold=True).pack(anchor='w'); label(frame,sub,9,C['muted']).pack(anchor='w')
        return stats

    def dashboard(self):
        rows=self.repo.all(); self.heading('Dashboard Kebersihan','Pantau kondisi lingkungan dan tindak lanjut dalam satu tempat.',('+ Pemeriksaan',lambda:RecordDialog(self)))
        if any(r['contoh'] for r in rows):
            banner=tk.Frame(self.content,bg='#DCEFCF',padx=12,pady=8); banner.pack(fill='x',pady=(0,14))
            label(banner,'Mode contoh: data awal bersifat ilustratif, bukan hasil pemeriksaan nyata.',10,C['side'],bold=True,wraplength=600,justify='left').pack(side='left')
            button(banner,'Hapus Contoh',self.remove_samples,False).pack(side='right')
        stats=self.metrics(rows)
        group=tk.Frame(self.content,bg=C['bg']); group.pack(fill='x',pady=(0,16)); group.grid_columnconfigure(0,weight=3,uniform='charts'); group.grid_columnconfigure(1,weight=2,uniform='charts')
        chart=self.panel(group,'Distribusi kondisi','Jumlah catatan berdasarkan kategori skor.'); chart.grid(row=0,column=0,sticky='nsew',padx=(0,7))
        graph=tk.Canvas(chart,bg=C['white'],height=180,highlightthickness=0); graph.pack(fill='x')
        def draw(e=None):
            graph.delete('all'); w=max(graph.winfo_width(),250); total=max(len(rows),1)
            for i,(st,col) in enumerate(zip(STATUSES,(C['green'],C['amber'],C['red']))):
                y=14+i*54; n=stats[st]; graph.create_text(0,y,anchor='w',text=st,fill=C['ink'],font=(FONT,10)); graph.create_text(w-2,y,anchor='e',text=f'{n}  ({n/total*100:.0f}%)',fill=C['muted'],font=(FONT,9,'bold'))
                graph.create_rectangle(0,y+13,w-2,y+27,fill=C['pale'],outline='')
                if n: graph.create_rectangle(0,y+13,(w-2)*n/total,y+27,fill=col,outline='')
        graph.bind('<Configure>',draw)
        follow=self.panel(group,'Tindak lanjut','Prioritas pemantauan kebersihan.'); follow.grid(row=0,column=1,sticky='nsew',padx=(7,0))
        pending=sum(r['tindak_lanjut']!='Selesai' for r in rows); avg=sum(r['skor'] for r in rows)/len(rows) if rows else None
        label(follow,str(pending),33,C['pink'],bold=True).pack(anchor='w',pady=(7,0)); label(follow,'Catatan belum selesai',10,C['muted']).pack(anchor='w')
        tk.Frame(follow,bg=C['line'],height=1).pack(fill='x',pady=12)
        label(follow,f'{avg:.1f}/100' if avg is not None else 'Belum ada data',20,C['side'],bold=True).pack(anchor='w'); label(follow,'Rata-rata skor kebersihan',9,C['muted']).pack(anchor='w')
        recent=self.panel(self.content,'Pemeriksaan terbaru'); recent.pack(fill='x')
        self.make_table(recent,rows[:5],height=5,compact=True)
        button(recent,'Lihat Semua Data',lambda:self.show('monitor'),False).pack(anchor='e',pady=(10,0))

    def make_table(self,parent,rows,height=10,compact=False):
        container=tk.Frame(parent,bg=C['white']); container.pack(fill='x',pady=(11,0))
        cols=('tanggal','lokasi','petugas','skor','status','tindak_lanjut') if compact else ('tanggal','lokasi','petugas','skor','status','tindak_lanjut','catatan','sumber','foto','visual')
        headings={'tanggal':'Tanggal','lokasi':'Lokasi','petugas':'Petugas','skor':'Skor','status':'Kondisi','tindak_lanjut':'Tindak Lanjut','catatan':'Catatan','sumber':'Sumber','foto':'Bukti Foto','visual':'Estimasi Foto'}
        widths={'tanggal':96,'lokasi':125,'petugas':100,'skor':55,'status':145,'tindak_lanjut':154,'catatan':210,'sumber':75,'foto':95,'visual':105}
        table=ttk.Treeview(container,columns=cols,show='headings',height=height,selectmode='browse')
        for col in cols:
            table.heading(col,text=headings[col]); table.column(col,width=widths[col],minwidth=50,anchor='center' if col in ('tanggal','skor','sumber') else 'w',stretch=col not in ('skor','tanggal'))
        v=ttk.Scrollbar(container,orient='vertical',command=table.yview); h=ttk.Scrollbar(container,orient='horizontal',command=table.xview)
        table.configure(yscrollcommand=v.set,xscrollcommand=h.set); container.grid_columnconfigure(0,weight=1); container.grid_rowconfigure(0,weight=1)
        table.grid(row=0,column=0,sticky='nsew'); v.grid(row=0,column=1,sticky='ns'); h.grid(row=1,column=0,sticky='ew')
        table.tag_configure('Bersih',foreground=C['green']); table.tag_configure('Perlu Dibersihkan',foreground=C['amber']); table.tag_configure('Kotor',foreground=C['red'])
        self.populate(table,rows); return table

    def populate(self,table,rows):
        table.delete(*table.get_children())
        for r in rows:
            st=status_for(r['skor']); values=[st if c=='status' else ('Contoh' if r['contoh'] else 'Aktual') if c=='sumber' else ('Ada' if r['has_photo'] else 'Tidak') if c=='foto' else (r['skor_visual'] if r['skor_visual'] is not None else '—') if c=='visual' else r[c] for c in table['columns']]
            table.insert('','end',iid=str(r['id']),values=values,tags=(st,))

    def monitor(self):
        self.heading('Data Monitoring','Kelola hasil pemeriksaan, kondisi area, dan tindak lanjut.',('+ Tambah Data',lambda:RecordDialog(self)))
        panel=self.panel(self.content,'Daftar pemeriksaan'); panel.pack(fill='x')
        filters=tk.Frame(panel,bg=C['white']); filters.pack(fill='x',pady=(12,0)); filters.grid_columnconfigure(0,weight=1)
        self.search=tk.StringVar(); self.status_filter=tk.StringVar(value='Semua Status'); self.period=tk.StringVar(value='Semua Waktu')
        for i,(title,var,choices) in enumerate([('Cari lokasi / petugas',self.search,None),('Kondisi',self.status_filter,('Semua Status',*STATUSES)),('Periode',self.period,('Semua Waktu','Hari Ini','7 Hari Terakhir','Bulan Ini'))]):
            cell=tk.Frame(filters,bg=C['white']); cell.grid(row=0,column=i,sticky='ew',padx=(0,8)); label(cell,title,9,C['muted'],bold=True).pack(anchor='w',pady=(0,3))
            widget=ttk.Combobox(cell,textvariable=var,values=choices,state='readonly',width=17) if choices else ttk.Entry(cell,textvariable=var,width=20)
            widget.pack(fill='x')
        button(filters,'Reset',self.reset_filters,False).grid(row=0,column=3,sticky='s')
        self.table=self.make_table(panel,self.repo.all(),height=12)
        self.table.bind('<Double-1>',lambda e:self.edit_selected())
        actions=tk.Frame(panel,bg=C['white']); actions.pack(fill='x',pady=(12,0))
        self.count=label(actions,'',9,C['muted']); self.count.pack(side='left')
        button(actions,'Hapus',self.delete_selected,False).pack(side='right',padx=(6,0)); button(actions,'Edit',self.edit_selected,False).pack(side='right',padx=(6,0)); button(actions,'Detail',self.detail_selected,False).pack(side='right')
        for v in (self.search,self.status_filter,self.period): v.trace_add('write',lambda *_:self.refresh_table())
        self.refresh_table()
        if any(r['contoh'] for r in self.repo.all()):
            button(self.content,'Hapus Seluruh Data Contoh',self.remove_samples,False).pack(anchor='w',pady=12)

    def refresh_table(self):
        rows=self.repo.all(self.search.get(),self.status_filter.get(),self.period.get()); self.populate(self.table,rows); self.count.configure(text=f'{len(rows)} catatan ditampilkan')
    def reset_filters(self):
        self.search.set(''); self.status_filter.set('Semua Status'); self.period.set('Semua Waktu')
    def selected(self):
        sel=self.table.selection()
        if not sel: messagebox.showinfo('Pilih data','Pilih salah satu baris terlebih dahulu.',parent=self); return None
        return self.repo.get(int(sel[0]))
    def edit_selected(self):
        r=self.selected()
        if r: RecordDialog(self,r)
    def detail_selected(self):
        r=self.selected()
        if r: InspectionDetail(self,r['id'])
    def delete_selected(self):
        r=self.selected()
        if r and messagebox.askyesno('Konfirmasi penghapusan',f"Hapus pemeriksaan {r['lokasi']} tanggal {r['tanggal']}?",parent=self):
            self.repo.delete(r['id']); self.refresh_table(); self.notice('Data berhasil dihapus.')
    def remove_samples(self):
        if messagebox.askyesno('Hapus data contoh','Hapus semua catatan ilustratif? Data yang ditambahkan sendiri tetap aman.',parent=self):
            self.repo.delete_samples(); self.show('dashboard'); self.notice('Data contoh telah dihapus.')

    def report(self):
        self.heading('Laporan Kebersihan','Rekapitulasi berdasarkan periode dan ekspor untuk dokumentasi.')
        bar=tk.Frame(self.content,bg=C['bg']); bar.pack(fill='x',pady=(0,13))
        self.report_period=tk.StringVar(value='Semua Waktu'); label(bar,'Periode laporan',10,bold=True).pack(side='left',padx=(0,10))
        combo=ttk.Combobox(bar,textvariable=self.report_period,values=('Semua Waktu','Hari Ini','7 Hari Terakhir','Bulan Ini'),state='readonly',width=22); combo.pack(side='left')
        button(bar,'Ekspor CSV',self.export_report).pack(side='right')
        self.report_body=tk.Frame(self.content,bg=C['bg']); self.report_body.pack(fill='x')
        combo.bind('<<ComboboxSelected>>',lambda e:self.render_report()); self.render_report()

    def render_report(self):
        for w in self.report_body.winfo_children():w.destroy()
        rows=self.repo.all(period=self.report_period.get()); total=len(rows); avg=sum(r['skor'] for r in rows)/total if total else 0
        panel=self.panel(self.report_body,'Ringkasan laporan',f'{total} catatan | {sum(r["contoh"] for r in rows)} data contoh'); panel.pack(fill='x',pady=(0,14))
        label(panel,f'Rata-rata skor: {avg:.1f}/100' if total else 'Rata-rata skor: belum ada data',20,C['pink'],bold=True).pack(anchor='w',pady=(7,5))
        for st in STATUSES:
            n=sum(status_for(r['skor'])==st for r in rows); label(panel,f'{st}: {n} catatan ({n/total*100 if total else 0:.1f}%)',11).pack(anchor='w',pady=2)
        label(panel,f'Tindak lanjut selesai: {sum(r["tindak_lanjut"]=="Selesai" for r in rows)} dari {total}',10,C['muted']).pack(anchor='w',pady=(6,0))
        tablepanel=self.panel(self.report_body,'Rincian per lokasi','Rata-rata dihitung dari semua pemeriksaan pada periode terpilih.'); tablepanel.pack(fill='x')
        wrap=tk.Frame(tablepanel,bg=C['white']); wrap.pack(fill='x',pady=(7,0)); table=ttk.Treeview(wrap,columns=('lokasi','jumlah','rata','pending'),show='headings',height=7)
        for col,t,w in [('lokasi','Lokasi',200),('jumlah','Pemeriksaan',100),('rata','Rata-rata skor',110),('pending','Belum selesai',120)]: table.heading(col,text=t); table.column(col,width=w,anchor='w' if col=='lokasi' else 'center')
        sb=ttk.Scrollbar(wrap,command=table.yview); table.configure(yscrollcommand=sb.set); sb.pack(side='right',fill='y'); table.pack(fill='x',expand=True)
        for loc in sorted(set(r['lokasi'] for r in rows),key=str.casefold):
            group=[r for r in rows if r['lokasi']==loc]; table.insert('','end',values=(loc,len(group),f'{sum(r["skor"] for r in group)/len(group):.1f}',sum(r['tindak_lanjut']!='Selesai' for r in group)))

    def export_report(self):
        rows=self.repo.all(period=self.report_period.get())
        if not rows: messagebox.showinfo('Tidak ada data','Tidak ada catatan untuk periode tersebut.',parent=self); return
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.csv',initialfile=f'Laporan_Kebersihan_{date.today()}.csv',filetypes=[('CSV (Excel)','*.csv')])
        if not path:return
        def safe(v):
            return "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
        try:
            with open(path,'w',newline='',encoding='utf-8-sig') as f:
                writer=csv.writer(f); writer.writerow(['ID','Tanggal','Lokasi','Petugas','Skor','Kondisi','Catatan','Tindak Lanjut','Sumber','Estimasi Foto','Indeks Anomali Visual','Bukti Foto'])
                for r in rows: writer.writerow([safe(v) for v in (r['id'],r['tanggal'],r['lokasi'],r['petugas'],r['skor'],status_for(r['skor']),r['catatan'],r['tindak_lanjut'],'Contoh' if r['contoh'] else 'Aktual',r['skor_visual'],100-r['skor_visual'] if r['skor_visual'] is not None else None,'Ada' if r['has_photo'] else 'Tidak')])
        except OSError as e: messagebox.showerror('Gagal ekspor',str(e),parent=self); return
        self.notice('Laporan CSV berhasil diekspor.'); messagebox.showinfo('Ekspor berhasil',f'{len(rows)} catatan disimpan ke:\n{path}',parent=self)

    def guide(self):
        self.heading('Panduan Penggunaan','Kenali alur kerja dan aturan penilaian pada RACLEAN.')
        for title,txt in [('01  Dashboard','Menampilkan jumlah pemeriksaan, distribusi kondisi, rata-rata skor, serta jumlah tindak lanjut yang belum selesai.'),('02  Pemeriksaan','Buka Data Monitoring, tambah data, pilih atau ketik lokasi, masukkan petugas, tanggal, unggah foto jika ada, periksa atau koreksi skor dan isi catatan. Pilih baris untuk melihat detail, mengedit atau menghapus.'),('03  Kategori skor','Bersih = 80–100; Perlu Dibersihkan = 60–79; Kotor = 0–59. Batas ini merupakan aturan contoh aplikasi, bukan standar resmi kesehatan. Foto dapat menghasilkan estimasi visual awal; skor akhir dikonfirmasi petugas. Estimasi bukan pengukuran kotoran yang tervalidasi.'),('04  Laporan','Pilih periode untuk menampilkan rekap dan ekspor CSV yang dapat dibuka di Excel. Angka pada dashboard dan laporan dihitung dari catatan pemeriksaan, bukan jumlah lokasi unik.'),('05  Penyimpanan','Database monitoring_kebersihan.db dibuat otomatis di folder program. Data contoh dapat dihapus sebelum penggunaan nyata. Cadangkan file database saat aplikasi ditutup. Aplikasi ini berjalan lokal tanpa login atau sinkronisasi daring.')]:
            panel=self.panel(self.content,title); panel.pack(fill='x',pady=(0,11)); desc=label(panel,txt,11,C['muted'],justify='left',wraplength=750); desc.pack(anchor='w',pady=(7,1)); panel.bind('<Configure>',lambda e,d=desc:d.configure(wraplength=max(200,e.width-36)))



# --- Modul pengaduan visual RACLEAN ---
import io
import json
from PIL import Image, ImageTk, ImageOps, ImageFilter, ImageStat

FLOW = ('Menunggu Verifikasi', 'Terverifikasi', 'Dalam Proses', 'Selesai', 'Ditolak')
PRIORITIES = ('Rendah', 'Sedang', 'Tinggi', 'Mendesak')
CATEGORIES = ('Sampah berserakan', 'Lantai kotor', 'Toilet kotor', 'Saluran tersumbat', 'Debu / noda', 'Lainnya')

def read_photo(path):
    if Path(path).stat().st_size > 15*1024*1024:
        raise ValueError('Ukuran foto maksimal 15 MB.')
    with Image.open(path) as original:
        if original.width*original.height > 40_000_000:
            raise ValueError('Resolusi foto terlalu besar (maksimal 40 megapiksel).')
        im = ImageOps.exif_transpose(original).convert('RGB')
        im.thumbnail((2000,2000), Image.Resampling.LANCZOS)
        data=io.BytesIO(); im.save(data,format='JPEG',quality=90)
        return data.getvalue()

def choose_photo(parent):
    path=filedialog.askopenfilename(parent=parent,filetypes=[('Foto','*.jpg *.jpeg *.png *.webp *.bmp'),('Semua file','*.*')])
    if not path: return None
    try: return read_photo(path)
    except (OSError,ValueError,Image.DecompressionBombError) as e:
        messagebox.showerror('Foto tidak dapat dibuka',str(e),parent=parent)
        return None

class VisualCleanlinessAnalyzer:
    """Heuristik anomali visual untuk permukaan relatif seragam, bukan detektor kotoran.
    Menggunakan kontras lokal dan deviasi warna terhadap tetangga. Tidak dilatih.
    Skor adalah indeks prototipe arbitrer, bukan probabilitas atau persentase area kotor.
    """
    @staticmethod
    def analyze(photo):
        from statistics import median
        with Image.open(io.BytesIO(photo)) as raw:
            im=raw.convert('RGB')
        if min(im.size)<64: raise ValueError('Gunakan foto dengan lebar dan tinggi minimal 64 piksel.')
        im.thumbnail((480,480),Image.Resampling.LANCZOS)
        w,h=im.size; nx=8; ny=8
        if min(w,h)<8: raise ValueError('Rasio foto terlalu ekstrem untuk dianalisis.')
        gray=ImageOps.grayscale(im)
        # Selisih terhadap versi halus mengukur tekstur/kontras lokal.
        from PIL import ImageChops
        residual=ImageChops.difference(gray,gray.filter(ImageFilter.GaussianBlur(3)))
        stats={}
        for j in range(ny):
            for i in range(nx):
                box=(i*w//nx,j*h//ny,(i+1)*w//nx,(j+1)*h//ny)
                rgb=ImageStat.Stat(im.crop(box)).mean
                texture=ImageStat.Stat(residual.crop(box)).mean[0]
                stats[i,j]=(rgb,texture)
        marks=[]; severity=[]
        for (i,j),(rgb,texture) in stats.items():
            neighbours=[stats[x,y][0] for y in range(max(0,j-1),min(ny,j+2)) for x in range(max(0,i-1),min(nx,i+2)) if (x,y)!=(i,j)]
            center=[median(v[k] for v in neighbours) for k in range(3)]
            contrast=sum(abs(a-b) for a,b in zip(rgb,center))/3
            # Ambang dan bobot hanya untuk demonstrasi; bukan hasil kalibrasi lapangan.
            t=min(1,max(0,(texture-3)/15)); c=min(1,max(0,(contrast-12)/55))
            value=0.65*t+0.35*c; severity.append(value)
            if value>=0.26: marks.append([i/nx,j/ny,(i+1)/nx,(j+1)/ny])
        anomaly=min(100,round(100*sum(severity)/len(severity)))
        return {'score':100-anomaly,'marks':marks,'flagged':len(marks),'tiles':nx*ny,'method':'heuristik-kontras-tekstur-v1'}


class ComplaintRepository(MonitoringRepository):
    def __init__(self,path):
        super().__init__(path)
        self.conn.execute('PRAGMA foreign_keys=ON')
        with self.conn:
            self.conn.execute('''CREATE TABLE IF NOT EXISTS complaints (
              id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT NOT NULL,
              reporter TEXT NOT NULL, location TEXT NOT NULL, spot TEXT NOT NULL,
              category TEXT NOT NULL, description TEXT NOT NULL, priority TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'Menunggu Verifikasi', officer TEXT NOT NULL DEFAULT '',
              before_photo BLOB NOT NULL, after_photo BLOB, marks TEXT NOT NULL DEFAULT '[]',
              score_before INTEGER, score_after INTEGER, updated TEXT NOT NULL)''')
            self.conn.execute('''CREATE TABLE IF NOT EXISTS complaint_history (
              id INTEGER PRIMARY KEY AUTOINCREMENT, complaint_id INTEGER NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
              time TEXT NOT NULL, actor TEXT NOT NULL, status TEXT NOT NULL, note TEXT NOT NULL)''')

    def create_complaint(self, reporter, location, spot, category, description, priority, photo):
        if not all(str(v).strip() for v in (reporter,location,spot,category,description)) or not photo or priority not in PRIORITIES or category not in CATEGORIES:
            raise ValueError('Lengkapi seluruh informasi dan foto bukti.')
        now=datetime.now().isoformat(timespec='seconds')
        with self.conn:
            ident=self.conn.execute('''INSERT INTO complaints(created,reporter,location,spot,category,description,priority,before_photo,updated)
                VALUES(?,?,?,?,?,?,?,?,?)''',(now,reporter,location,spot,category,description,priority,photo,now)).lastrowid
            self.conn.execute('INSERT INTO complaint_history(complaint_id,time,actor,status,note) VALUES(?,?,?,?,?)',(ident,now,reporter,FLOW[0],'Pengaduan diterima.'))
        return ident

    def complaints(self, search='', status='Semua Status', period='Semua Waktu'):
        q='''SELECT id,created,reporter,location,spot,category,description,priority,status,officer,score_before,score_after,updated,
          CASE WHEN after_photo IS NULL THEN 0 ELSE 1 END AS has_after FROM complaints ORDER BY id DESC'''
        rows=self.conn.execute(q).fetchall(); term=search.strip().casefold(); today=date.today()
        return [r for r in rows if (status=='Semua Status' or r['status']==status)
                and (not term or term in ' '.join(str(r[k]) for k in ('id','reporter','location','spot','category','description','officer','priority')).casefold() or term in f'cc-{r["id"]:04d}')
                and (period=='Semua Waktu' or (period=='Hari Ini' and r['created'][:10]==today.isoformat()) or (period=='7 Hari Terakhir' and (today-timedelta(days=6)).isoformat()<=r['created'][:10]<=today.isoformat()) or (period=='Bulan Ini' and r['created'].startswith(today.strftime('%Y-%m'))))]

    def complaint(self,ident):
        return self.conn.execute('SELECT * FROM complaints WHERE id=?',(ident,)).fetchone()

    def history(self,ident):
        return self.conn.execute('SELECT * FROM complaint_history WHERE complaint_id=? ORDER BY id',(ident,)).fetchall()

    def advance(self,ident,status,actor,note,priority,marks=None,score=None,photo=None):
        allowed={FLOW[0]:(FLOW[1],FLOW[4]),FLOW[1]:(FLOW[2],),FLOW[2]:(FLOW[3],)}
        if not actor.strip() or not note.strip() or priority not in PRIORITIES: raise ValueError('Nama petugas, prioritas, dan catatan wajib diisi.')
        if status in (FLOW[1],FLOW[3]) and (not isinstance(score,int) or not 0<=score<=100): raise ValueError('Skor wajib berupa bilangan bulat 0–100.')
        if status==FLOW[3] and not photo: raise ValueError('Foto sesudah pembersihan wajib diunggah.')
        if status==FLOW[1] and not marks: raise ValueError('Tandai setidaknya satu bagian yang kotor pada foto.')
        now=datetime.now().isoformat(timespec='seconds')
        with self.conn:
            r=self.complaint(ident)
            if not r or status not in allowed.get(r['status'],()): raise ValueError('Perubahan status tidak diperbolehkan.')
            if status==FLOW[3] and photo==r['before_photo']: raise ValueError('Foto sesudah tidak boleh identik dengan foto awal.')
            fields={'status':status,'officer':actor,'priority':priority,'updated':now}
            if status==FLOW[1]: fields.update(marks=json.dumps(marks),score_before=score)
            if status==FLOW[3]: fields.update(after_photo=photo,score_after=score)
            self.conn.execute('UPDATE complaints SET '+','.join(k+'=?' for k in fields)+' WHERE id=?',(*fields.values(),ident))
            self.conn.execute('INSERT INTO complaint_history(complaint_id,time,actor,status,note) VALUES(?,?,?,?,?)',(ident,now,actor,status,note))

class PhotoPanel(tk.Frame):
    """Preview gambar dengan kotak anotasi yang disimpan dalam koordinat relatif 0–1."""
    def __init__(self,parent,photo=None,marks=None,editable=False,height=280):
        super().__init__(parent,bg=C['white']); self.photo=photo; self.marks=[list(m) for m in (marks or [])]; self.editable=editable; self.start=None; self.ghost=None; self.bounds=None; self.tkimage=None
        self.canvas=tk.Canvas(self,bg='#F1F7EA',height=height,highlightthickness=1,highlightbackground=C['line']); self.canvas.pack(fill='x',expand=True)
        self.canvas.bind('<Configure>',lambda e:self.render())
        if editable:
            self.canvas.configure(cursor='crosshair'); self.canvas.bind('<ButtonPress-1>',self.press); self.canvas.bind('<B1-Motion>',self.drag); self.canvas.bind('<ButtonRelease-1>',self.release)
            tools=tk.Frame(self,bg=C['white']); tools.pack(fill='x',pady=4)
            self.counter=label(tools,'',9,C['muted']); self.counter.pack(side='left')
            button(tools,'Hapus tanda terakhir',self.undo,False).pack(side='right')
        self.render()

    def set_photo(self,data): self.photo=data; self.marks=[]; self.render()
    def render(self):
        c=self.canvas; c.delete('all'); self.bounds=None; self.ghost=None
        w=max(c.winfo_width(),1); h=max(c.winfo_height(),1)
        if w<5 or h<5:return
        if not self.photo:
            c.create_text(w/2,h/2,text='Belum ada foto',fill=C['muted'],font=(FONT,12),width=max(w-20,10)); return
        im=Image.open(io.BytesIO(self.photo)); im.thumbnail((max(w-12,1),max(h-12,1)),Image.Resampling.LANCZOS)
        self.tkimage=ImageTk.PhotoImage(im,master=c); x=(w-im.width)/2; y=(h-im.height)/2; self.bounds=(x,y,im.width,im.height)
        c.create_image(x,y,anchor='nw',image=self.tkimage)
        for i,(x1,y1,x2,y2) in enumerate(self.marks,1):
            a,b,d,e=x+x1*im.width,y+y1*im.height,x+x2*im.width,y+y2*im.height
            c.create_rectangle(a,b,d,e,outline='#DC2626',width=3); c.create_rectangle(a,b,a+23,b+20,fill='#DC2626',outline=''); c.create_text(a+11,b+10,text=str(i),fill='white',font=(FONT,9,'bold'))
        if self.editable:self.counter.configure(text=f'{len(self.marks)} area ditandai • Tarik kotak pada foto')
    def clamp(self,x,y):
        a,b,w,h=self.bounds; return max(a,min(x,a+w)),max(b,min(y,b+h))
    def press(self,e):
        if not self.bounds:return
        x,y,w,h=self.bounds
        if x<=e.x<=x+w and y<=e.y<=y+h:self.start=(e.x,e.y)
    def drag(self,e):
        if self.start is None or not self.bounds:return
        if self.ghost:self.canvas.delete(self.ghost)
        self.ghost=self.canvas.create_rectangle(*self.start,*self.clamp(e.x,e.y),outline='#DC2626',width=3,dash=(4,2))
    def release(self,e):
        if self.start is None or not self.bounds:return
        a,b=self.start; d,f=self.clamp(e.x,e.y); x,y,w,h=self.bounds; self.start=None
        if abs(d-a)>=5 and abs(f-b)>=5:self.marks.append([(min(a,d)-x)/w,(min(b,f)-y)/h,(max(a,d)-x)/w,(max(b,f)-y)/h])
        self.render()
    def undo(self):
        if self.marks:self.marks.pop(); self.render()

class ComplaintWindow(tk.Toplevel):
    def __init__(self,app,title,subtitle,width=950,height=760):
        super().__init__(app); self.app=app; self.title(title); self.configure(bg=C['bg']); self.transient(app)
        self.geometry(f'{min(width,self.winfo_screenwidth()-60)}x{min(height,self.winfo_screenheight()-100)}'); self.minsize(550,400)
        head=tk.Frame(self,bg=C['side'],padx=20,pady=13); head.pack(fill='x'); label(head,title,18,'white',bold=True).pack(anchor='w'); label(head,subtitle,10,'#DCEFCF',wraplength=690,justify='left').pack(anchor='w')
        self.footer=tk.Frame(self,bg=C['white'],padx=16,pady=9); self.footer.pack(side='bottom',fill='x')
        self.scrollpage=ScrollPage(self); self.scrollpage.pack(fill='both',expand=True)
        self.body=tk.Frame(self.scrollpage.body,bg=C['white'],padx=18,pady=14); self.body.pack(fill='both',expand=True,padx=15,pady=15)
        self.bind('<MouseWheel>',self.scrollpage.scroll); self.bind('<Button-4>',self.scrollpage.scroll); self.bind('<Button-5>',self.scrollpage.scroll); self.grab_set()
    def field(self,parent,title,value='',options=None):
        label(parent,title,10,bold=True).pack(anchor='w',pady=(8,3)); var=tk.StringVar(value=value)
        w=ttk.Combobox(parent,textvariable=var,values=options,state='readonly') if options else ttk.Entry(parent,textvariable=var)
        w.pack(fill='x'); return var
    def textfield(self,parent,title,height=4):
        label(parent,title,10,bold=True).pack(anchor='w',pady=(8,3)); w=tk.Text(parent,height=height,font=(FONT,10),bg=C['pale'],fg=C['ink'],relief='flat',wrap='word',padx=8,pady=5); w.pack(fill='x'); return w
    def fail(self,e):messagebox.showwarning('Periksa isian',str(e),parent=self)

class InspectionDetail(ComplaintWindow):
    def __init__(self,app,ident):
        super().__init__(app,'Detail Pemeriksaan','Bukti foto, estimasi awal dan hasil penilaian petugas.',900,700)
        r=app.repo.get(ident); a=json.loads(r['analisis_visual']) if r['analisis_visual'] else None
        grid=tk.Frame(self.body,bg=C['white']); grid.pack(fill='both',expand=True)
        grid.grid_columnconfigure(0,weight=1,uniform='detail'); grid.grid_columnconfigure(1,weight=1,uniform='detail')
        left=tk.Frame(grid,bg=C['white']); left.grid(row=0,column=0,sticky='nsew',padx=(0,12))
        right=tk.Frame(grid,bg=C['white']); right.grid(row=0,column=1,sticky='nsew',padx=(12,0))
        label(left,'HASIL AKHIR PETUGAS',10,C['muted'],bold=True).pack(anchor='w')
        label(left,f"{r['skor']}/100 • {status_for(r['skor'])}",18,C['pink'],bold=True,wraplength=340,justify='left').pack(anchor='w',pady=(3,12))
        for t,v in [('Kode pemeriksaan',f"PM-{r['id']:04d}"),('Tanggal',r['tanggal']),('Lokasi',r['lokasi']),('Petugas',r['petugas']),('Tindak lanjut',r['tindak_lanjut']),('Catatan',r['catatan'] or '—')]:
            label(left,t,9,C['muted'],bold=True).pack(anchor='w',pady=(5,1)); label(left,v,11,wraplength=330,justify='left').pack(anchor='w')
        label(right,'Bukti foto pemeriksaan',13,bold=True).pack(anchor='w',pady=(0,5))
        self.photo=PhotoPanel(right,r['foto'],a['marks'] if a else [],height=280); self.photo.pack(fill='x')
        if a:
            label(right,f"Estimasi foto: {a['score']}/100 | Indeks anomali: {100-a['score']}/100",11,C['pink'],bold=True,wraplength=340,justify='left').pack(anchor='w',pady=8)
            label(right,f"Kandidat anomali: {a['flagged']}/{a['tiles']} sel. Selisih skor akhir dan estimasi: {r['skor']-a['score']:+d} poin.",10,wraplength=340,justify='left').pack(anchor='w')
            label(right,'Kotak merah adalah indikasi tekstur/kontras yang tidak biasa, bukan identifikasi kotoran. Skor akhir berdasarkan pemeriksaan petugas.',9,C['muted'],wraplength=340,justify='left').pack(anchor='w',pady=6)
            button(right,'Tampilkan / sembunyikan tanda',self.toggle,False).pack(anchor='w')
        else: label(right,'Tidak ada hasil estimasi foto. Skor berasal dari input manual.',10,C['muted'],wraplength=330,justify='left').pack(anchor='w',pady=6)
        self.marks=a['marks'] if a else []
        button(self.footer,'Tutup',self.destroy).pack(side='right')
    def toggle(self):
        self.photo.marks=[] if self.photo.marks else self.marks; self.photo.render()


class NewComplaint(ComplaintWindow):
    def __init__(self,app):
        super().__init__(app,'Buat Pengaduan','Laporkan lokasi yang kotor beserta foto bukti kondisi awal.')
        columns=tk.Frame(self.body,bg=C['white']); columns.pack(fill='both',expand=True); columns.grid_columnconfigure((0,1),weight=1,uniform='form')
        left=tk.Frame(columns,bg=C['white']); left.grid(row=0,column=0,sticky='nsew',padx=(0,12)); right=tk.Frame(columns,bg=C['white']); right.grid(row=0,column=1,sticky='nsew',padx=(12,0))
        self.reporter=self.field(left,'Nama pelapor *'); self.location=self.field(left,'Lokasi utama *',AREAS[0],AREAS); self.spot=self.field(left,'Titik spesifik * (mis. dekat pintu toilet)'); self.category=self.field(left,'Jenis masalah *',CATEGORIES[0],CATEGORIES); self.priority=self.field(left,'Prioritas usulan',PRIORITIES[1],PRIORITIES); self.description=self.textfield(left,'Deskripsi kondisi *')
        label(right,'Foto sebelum pembersihan *',13,bold=True).pack(anchor='w'); label(right,'JPG, PNG, WEBP, BMP • maksimal 15 MB',9,C['muted']).pack(anchor='w',pady=5)
        self.preview=PhotoPanel(right,height=320); self.preview.pack(fill='x'); button(right,'Upload Foto',self.upload).pack(anchor='w',pady=10)
        label(right,'Foto disimpan di database. Gunakan bukti yang sesuai lokasi laporan.',10,C['muted'],wraplength=300,justify='left').pack(anchor='w')
        button(self.footer,'Kirim Pengaduan',self.submit).pack(side='right'); button(self.footer,'Batal',self.destroy,False).pack(side='right',padx=8)
    def upload(self):
        data=choose_photo(self)
        if data:self.preview.set_photo(data)
    def submit(self):
        try:
            ident=self.app.repo.create_complaint(self.reporter.get().strip(),self.location.get().strip(),self.spot.get().strip(),self.category.get(),self.description.get('1.0','end-1c').strip(),self.priority.get(),self.preview.photo)
        except (ValueError,sqlite3.Error) as e:self.fail(e); return
        self.destroy(); self.app.show('complaints'); self.app.notice(f'Pengaduan CC-{ident:04d} berhasil dikirim.'); ComplaintDetail(self.app,ident)

class ComplaintDetail(ComplaintWindow):
    def __init__(self,app,ident):
        r=app.repo.complaint(ident); super().__init__(app,f'Detail CC-{ident:04d}',f'{r["location"]} • {r["spot"]} • {r["status"]}',1020,800); self.ident=ident
        info=tk.Frame(self.body,bg=C['pale'],padx=14,pady=12); info.pack(fill='x')
        label(info,f'{r["status"]}  |  Prioritas: {r["priority"]}',13,C['pink'],bold=True).pack(anchor='w')
        for key,value in [('Pelapor',r['reporter']),('Waktu laporan',r['created'].replace('T',' ')),('Lokasi',r['location']),('Titik spesifik',r['spot']),('Jenis masalah',r['category']),('Petugas terakhir',r['officer'] or 'Belum ditentukan'),('Deskripsi',r['description'])]:
            label(info,f'{key}: {value}',10,wraplength=760,justify='left').pack(anchor='w',pady=2)
        photoarea=tk.Frame(self.body,bg=C['white']); photoarea.pack(fill='x',pady=14); photoarea.grid_columnconfigure((0,1),weight=1,uniform='photo')
        for i,(title,data,marks,score) in enumerate([('SEBELUM • bukti pelapor',r['before_photo'],json.loads(r['marks']),r['score_before']),('SESUDAH • bukti petugas',r['after_photo'],[],r['score_after'])]):
            f=tk.Frame(photoarea,bg=C['white']); f.grid(row=0,column=i,sticky='nsew',padx=5); label(f,title,11,bold=True).pack(anchor='w',pady=4); p=PhotoPanel(f,data,marks,height=285); p.pack(fill='x'); label(f,'Skor: '+(f'{score}/100 • {status_for(score)}' if score is not None else 'Belum dinilai'),10,C['muted']).pack(anchor='w',pady=4)
            if i==0:label(f,f'{len(marks)} area kotor ditandai petugas',9,C['muted']).pack(anchor='w')
        if r['score_before'] is not None and r['score_after'] is not None:
            label(self.body,f'Perubahan skor: {r["score_after"]-r["score_before"]:+d} poin',13,C['pink'],bold=True).pack(anchor='w')
        label(self.body,'Riwayat penanganan',14,bold=True).pack(anchor='w',pady=(15,6))
        for event in app.repo.history(ident):
            block=tk.Frame(self.body,bg=C['pale'],padx=10,pady=8); block.pack(fill='x',pady=3); label(block,f'{event["status"]} • {event["actor"]} • {event["time"].replace("T"," ")}',10,C['side'],bold=True,wraplength=740,justify='left').pack(anchor='w'); label(block,event['note'],10,wraplength=740,justify='left').pack(anchor='w')
        button(self.footer,'Tutup',self.destroy,False).pack(side='right')
        for status,caption in {FLOW[0]:[(FLOW[1],'Verifikasi & Tandai'),(FLOW[4],'Tolak Laporan')],FLOW[1]:[(FLOW[2],'Mulai Pembersihan')],FLOW[2]:[(FLOW[3],'Selesaikan & Upload Foto')]}.get(r['status'],[]):
            button(self.footer,caption,lambda s=status:self.open_action(s),status!=FLOW[4]).pack(side='right',padx=5)
    def open_action(self,status):
        self.destroy(); ComplaintAction(self.app,self.ident,status)

class ComplaintAction(ComplaintWindow):
    def __init__(self,app,ident,status):
        r=app.repo.complaint(ident); super().__init__(app,'Penanganan '+f'CC-{ident:04d}',f'{r["location"]} • {r["spot"]} | Status berikutnya: {status}'); self.ident=ident; self.target=status
        self.actor=self.field(self.body,'Nama petugas *',r['officer']); self.priority=self.field(self.body,'Prioritas penanganan *',r['priority'],PRIORITIES); self.notes=self.textfield(self.body,'Catatan pemeriksaan / tindakan *',3); self.score=None; self.after=None; self.marker=None
        if status==FLOW[1]:
            self.score=self.field(self.body,'Skor kondisi awal (0–100) *'); label(self.body,'Tandai area kotor pada foto dengan menarik kotak merah.',11,C['pink'],bold=True).pack(anchor='w',pady=9); self.marker=PhotoPanel(self.body,r['before_photo'],editable=True,height=320); self.marker.pack(fill='x')
        elif status==FLOW[3]:
            self.score=self.field(self.body,'Skor setelah pembersihan (0–100) *'); label(self.body,'Unggah foto hasil pembersihan *',11,bold=True).pack(anchor='w',pady=8); self.after=PhotoPanel(self.body,height=290); self.after.pack(fill='x'); button(self.body,'Upload Foto Sesudah',self.upload).pack(anchor='w',pady=8)
        else:
            label(self.body,'Bukti awal dan tanda area',11,bold=True).pack(anchor='w',pady=6); PhotoPanel(self.body,r['before_photo'],json.loads(r['marks']),height=280).pack(fill='x')
        button(self.footer,'Simpan Perubahan',self.submit).pack(side='right'); button(self.footer,'Kembali',self.back,False).pack(side='right',padx=8)
    def back(self): self.destroy(); ComplaintDetail(self.app,self.ident)
    def upload(self):
        data=choose_photo(self)
        if data:self.after.set_photo(data)
    def submit(self):
        try:
            score=int(self.score.get()) if self.score else None
            self.app.repo.advance(self.ident,self.target,self.actor.get().strip(),self.notes.get('1.0','end-1c').strip(),self.priority.get(),self.marker.marks if self.marker else None,score,self.after.photo if self.after else None)
        except (ValueError,sqlite3.Error) as e:self.fail(e); return
        self.destroy(); self.app.show('complaints'); self.app.notice('Status pengaduan berhasil diperbarui.'); ComplaintDetail(self.app,self.ident)

class RACLEANApp(MonitoringApp):
    def dashboard(self):
        super().dashboard()
        rows=self.repo.complaints(); box=self.panel(self.content,'Pengaduan berbasis foto','Ringkasan pengaduan aktual, terpisah dari pemeriksaan rutin.'); box.pack(fill='x',pady=(14,0))
        grid=tk.Frame(box,bg=C['white']); grid.pack(fill='x',pady=8)
        for i,(title,n) in enumerate([('Total laporan',len(rows)),('Menunggu verifikasi',sum(r['status']==FLOW[0] for r in rows)),('Terverifikasi / proses',sum(r['status'] in FLOW[1:3] for r in rows)),('Selesai',sum(r['status']==FLOW[3] for r in rows)),('Ditolak',sum(r['status']==FLOW[4] for r in rows))]):
            grid.grid_columnconfigure(i,weight=1); cell=tk.Frame(grid,bg=C['pale'],padx=7,pady=10); cell.grid(row=0,column=i,sticky='nsew',padx=3); label(cell,str(n),22,C['pink'],bold=True).pack(); label(cell,title,9,wraplength=100).pack()
        button(box,'Buka Pengaduan Foto',lambda:self.show('complaints')).pack(anchor='e')
    def complaints_page(self):
        self.heading('Pengaduan Kebersihan','Bukti visual, verifikasi, penugasan dan hasil pembersihan.',('+ Buat Pengaduan',lambda:NewComplaint(self)))
        panel=self.panel(self.content,'Daftar pengaduan','Klik dua kali pada baris untuk membuka foto dan detail.'); panel.pack(fill='x')
        filters=tk.Frame(panel,bg=C['white']); filters.pack(fill='x',pady=8); filters.grid_columnconfigure(0,weight=1)
        self.cs=tk.StringVar(); self.cf=tk.StringVar(value='Semua Status'); self.cp=tk.StringVar(value='Semua Waktu')
        for i,(title,var,opts) in enumerate([('Cari kode, pelapor atau lokasi',self.cs,None),('Status',self.cf,('Semua Status',*FLOW)),('Periode laporan',self.cp,('Semua Waktu','Hari Ini','7 Hari Terakhir','Bulan Ini'))]):
            f=tk.Frame(filters,bg=C['white']); f.grid(row=0,column=i,sticky='ew',padx=4); label(f,title,9,C['muted']).pack(anchor='w'); w=ttk.Combobox(f,textvariable=var,values=opts,state='readonly',width=21) if opts else ttk.Entry(f,textvariable=var); w.pack(fill='x')
        wrap=tk.Frame(panel,bg=C['white']); wrap.pack(fill='both',expand=True); wrap.grid_columnconfigure(0,weight=1)
        cols=('code','date','location','spot','reporter','priority','status','officer','after'); self.ct=ttk.Treeview(wrap,columns=cols,show='headings',height=12,selectmode='browse')
        for col,t,w in zip(cols,('Kode','Tanggal','Lokasi','Titik spesifik','Pelapor','Prioritas','Status','Petugas','Foto hasil'),(85,105,135,180,125,85,160,120,85)):
            self.ct.heading(col,text=t); self.ct.column(col,width=w,minwidth=65,stretch=False)
        v=ttk.Scrollbar(wrap,orient='vertical',command=self.ct.yview); h=ttk.Scrollbar(wrap,orient='horizontal',command=self.ct.xview); self.ct.configure(yscrollcommand=v.set,xscrollcommand=h.set); self.ct.grid(row=0,column=0,sticky='nsew'); v.grid(row=0,column=1,sticky='ns'); h.grid(row=1,column=0,sticky='ew')
        self.ct.tag_configure(FLOW[0],foreground=C['amber']); self.ct.tag_configure(FLOW[3],foreground=C['green']); self.ct.tag_configure(FLOW[4],foreground=C['red'])
        actions=tk.Frame(panel,bg=C['white']); actions.pack(fill='x',pady=10); self.ccount=label(actions,'',9,C['muted']); self.ccount.pack(side='left'); button(actions,'Lihat Detail / Tangani',self.open_complaint).pack(side='right'); button(actions,'Ekspor CSV',self.export_complaints,False).pack(side='right',padx=8)
        self.ct.bind('<Double-1>',lambda e:self.open_complaint())
        for var in (self.cs,self.cf,self.cp):var.trace_add('write',lambda *_:self.refresh_complaints())
        self.refresh_complaints()
        box=self.panel(self.content,'Alur penanganan','Menunggu Verifikasi → Terverifikasi → Dalam Proses → Selesai. Laporan tidak valid dapat ditolak pada tahap verifikasi.'); box.pack(fill='x',pady=14)
        label(box,'Bukti awal dan akhir disimpan di database. Penandaan dilakukan oleh petugas, bukan AI.',10,C['muted'],wraplength=650,justify='left').pack(anchor='w')
    def refresh_complaints(self):
        rows=self.repo.complaints(self.cs.get(),self.cf.get(),self.cp.get()); self.ct.delete(*self.ct.get_children())
        for r in rows:self.ct.insert('','end',iid=str(r['id']),values=(f'CC-{r["id"]:04d}',r['created'][:10],r['location'],r['spot'],r['reporter'],r['priority'],r['status'],r['officer'] or '—','Ada' if r['has_after'] else 'Belum'),tags=(r['status'],))
        self.ccount.configure(text=f'{len(rows)} laporan ditampilkan')
    def open_complaint(self):
        sel=self.ct.selection()
        if not sel:messagebox.showinfo('Pilih laporan','Pilih satu laporan terlebih dahulu.',parent=self); return
        ComplaintDetail(self,int(sel[0]))
    def export_complaints(self):
        rows=self.repo.complaints(self.cs.get(),self.cf.get(),self.cp.get())
        if not rows:messagebox.showinfo('Tidak ada laporan','Tidak ada pengaduan untuk filter tersebut.',parent=self); return
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.csv',initialfile=f'Pengaduan_{date.today()}.csv',filetypes=[('CSV Excel','*.csv')])
        if not path:return
        def safe(v):return "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
        try:
            with open(path,'w',encoding='utf-8-sig',newline='') as f:
                writer=csv.writer(f); writer.writerow(['Kode','Waktu laporan','Pelapor','Lokasi','Titik spesifik','Kategori','Deskripsi','Prioritas','Status','Petugas','Skor awal','Skor akhir','Perubahan skor','Jumlah tanda','Foto awal','Foto akhir','Terakhir diperbarui','Riwayat'])
                for r in rows:
                    a,b=r['score_before'],r['score_after']; delta=b-a if a is not None and b is not None else ''; hist=' | '.join(f'{x["time"]} {x["actor"]}: {x["status"]} - {x["note"]}' for x in self.repo.history(r['id'])); marks=len(json.loads(self.repo.complaint(r['id'])['marks'])); writer.writerow([safe(x) for x in (f'CC-{r["id"]:04d}',r['created'],r['reporter'],r['location'],r['spot'],r['category'],r['description'],r['priority'],r['status'],r['officer'],a,b,delta,marks,'Ada','Ada' if r['has_after'] else 'Belum',r['updated'],hist)])
        except OSError as e:messagebox.showerror('Gagal ekspor',str(e),parent=self); return
        self.notice(f'{len(rows)} pengaduan berhasil diekspor.'); messagebox.showinfo('Ekspor berhasil','Data teks dan indikator foto disimpan. Foto tetap berada di database.',parent=self)
    def guide(self):
        super().guide(); panel=self.panel(self.content,'06  Pengaduan berbasis foto'); panel.pack(fill='x',pady=10); label(panel,'Buat pengaduan, isi lokasi dan titik spesifik, unggah foto. Petugas membuka detail, memverifikasi dengan menarik kotak pada area kotor, memberi skor, memulai pembersihan dan mengunggah foto akhir. Catatan, gambar dan riwayat disimpan lokal. Tidak ada deteksi AI maupun akun terpisah.',11,C['muted'],wraplength=670,justify='left').pack(anchor='w',pady=5)

if __name__=='__main__':
    app=RACLEANApp(); app.mainloop()
