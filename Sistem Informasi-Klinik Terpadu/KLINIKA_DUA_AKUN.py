"""KLINIKA • Desktop Python OOP. Prototipe tugas kuliah; data fiktif saja.
Jalankan: python KLINIKA_DUA_AKUN.py
Dua akun utama: pasien / 12345 dan dokter / 12345.
Profil pasien dilindungi PIN tersendiri. Transaksi hanya simulasi, bukan payment gateway.
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
from pathlib import Path
from datetime import date, datetime
from contextlib import contextmanager
import hashlib, hmac, secrets, math

BG='#FFF5FA'; WHITE='#FFFFFF'; PINK='#FBE2EE'; ACCENT='#A95286'; PURPLE='#7956A5'
TEXT='#392B43'; MUTED='#796A84'; BORDER='#EADDE9'; GREEN='#E5F5ED'; FONT='Segoe UI'

def rup(n): return 'Rp '+f'{int(n or 0):,}'.replace(',','.')
def today(): return date.today().isoformat()
def money(v, label='Biaya'):
    try: n=int(str(v).strip())
    except (ValueError, TypeError): raise ValueError(label+' harus berupa angka bulat.')
    if n<0 or n>10**10: raise ValueError(label+' tidak valid.')
    return n

def required(v,label):
    v=str(v).strip()
    if not v: raise ValueError(label+' wajib diisi.')
    return v

def rounded(canvas,x1,y1,x2,y2,r,**kw):
    return canvas.create_polygon(x1+r,y1,x2-r,y1,x2,y1,x2,y1+r,x2,y2-r,x2,y2,x2-r,y2,x1+r,y2,x1,y2,x1,y2-r,x1,y1+r,x1,y1, smooth=True,**kw)

from datetime import timedelta
import re

class Button(tk.Canvas):
    def __init__(self,parent,text,command,bg=ACCENT,fg=WHITE,width=130,height=40):
        super().__init__(parent,width=width,height=height,bg=parent.cget('bg'),highlightthickness=0,cursor='hand2',takefocus=1)
        self._color=bg; self._fg=fg; self._text=text; self._command=command
        self.bind('<Configure>',self.draw); self.bind('<Button-1>',lambda e:command()); self.bind('<Return>',lambda e:command()); self.bind('<space>',lambda e:command())
        self.bind('<Enter>',lambda e:self.draw(hover=True)); self.bind('<Leave>',self.draw)
    def draw(self,event=None,hover=False):
        self.delete('all'); w=self.winfo_width(); h=self.winfo_height()
        rounded(self,2,2,w-2,h-2,11,fill=PURPLE if hover and self._fg==WHITE else self._color,outline='')
        self.create_text(w/2,h/2,text=self._text,fill=self._fg,font=(FONT,10,'bold'))

def label(parent,text,size=11,fg=TEXT,bold=False,**kw):
    return tk.Label(parent,text=text,bg=parent.cget('bg'),fg=fg,font=(FONT,size,'bold' if bold else 'normal'),**kw)

class FormDialog:
    def __init__(self,app,title,specs,callback,defaults=None):
        self.app=app; self.callback=callback; self.inputs={}; self.mapping={}; defaults=defaults or {}
        w=self.window=tk.Toplevel(app.root); w.title(title); w.configure(bg=WHITE); w.transient(app.root); w.grab_set(); w.resizable(True,True)
        width=510; height=min(650,150+len(specs)*67); w.geometry(f'{width}x{height}+{app.root.winfo_rootx()+35}+{app.root.winfo_rooty()+30}')
        label(w,title,19,bold=True).pack(anchor='w',padx=24,pady=(20,10)); footer=tk.Frame(w,bg=WHITE); footer.pack(side='bottom',fill='x',padx=24,pady=12)
        Button(footer,'Simpan',self.submit).pack(side='right'); Button(footer,'Batal',w.destroy,bg=PINK,fg=TEXT,width=90).pack(side='right',padx=8)
        host=tk.Frame(w,bg=WHITE); host.pack(fill='both',expand=True,padx=24); canvas=tk.Canvas(host,bg=WHITE,highlightthickness=0); scroll=ttk.Scrollbar(host,orient='vertical',command=canvas.yview); canvas.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); canvas.pack(side='left',fill='both',expand=True)
        form=tk.Frame(canvas,bg=WHITE); item=canvas.create_window((0,0),window=form,anchor='nw'); form.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all'))); canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
        for key,title,options in specs:
            label(form,title,10,bold=True).pack(anchor='w',pady=(5,4)); var=tk.StringVar(value=str(defaults.get(key,''))); self.inputs[key]=var
            if options:
                if isinstance(options[0],tuple):
                    mp={str(b):str(a) for a,b in options}; self.mapping[key]=mp; reverse={v:k for k,v in mp.items()}; var.set(reverse.get(var.get(),next(iter(mp)))); values=list(mp)
                else:
                    values=options
                    if var.get() not in values: var.set(values[0])
                field=ttk.Combobox(form,textvariable=var,values=values,state='readonly')
            else: field=ttk.Entry(form,textvariable=var,show='•' if 'password' in key or key=='pin' else '')
            field.pack(fill='x',ipady=5,pady=(0,5),padx=(0,5))
        w.bind('<Escape>',lambda e:w.destroy())
    def submit(self):
        data={k:self.mapping[k].get(v.get(),'') if k in self.mapping else v.get() for k,v in self.inputs.items()}
        try: self.callback(data)
        except Exception as e: self.app.error(e,self.window); return
        if self.window.winfo_exists(): self.window.destroy()
        if 'pin' not in self.inputs: self.app.show(self.app.page)
        self.app.notice.set('Data berhasil disimpan.')

class SymptomAnalyzer:
    """Aturan edukasi yang transparan; bukan model ML atau alat klinis tervalidasi.
    Rujukan edukasi: https://www.nhs.uk/symptoms/fever-in-adults/
    https://www.cdc.gov/common-cold/treatment/
    https://www.who.int/en/news-room/fact-sheets/detail/diarrhoeal-disease
    Aturan rujukan spesialis adalah ilustrasi, bukan protokol triase lengkap.
    """
    symptoms=('Batuk','Pilek / hidung tersumbat','Nyeri tenggorokan','Badan terasa panas','Nyeri otot','Sakit kepala','Diare','Mual / muntah','Nyeri perut','Gatal / ruam','Nyeri telinga','Nyeri gigi','Mata merah','Nyeri sendi','Nyeri saat berkemih','Sesak napas berat','Nyeri dada berat','Kejang / penurunan kesadaran','Perdarahan / BAB berdarah','Tidak mampu minum / dehidrasi berat')
    emergency=set(symptoms[-5:])
    @staticmethod
    def match_complaint(raw):
        """Only simple positive phrases, not a free-text diagnostic model."""
        aliases={'batuk':'Batuk','pilek':'Pilek / hidung tersumbat','hidung tersumbat':'Pilek / hidung tersumbat','demam':'Badan terasa panas','badan panas':'Badan terasa panas','badan terasa panas':'Badan terasa panas','suhu tubuh naik menjadi panas':'Badan terasa panas','sakit kepala':'Sakit kepala','nyeri tenggorokan':'Nyeri tenggorokan','sakit tenggorokan':'Nyeri tenggorokan','diare':'Diare','mual':'Mual / muntah','muntah':'Mual / muntah','nyeri perut':'Nyeri perut','sakit perut':'Nyeri perut','gatal':'Gatal / ruam','ruam':'Gatal / ruam','sakit gigi':'Nyeri gigi','nyeri gigi':'Nyeri gigi','sesak napas berat':'Sesak napas berat','nyeri dada berat':'Nyeri dada berat'}
        text=raw.casefold().strip()
        # Do not infer symptoms from uncertain or negated statements.
        if re.search(r'\b(tidak|tak|bukan|belum|tanpa|mungkin|riwayat|pernah|sudah sembuh|tidak lagi)\b',text): return []
        text=re.sub(r'^(saya|pasien)\s+(mengalami|mengeluh|merasa)?\s*','',text)
        parts=re.split(r'[,;.!]+|\s+dan\s+|\s+serta\s+',text)
        return list(dict.fromkeys(aliases[x.strip()] for x in parts if x.strip() in aliases))
    @staticmethod
    def temperature(raw):
        if raw is None or not str(raw).strip(): return None
        try: t=float(str(raw).replace(',','.'))
        except ValueError: raise ValueError('Suhu harus berupa angka dalam °C.')
        if not math.isfinite(t) or not 30<=t<=45: raise ValueError('Periksa kembali pengukuran suhu (30–45 °C).')
        return t
    def analyze(self,selected,temp,age,safety=False):
        signs=set(selected); fever=temp is not None and temp>=38; findings=[]; specialty='Umum'; options=[]; notes=[]
        if signs & self.emergency or (temp is not None and (temp>=40 or temp<35)) or (age<0.25 and fever):
            return {'condition':'Tanda bahaya / perlu penilaian segera','specialty':'IGD / layanan darurat','options':'Tidak ada rekomendasi obat otomatis.','notes':'Segera lakukan evaluasi langsung. Jangan menunda penanganan untuk menggunakan aplikasi.','urgent':True}
        if fever: findings.append('Demam terukur (≥38 °C)')
        elif 'Badan terasa panas' in signs: findings.append('Keluhan demam; perlu pengukuran suhu')
        if signs & {'Batuk','Pilek / hidung tersumbat','Nyeri tenggorokan'}:
            findings.append('Pola gejala infeksi saluran napas atas; penyebab belum dipastikan'); specialty='Umum / THT'; notes.append('Pertimbangkan influenza, COVID-19 atau penyebab lain sesuai pemeriksaan. Antibiotik tidak disarankan otomatis.')
            if 'Pilek / hidung tersumbat' in signs: options.append('Larutan saline hidung: pertimbangkan sesuai kondisi dan usia.')
        if 'Diare' in signs:
            findings.append('Keluhan diare; nilai penyebab dan dehidrasi'); specialty='Umum / Penyakit Dalam'; options.append('Oralit: pertimbangkan untuk rehidrasi jika pasien mampu minum.'); notes.append('Periksa tanda dehidrasi dan perdarahan.')
        for symptom,condition,spec in [('Mual / muntah','Keluhan mual atau muntah','Penyakit Dalam'),('Nyeri perut','Keluhan nyeri perut','Penyakit Dalam'),('Gatal / ruam','Keluhan kulit','Kulit dan Kelamin'),('Nyeri telinga','Keluhan telinga','THT'),('Nyeri gigi','Keluhan gigi','Gigi'),('Mata merah','Keluhan mata','Mata'),('Nyeri sendi','Keluhan sendi','Ortopedi'),('Nyeri saat berkemih','Keluhan saluran kemih','Urologi'),('Sakit kepala','Keluhan sakit kepala','Umum / Saraf'),('Nyeri otot','Keluhan nyeri otot','Umum')]:
            if symptom in signs:
                if not findings: specialty=spec
                findings.append(condition)
        if age<18: specialty='Anak / Umum'; notes.append('Pasien anak: evaluasi berdasarkan usia dan berat badan; tidak ada saran dosis otomatis.')
        if fever and age>=18 and safety: options.append('Parasetamol: opsi pereda demam/nyeri setelah dokter memastikan tidak ada kontraindikasi atau duplikasi obat.')
        if not safety: options=[]; notes.append('Lengkapi penilaian alergi, obat lain, kehamilan dan penyakit penyerta sebelum mempertimbangkan obat.')
        if age<18: options=[]
        if not findings: findings=['Informasi belum cukup untuk menyimpulkan kondisi.']
        if temp is None: notes.append('Suhu belum dicatat; demam terukur tidak dapat dinyatakan.')
        notes.append('Hasil bukan diagnosis pasti. Periksa durasi gejala, tanda vital dan faktor risiko; evaluasi langsung bila memburuk.')
        return {'condition':'; '.join(findings),'specialty':specialty,'options':'\n'.join(options) or 'Tidak ada opsi obat otomatis; dokter menentukan terapi.','notes':'\n'.join(notes),'urgent':False}


class Database:
    def __init__(self,path):
        self._path=path
        with self.transaction() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS users(role TEXT PRIMARY KEY CHECK(role IN ('pasien','dokter')),salt TEXT NOT NULL,digest TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS patients(id INTEGER PRIMARY KEY,name TEXT NOT NULL,birth TEXT NOT NULL,phone TEXT,salt TEXT NOT NULL,digest TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS doctors(id INTEGER PRIMARY KEY,name TEXT NOT NULL,specialty TEXT NOT NULL,days TEXT NOT NULL,start TEXT NOT NULL,end TEXT NOT NULL,fee INTEGER NOT NULL CHECK(fee>=0));
            CREATE TABLE IF NOT EXISTS medicines(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL,price INTEGER NOT NULL CHECK(price>=0),stock INTEGER NOT NULL CHECK(stock>=0));
            CREATE TABLE IF NOT EXISTS visits(id INTEGER PRIMARY KEY,patient_id INTEGER NOT NULL REFERENCES patients(id),doctor_id INTEGER NOT NULL REFERENCES doctors(id),day TEXT NOT NULL,slot TEXT NOT NULL,queue INTEGER NOT NULL,complaint TEXT NOT NULL,signs TEXT NOT NULL,temp REAL,status TEXT NOT NULL DEFAULT 'Menunggu' CHECK(status IN ('Menunggu','Selesai','Batal')),diagnosis TEXT,analysis TEXT,notes TEXT,fee INTEGER NOT NULL DEFAULT 0,UNIQUE(doctor_id,day,queue));
            CREATE UNIQUE INDEX IF NOT EXISTS reserved_slot ON visits(doctor_id,day,slot) WHERE status!='Batal';
            CREATE UNIQUE INDEX IF NOT EXISTS patient_slot ON visits(patient_id,day,slot) WHERE status!='Batal';
            CREATE TABLE IF NOT EXISTS visit_medicines(visit_id INTEGER REFERENCES visits(id),medicine_id INTEGER REFERENCES medicines(id),name TEXT NOT NULL,qty INTEGER NOT NULL CHECK(qty>0),price INTEGER NOT NULL CHECK(price>=0),PRIMARY KEY(visit_id,medicine_id));
            CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY,visit_id INTEGER UNIQUE REFERENCES visits(id),method TEXT NOT NULL,total INTEGER NOT NULL,cash INTEGER NOT NULL,paid_at TEXT NOT NULL);
            ''')
            if not c.execute('SELECT 1 FROM users').fetchone():
                for role in ('pasien','dokter'):
                    salt=secrets.token_hex(16); c.execute('INSERT INTO users VALUES(?,?,?)',(role,salt,self.hash('12345',salt)))
                specs=['Umum','Gigi','Penyakit Dalam','Anak','THT','Paru','Jantung','Kulit dan Kelamin','Saraf','Mata','Ortopedi','Kebidanan dan Kandungan','Urologi','Psikiatri','Gizi Klinik','Bedah Umum','Rehabilitasi Medik']
                names=['Nadia','Raka','Maya','Dimas','Intan','Rani','Arman','Sinta','Fajar','Laras','Bima','Dewi','Rizal','Nina','Hana','Bagas','Tari']
                for i,(name,spec) in enumerate(zip(names,specs)):
                    c.execute('INSERT INTO doctors(name,specialty,days,start,end,fee) VALUES(?,?,?,?,?,?)',(f'dr. {name} (Demo)',spec,'0,1,2,3,4,5' if i%2 else '0,1,2,3,4','13:00' if i%2 else '08:00','16:00' if i%2 else '12:00',50000 if i==0 else 85000))
                c.executemany('INSERT INTO medicines(name,price,stock) VALUES(?,?,?)',[('Parasetamol',2000,100),('Larutan saline hidung',15000,40),('Oralit',3500,60)])
    @staticmethod
    def hash(pw,salt): return hashlib.pbkdf2_hmac('sha256',pw.encode(),bytes.fromhex(salt),300000).hex()
    @contextmanager
    def transaction(self):
        c=sqlite3.connect(self._path,timeout=10); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
        try: c.execute('BEGIN IMMEDIATE'); yield c; c.commit()
        except Exception: c.rollback(); raise
        finally: c.close()
    def rows(self,sql,args=()):
        with self.transaction() as c: return [dict(r) for r in c.execute(sql,args)]
    def one(self,sql,args=()):
        rows=self.rows(sql,args); return rows[0] if rows else None
    def login(self,role,pw):
        r=self.one('SELECT * FROM users WHERE role=?',(role,)); return bool(r and hmac.compare_digest(r['digest'],self.hash(pw,r['salt'])))

class ClinicService:
    day_names=('Sen','Sel','Rab','Kam','Jum','Sab','Min')
    def __init__(self,db): self._db=db; self.role=None; self.patient_id=None
    def require(self,role):
        if self.role!=role: raise PermissionError('Akses tidak diizinkan.')
    def register_patient(self,d):
        self.require('pasien'); name=required(d['name'],'Nama'); birth=date.fromisoformat(d['birth']); pin=d['pin']
        if birth>date.today() or birth.year<1900: raise ValueError('Tanggal lahir tidak valid.')
        if not re.fullmatch(r'\d{6,12}',pin): raise ValueError('PIN profil harus 6–12 angka.')
        salt=secrets.token_hex(16)
        with self._db.transaction() as c:
            pid=c.execute('INSERT INTO patients(name,birth,phone,salt,digest) VALUES(?,?,?,?,?)',(name,birth.isoformat(),d['phone'],salt,self._db.hash(pin,salt))).lastrowid
        self.patient_id=pid; return pid
    def open_profile(self,pid,pin):
        self.require('pasien'); r=self._db.one('SELECT * FROM patients WHERE id=?',(pid,))
        if not r or not hmac.compare_digest(r['digest'],self._db.hash(pin,r['salt'])): raise ValueError('Nomor pasien atau PIN salah.')
        self.patient_id=r['id']
    @staticmethod
    def minutes(t):
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',t): raise ValueError('Jam harus HH:MM, contoh 08:00.')
        h,m=map(int,t.split(':')); return h*60+m
    def doctor_save(self,d,ident=None):
        self.require('dokter'); name=required(d['name'],'Nama dokter'); spec=required(d['specialty'],'Spesialis'); days=d['days']; start=d['start']; end=d['end']; fee=money(d['fee'])
        try: dayset=sorted(set(int(x.strip()) for x in days.split(',')))
        except ValueError: raise ValueError('Hari: masukkan angka 0–6 dipisah koma.')
        if not dayset or min(dayset)<0 or max(dayset)>6: raise ValueError('Hari harus 0–6.')
        if self.minutes(end)-self.minutes(start)<30: raise ValueError('Jadwal minimal 30 menit.')
        vals=(name,spec,','.join(map(str,dayset)),start,end,fee)
        with self._db.transaction() as c:
            if ident:
                pending=c.execute("SELECT day,slot FROM visits WHERE doctor_id=? AND status='Menunggu' AND day>=?",(ident,today())).fetchall()
                for v in pending:
                    sm=self.minutes(v['slot']); a=self.minutes(start); b=self.minutes(end)
                    if date.fromisoformat(v['day']).weekday() not in dayset or sm<a or sm+30>b or (sm-a)%30: raise ValueError('Jadwal baru bertabrakan dengan pemesanan aktif.')
                c.execute('UPDATE doctors SET name=?,specialty=?,days=?,start=?,end=?,fee=? WHERE id=?',(*vals,ident))
            else: c.execute('INSERT INTO doctors(name,specialty,days,start,end,fee) VALUES(?,?,?,?,?,?)',vals)
    def doctors(self): return self._db.rows('SELECT * FROM doctors ORDER BY id')
    def schedule(self,r): return ', '.join(self.day_names[int(x)] for x in r['days'].split(','))+' | '+r['start']+'–'+r['end']
    def slots(self,doctor_id,day,c=None):
        if c is None:
            with self._db.transaction() as conn: return self.slots(doctor_id,day,conn)
        dt=date.fromisoformat(day); dr=c.execute('SELECT * FROM doctors WHERE id=?',(doctor_id,)).fetchone()
        if not dr or dt<date.today() or dt.weekday() not in map(int,dr['days'].split(',')): return []
        taken={r[0] for r in c.execute("SELECT slot FROM visits WHERE doctor_id=? AND day=? AND status!='Batal'",(doctor_id,day))}
        if self.role=='pasien' and self.patient_id:
            taken.update(r[0] for r in c.execute("SELECT slot FROM visits WHERE patient_id=? AND day=? AND status!='Batal'",(self.patient_id,day)))
        result=[]
        for minute in range(self.minutes(dr['start']),self.minutes(dr['end'])-29,30):
            t=f'{minute//60:02d}:{minute%60:02d}'
            if t not in taken and datetime.fromisoformat(day+'T'+t)>datetime.now(): result.append(t)
        return result
    def book(self,doctor_id,day,slot,complaint,signs,temp):
        self.require('pasien')
        if not self.patient_id: raise PermissionError('Buka profil pasien dahulu.')
        complaint=required(complaint,'Keluhan'); temp=SymptomAnalyzer.temperature(temp)
        if not set(signs)<=set(SymptomAnalyzer.symptoms): raise ValueError('Gejala tidak dikenal.')
        with self._db.transaction() as c:
            if slot not in self.slots(doctor_id,day,c): raise ValueError('Slot sudah habis, lewat, atau tidak sesuai jadwal. Pilih waktu lain.')
            q=c.execute('SELECT COALESCE(MAX(queue),0)+1 FROM visits WHERE doctor_id=? AND day=?',(doctor_id,day)).fetchone()[0]
            return c.execute('INSERT INTO visits(patient_id,doctor_id,day,slot,queue,complaint,signs,temp) VALUES(?,?,?,?,?,?,?,?)',(self.patient_id,doctor_id,day,slot,q,complaint,'|'.join(signs),temp)).lastrowid
    def visits(self):
        if self.role not in ('pasien','dokter'): raise PermissionError('Login dahulu.')
        sql='''SELECT v.*,p.name patient,p.birth,d.name doctor,d.specialty,d.fee default_fee,py.id payment_id,py.total paid_total,py.method,py.cash,py.paid_at,COALESCE((SELECT SUM(qty*price) FROM visit_medicines m WHERE m.visit_id=v.id),0) drug_total FROM visits v JOIN patients p ON p.id=v.patient_id JOIN doctors d ON d.id=v.doctor_id LEFT JOIN payments py ON py.visit_id=v.id'''
        return self._db.rows(sql+(' WHERE v.patient_id=?' if self.role=='pasien' else '')+' ORDER BY v.day DESC,v.slot ASC',(self.patient_id,) if self.role=='pasien' else ())
    def get_visit(self,vid):
        r=next((r for r in self.visits() if r['id']==vid),None)
        if not r: raise PermissionError('Kunjungan tidak tersedia.')
        return r
    def cancel(self,vid):
        self.get_visit(vid)
        with self._db.transaction() as c:
            if c.execute("UPDATE visits SET status='Batal' WHERE id=? AND status='Menunggu'",(vid,)).rowcount!=1: raise ValueError('Hanya kunjungan menunggu dapat dibatalkan.')
    def medicines(self): self.require('dokter'); return self._db.rows('SELECT * FROM medicines ORDER BY name')
    def save_medicine(self,d,ident=None):
        self.require('dokter'); vals=(required(d['name'],'Nama obat'),money(d['price'],'Harga'),money(d['stock'],'Stok'))
        with self._db.transaction() as c:
            if ident: c.execute('UPDATE medicines SET name=?,price=?,stock=? WHERE id=?',(*vals,ident))
            else: c.execute('INSERT INTO medicines(name,price,stock) VALUES(?,?,?)',vals)
    def examine(self,vid,diagnosis,notes,fee,items,signs,temp,safety,confirmed):
        self.require('dokter'); v=self.get_visit(vid); diagnosis=required(diagnosis,'Diagnosis akhir'); fee=money(fee); temp=SymptomAnalyzer.temperature(temp)
        age=(date.today()-date.fromisoformat(v['birth'])).days/365.2425; analysis=SymptomAnalyzer().analyze(signs,temp,age,safety)
        if not confirmed: raise ValueError('Konfirmasi dokter diperlukan.')
        if diagnosis=='Informasi belum cukup untuk menyimpulkan kondisi.': raise ValueError('Lengkapi diagnosis atau catat hasil evaluasi dokter sebelum menyimpan.')
        if items and (not safety or analysis['urgent']): raise ValueError('Obat tidak dapat diproses: pemeriksaan keamanan belum lengkap atau terdapat tanda bahaya.')
        with self._db.transaction() as c:
            current=c.execute('SELECT status FROM visits WHERE id=?',(vid,)).fetchone()
            if not current or current['status']!='Menunggu': raise ValueError('Kunjungan sudah diproses.')
            for mid,qty in items.items():
                qty=money(qty,'Jumlah unit'); m=c.execute('SELECT * FROM medicines WHERE id=?',(mid,)).fetchone()
                if qty<=0 or not m or m['stock']<qty: raise ValueError('Jumlah unit atau stok obat tidak mencukupi.')
                c.execute('UPDATE medicines SET stock=stock-? WHERE id=?',(qty,mid)); c.execute('INSERT INTO visit_medicines VALUES(?,?,?,?,?)',(vid,mid,m['name'],qty,m['price']))
            c.execute("UPDATE visits SET diagnosis=?,analysis=?,notes=?,fee=?,signs=?,temp=?,status='Selesai' WHERE id=?",(diagnosis,analysis['condition']+' | '+analysis['options'],notes,fee,'|'.join(signs),temp,vid))
    def items(self,vid): self.get_visit(vid); return self._db.rows('SELECT * FROM visit_medicines WHERE visit_id=?',(vid,))
    def pay(self,vid,method,cash):
        self.require('pasien'); self.get_visit(vid)
        if method not in ('Tunai','Transfer','QRIS'): raise ValueError('Metode pembayaran tidak valid.')
        with self._db.transaction() as c:
            v=c.execute('SELECT * FROM visits WHERE id=? AND patient_id=?',(vid,self.patient_id)).fetchone()
            if not v or v['status']!='Selesai': raise ValueError('Pemeriksaan belum selesai.')
            if c.execute('SELECT 1 FROM payments WHERE visit_id=?',(vid,)).fetchone(): raise ValueError('Tagihan sudah lunas.')
            total=v['fee']+c.execute('SELECT COALESCE(SUM(qty*price),0) FROM visit_medicines WHERE visit_id=?',(vid,)).fetchone()[0]
            cash=money(cash,'Uang bayar') if method=='Tunai' else total
            if cash<total: raise ValueError('Uang pembayaran kurang.')
            c.execute('INSERT INTO payments(visit_id,method,total,cash,paid_at) VALUES(?,?,?,?,?)',(vid,method,total,cash,datetime.now().isoformat(timespec='seconds')))

class Receipt:
    def __init__(self,service,vid):
        self.visit=service.get_visit(vid); self.items=service.items(vid)
        if not self.visit['payment_id']: raise ValueError('Tagihan belum lunas.')
    def text(self):
        v=self.visit; lines=['KLINIKA CARE','STRUK PEMBAYARAN • SIMULASI',f"No. transaksi : TRX-{v['payment_id']:05d}",f"Tanggal       : {v['paid_at'].replace('T',' ')}",f"Pasien        : {v['patient']}",f"Dokter        : {v['doctor']}",f"Kunjungan     : {v['day']} {v['slot']}",'─'*44,'BIAYA BEROBAT',rup(v['fee']),'','BIAYA OBAT']
        lines += [f"{m['name']} × {m['qty']}  {rup(m['qty']*m['price'])}" for m in self.items] or ['Tidak ada obat']
        lines += ['Subtotal obat : '+rup(v['drug_total']),'─'*44,'TOTAL         : '+rup(v['paid_total']),'Metode        : '+v['method'],'Dibayar       : '+rup(v['cash']),'Kembalian     : '+rup(v['cash']-v['paid_total']),'STATUS        : LUNAS','','Terima kasih. Bukti simulasi, bukan transaksi nyata.']
        return '\n'.join(lines)

class BookingDialog:
    def __init__(self,app,doctor=None):
        self.app=app; self.s=app.services; self.w=w=tk.Toplevel(app.root); w.title('Pendaftaran kunjungan'); w.geometry('780x650'); w.configure(bg=WHITE); w.transient(app.root); w.grab_set()
        label(w,'Buat janji pemeriksaan',20,bold=True).pack(anchor='w',padx=22,pady=(16,5)); label(w,'Pilih jadwal yang tersedia. Satu slot = 30 menit.',10,fg=MUTED).pack(anchor='w',padx=22)
        footer=tk.Frame(w,bg=WHITE); footer.pack(side='bottom',fill='x',padx=22,pady=12); Button(footer,'Daftar kunjungan',self.save,width=175).pack(side='right'); Button(footer,'Batal',w.destroy,bg=PINK,fg=TEXT).pack(side='right',padx=8)
        top=tk.Frame(w,bg=WHITE); top.pack(fill='x',padx=22,pady=12); self.docs={f"{r['name']} | {r['specialty']}":r for r in self.s.doctors()}; self.doc=tk.StringVar(value=next((k for k,v in self.docs.items() if doctor and v['id']==doctor['id']),next(iter(self.docs),''))); self.day=tk.StringVar(value=today()); self.slot=tk.StringVar(); self.info=tk.StringVar()
        for title,var,vals in [('Dokter / spesialis',self.doc,list(self.docs)),('Tanggal kunjungan',self.day,[(date.today()+timedelta(days=i)).isoformat() for i in range(60)]),('Jam tersedia',self.slot,[])]:
            label(top,title,10,bold=True).pack(anchor='w'); cb=ttk.Combobox(top,textvariable=var,values=vals,state='readonly'); cb.pack(fill='x',pady=(2,7));
            if var is self.slot: self.slotbox=cb
            else: cb.bind('<<ComboboxSelected>>',lambda e:self.refresh())
        label(top,'',10,fg=PURPLE,textvariable=self.info,wraplength=700,justify='left').pack(anchor='w'); self.refresh()
        form=tk.Frame(w,bg=WHITE); form.pack(fill='both',expand=True,padx=22); label(form,'Keluhan pasien (teks bebas)',10,bold=True).pack(anchor='w'); self.complaint=tk.StringVar(); ttk.Entry(form,textvariable=self.complaint).pack(fill='x',pady=(2,6)); tempbar=tk.Frame(form,bg=WHITE); tempbar.pack(fill='x'); label(tempbar,'Suhu °C (jika sudah diukur)',10,bold=True).pack(side='left'); self.temp=tk.StringVar(); ttk.Entry(tempbar,textvariable=self.temp,width=9).pack(side='left',padx=8)
        label(form,'Centang gejala yang benar-benar dialami',10,bold=True).pack(anchor='w',pady=5); self.flags={}; grid=tk.Frame(form,bg=WHITE); grid.pack(fill='both',expand=True); 
        for i,s in enumerate(SymptomAnalyzer.symptoms):
            v=tk.BooleanVar(); self.flags[s]=v; tk.Checkbutton(grid,text=s,variable=v,bg=WHITE,fg=ACCENT if s in SymptomAnalyzer.emergency else TEXT,font=(FONT,9),wraplength=225,justify='left',anchor='w').grid(row=i//3,column=i%3,sticky='w')
    def refresh(self):
        d=self.docs.get(self.doc.get()); slots=self.s.slots(d['id'],self.day.get()) if d else []; self.slotbox.config(values=slots); self.slot.set(slots[0] if slots else ''); self.info.set((self.s.schedule(d)+' | Biaya '+rup(d['fee'])+' | ') + (f'{len(slots)} slot tersedia' if slots else 'Tidak tersedia / jadwal penuh') if d else 'Belum ada dokter')
    def save(self):
        try:
            signs=[s for s,v in self.flags.items() if v.get()]; inferred=[x for x in SymptomAnalyzer.match_complaint(self.complaint.get()) if x not in signs]
            if inferred and messagebox.askyesno('Konfirmasi gejala','Apakah gejala berikut benar dialami?\n'+', '.join(inferred),parent=self.w):
                signs+=inferred
                for x in inferred: self.flags[x].set(True)
            temp=SymptomAnalyzer.temperature(self.temp.get()); p=self.app.db.one('SELECT birth FROM patients WHERE id=?',(self.s.patient_id,)); age=(date.today()-date.fromisoformat(p['birth'])).days/365.2425
            if SymptomAnalyzer().analyze(signs,temp,age)['urgent']: raise ValueError('Ada tanda bahaya. Jangan menunggu jadwal klinik; segera cari layanan darurat/IGD.')
            if not self.slot.get(): raise ValueError('Tidak ada slot tersedia.')
            vid=self.s.book(self.docs[self.doc.get()]['id'],self.day.get(),self.slot.get(),self.complaint.get() or ', '.join(signs),signs,temp)
        except Exception as e: self.app.error(e,self.w); self.refresh(); return
        self.w.destroy(); self.app.show('visits'); self.app.notice.set(f'Kunjungan K-{vid:05d} berhasil didaftarkan.')

class ExaminationDialog:
    def __init__(self,app,r):
        self.app=app; self.s=app.services; self.r=r; self.engine=SymptomAnalyzer(); self.age=(date.today()-date.fromisoformat(r['birth'])).days/365.2425
        w=self.w=tk.Toplevel(app.root); w.title('Pemeriksaan dan diagnosis'); w.geometry('1000x700'); w.minsize(800,600); w.configure(bg=BG); w.transient(app.root); w.grab_set(); label(w,'Pemeriksaan • '+r['patient'],20,bold=True).pack(anchor='w',padx=18,pady=(12,3)); label(w,r['specialty']+' | Keluhan: '+r['complaint'],11,fg=MUTED,wraplength=930,justify='left').pack(anchor='w',padx=18)
        footer=tk.Frame(w,bg=BG); footer.pack(side='bottom',fill='x',padx=18,pady=10); Button(footer,'Konfirmasi & simpan',self.save,width=190).pack(side='right'); Button(footer,'Tutup',w.destroy,bg=WHITE,fg=TEXT).pack(side='right',padx=8)
        host=tk.Frame(w,bg=BG); host.pack(fill='both',expand=True,padx=18,pady=10); a=tk.Frame(host,bg=WHITE); a.pack(side='left',fill='both',expand=True,padx=(0,6)); b=tk.Frame(host,bg=WHITE); b.pack(side='left',fill='both',expand=True,padx=(6,0));
        label(a,'01  Gejala & hasil otomatis',14,bold=True).pack(anchor='w',padx=12,pady=8); t=tk.Frame(a,bg=WHITE); t.pack(fill='x',padx=12); label(t,'Suhu °C',10).pack(side='left'); self.temp=tk.StringVar(value='' if r['temp'] is None else r['temp']); ttk.Entry(t,textvariable=self.temp,width=8).pack(side='left',padx=6)
        grid=tk.Frame(a,bg=WHITE); grid.pack(fill='x',padx=8,pady=4); self.flags={}; initial=r['signs'].split('|');
        for i,x in enumerate(self.engine.symptoms):
            v=tk.BooleanVar(value=x in initial); self.flags[x]=v; tk.Checkbutton(grid,text=x,variable=v,command=self.analyze,bg=WHITE,fg=TEXT,font=(FONT,9),wraplength=175,justify='left').grid(row=i//2,column=i%2,sticky='w')
        self.out=tk.Text(a,height=9,width=36,wrap='word',bg=BG,fg=TEXT,relief='flat',font=(FONT,10),padx=8,pady=8); self.out.pack(fill='both',expand=True,padx=12,pady=6)
        label(b,'02  Konfirmasi dokter & biaya',14,bold=True).pack(anchor='w',padx=12,pady=8); self.diag=tk.StringVar(); self.extra=tk.StringVar(); self.fee=tk.StringVar(value=r['default_fee']); self.notes=tk.StringVar();
        for title,var in [('Draf diagnosis (otomatis, dapat diedit)',self.diag),('Diagnosis tambahan (opsional)',self.extra),('Catatan / tindakan dokter',self.notes),('Biaya berobat (Rp)',self.fee)]:
            label(b,title,10,bold=True).pack(anchor='w',padx=12,pady=(4,2)); ttk.Entry(b,textvariable=var).pack(fill='x',padx=12,pady=(0,3))
        self.safety=tk.BooleanVar(); tk.Checkbutton(b,text='Alergi, obat lain, penyakit penyerta dan kehamilan telah dinilai.',variable=self.safety,command=self.analyze,bg=WHITE,fg=TEXT,wraplength=350,justify='left').pack(anchor='w',padx=8,pady=4)
        label(b,'Obat yang dipilih dokter (jumlah unit, bukan dosis)',10,bold=True,wraplength=360,justify='left').pack(anchor='w',padx=12); medhost=tk.Frame(b,bg=WHITE); medhost.pack(fill='both',expand=True,padx=12); cv=tk.Canvas(medhost,bg=WHITE,highlightthickness=0,height=95); sc=ttk.Scrollbar(medhost,orient='vertical',command=cv.yview); cv.configure(yscrollcommand=sc.set); sc.pack(side='right',fill='y'); cv.pack(side='left',fill='both',expand=True); mgrid=tk.Frame(cv,bg=WHITE); ci=cv.create_window((0,0),window=mgrid,anchor='nw'); mgrid.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all'))); cv.bind('<Configure>',lambda e:cv.itemconfigure(ci,width=e.width)); self.quant={}
        for m in self.s.medicines():
            row=tk.Frame(mgrid,bg=WHITE); row.pack(fill='x',pady=2); label(row,f"{m['name']} • {rup(m['price'])} • stok {m['stock']}",9,wraplength=260,justify='left').pack(side='left'); v=tk.StringVar(value='0'); self.quant[m['id']]=v; ttk.Entry(row,textvariable=v,width=5).pack(side='right')
        self.confirm=tk.BooleanVar(); tk.Checkbutton(b,text='Saya mengonfirmasi diagnosis akhir dan terapi setelah pemeriksaan.',variable=self.confirm,bg=WHITE,fg=TEXT,wraplength=350,justify='left').pack(anchor='w',padx=8,pady=6); self.last_draft='';
        for var in [self.diag,self.extra,self.fee,self.notes,*self.quant.values()]: var.trace_add('write',lambda *_:self.confirm.set(False))
        self.temp.trace_add('write',lambda *_:self.analyze()); self.analyze()
    def analyze(self):
        self.confirm.set(False)
        try:
            signs=[k for k,v in self.flags.items() if v.get()]; temp=self.engine.temperature(self.temp.get()); r=self.engine.analyze(signs,temp,self.age,True); draft=r['condition'];
            if not self.diag.get() or self.diag.get()==self.last_draft: self.diag.set(draft)
            self.last_draft=draft; text='DUGAAN OTOMATIS\n'+draft+'\n\nARAH LAYANAN\n'+r['specialty']+'\n\nOPSI OBAT (untuk ditinjau dokter)\n'+r['options']+'\n\n'+r['notes']
            if not self.safety.get(): text+='\n\nBelum boleh memberikan obat: penilaian keamanan belum dikonfirmasi.'
        except ValueError as e: text=str(e)
        self.out.config(state='normal'); self.out.delete('1.0','end'); self.out.insert('1.0',text); self.out.config(state='disabled')
    def save(self):
        try:
            items={k:money(v.get(),'Jumlah obat') for k,v in self.quant.items()}; items={k:v for k,v in items.items() if v}; self.s.examine(self.r['id'],self.diag.get()+(' | '+self.extra.get() if self.extra.get().strip() else ''),self.notes.get(),self.fee.get(),items,[k for k,v in self.flags.items() if v.get()],self.temp.get(),self.safety.get(),self.confirm.get())
        except Exception as e: self.app.error(e,self.w); return
        self.w.destroy(); self.app.show('visits'); self.app.notice.set('Diagnosis dan tagihan berhasil disimpan.')

class ClinicApp:
    def __init__(self,root,db):
        self.root=root; self.db=db; self.services=ClinicService(db); self.notice=tk.StringVar(); self.page='dashboard'; self.role=None; self.logged=False
        root.title('KLINIKA CARE | Klinik Terpadu'); root.geometry('1160x760'); root.minsize(940,650); root.configure(bg=BG)
        s=ttk.Style(root); s.theme_use('clam'); s.configure('Treeview',background=WHITE,fieldbackground=WHITE,foreground=TEXT,rowheight=36,font=(FONT,10),borderwidth=0); s.configure('Treeview.Heading',background=PINK,foreground=TEXT,font=(FONT,10,'bold'),relief='flat',padding=7); s.map('Treeview',background=[('selected','#E9D6F2')],foreground=[('selected',TEXT)]); s.configure('TEntry',fieldbackground=WHITE,padding=5); s.configure('TCombobox',padding=5); self.login_screen()
    def clear(self):
        for x in self.root.winfo_children(): x.destroy()
    def error(self,e,parent=None):
        msg=str(e)
        if isinstance(e,sqlite3.IntegrityError): msg='Data sudah ada atau masih digunakan dalam transaksi. Data terkait tidak dapat dihapus.'
        elif isinstance(e,ValueError) and ('isoformat' in msg or 'Invalid isoformat' in msg): msg='Tanggal harus berformat YYYY-MM-DD dan valid.'
        messagebox.showerror('KLINIKA',msg,parent=parent or self.root)
    def run(self,fn):
        try: fn(); self.show(self.page); self.notice.set('Perubahan berhasil disimpan.')
        except Exception as e: self.error(e)
    def login_screen(self):
        self.logged=False; self.role=None; self.services.role=None; self.services.patient_id=None; self.clear(); self.root.configure(bg=BG)
        outer=tk.Frame(self.root,bg=BG); outer.place(relx=.5,rely=.5,anchor='center',relwidth=.89,relheight=.79)
        left=tk.Frame(outer,bg=PINK); left.place(relx=0,rely=0,relwidth=.48,relheight=1); right=tk.Frame(outer,bg=WHITE); right.place(relx=.48,rely=0,relwidth=.52,relheight=1)
        logo=tk.Canvas(left,width=86,height=86,bg=PINK,highlightthickness=0); logo.pack(pady=(48,18)); rounded(logo,4,4,82,82,22,fill=ACCENT,outline=''); logo.create_rectangle(35,19,51,67,fill=WHITE,outline=''); logo.create_rectangle(19,35,67,51,fill=WHITE,outline='')
        label(left,'KLINIKA',31,bold=True).pack(); label(left,'CARE  •  CLINIC MANAGEMENT',10,fg=PURPLE,bold=True).pack(pady=8); label(left,'Pelayanan lebih teratur.\nPengelolaan lebih mudah.',17,fg=TEXT,justify='center').pack(pady=24); label(left,'Pasien  ·  Kunjungan  ·  Pembayaran',10,fg=MUTED).pack()
        box=tk.Frame(right,bg=WHITE); box.place(relx=.5,rely=.5,anchor='center',relwidth=.79)
        label(box,'Selamat datang',23,bold=True).pack(anchor='w'); label(box,'Masuk ke ruang kerja klinik Anda.',11,fg=MUTED).pack(anchor='w',pady=(5,24)); self.username=tk.StringVar(value='pasien'); self.password=tk.StringVar()
        for name,var,show in [('Username',self.username,''),('Password',self.password,'•')]:
            label(box,name,11,bold=True).pack(anchor='w',pady=(8,4)); e=ttk.Combobox(box,textvariable=var,values=('pasien','dokter'),state='readonly') if name=='Username' else ttk.Entry(box,textvariable=var,show=show); e.pack(fill='x',ipady=5); e.bind('<Return>',lambda ev:self.do_login())
        Button(box,'Masuk ke KLINIKA',self.do_login,width=270,height=46).pack(fill='x',pady=(23,12)); label(box,'2 akun demo: pasien, dokter / 12345',10,fg=MUTED).pack(anchor='w'); e.focus_set()
    def section(self,title,sub):
        label(self.content,title,18,bold=True).pack(anchor='w'); label(self.content,sub,10,fg=MUTED).pack(anchor='w',pady=(3,14))
    def toolbar(self,actions):
        row=tk.Frame(self.content,bg=BG); row.pack(fill='x',pady=(0,12))
        for i,(text,fn) in enumerate(actions): Button(row,text,fn,bg=ACCENT if i==0 else WHITE,fg=WHITE if i==0 else TEXT,width=max(92,len(text)*8+20)).pack(side='left',padx=(0,7))
    def table(self,headers,records,values):
        panel=tk.Frame(self.content,bg=WHITE); panel.pack(fill='both',expand=True); search=tk.Frame(panel,bg=WHITE); search.pack(fill='x',padx=12,pady=10); label(search,'Cari data',10,bold=True).pack(side='left',padx=(0,12)); q=tk.StringVar(); ttk.Entry(search,textvariable=q).pack(side='left',fill='x',expand=True); info=label(search,'',10,fg=MUTED); info.pack(side='right',padx=12)
        host=tk.Frame(panel,bg=WHITE); host.pack(fill='both',expand=True,padx=12,pady=(0,12)); cols=[str(i) for i in range(len(headers))]; tree=ttk.Treeview(host,columns=cols,show='headings',selectmode='browse'); v=ttk.Scrollbar(host,orient='vertical',command=tree.yview); h=ttk.Scrollbar(host,orient='horizontal',command=tree.xview); tree.configure(yscrollcommand=v.set,xscrollcommand=h.set); host.columnconfigure(0,weight=1); host.rowconfigure(0,weight=1); tree.grid(row=0,column=0,sticky='nsew'); v.grid(row=0,column=1,sticky='ns'); h.grid(row=1,column=0,sticky='ew')
        for c,name in zip(cols,headers): tree.heading(c,text=name); tree.column(c,width=max(100,min(190,len(name)*9+20)),minwidth=75,stretch=True)
        tree.tag_configure('odd',background='#FFF8FC'); self._table_records={str(r['id']):r for r in records}; self._tree=tree
        def populate(*_):
            tree.delete(*tree.get_children()); n=0; term=q.get().casefold().strip()
            for r in records:
                vals=values(r)
                if term in ' '.join(map(str,vals)).casefold(): tree.insert('', 'end',iid=str(r['id']),values=vals,tags=('odd',) if n%2 else ()); n+=1
            info.config(text=f'{n} data')
        q.trace_add('write',populate); populate()
    def selected(self):
        sel=self._tree.selection()
        if not sel: messagebox.showinfo('Pilih data','Pilih satu baris pada tabel terlebih dahulu.',parent=self.root); return None
        return self._table_records[sel[0]]
    def with_selected(self,fn):
        r=self.selected()
        if r is not None: fn(r)
    def details(self,title,items):
        messagebox.showinfo(title,'\n'.join(f'{k}: {v if v is not None else "-"}' for k,v in items),parent=self.root)
    def confirm(self,text,fn):
        if messagebox.askyesno('Konfirmasi',text,parent=self.root): self.run(fn)
    def do_login(self):
        if not self.db.login(self.username.get(),self.password.get()): return self.error(ValueError('Username atau password salah.'))
        self.role=self.services.role=self.username.get(); self.logged=True
        if self.role=='pasien': self.profile_screen()
        else: self.shell(); self.show('dashboard')
    def profile_screen(self):
        self.services.patient_id=None; self.clear(); box=tk.Frame(self.root,bg=WHITE); box.place(relx=.5,rely=.5,anchor='center',width=560,height=470); label(box,'✚  KLINIKA CARE',21,fg=ACCENT,bold=True).pack(pady=(25,8)); label(box,'Profil pasien',24,bold=True).pack(); label(box,'Daftar profil baru atau buka profil yang sudah terdaftar.',11,fg=MUTED).pack(pady=10); self.pid=tk.StringVar(); self.pin=tk.StringVar()
        for title,var in [('Nomor pasien (angka)',self.pid),('PIN profil',self.pin)]:
            label(box,title,10,bold=True).pack(anchor='w',padx=45,pady=(8,3)); ttk.Entry(box,textvariable=var,show='•' if var is self.pin else '').pack(fill='x',padx=45)
        Button(box,'Buka profil',self.open_profile,width=220).pack(pady=15); Button(box,'Daftar pasien baru',self.new_profile,bg=PINK,fg=TEXT,width=220).pack(); Button(box,'Kembali ke login',self.login_screen,bg=WHITE,fg=PURPLE,width=200).pack(pady=5)
    def open_profile(self):
        try: self.services.open_profile(int(self.pid.get()),self.pin.get())
        except Exception as e: self.error(e); return
        self.shell(); self.show('dashboard')
    def new_profile(self):
        # FormDialog invokes show after callback; callback builds workspace first.
        def save(d):
            pid=self.services.register_patient(d); self.page='dashboard'
            def finish():
                self.shell(); self.show('dashboard'); messagebox.showinfo('Profil berhasil dibuat',f'Nomor pasien Anda: {pid}\nSimpan nomor dan PIN untuk membuka profil kembali.',parent=self.root)
            self.root.after_idle(finish)
        FormDialog(self,'Pendaftaran pasien baru',[('name','Nama lengkap',()),('birth','Tanggal lahir (YYYY-MM-DD)',()),('phone','Nomor telepon',()),('pin','PIN pribadi (6–12 angka)',())],save)
    def active_nav(self):
        if self.role=='pasien': return [('dashboard','⌂','Beranda'),('directory','✚','Jadwal dokter'),('visits','▤','Kunjungan saya'),('payments','▣','Tagihan & struk')]
        return [('dashboard','⌂','Dashboard dokter'),('visits','✚','Pemeriksaan'),('directory','▤','Kelola dokter'),('medicines','✿','Data obat'),('payments','▣','Riwayat transaksi')]
    def shell(self):
        self.clear(); sidebar=tk.Frame(self.root,bg=PINK,width=218); sidebar.pack(side='left',fill='y'); sidebar.pack_propagate(False); label(sidebar,'✚  KLINIKA',22,fg=ACCENT,bold=True).pack(anchor='w',padx=18,pady=(25,2)); label(sidebar,'CARE / DESKTOP',10,fg=PURPLE,bold=True).pack(anchor='w',padx=18,pady=(0,26)); label(sidebar,'RUANG '+self.role.upper(),10,fg=MUTED,bold=True).pack(anchor='w',padx=20,pady=6); self.nav={}
        for k,icon,t in self.active_nav():
            b=tk.Button(sidebar,text=f'{icon}   {t}',anchor='w',bg=PINK,fg=TEXT,relief='flat',font=(FONT,11),pady=12,padx=13,command=lambda k=k:self.show(k)); b.pack(fill='x',padx=10,pady=3); self.nav[k]=b
        bottom=tk.Frame(sidebar,bg=PINK); bottom.pack(side='bottom',fill='x',padx=12,pady=16)
        if self.role=='pasien': Button(bottom,'Ganti profil',self.profile_screen,bg=WHITE,fg=PURPLE,width=180).pack(fill='x',pady=5)
        Button(bottom,'Keluar',self.login_screen,bg=WHITE,fg=ACCENT,width=180).pack(fill='x'); body=tk.Frame(self.root,bg=BG); body.pack(fill='both',expand=True); header=tk.Frame(body,bg=WHITE); header.pack(fill='x'); self.heading=label(header,'',19,bold=True); self.heading.pack(side='left',padx=20,pady=15); label(header,date.today().strftime('%d/%m/%Y')+'   •   '+self.role.capitalize(),10,fg=MUTED).pack(side='right',padx=20); self.content=tk.Frame(body,bg=BG); self.content.pack(fill='both',expand=True,padx=20,pady=16); label(body,'',10,fg=MUTED,textvariable=self.notice).pack(anchor='w',padx=20,pady=(0,8))
    def show(self,key):
        titles={k:t for k,_,t in self.active_nav()};
        if not self.logged or key not in titles: return
        self.page=key; self.notice.set(''); self.heading.config(text=titles[key]);
        for k,b in self.nav.items(): b.config(bg=WHITE if k==key else PINK,fg=ACCENT if k==key else TEXT)
        for x in self.content.winfo_children(): x.destroy()
        {'dashboard':self.dashboard,'directory':self.directory,'visits':self.visits_page,'payments':self.payments,'medicines':self.medicines_page}[key]()
    def dashboard(self):
        rows=self.services.visits(); name='Dokter' if self.role=='dokter' else self.db.one('SELECT name FROM patients WHERE id=?',(self.services.patient_id,))['name']; self.section('Selamat datang, '+name,'Layanan kesehatan terjadwal • Prototipe pendidikan'); cards=tk.Frame(self.content,bg=BG); cards.pack(fill='x',pady=(0,20)); stats=[('Kunjungan',len(rows)),('Menunggu',sum(r['status']=='Menunggu' for r in rows)),('Selesai',sum(r['status']=='Selesai' for r in rows)),('Lunas',sum(bool(r['payment_id']) for r in rows))]
        for i,(title,n) in enumerate(stats):
            card=tk.Frame(cards,bg=[WHITE,PINK,'#EDE1F7',GREEN][i]); card.pack(side='left',fill='both',expand=True,padx=(0,8)); label(card,title,11,fg=MUTED).pack(anchor='w',padx=15,pady=(14,4)); label(card,str(n),28,bold=True).pack(anchor='w',padx=15,pady=(0,14))
        self.toolbar([('Daftar kunjungan',lambda:BookingDialog(self))] if self.role=='pasien' else [('Buka pemeriksaan',lambda:self.show('visits')),('Kelola dokter',lambda:self.show('directory'))]); label(self.content,'Kunjungan terbaru',14,bold=True).pack(anchor='w',pady=(0,8)); self.table(['Tanggal','Jam','Pasien','Spesialis','Status'],rows,lambda r:[r['day'],r['slot'],r['patient'],r['specialty'],r['status']])
    def directory(self):
        self.section('Jadwal dan dokter spesialis','Jadwal mingguan • setiap sesi dibagi menjadi slot 30 menit');
        if self.role=='dokter': self.toolbar([('Tambah dokter',lambda:self.doctor_form()),('Edit jadwal',lambda:self.with_selected(self.doctor_form))])
        else: self.toolbar([('Pilih & daftar',lambda:self.with_selected(lambda r:BookingDialog(self,r))),('Daftar kunjungan',lambda:BookingDialog(self))])
        self.table(['Nama dokter','Spesialisasi','Jadwal praktik','Biaya berobat'],self.services.doctors(),lambda r:[r['name'],r['specialty'],self.services.schedule(r),rup(r['fee'])])
    def doctor_form(self,r=None):
        FormDialog(self,'Tambah / edit dokter',[('name','Nama dokter',()),('specialty','Spesialisasi',()),('days','Hari: 0=Senin ... 6=Minggu (pisahkan koma)',()),('start','Jam mulai (HH:MM)',()),('end','Jam selesai (HH:MM)',()),('fee','Biaya berobat (Rp)',())],lambda d:self.services.doctor_save(d,r['id'] if r else None),r or {'days':'0,1,2,3,4','start':'08:00','end':'12:00','fee':'50000'})
    def visits_page(self):
        self.section('Kunjungan dan hasil pemeriksaan','Pilih satu kunjungan untuk membuka rincian.'); actions=[('Daftar baru',lambda:BookingDialog(self))] if self.role=='pasien' else [('Periksa pasien',lambda:self.with_selected(self.examine))]; actions += [('Lihat hasil',lambda:self.with_selected(self.visit_detail)),('Batalkan',lambda:self.with_selected(lambda r:self.confirm('Batalkan kunjungan ini?',lambda:self.services.cancel(r['id']))))]; self.toolbar(actions); self.table(['Nomor','Tanggal','Jam','Pasien','Dokter','Status','Diagnosis'],self.services.visits(),lambda r:[f"K-{r['id']:05d}",r['day'],r['slot'],r['patient'],r['doctor'],r['status'],r['diagnosis'] or 'Belum diperiksa'])
    def examine(self,r):
        if r['status']!='Menunggu': return self.error(ValueError('Kunjungan tidak dalam status menunggu.'))
        ExaminationDialog(self,r)
    def visit_detail(self,r):
        r=self.services.get_visit(r['id']); items=self.services.items(r['id']); self.details('Hasil kunjungan',[('Pasien',r['patient']),('Dokter',r['doctor']),('Jadwal',r['day']+' '+r['slot']),('Antrean',r['queue']),('Keluhan',r['complaint']),('Status',r['status']),('Diagnosis dokter',r['diagnosis'] or 'Menunggu pemeriksaan'),('Catatan',r['notes']),('Obat',', '.join(f"{i['name']} × {i['qty']}" for i in items) or '-'),('Biaya berobat',rup(r['fee'])),('Biaya obat',rup(r['drug_total']))])
    def medicines_page(self):
        self.section('Persediaan obat','Harga dan stok obat untuk pemeriksaan.'); self.toolbar([('Tambah obat',lambda:self.medicine_form()),('Edit obat',lambda:self.with_selected(self.medicine_form))]); self.table(['Nama obat','Harga/unit','Stok'],self.services.medicines(),lambda r:[r['name'],rup(r['price']),r['stock']])
    def medicine_form(self,r=None):
        FormDialog(self,'Tambah / edit obat',[('name','Nama obat',()),('price','Harga per unit (Rp)',()),('stock','Stok unit',())],lambda d:self.services.save_medicine(d,r['id'] if r else None),r or {'price':'0','stock':'0'})
    def payments(self):
        self.section('Tagihan dan struk pembayaran','Biaya pemeriksaan dan obat dihitung secara terpisah.'); actions=[('Bayar tagihan',lambda:self.with_selected(self.pay_dialog))] if self.role=='pasien' else []; actions += [('Rincian',lambda:self.with_selected(self.visit_detail)),('Lihat struk',lambda:self.with_selected(self.receipt))]; self.toolbar(actions); self.table(['Pasien','Tanggal','Berobat','Obat','Total','Status'],[r for r in self.services.visits() if r['status']=='Selesai'],lambda r:[r['patient'],r['day'],rup(r['fee']),rup(r['drug_total']),rup(r['fee']+r['drug_total']),'Lunas' if r['payment_id'] else 'Belum bayar'])
    def pay_dialog(self,r):
        if r['payment_id']: return self.receipt(r)
        total=r['fee']+r['drug_total']; w=tk.Toplevel(self.root); w.title('Pembayaran'); w.geometry('440x410'); w.configure(bg=WHITE); w.transient(self.root); w.grab_set(); label(w,'Rincian pembayaran',20,bold=True).pack(anchor='w',padx=20,pady=16)
        for title,n in [('Biaya berobat',r['fee']),('Biaya obat',r['drug_total']),('Total pembayaran',total)]: label(w,title+'  •  '+rup(n),13,bold=title.startswith('Total')).pack(anchor='w',padx=20,pady=5)
        method=tk.StringVar(value='Tunai'); cash=tk.StringVar(value=str(total)); label(w,'Metode (simulasi)',10,bold=True).pack(anchor='w',padx=20,pady=(10,3)); cb=ttk.Combobox(w,textvariable=method,values=['Tunai','Transfer','QRIS'],state='readonly'); cb.pack(fill='x',padx=20); label(w,'Uang dibayar (Rp, khusus tunai)',10,bold=True).pack(anchor='w',padx=20,pady=(8,3)); ttk.Entry(w,textvariable=cash).pack(fill='x',padx=20)
        def submit():
            try: self.services.pay(r['id'],method.get(),cash.get())
            except Exception as e: self.error(e,w); return
            w.destroy(); self.show('payments'); self.receipt(r)
        Button(w,'Bayar & tampilkan struk',submit,width=230).pack(pady=20)
    def receipt(self,r):
        try: receipt=Receipt(self.services,r['id']); text=receipt.text()
        except Exception as e: self.error(e); return
        w=tk.Toplevel(self.root); w.title('Struk KLINIKA'); w.geometry('510x620'); w.configure(bg=BG); label(w,'Pembayaran berhasil',20,fg=ACCENT,bold=True).pack(pady=12); body=tk.Text(w,bg=WHITE,fg=TEXT,font=('Consolas',11),wrap='word',relief='flat',padx=18,pady=14); body.pack(fill='both',expand=True,padx=20,pady=6); body.insert('1.0',text); body.config(state='disabled')
        def save():
            p=filedialog.asksaveasfilename(parent=w,defaultextension='.txt',initialfile=f"struk_{r['id']}.txt",filetypes=[('File teks','*.txt')]);
            if p: Path(p).write_text(text,encoding='utf-8')
        footer=tk.Frame(w,bg=BG); footer.pack(pady=10); Button(footer,'Simpan struk',save).pack(side='left'); Button(footer,'Tutup',w.destroy,bg=WHITE,fg=TEXT).pack(side='left',padx=8)

def main():
    root=tk.Tk(); db=Database(Path(__file__).resolve().with_name('klinika_dua_akun.sqlite3')); ClinicApp(root,db); root.mainloop()

if __name__=='__main__': main()
