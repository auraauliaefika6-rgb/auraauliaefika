"""BUKUKITA | Toko buku desktop, Python OOP + Tkinter + SQLite.
Demo pendidikan, terinspirasi alur belanja Gramedia.com. Tidak berafiliasi.
Install: python -m pip install pillow requests
Run: python BukuKita_Soft_Ungu.py
Admin demo: admin@bukukita.com / admin123
Pembeli demo: pembeli@bukukita.com / pembeli123
Sampul asli: sumber penerbit, Open Library, Google Books. Internet diperlukan saat unduh pertama.
Tema lavender. Sampul yang belum tersedia dapat diunduh ulang atau diunggah admin.
Foto upload disimpan dalam database. Pembayaran dan pengiriman simulasi.
"""
import csv, hashlib, hmac, io, os, queue, re, secrets, sqlite3, tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
try:
    from PIL import Image, ImageTk, ImageOps
except ImportError:
    Image = ImageTk = ImageOps = None
try:
    import requests
except ImportError:
    requests = None

BASE = Path(__file__).resolve().parent
DB_FILE = BASE / 'bukukita.db'
CACHE = BASE / 'bukukita_sampul'
BG='#F5F0FA'; WHITE='#FFFFFF'; INK='#332443'; MUTED='#756781'; LINE='#E4D9EE'
PURPLE='#7953A3'; DARK='#48315F'; LAVENDER='#EDE2F8'; PERIWINKLE='#E6E3FA'; LILAC='#F1E7F9'
ROSE='#F5E3EC'; GOLD='#9B681F'; RED='#AD3946'; GREEN='#21774D'; FONT='Segoe UI'
STATES=('Pesanan dibuat','Diproses','Dikirim','Selesai','Dibatalkan')
PAYMENTS=('Transfer Bank (simulasi)','QRIS (simulasi)','COD (simulasi)')

SEED = [
 ("Petualangan Tintin: Tintin di Congo","Herge","Fiksi Anak & Remaja",74250,"Petualangan Tintin membawa pembaca mengikuti perjalanan Tintin dan Snowy ke Afrika. Kisah klasik penuh aksi, misteri, dan humor.","9786020302713",20),
 ("Laut Bercerita","Leila S. Chudori","Novel",105000,"Novel yang mengisahkan persahabatan, keluarga, kehilangan, dan perjuangan di tengah gejolak sejarah Indonesia.","9786024246945",15),
 ("Bumi","Tere Liye","Novel Fantasi",89000,"Petualangan Raib membuka pintu menuju dunia paralel yang penuh rahasia, persahabatan, dan keberanian.","9786020332956",18),
 ("Filosofi Teras","Henry Manampiring","Pengembangan Diri",98000,"Pengantar filsafat Stoisisme yang membantu pembaca mengelola emosi dan menghadapi tantangan sehari-hari.","9786024125189",12),
 ("Atomic Habits","James Clear","Pengembangan Diri",119000,"Strategi praktis membangun kebiasaan baik melalui perubahan kecil yang dilakukan secara konsisten.","9780735211292",10),
 ("Laskar Pelangi","Andrea Hirata","Novel",99000,"Kisah inspiratif sepuluh anak Belitung yang berjuang mendapatkan pendidikan dan meraih cita-cita.","9789793062792",14),
 ("The Psychology of Money","Morgan Housel","Bisnis",125000,"Cerita dan pelajaran tentang perilaku manusia, pengambilan keputusan, serta hubungan dengan uang.","9780857197689",9),
 ("Negeri 5 Menara","Ahmad Fuadi","Novel",89000,"Enam sahabat di pesantren belajar bermimpi tinggi dan percaya bahwa usaha tidak akan mengkhianati hasil.","9789792248616",13),
 ("Sapiens","Yuval Noah Harari","Pengetahuan",145000,"Perjalanan panjang sejarah manusia dan gagasan yang membentuk peradaban modern.","9780062316097",8),
 ("Python Crash Course","Eric Matthes","Teknologi",185000,"Panduan praktik pemrograman Python, dari dasar hingga proyek.","9781718502703",25),
 ("Marmut Merah Jambu","Raditya Dika","Komedi",79000,"Kumpulan cerita ringan dan jenaka tentang pengalaman sehari-hari, cinta, dan kehidupan.","9786028066648",11),
 ("Rich Dad Poor Dad","Robert T. Kiyosaki","Bisnis",115000,"Mengenal dasar literasi keuangan, aset, kewajiban, dan cara berpikir tentang pengelolaan uang.","9781612680194",7),
]


def rupiah(n): return 'Rp'+f'{int(n):,}'.replace(',','.')
def stamp(): return datetime.now().strftime('%Y-%m-%d %H:%M:%S')
def pw_hash(password):
    salt=secrets.token_hex(16); n=210000
    digest=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),n).hex()
    return f'pbkdf2${n}${salt}${digest}'
def pw_check(password, stored):
    try:
        if stored.startswith('pbkdf2$'):
            _,n,salt,digest=stored.split('$'); calc=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),int(n)).hex()
        else: calc=hashlib.sha256(password.encode()).hexdigest(); digest=stored
        return hmac.compare_digest(calc,digest)
    except (ValueError,TypeError): return False

class Database:
    """Repository SQLite: mempertahankan tabel dasar dari file awal, migrasi aditif."""
    def __init__(self,path=DB_FILE):
        self.con=sqlite3.connect(path); self.con.row_factory=sqlite3.Row
        self.con.execute('PRAGMA foreign_keys=ON'); self.init()
    def init(self):
        self.con.executescript('''
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,role TEXT DEFAULT 'customer');
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,title TEXT NOT NULL,author TEXT,category TEXT,price INTEGER,description TEXT,isbn TEXT,stock INTEGER DEFAULT 0,cover_path TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,user_id INTEGER,customer TEXT,address TEXT,payment TEXT,total INTEGER,status TEXT DEFAULT 'Pesanan dibuat',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY,order_id INTEGER,product_id INTEGER,title TEXT,qty INTEGER,price INTEGER);
        CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY,product_id INTEGER,user_id INTEGER,user_name TEXT,rating INTEGER,comment TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP,UNIQUE(product_id,user_id));
        CREATE TABLE IF NOT EXISTS carts(user_id INTEGER NOT NULL REFERENCES users(id),product_id INTEGER NOT NULL REFERENCES products(id),qty INTEGER NOT NULL CHECK(qty>0),PRIMARY KEY(user_id,product_id));
        CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id),action TEXT NOT NULL,detail TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS app_settings(key TEXT PRIMARY KEY,value TEXT);
        ''')
        with self.con:
            for table, cols in {'products':{'cover_path':"TEXT DEFAULT ''",'cover_blob':'BLOB','active':'INTEGER NOT NULL DEFAULT 1'},'orders':{'address':'TEXT','payment':'TEXT','recipient':"TEXT DEFAULT ''",'phone':"TEXT DEFAULT ''",'delivery':"TEXT DEFAULT 'Pengiriman'",'shipping':'INTEGER DEFAULT 0'}}.items():
                existing={r[1] for r in self.con.execute(f'PRAGMA table_info({table})')}
                for col,typ in cols.items():
                    if col not in existing: self.con.execute(f'ALTER TABLE {table} ADD COLUMN {col} {typ}')
            if not self.con.execute("SELECT 1 FROM app_settings WHERE key='seeded'").fetchone():
                if not self.con.execute('SELECT 1 FROM products LIMIT 1').fetchone():
                    self.con.executemany('INSERT INTO products(title,author,category,price,description,isbn,stock) VALUES(?,?,?,?,?,?,?)',SEED)
                for name,email,pw,role in [('Administrator','admin@bukukita.com','admin123','admin'),('Pembeli Demo','pembeli@bukukita.com','pembeli123','customer')]:
                    if not self.con.execute('SELECT 1 FROM users WHERE email=?',(email,)).fetchone():
                        self.con.execute('INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)',(name,email,pw_hash(pw),role))
                self.con.execute("INSERT INTO app_settings VALUES('seeded','1')")
            self.con.execute("UPDATE products SET isbn='9786028066648' WHERE isbn='9789797807214' AND title='Marmut Merah Jambu' AND author='Raditya Dika'")
    def log(self,uid,action,detail=''):
        self.con.execute('INSERT INTO activity(user_id,action,detail,created_at) VALUES(?,?,?,?)',(uid,action,detail,stamp()))
    def event(self,uid,action,detail=''):
        if uid:
            with self.con: self.log(uid,action,detail)
    def login(self,email,password):
        r=self.con.execute('SELECT * FROM users WHERE email=?',(email.strip().lower(),)).fetchone()
        if not r or not pw_check(password,r['password']): return None
        with self.con:
            if not r['password'].startswith('pbkdf2$'): self.con.execute('UPDATE users SET password=? WHERE id=?',(pw_hash(password),r['id']))
            self.log(r['id'],'Masuk','Sesi login berhasil')
        return dict(id=r['id'],name=r['name'],email=r['email'],role=r['role'])
    def register(self,name,email,password):
        name=name.strip(); email=email.strip().lower()
        if not name or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(password)<6: raise ValueError('Isi nama, email yang valid, dan sandi minimal 6 karakter.')
        with self.con:
            uid=self.con.execute('INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)',(name,email,pw_hash(password),'customer')).lastrowid
            self.log(uid,'Daftar','Akun pembeli dibuat')
    def products(self,term='',category='Semua',sort='Terbaru',include_inactive=False):
        sql='''SELECT p.id,p.title,p.author,p.category,p.price,p.description,p.isbn,p.stock,p.cover_path,p.active,COALESCE(AVG(r.rating),0) AS rating,COUNT(r.id) AS reviews,COALESCE((SELECT SUM(i.qty) FROM order_items i JOIN orders o ON o.id=i.order_id WHERE i.product_id=p.id AND o.status='Selesai'),0) AS sold FROM products p LEFT JOIN reviews r ON p.id=r.product_id WHERE 1=1'''; args=[]
        if not include_inactive: sql+=' AND p.active=1'
        if term.strip(): sql+=' AND (p.title LIKE ? OR p.author LIKE ? OR p.category LIKE ? OR p.isbn LIKE ?)'; args += ['%'+term.strip()+'%']*4
        if category!='Semua': sql+=' AND p.category=?'; args.append(category)
        order={'Terbaru':'p.id DESC','Harga terendah':'p.price ASC','Harga tertinggi':'p.price DESC','Rating tertinggi':'rating DESC, reviews DESC','Terlaris':'sold DESC,p.id DESC','Judul A–Z':'p.title COLLATE NOCASE'}
        return self.con.execute(sql+' GROUP BY p.id ORDER BY '+order.get(sort,order['Terbaru']),args).fetchall()
    def product(self,pid):
        return next((p for p in self.products(include_inactive=True) if p['id']==pid),None)
    def categories(self): return ['Semua']+[r[0] for r in self.con.execute("SELECT DISTINCT category FROM products WHERE active=1 AND category<>'' ORDER BY category")]
    def cover_blob(self,pid):
        r=self.con.execute('SELECT cover_blob FROM products WHERE id=?',(pid,)).fetchone(); return r[0] if r else None
    def save_product(self,admin,values,photo=None,pid=None):
        if admin['role']!='admin': raise ValueError('Akses admin diperlukan.')
        title,author,category,price,desc,isbn,stock=values
        if not all(x.strip() for x in (title,author,category,desc)) or not isinstance(price,int) or price<=0 or not isinstance(stock,int) or stock<0: raise ValueError('Isi judul, penulis, kategori, deskripsi, harga positif dan stok ≥ 0.')
        with self.con:
            if pid is None: pid=self.con.execute('INSERT INTO products(title,author,category,price,description,isbn,stock,cover_blob) VALUES(?,?,?,?,?,?,?,?)',(*values,photo)).lastrowid; action='Tambah buku'
            else:
                if self.con.execute('UPDATE products SET title=?,author=?,category=?,price=?,description=?,isbn=?,stock=? WHERE id=?',(*values,pid)).rowcount!=1: raise ValueError('Buku tidak ditemukan.')
                if photo is not None: self.con.execute("UPDATE products SET cover_blob=?,cover_path='' WHERE id=?",(photo,pid))
                action='Edit buku'
            self.log(admin['id'],action,title)
        return pid
    def archive(self,admin,pid,active=0):
        if admin['role']!='admin': raise ValueError('Akses admin diperlukan.')
        with self.con:
            self.con.execute('UPDATE products SET active=? WHERE id=?',(int(bool(active)),pid))
            self.log(admin['id'],'Pulihkan buku' if active else 'Hapus buku',f'Buku #{pid}')
    def cart(self,uid):
        return self.con.execute('SELECT c.product_id,c.qty,p.title,p.author,p.price,p.stock,p.active,p.isbn,p.cover_path FROM carts c JOIN products p ON c.product_id=p.id WHERE c.user_id=? ORDER BY c.product_id',(uid,)).fetchall()
    def set_cart(self,user,pid,qty):
        if user['role']!='customer': raise ValueError('Gunakan akun pembeli.')
        with self.con:
            p=self.con.execute('SELECT title,stock,active FROM products WHERE id=?',(pid,)).fetchone()
            if not p or not isinstance(qty,int) or qty<0 or (qty>0 and (not p['active'] or qty>p['stock'])): raise ValueError('Jumlah tidak valid atau stok tidak tersedia.')
            if qty==0: self.con.execute('DELETE FROM carts WHERE user_id=? AND product_id=?',(user['id'],pid))
            else: self.con.execute('INSERT INTO carts VALUES(?,?,?) ON CONFLICT(user_id,product_id) DO UPDATE SET qty=excluded.qty',(user['id'],pid,qty))
            self.log(user['id'],'Hapus keranjang' if qty==0 else 'Ubah keranjang',f'{p["title"]} | jumlah {qty}')
    def create_order(self,user,recipient,phone,address,payment,delivery,items):
        if user['role']!='customer' or not items or not recipient.strip() or not re.fullmatch(r'[+\d][\d\s-]{7,19}',phone.strip()) or len(address.strip())<10 or payment not in PAYMENTS or delivery not in ('Kurir','Ambil di toko'): raise ValueError('Lengkapi data transaksi dengan benar.')
        shipping=15000 if delivery=='Kurir' else 0
        try:
            self.con.execute('BEGIN IMMEDIATE'); lines=[]
            for pid,qty,expected in items:
                p=self.con.execute('SELECT title,price,stock,active FROM products WHERE id=?',(pid,)).fetchone()
                if not p or not p['active'] or not isinstance(qty,int) or qty<1 or qty>p['stock']: raise ValueError('Stok berubah atau buku sudah tidak tersedia. Periksa keranjang.')
                if p['price']!=expected: raise ValueError('Harga berubah. Buka ulang checkout untuk memperbarui total.')
                lines.append((pid,p['title'],qty,p['price']))
            total=sum(q*price for _,_,q,price in lines)+shipping
            oid=self.con.execute('INSERT INTO orders(user_id,customer,address,payment,total,recipient,phone,delivery,shipping,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)',(user['id'],user['name'],address,payment,total,recipient,phone,delivery,shipping,stamp())).lastrowid
            for pid,title,qty,price in lines:
                if self.con.execute('UPDATE products SET stock=stock-? WHERE id=? AND stock>=? AND active=1',(qty,pid,qty)).rowcount!=1: raise ValueError('Stok berubah.')
                self.con.execute('INSERT INTO order_items(order_id,product_id,title,qty,price) VALUES(?,?,?,?,?)',(oid,pid,title,qty,price))
                existing=self.con.execute('SELECT qty FROM carts WHERE user_id=? AND product_id=?',(user['id'],pid)).fetchone()
                if existing:
                    if existing[0]>qty: self.con.execute('UPDATE carts SET qty=qty-? WHERE user_id=? AND product_id=?',(qty,user['id'],pid))
                    else: self.con.execute('DELETE FROM carts WHERE user_id=? AND product_id=?',(user['id'],pid))
            self.log(user['id'],'Checkout',f'BK-{oid:05d} | {rupiah(total)}'); self.con.commit(); return oid,total
        except Exception: self.con.rollback(); raise
    def orders(self,uid=None):
        return self.con.execute('SELECT * FROM orders'+(' WHERE user_id=?' if uid is not None else '')+' ORDER BY id DESC',() if uid is None else (uid,)).fetchall()
    def order_items(self,oid): return self.con.execute('SELECT * FROM order_items WHERE order_id=?',(oid,)).fetchall()
    def update_status(self,admin,oid,status):
        if admin['role']!='admin': raise ValueError('Akses admin diperlukan.')
        allowed={STATES[0]:(STATES[1],STATES[4]),STATES[1]:(STATES[2],STATES[3],STATES[4]),STATES[2]:(STATES[3],)}
        with self.con:
            r=self.con.execute('SELECT status,delivery FROM orders WHERE id=?',(oid,)).fetchone()
            if not r or status not in allowed.get(r['status'],()): raise ValueError('Perubahan status tidak diizinkan.')
            if r['status']==STATES[1] and status==STATES[3] and r['delivery']!='Ambil di toko': raise ValueError('Pesanan kurir harus berstatus Dikirim terlebih dahulu.')
            if status==STATES[4]:
                for item in self.order_items(oid): self.con.execute('UPDATE products SET stock=stock+? WHERE id=?',(item['qty'],item['product_id']))
            self.con.execute('UPDATE orders SET status=? WHERE id=?',(status,oid)); self.log(admin['id'],'Status pesanan',f'BK-{oid:05d}: {status}')
    def review(self,user,pid,rating,comment):
        if user['role']!='customer' or not isinstance(rating,int) or not 1<=rating<=5 or len(comment.strip())<5 or not self.product(pid) or not self.product(pid)['active']: raise ValueError('Pilih 1–5 bintang dan tulis ulasan minimal 5 karakter.')
        with self.con:
            self.con.execute('INSERT INTO reviews(product_id,user_id,user_name,rating,comment,created_at) VALUES(?,?,?,?,?,?) ON CONFLICT(product_id,user_id) DO UPDATE SET rating=excluded.rating,comment=excluded.comment,created_at=excluded.created_at',(pid,user['id'],user['name'],rating,comment.strip(),stamp()))
            self.log(user['id'],'Ulasan',f'Buku #{pid} | {rating}/5')
    def reviews(self,pid=None):
        return self.con.execute('SELECT r.*,p.title FROM reviews r LEFT JOIN products p ON p.id=r.product_id'+(' WHERE r.product_id=?' if pid is not None else '')+' ORDER BY r.created_at DESC,r.id DESC',() if pid is None else (pid,)).fetchall()
    def customers(self): return self.con.execute("SELECT id,name,email FROM users WHERE role='customer' ORDER BY id DESC").fetchall()
    def activities(self): return self.con.execute('SELECT a.*,u.name,u.role FROM activity a JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 2000').fetchall()
    def close(self): self.con.close()

# Direct image addresses from public catalog records. Google Books volume IDs
# were matched to the book title / ISBN. Some covers are newer printings.
PUBLISHER_COVERS = {
    '9786020302713': 'https://cdn.gramedia.com/uploads/items/9786020302713_petualangan_tintin_tintin_di_congo.jpg',
    '9786024246945': 'https://cdn.gramedia.com/uploads/product-metas/c7zl00re93.jpg',
    '9786020332956': 'https://gpu.id/data-gpu/images/uploads/dirimg_buku/616153002.jpg',
    '9786024125189': 'https://cdn.gramedia.com/uploads/picture_meta/2023/11/27/kjf6cgigkomf6sy9o5qauu.jpg',
    '9789793062792': 'https://mizan.com/storage/images/book/covFL-22.jpg',
    '9789792248616': 'https://gpu.id/data-gpu/images/img-book/95203/625202017.jpg',
}
GOOGLE_VOLUMES = {
    '9786024246945': 'e-ZDDwAAQBAJ',
    '9786020332956': 'BsU8DwAAQBAJ',
    '9780735211292': 'XfFvDwAAQBAJ',
    '9789793062792': 'S0ZNe2iqM54C',
    '9780857197689': '5HrrDwAAQBAJ',
    '9789792248616': '6oxlLPMpuX0C',
    '9780062316097': 'ibALnwEACAAJ',
    '9781718502703': 'TtOQEAAAQBAJ',
    '9786028066648': 'dGRCpUmYwVYC',
    '9781612680194': '8QFwvgAACAAJ',
}
# Alternate editions of the same title, used only if exact-edition sources fail.
ALTERNATE_COVERS = {
    '9786024125189': 'https://books.google.com/books/content?id=1_DezwEACAAJ&printsec=frontcover&img=1&zoom=1',
    '9786028066648': 'https://cdn.gramedia.com/uploads/items/9786022202325C_9786022202325.jpg',
}

class CoverService:
    """Sampul asli melalui ISBN; worker tidak menyentuh widget atau SQLite."""
    def __init__(self,root,db):
        self.root=root; self.db=db; self.executor=ThreadPoolExecutor(max_workers=4); self.queue=queue.Queue(); self.waiting={}; self.photos={}; self.failed=set(); self.closed=False
        root.after(100,self.poll)
    @staticmethod
    def decode(data):
        if not Image: raise ValueError('Pillow belum terpasang.')
        with Image.open(io.BytesIO(data)) as img:
            if img.width*img.height>30_000_000 or min(img.size)<40: raise ValueError('Ukuran gambar tidak valid.')
            img=ImageOps.exif_transpose(img).convert('RGB'); img.thumbnail((900,1200)); out=io.BytesIO(); img.save(out,'JPEG',quality=90); return out.getvalue()
    @classmethod
    def upload(cls,path):
        if Path(path).stat().st_size>15*1024*1024: raise ValueError('Ukuran foto maksimal 15 MB.')
        return cls.decode(Path(path).read_bytes())
    def image(self,data,size):
        with Image.open(io.BytesIO(data)) as src:
            im=src.convert('RGB'); im.thumbnail(size,Image.Resampling.LANCZOS)
        canvas=Image.new('RGB',size,WHITE); canvas.paste(im,((size[0]-im.width)//2,(size[1]-im.height)//2)); return ImageTk.PhotoImage(canvas,master=self.root)
    def apply(self,label,data,size):
        if not label.winfo_exists(): return
        try:
            photo=self.image(data,size); label.configure(image=photo,text='',width=0,height=0); label.image=photo
        except Exception: label.configure(text='Sampul tidak dapat dibuka')
    def show(self,parent,p,size=(132,185)):
        # Fixed photo frame, no illustrated/fabricated cover fallback.
        frame=tk.Frame(parent,bg=WHITE,width=size[0]+10,height=size[1]+10,highlightthickness=1,highlightbackground=LINE); frame.pack_propagate(False)
        lab=tk.Label(frame,text='Sampul belum tersedia',wraplength=size[0]-8,bg=WHITE,fg=MUTED,font=(FONT,9),justify='center'); lab.pack(expand=True,fill='both')
        if not Image: lab.configure(text='Pasang Pillow untuk foto'); return frame
        data=self.db.cover_blob(p['id']); path=p['cover_path'] or ''
        if not data and path:
            try: data=self.upload(path)
            except Exception: pass
        if data: self.apply(lab,data,size); return frame
        isbn=re.sub(r'[^0-9Xx]','',p['isbn'] or '')
        if len(isbn) not in (10,13): return frame
        local=CACHE/(isbn+'.jpg')
        if local.exists():
            try: self.apply(lab,local.read_bytes(),size); return frame
            except OSError: pass
        if isbn in self.failed or not requests: return frame
        lab.configure(text='Memuat sampul asli…')
        if isbn in self.waiting: self.waiting[isbn].append((lab,size))
        else:
            self.waiting[isbn]=[(lab,size)]; self.executor.submit(self.fetch,isbn)
        return frame
    def prefetch(self, products, retry=False):
        """Queue every missing cover, including books not on the first page."""
        if retry: self.failed.clear()
        if not requests or not Image or self.closed: return
        for p in products:
            isbn=re.sub(r'[^0-9Xx]','',p['isbn'] or '')
            if len(isbn) not in (10,13) or self.db.cover_blob(p['id']): continue
            if p['cover_path'] and Path(p['cover_path']).is_file(): continue
            if isbn in self.waiting or isbn in self.failed or (CACHE/(isbn+'.jpg')).is_file(): continue
            self.waiting[isbn]=[]; self.executor.submit(self.fetch,isbn)
    def fetch(self,isbn):
        data=None
        try:
            headers={'User-Agent':'BukuKitaEducationalDesktop/2.0','Accept':'image/*,*/*;q=0.8'}
            def retrieve(url):
                r=requests.get(url,headers=headers,timeout=(4,8)); r.raise_for_status()
                if len(r.content)>15*1024*1024: raise ValueError('Gambar terlalu besar')
                return self.decode(r.content)
            urls=[f'https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false']
            if isbn in PUBLISHER_COVERS: urls.insert(0,PUBLISHER_COVERS[isbn])
            if isbn in GOOGLE_VOLUMES: urls.insert(0, f'https://books.google.com/books/content?id={GOOGLE_VOLUMES[isbn]}&printsec=frontcover&img=1&zoom=1')
            for url in urls:
                if self.closed: break
                try: data=retrieve(url); break
                except Exception: continue
            if not data and not self.closed:
                try:
                    r=requests.get('https://www.googleapis.com/books/v1/volumes',params={'q':'isbn:'+isbn,'maxResults':5},timeout=(4,8)); r.raise_for_status()
                    for item in r.json().get('items',[]):
                        info=item['volumeInfo']; ids=[x['identifier'] for x in info.get('industryIdentifiers',[])]
                        if isbn not in ids: continue
                        url=info.get('imageLinks',{}).get('thumbnail')
                        if url: data=retrieve(url.replace('http://','https://')); break
                except Exception: pass
            if not data and isbn in ALTERNATE_COVERS and not self.closed:
                try: data=retrieve(ALTERNATE_COVERS[isbn])
                except Exception: pass
            if data:
                try:
                    CACHE.mkdir(exist_ok=True)
                    tmp=CACHE/(isbn+'.tmp'); tmp.write_bytes(data); tmp.replace(CACHE/(isbn+'.jpg'))
                except OSError: pass
        finally: self.queue.put((isbn,data))
    def poll(self):
        if self.closed:return
        try:
            while True:
                isbn,data=self.queue.get_nowait(); targets=self.waiting.pop(isbn,[])
                if not data:self.failed.add(isbn)
                for lab,size in targets:
                    if lab.winfo_exists():
                        if data:self.apply(lab,data,size)
                        else:lab.configure(text='Sampul belum tersedia\nAdmin dapat upload foto')
        except queue.Empty: pass
        self.root.after(100,self.poll)
    def close(self): self.closed=True; self.executor.shutdown(wait=False,cancel_futures=True)

class ScrollFrame(tk.Frame):
    def __init__(self,parent,bg=BG):
        super().__init__(parent,bg=bg); self.canvas=tk.Canvas(self,bg=bg,highlightthickness=0); bar=ttk.Scrollbar(self,orient='vertical',command=self.canvas.yview)
        bar.pack(side='right',fill='y'); self.canvas.pack(side='left',fill='both',expand=True); self.canvas.configure(yscrollcommand=bar.set)
        self.body=tk.Frame(self.canvas,bg=bg); self.win=self.canvas.create_window((0,0),window=self.body,anchor='nw')
        self.body.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all'))); self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(self.win,width=e.width))
    def scroll(self,e):
        self.canvas.yview_scroll(-3 if getattr(e,'num',0)==4 or getattr(e,'delta',0)>0 else 3,'units')

def label(p,text='',size=10,fg=INK,bold=False,bg=None,**kw):
    return tk.Label(p,text=text,font=(FONT,size,'bold' if bold else 'normal'),fg=fg,bg=bg or p.cget('bg'),**kw)
def button(p,text,cmd,primary=True,**kw):
    bg=kw.pop('bg',PURPLE if primary else LAVENDER); fg=kw.pop('fg',WHITE if primary else DARK)
    return tk.Button(p,text=text,command=cmd,bg=bg,fg=fg,activebackground=DARK if primary else PERIWINKLE,activeforeground=WHITE if primary else INK,font=(FONT,10,'bold'),bd=0,relief='flat',padx=13,pady=9,cursor='hand2',**kw)
def panel(p,bg=WHITE,**kw): return tk.Frame(p,bg=bg,highlightthickness=1,highlightbackground=LINE,**kw)
def entry(p,var,show=''):
    return tk.Entry(p,textvariable=var,show=show,font=(FONT,11),bg='#FBF8FD',fg=INK,insertbackground=INK,relief='flat',highlightthickness=1,highlightbackground=LINE,highlightcolor=PURPLE)
def field(p,title,var,show=''):
    label(p,title,10,bold=True).pack(anchor='w',pady=(8,4)); e=entry(p,var,show); e.pack(fill='x',ipady=7); return e

class BookStore:
    def __init__(self,root,db_path=DB_FILE):
        self.root=root; self.db=Database(db_path); self.user=None; self.query=tk.StringVar(master=root); self.category='Semua'; self.sort='Terbaru'; self.page_frame=None
        root.title('BUKUKITA | Ruang baca, ruang belanja'); root.geometry('1300x820'); root.minsize(850,570); root.configure(bg=BG); root.protocol('WM_DELETE_WINDOW',self.close)
        self.covers=CoverService(root,self.db); self.style(); root.bind_all('<MouseWheel>',self.wheel); root.bind_all('<Button-4>',self.wheel); root.bind_all('<Button-5>',self.wheel); root.update_idletasks(); self.home(); self.covers.prefetch(self.db.products())
    def style(self):
        s=ttk.Style(self.root); s.theme_use('clam'); s.configure('Treeview',font=(FONT,10),rowheight=34,background=WHITE,fieldbackground=WHITE,foreground=INK,borderwidth=0); s.configure('Treeview.Heading',font=(FONT,10,'bold'),background=LAVENDER,foreground=DARK,padding=7); s.map('Treeview',background=[('selected','#DBC5EF')],foreground=[('selected',DARK)]); s.configure('TCombobox',padding=7,fieldbackground=WHITE,foreground=INK); s.configure('Horizontal.TProgressbar',background=PURPLE,troughcolor=LAVENDER); s.configure('Vertical.TScrollbar',background=LAVENDER,troughcolor=BG); s.configure('Horizontal.TScrollbar',background=LAVENDER,troughcolor=BG)
    def wheel(self,e):
        if isinstance(e.widget,(tk.Text,ttk.Treeview,ttk.Combobox)):return
        if e.widget.winfo_toplevel()!=self.root:return
        if self.page_frame and self.page_frame.winfo_exists():self.page_frame.scroll(e)
    def event(self,action,detail=''):
        if self.user:self.db.event(self.user['id'],action,detail)
    def require_customer(self):
        if not self.user: messagebox.showinfo('Masuk dahulu','Silakan masuk menggunakan akun pembeli.'); self.auth(); return False
        if self.user['role']!='customer':messagebox.showwarning('Akun admin','Gunakan akun pembeli untuk belanja.'); return False
        return True
    def is_admin(self): return self.user and self.user['role']=='admin'
    def cart_count(self): return sum(r['qty'] for r in self.db.cart(self.user['id'])) if self.user and self.user['role']=='customer' else 0
    def clear(self):
        for w in self.root.winfo_children():w.destroy()
        self.page_frame=None
    def header(self):
        strip=tk.Frame(self.root,bg=DARK,padx=22,pady=6); strip.pack(fill='x'); label(strip,'BUKUKITA   /   TOKO BUKU DIGITAL',9,WHITE,True).pack(side='left'); label(strip,'Demo lokal  •  Pembayaran simulasi',9,'#E8D9F7').pack(side='right')
        top=tk.Frame(self.root,bg=WHITE,padx=20,pady=12); top.pack(fill='x')
        button(top,'BUKUKITA',self.home,False,bg=WHITE,fg=PURPLE).pack(side='left'); e=entry(top,self.query); e.pack(side='left',fill='x',expand=True,ipady=7,padx=(15,4)); e.bind('<Return>',lambda _:self.search_catalog()); button(top,'Cari',self.search_catalog).pack(side='left',padx=(0,7))
        if self.is_admin(): button(top,'Panel admin',self.admin).pack(side='left',padx=4)
        else: button(top,f'Keranjang ({self.cart_count()})',self.cart_page,False).pack(side='left',padx=4)
        if self.user: button(top,'Keluar',self.logout,False).pack(side='right',padx=4)
        else: button(top,'Masuk',self.auth).pack(side='right',padx=4); button(top,'Daftar',lambda:self.auth(True),False).pack(side='right')
        nav=tk.Frame(self.root,bg=WHITE,padx=20,pady=6); nav.pack(fill='x'); button(nav,'Beranda',self.home,False,bg=WHITE).pack(side='left'); button(nav,'Semua buku',lambda:self.select_category('Semua'),False,bg=WHITE).pack(side='left'); button(nav,'Kategori',self.category_dialog,False,bg=WHITE).pack(side='left'); button(nav,'Terlaris',lambda:self.open_sorted('Terlaris'),False,bg=WHITE).pack(side='left')
        if self.user:
            label(nav,'Halo, '+self.user['name'],10,PURPLE,True).pack(side='right',padx=8)
            if not self.is_admin():button(nav,'Pesanan saya',self.my_orders,False,bg=WHITE).pack(side='right')
        tk.Frame(self.root,bg=LINE,height=1).pack(fill='x')
    def page(self):
        self.clear(); self.header(); footer=tk.Frame(self.root,bg=DARK,padx=20,pady=8); footer.pack(side='bottom',fill='x'); label(footer,'BUKUKITA  •  Temukan cerita berikutnya',9,WHITE,True).pack(side='left'); label(footer,'Python GUI  /  SQLite  /  Demo independen',9,'#E8D9F7').pack(side='right'); self.page_frame=ScrollFrame(self.root); self.page_frame.pack(fill='both',expand=True); body=tk.Frame(self.page_frame.body,bg=BG,padx=22,pady=18); body.pack(fill='both',expand=True); return body
    def heading(self,b,title,sub='',action=None):
        row=tk.Frame(b,bg=b.cget('bg')); row.pack(fill='x',pady=(10,12)); left=tk.Frame(row,bg=row.cget('bg')); left.pack(side='left',fill='x',expand=True); label(left,title,21,bold=True).pack(anchor='w');
        if sub:label(left,sub,10,MUTED,wraplength=710,justify='left').pack(anchor='w',pady=(3,0))
        if action:button(row,*action).pack(side='right',padx=5)
    def retry_covers(self):
        self.covers.prefetch(self.db.products(),retry=True)
        self.category='Semua'; self.query.set(''); self.catalog()
    def search_catalog(self): self.category='Semua'; self.event('Pencarian',self.query.get().strip()); self.catalog()
    def select_category(self,cat): self.category=cat; self.query.set(''); self.event('Kategori',cat); self.catalog()
    def open_sorted(self,sort): self.sort=sort; self.category='Semua'; self.query.set(''); self.catalog()
    def category_dialog(self):
        w=self.dialog('Kategori buku',460,430); area=ScrollFrame(w,WHITE); area.pack(fill='both',expand=True,padx=16,pady=16)
        for cat in self.db.categories():button(area.body,cat,lambda c=cat:(w.destroy(),self.select_category(c)),False).pack(fill='x',pady=4)
    def home(self):
        b=self.page(); hero=panel(b,LAVENDER,padx=26,pady=20); hero.pack(fill='x'); left=tk.Frame(hero,bg=LAVENDER); left.pack(side='left',fill='both',expand=True)
        label(left,'RUANG BACA  /  KOLEKSI PILIHAN',10,PURPLE,True).pack(anchor='w'); label(left,'Temukan buku.\nMulai cerita baru.',29,DARK,True,justify='left').pack(anchor='w',pady=9); label(left,'Novel, pengembangan diri, bisnis, dan pengetahuan.\nPilih buku favoritmu dan belanja dengan mudah.',11,MUTED,justify='left').pack(anchor='w'); button(left,'Jelajahi koleksi',lambda:self.select_category('Semua')).pack(anchor='w',pady=(15,0))
        right=tk.Frame(hero,bg=LAVENDER); right.pack(side='right',padx=8)
        for p in self.db.products()[:3 if self.root.winfo_width()>=1150 else 2]: self.covers.show(right,p,(102,146)).pack(side='left',padx=5)
        self.heading(b,'Jelajahi kategori','Temukan bacaan berdasarkan minatmu.'); cats=tk.Frame(b,bg=BG); cats.pack(fill='x')
        for i,cat in enumerate(self.db.categories()[1:]):
            cats.grid_columnconfigure(i%4,weight=1,uniform='cat'); button(cats,cat,lambda c=cat:self.select_category(c),False,bg=(PERIWINKLE,LAVENDER,LILAC,ROSE)[i%4]).grid(row=i//4,column=i%4,sticky='ew',padx=4,pady=4)
        self.heading(b,'Rekomendasi buku','Koleksi katalog demo. Sampul asli dimuat dari internet dan disimpan lokal.',('Lihat semua',lambda:self.select_category('Semua'))); self.cards(b,self.db.products()[:8])
        popular=self.db.products(sort='Terlaris'); self.heading(b,'Pilihan pembaca','Diurutkan berdasarkan penjualan selesai dalam aplikasi.'); self.cards(b,popular[:4])
    def cards(self,b,products):
        if not products:label(b,'Tidak ada buku yang cocok.',13,MUTED).pack(pady=36); return
        area=tk.Frame(b,bg=BG); area.pack(fill='x'); width=max(self.root.winfo_width(),850); cols=max(3,min(5,(width-70)//205)); wrap=max(135,(width-80)//cols-34)
        for col in range(cols):area.grid_columnconfigure(col,weight=1,uniform='books')
        for i,p in enumerate(products):
            card=panel(area,padx=10,pady=10); card.grid(row=i//cols,column=i%cols,sticky='nsew',padx=5,pady=6)
            label(card,p['category'],8,PURPLE,True,wraplength=wrap).pack(anchor='w'); self.covers.show(card,p,(124,172)).pack(pady=7)
            label(card,p['author'],9,MUTED,wraplength=wrap,justify='left').pack(anchor='w'); label(card,p['title'],11,bold=True,wraplength=wrap,justify='left',height=3,anchor='nw').pack(fill='x'); label(card,rupiah(p['price']),13,PURPLE,True).pack(anchor='w'); label(card,(f"★ {p['rating']:.1f}  ({p['reviews']})" if p['reviews'] else 'Belum ada ulasan')+f"  |  Stok {p['stock']}",9,GOLD,wraplength=wrap).pack(anchor='w',pady=4); label(card,f"{p['sold']} terjual",8,MUTED).pack(anchor='w'); button(card,'Lihat buku',lambda pid=p['id']:self.detail(pid),False).pack(fill='x',pady=(6,0))
    def catalog(self):
        b=self.page(); products=self.db.products(self.query.get(),self.category,self.sort); self.heading(b,'Katalog buku',f'{len(products)} buku ditemukan  •  {self.category}'); row=panel(b,padx=12,pady=10); row.pack(fill='x',pady=(0,10)); label(row,'Kategori',10,bold=True).pack(side='left',padx=4); c=ttk.Combobox(row,values=self.db.categories(),state='readonly',width=23); c.set(self.category); c.pack(side='left',padx=6); label(row,'Urutkan',10,bold=True).pack(side='left',padx=5); s=ttk.Combobox(row,values=['Terbaru','Harga terendah','Harga tertinggi','Rating tertinggi','Terlaris','Judul A–Z'],state='readonly',width=20); s.set(self.sort); s.pack(side='left');
        def apply(): self.category=c.get(); self.sort=s.get(); self.event('Filter katalog',self.category+' / '+self.sort); self.catalog()
        button(row,'Terapkan',apply).pack(side='left',padx=9); button(row,'Reset',lambda:self.select_category('Semua'),False).pack(side='right'); tools=tk.Frame(b,bg=BG); tools.pack(fill='x',pady=(0,8)); label(tools,'Sampul asli • internet saat pertama kali • edisi sampul dapat berbeda',9,MUTED,wraplength=550,justify='left').pack(side='left'); button(tools,'Muat ulang sampul',self.retry_covers,False).pack(side='right'); self.cards(b,products)
    def detail(self,pid):
        p=self.db.product(pid)
        if not p or not p['active']:messagebox.showwarning('Buku','Buku tidak tersedia.'); self.catalog(); return
        self.event('Lihat buku',p['title']); b=self.page(); self.heading(b,'Beranda  ›  Buku  ›  '+p['category']); main=panel(b,padx=22,pady=22); main.pack(fill='x'); self.covers.show(main,p,(220,305)).pack(side='left',anchor='n',padx=(0,22)); info=tk.Frame(main,bg=WHITE); info.pack(side='left',fill='both',expand=True)
        label(info,p['author'],11,MUTED).pack(anchor='w'); label(info,p['title'],23,bold=True,wraplength=650,justify='left').pack(anchor='w',pady=5); label(info,rupiah(p['price']),22,PURPLE,True).pack(anchor='w'); label(info,f"★ {p['rating']:.1f}/5  •  {p['reviews']} ulasan  •  {p['sold']} terjual",10,GOLD,True).pack(anchor='w',pady=7); label(info,'Stok tersedia: '+str(p['stock']),10,GREEN if p['stock'] else RED,True).pack(anchor='w'); label(info,'Deskripsi buku',13,bold=True).pack(anchor='w',pady=(15,4)); label(info,p['description'],11,MUTED,wraplength=max(350,min(640,self.root.winfo_width()-340)),justify='left').pack(anchor='w'); label(info,'ISBN: '+(p['isbn'] or 'Tidak dicantumkan'),10,MUTED).pack(anchor='w',pady=7)
        q=tk.StringVar(value='1'); r=tk.Frame(info,bg=WHITE); r.pack(anchor='w',pady=8); label(r,'Jumlah',10,bold=True).pack(side='left',padx=(0,8)); tk.Spinbox(r,from_=1,to=max(1,p['stock']),textvariable=q,width=5,font=(FONT,11)).pack(side='left',ipady=5); button(r,'+ Keranjang',lambda:self.add_cart(p,q.get()),False,state='normal' if p['stock'] else 'disabled').pack(side='left',padx=6); button(r,'Beli sekarang',lambda:self.add_cart(p,q.get(),True),state='normal' if p['stock'] else 'disabled').pack(side='left')
        self.heading(b,'Rating & ulasan','Ulasan berasal dari pengguna aplikasi.',('Tulis ulasan',lambda:self.review_dialog(pid)))
        reviews=self.db.reviews(pid)
        if not reviews:label(b,'Belum ada ulasan untuk buku ini.',10,MUTED).pack(anchor='w')
        for review in reviews:
            box=panel(b,padx=15,pady=12); box.pack(fill='x',pady=4); label(box,review['user_name']+'   '+'★'*review['rating']+'☆'*(5-review['rating']),11,GOLD,True).pack(anchor='w'); label(box,review['comment'],11,wraplength=900,justify='left').pack(anchor='w',pady=6); label(box,review['created_at'],9,MUTED).pack(anchor='w')
    def dialog(self,title,w=640,h=620):
        win=tk.Toplevel(self.root); win.title(title+' | BukuKita'); win.configure(bg=WHITE); win.transient(self.root); win.geometry(f'{min(w,win.winfo_screenwidth()-50)}x{min(h,win.winfo_screenheight()-90)}'); win.minsize(360,300); win.grab_set(); return win
    def review_dialog(self,pid):
        if not self.require_customer():return
        w=self.dialog('Tulis ulasan',500,420); body=tk.Frame(w,bg=WHITE,padx=22,pady=20); body.pack(fill='both',expand=True); label(body,'Bagaimana pengalaman membaca?',17,bold=True).pack(anchor='w'); current=next((x for x in self.db.reviews(pid) if x['user_id']==self.user['id']),None); rating=tk.IntVar(value=current['rating'] if current else 5); row=tk.Frame(body,bg=WHITE); row.pack(anchor='w',pady=12); stars=[]
        def select(n):
            rating.set(n)
            for i,star in enumerate(stars,1):star.configure(text='★' if i<=n else '☆')
        for i in range(1,6):
            star=tk.Button(row,text='★',font=(FONT,24),fg=GOLD,bg=WHITE,bd=0,cursor='hand2',command=lambda n=i:select(n)); star.pack(side='left'); stars.append(star)
        select(rating.get()); label(body,'Ulasan Anda',10,bold=True).pack(anchor='w'); t=tk.Text(body,height=6,font=(FONT,11),wrap='word',bg=BG,fg=INK,relief='flat'); t.pack(fill='both',expand=True,pady=8)
        if current:t.insert('1.0',current['comment'])
        def save():
            try:self.db.review(self.user,pid,rating.get(),t.get('1.0','end-1c'))
            except ValueError as e:messagebox.showwarning('Ulasan',str(e),parent=w);return
            w.destroy(); self.detail(pid)
        button(body,'Simpan ulasan',save).pack(anchor='e')
    def add_cart(self,p,qty,buy=False):
        if not self.require_customer():return
        try:
            n=int(qty)
            if n<1:raise ValueError('Jumlah minimal satu.')
            old=next((x['qty'] for x in self.db.cart(self.user['id']) if x['product_id']==p['id']),0); self.db.set_cart(self.user,p['id'],old+n)
        except ValueError as e:messagebox.showwarning('Keranjang',str(e));return
        if buy:self.checkout([p['id']],{p['id']:n})
        else:self.cart_page()
    def cart_page(self):
        if not self.require_customer():return
        b=self.page(); rows=self.db.cart(self.user['id']); self.heading(b,'Keranjang belanja','Ubah jumlah, pilih buku yang akan dipesan, lalu checkout.'); picks={}; quantities={}; total=tk.StringVar(); summary=panel(b,LAVENDER,padx=15,pady=12); summary.pack(side='bottom',fill='x',pady=12)
        def recalc():
            val=sum(r['price']*r['qty'] for r in rows if picks[r['product_id']].get()); total.set('Subtotal terpilih: '+rupiah(val))
        for r in rows:
            pid=r['product_id']; p=self.db.product(pid); available=r['active'] and r['qty']<=r['stock']; picks[pid]=tk.BooleanVar(value=bool(available)); quantities[pid]=tk.StringVar(value=str(r['qty'])); card=panel(b,padx=12,pady=10); card.pack(fill='x',pady=5)
            tk.Checkbutton(card,variable=picks[pid],bg=WHITE,activebackground=WHITE,state='normal' if available else 'disabled',command=recalc).pack(side='left'); self.covers.show(card,p,(52,74)).pack(side='left',padx=10); text=tk.Frame(card,bg=WHITE); text.pack(side='left',fill='x',expand=True); label(text,r['title'],11,bold=True,wraplength=330,justify='left').pack(anchor='w'); label(text,rupiah(r['price'])+'  |  Stok '+str(r['stock']),10,PURPLE).pack(anchor='w');
            if not available:label(text,'Jumlah melebihi stok / buku diarsipkan',9,RED).pack(anchor='w')
            tk.Spinbox(card,from_=1,to=max(1,r['stock']),textvariable=quantities[pid],width=5,font=(FONT,10)).pack(side='left'); button(card,'Ubah',lambda x=pid:self.change_cart(x,quantities[x].get()),False).pack(side='left',padx=5); label(card,rupiah(r['price']*r['qty']),11,PURPLE,True,width=13).pack(side='left'); button(card,'Hapus',lambda x=pid:self.change_cart(x,'0'),False,fg=RED,bg=ROSE).pack(side='right')
        if not rows:label(b,'Keranjang masih kosong.',16,MUTED).pack(pady=40); button(b,'Mulai belanja',self.catalog).pack(); return
        label(summary,textvariable=total,size=15,fg=PURPLE,bold=True).pack(side='left'); button(summary,'Checkout',lambda:self.checkout([pid for pid,v in picks.items() if v.get()])).pack(side='right'); button(summary,'Lanjut belanja',self.catalog,False).pack(side='right',padx=6); recalc()
    def change_cart(self,pid,qty):
        try:self.db.set_cart(self.user,pid,int(qty))
        except ValueError as e:messagebox.showwarning('Keranjang',str(e));return
        self.cart_page()
    def checkout(self,ids,quantities=None):
        if not self.require_customer():return
        rows=[dict(r) for r in self.db.cart(self.user['id']) if r['product_id'] in ids]
        if quantities:
            for r in rows: r['qty']=min(r['qty'],quantities.get(r['product_id'],r['qty']))
        if not rows:messagebox.showwarning('Checkout','Pilih buku terlebih dahulu.');return
        if any(not r['active'] or r['qty']>r['stock'] for r in rows):messagebox.showwarning('Checkout','Periksa stok buku.');return
        w=self.dialog('Checkout',680,740); bottom=tk.Frame(w,bg=WHITE,padx=20,pady=12); bottom.pack(side='bottom',fill='x'); scroll=ScrollFrame(w,WHITE); scroll.pack(fill='both',expand=True); b=tk.Frame(scroll.body,bg=WHITE,padx=20,pady=14); b.pack(fill='x'); label(b,'Checkout pesanan',20,bold=True).pack(anchor='w'); label(b,'Simulasi, tidak ada pembayaran sungguhan.',10,MUTED).pack(anchor='w')
        name=tk.StringVar(value=self.user['name']); phone=tk.StringVar(); field(b,'Nama penerima',name); field(b,'Nomor telepon',phone); label(b,'Alamat lengkap / lokasi toko pengambilan',10,bold=True).pack(anchor='w',pady=(8,4)); addr=tk.Text(b,height=3,font=(FONT,10),bg=BG,relief='flat',wrap='word'); addr.pack(fill='x'); delivery=tk.StringVar(value='Kurir'); pay=tk.StringVar(value=PAYMENTS[0]); label(b,'Metode pengiriman',10,bold=True).pack(anchor='w',pady=(8,4)); ttk.Combobox(b,textvariable=delivery,values=['Kurir','Ambil di toko'],state='readonly').pack(fill='x'); label(b,'Metode pembayaran',10,bold=True).pack(anchor='w',pady=(8,4)); ttk.Combobox(b,textvariable=pay,values=PAYMENTS,state='readonly').pack(fill='x'); label(b,'Ringkasan belanja',13,bold=True).pack(anchor='w',pady=(14,6)); subtotal=sum(r['qty']*r['price'] for r in rows)
        for r in rows:label(b,f"{r['title']} × {r['qty']}  |  {rupiah(r['qty']*r['price'])}",10,wraplength=540,justify='left').pack(anchor='w',pady=3)
        total=tk.StringVar(); label(bottom,textvariable=total,size=12,fg=PURPLE,bold=True,justify='left').pack(side='left');
        def calc(*_):
            fee=15000 if delivery.get()=='Kurir' else 0; total.set(f'Subtotal {rupiah(subtotal)}  +  Ongkir {rupiah(fee)}\nTotal {rupiah(subtotal+fee)}')
        delivery.trace_add('write',calc); calc()
        def submit():
            try:oid,amount=self.db.create_order(self.user,name.get(),phone.get(),addr.get('1.0','end-1c').strip(),pay.get(),delivery.get(),[(r['product_id'],r['qty'],r['price']) for r in rows])
            except (ValueError,sqlite3.Error) as e:messagebox.showwarning('Checkout',str(e),parent=w);return
            w.destroy(); messagebox.showinfo('Pesanan berhasil',f'BK-{oid:05d}\n{rupiah(amount)}\nTransaksi simulasi berhasil dicatat.'); self.my_orders()
        button(bottom,'Buat pesanan',submit).pack(side='right'); w.bind('<MouseWheel>',scroll.scroll)
    def table(self,parent,cols,rows,height=10):
        box=panel(parent); box.pack(fill='both',expand=True,pady=6); box.grid_rowconfigure(0,weight=1); box.grid_columnconfigure(0,weight=1); table=ttk.Treeview(box,columns=[c[0] for c in cols],show='headings',height=height,selectmode='browse'); table.grid(row=0,column=0,sticky='nsew'); v=ttk.Scrollbar(box,command=table.yview); v.grid(row=0,column=1,sticky='ns'); h=ttk.Scrollbar(box,orient='horizontal',command=table.xview); h.grid(row=1,column=0,sticky='ew'); table.configure(yscrollcommand=v.set,xscrollcommand=h.set)
        for key,title,width in cols:table.heading(key,text=title); table.column(key,width=width,minwidth=65,anchor='w',stretch=True)
        for ident,vals in rows:table.insert('','end',iid=str(ident),values=vals)
        return table
    def selected(self,table):
        sel=table.selection()
        if not sel:messagebox.showinfo('Pilih data','Pilih satu baris terlebih dahulu.'); return None
        return int(sel[0])
    def order_detail(self,oid):
        r=next((r for r in self.db.orders(None if self.is_admin() else self.user['id']) if r['id']==oid),None)
        if not r:return
        w=self.dialog('Detail pesanan',690,580); scroll=ScrollFrame(w,WHITE); scroll.pack(fill='both',expand=True); b=tk.Frame(scroll.body,bg=WHITE,padx=18,pady=14); b.pack(fill='x'); label(b,f'BK-{oid:05d}  •  {r["status"]}',18,PURPLE,True).pack(anchor='w');
        for k,v in [('Pembeli',r['customer']),('Penerima',r['recipient']),('Telepon',r['phone']),('Alamat',r['address']),('Pengiriman',r['delivery']),('Pembayaran',r['payment']),('Tanggal',r['created_at'])]:label(b,f'{k}: {v or "-"}',10,wraplength=600,justify='left').pack(anchor='w',pady=3)
        self.table(b,[('title','Buku',260),('qty','Qty',65),('price','Harga',100),('sub','Subtotal',110)],[(i['id'],(i['title'],i['qty'],rupiah(i['price']),rupiah(i['qty']*i['price']))) for i in self.db.order_items(oid)],5); label(b,'Ongkir: '+rupiah(r['shipping'] or 0),10,MUTED).pack(anchor='e'); label(b,'Total '+rupiah(r['total']),16,PURPLE,True).pack(anchor='e'); button(b,'Tutup',w.destroy,False).pack(anchor='e',pady=8); w.bind('<MouseWheel>',scroll.scroll)
    def order_table(self,b,rows):
        return self.table(b,[('id','Kode',100),('name','Pembeli',150),('total','Total',115),('status','Status',140),('date','Tanggal',160)],[(r['id'],(f'BK-{r["id"]:05d}',r['customer'],rupiah(r['total']),r['status'],r['created_at'])) for r in rows])
    def my_orders(self):
        if not self.require_customer():return
        b=self.page(); self.event('Riwayat pesanan','Membuka daftar pesanan'); self.heading(b,'Pesanan saya','Pantau status dan detail transaksi.'); t=self.order_table(b,self.db.orders(self.user['id'])); button(b,'Detail pesanan',lambda:self.open_order(t)).pack(anchor='e')
    def open_order(self,t):
        oid=self.selected(t)
        if oid is not None:self.order_detail(oid)
    def auth(self,register=False):
        b=self.page(); box=panel(b,padx=20,pady=20); box.pack(fill='x',padx=25,pady=20); box.grid_columnconfigure(0,weight=1); box.grid_columnconfigure(1,weight=1); left=tk.Frame(box,bg=PERIWINKLE,padx=22,pady=25); left.grid(row=0,column=0,sticky='nsew',padx=(0,12)); label(left,'BUKUKITA',22,PURPLE,True).pack(anchor='w'); label(left,'Buku yang tepat,\ncerita yang baru.',23,DARK,True,justify='left').pack(anchor='w',pady=12); label(left,'Masuk untuk menyimpan keranjang, membeli buku,\ndan membagikan ulasan.',10,MUTED,justify='left',wraplength=340).pack(anchor='w'); row=tk.Frame(left,bg=PERIWINKLE); row.pack(anchor='w',pady=20)
        for p in self.db.products()[:2]:self.covers.show(row,p,(104,144)).pack(side='left',padx=5)
        right=tk.Frame(box,bg=WHITE,padx=20,pady=12); right.grid(row=0,column=1,sticky='nsew'); label(right,'Daftar akun pembeli' if register else 'Masuk ke BukuKita',20,bold=True).pack(anchor='w'); label(right,'Gunakan akun lokal aplikasi.',10,MUTED).pack(anchor='w',pady=4); name=tk.StringVar(); email=tk.StringVar(); pw=tk.StringVar(); confirm=tk.StringVar();
        if register:field(right,'Nama lengkap',name)
        field(right,'Email',email); pass_entry=field(right,'Kata sandi',pw,'•')
        if register:field(right,'Ulangi kata sandi',confirm,'•')
        show=tk.BooleanVar(); tk.Checkbutton(right,text='Tampilkan kata sandi',variable=show,command=lambda:pass_entry.configure(show='' if show.get() else '•'),bg=WHITE,activebackground=WHITE,fg=MUTED).pack(anchor='w',pady=4)
        def submit():
            if register:
                if pw.get()!=confirm.get():messagebox.showwarning('Daftar','Kata sandi tidak sama.');return
                try:self.db.register(name.get(),email.get(),pw.get())
                except (ValueError,sqlite3.IntegrityError) as e:messagebox.showwarning('Daftar','Email sudah digunakan.' if isinstance(e,sqlite3.IntegrityError) else str(e));return
                messagebox.showinfo('Berhasil','Akun dibuat. Silakan masuk.'); self.auth();return
            u=self.db.login(email.get(),pw.get())
            if not u:messagebox.showerror('Masuk','Email atau kata sandi salah.');return
            self.user=u; self.admin() if self.is_admin() else self.home()
        button(right,'Buat akun' if register else 'Masuk',submit).pack(fill='x',pady=10); button(right,'Sudah punya akun? Masuk' if register else 'Belum punya akun? Daftar',lambda:self.auth(not register),False).pack(fill='x')
        if not register:
            label(right,'Akun demo untuk pengujian',9,MUTED,True).pack(anchor='w',pady=(14,3)); label(right,'Admin: admin@bukukita.com / admin123\nPembeli: pembeli@bukukita.com / pembeli123',9,MUTED,justify='left',wraplength=370).pack(anchor='w')
    def logout(self):self.event('Keluar','Sesi berakhir'); self.user=None; self.query.set(''); self.home()
    def close(self):self.covers.close(); self.db.close(); self.root.destroy()
    def admin(self,tab='Ringkasan'):
        if not self.is_admin():messagebox.showwarning('Akses','Halaman ini khusus admin.');return
        self.clear(); shell=tk.Frame(self.root,bg=BG); shell.pack(fill='both',expand=True); side=tk.Frame(shell,bg=DARK,width=205,padx=12,pady=16); side.pack(side='left',fill='y'); side.pack_propagate(False); label(side,'BUKUKITA',18,WHITE,True).pack(anchor='w',padx=8); label(side,'ADMIN STUDIO',9,'#DAC4EF',True).pack(anchor='w',padx=8,pady=(0,20))
        for name in ('Ringkasan','Kelola buku','Transaksi','Rating & ulasan','Data pembeli','Keranjang pembeli','Aktivitas'):
            button(side,name,lambda t=name:self.admin(t),False,bg=PURPLE if tab==name else DARK,fg=WHITE,anchor='w').pack(fill='x',pady=3)
        button(side,'Keluar akun',self.logout,False,bg='#654A81',fg=WHITE).pack(side='bottom',fill='x',pady=5); button(side,'Lihat toko',self.home,False,bg='#654A81',fg=WHITE).pack(side='bottom',fill='x',pady=5)
        host=tk.Frame(shell,bg=BG); host.pack(fill='both',expand=True); top=tk.Frame(host,bg=WHITE,padx=20,pady=14); top.pack(fill='x'); label(top,'Admin  /  '+tab,14,bold=True).pack(side='left'); label(top,self.user['name'],10,PURPLE,True).pack(side='right'); self.page_frame=ScrollFrame(host); self.page_frame.pack(fill='both',expand=True); b=tk.Frame(self.page_frame.body,bg=BG,padx=18,pady=14); b.pack(fill='both',expand=True)
        self.heading(b,tab,{'Ringkasan':'Pantau katalog, stok, penjualan, pembeli, dan ulasan.','Kelola buku':'Tambah, edit, upload sampul, dan hapus buku dari katalog.','Transaksi':'Periksa pesanan dan perbarui status pengiriman.','Rating & ulasan':'Seluruh ulasan yang dikirim pembeli.','Data pembeli':'Daftar akun pembeli lokal.','Keranjang pembeli':'Isi keranjang tersimpan, sebelum checkout.','Aktivitas':'Riwayat tindakan dalam aplikasi, maksimal 2.000 entri terbaru.'}[tab])
        if tab=='Ringkasan':self.admin_summary(b)
        elif tab=='Kelola buku':self.admin_books(b)
        elif tab=='Transaksi':self.admin_orders(b)
        elif tab=='Rating & ulasan':self.admin_reviews(b)
        elif tab=='Data pembeli':self.admin_customers(b)
        elif tab=='Keranjang pembeli':self.admin_carts(b)
        else:self.admin_activity(b)
    def admin_summary(self,b):
        products=self.db.products(); orders=self.db.orders(); customers=self.db.customers(); reviews=self.db.reviews(); completed=sum(r['total'] for r in orders if r['status']=='Selesai'); pending=sum(r['status'] not in ('Selesai','Dibatalkan') for r in orders)
        grid=tk.Frame(b,bg=BG); grid.pack(fill='x')
        for i,(title,num,sub,col) in enumerate([('BUKU AKTIF',len(products),'Katalog tersedia',PERIWINKLE),('PESANAN',len(orders),f'{pending} belum selesai',LAVENDER),('PEMBELI',len(customers),'Akun terdaftar',LILAC),('NILAI PESANAN SELESAI',rupiah(completed),'Termasuk ongkir simulasi',ROSE),('ULASAN',len(reviews),'Rating pelanggan',LAVENDER),('STOK MENIPIS',sum(p['stock']<=5 for p in products),'Stok ≤ 5',ROSE)]):
            grid.grid_columnconfigure(i%3,weight=1,uniform='metric'); c=panel(grid,col,padx=13,pady=13); c.grid(row=i//3,column=i%3,sticky='nsew',padx=4,pady=4); label(c,title,9,DARK,True,wraplength=165).pack(anchor='w'); label(c,str(num),21,PURPLE,True,wraplength=195).pack(anchor='w',pady=5); label(c,sub,9,MUTED,wraplength=160).pack(anchor='w')
        self.heading(b,'Status transaksi','Jumlah pesanan per tahap.'); chart=panel(b,padx=14,pady=12); chart.pack(fill='x')
        for state in STATES:
            count=sum(r['status']==state for r in orders); row=tk.Frame(chart,bg=WHITE); row.pack(fill='x',pady=5); label(row,state,10,width=16,anchor='w').pack(side='left'); label(row,str(count),10,PURPLE,True,width=6).pack(side='right'); bar=ttk.Progressbar(row,maximum=max(len(orders),1),value=count); bar.pack(side='left',fill='x',expand=True)
        self.heading(b,'Pesanan terbaru',action=('Semua transaksi',lambda:self.admin('Transaksi'))); self.order_table(b,orders[:5])
    def admin_books(self,b):
        toolbar=tk.Frame(b,bg=BG); toolbar.pack(fill='x'); search=tk.StringVar(); entry(toolbar,search).pack(side='left',fill='x',expand=True,ipady=7); active=tk.BooleanVar(value=False); tk.Checkbutton(toolbar,text='Tampilkan arsip',variable=active,bg=BG,activebackground=BG).pack(side='left',padx=5); button(toolbar,'+ Tambah buku',lambda:self.book_form()).pack(side='right')
        columns=[('title','Judul buku',235),('author','Penulis',130),('cat','Kategori',130),('price','Harga',100),('stock','Stok',70),('state','Status',90)]; t=self.table(b,columns,[],12)
        def refresh(*_):
            t.delete(*t.get_children())
            for p in self.db.products(search.get(),include_inactive=active.get()):t.insert('','end',iid=str(p['id']),values=(p['title'],p['author'],p['category'],rupiah(p['price']),p['stock'],'Aktif' if p['active'] else 'Arsip'))
        search.trace_add('write',refresh); active.trace_add('write',refresh); refresh(); row=tk.Frame(b,bg=BG); row.pack(fill='x',pady=8)
        def edit():
            pid=self.selected(t)
            if pid is not None:self.book_form(pid)
        def archive():
            pid=self.selected(t)
            if pid is None:return
            p=self.db.product(pid); target=0 if p['active'] else 1
            if messagebox.askyesno('Konfirmasi',('Hapus dari katalog: ' if not target else 'Pulihkan buku: ')+p['title']+'? Riwayat transaksi tetap tersimpan.'):
                self.db.archive(self.user,pid,target); refresh()
        button(row,'Edit buku',edit).pack(side='left'); button(row,'Hapus / pulihkan',archive,False,fg=RED,bg=ROSE).pack(side='left',padx=6); t.bind('<Double-1>',lambda _:edit())
        label(b,'Hapus menggunakan arsip, sehingga riwayat pembelian dan ulasan tidak hilang.',9,MUTED,wraplength=700,justify='left').pack(anchor='w')
    def book_form(self,pid=None):
        if not self.is_admin():return
        p=self.db.product(pid) if pid else None; w=self.dialog('Edit buku' if p else 'Tambah buku',850,720); footer=tk.Frame(w,bg=WHITE,padx=20,pady=10); footer.pack(side='bottom',fill='x'); scroll=ScrollFrame(w,WHITE); scroll.pack(fill='both',expand=True); b=tk.Frame(scroll.body,bg=WHITE,padx=18,pady=15); b.pack(fill='x'); label(b,'Informasi buku',19,bold=True).pack(anchor='w',pady=(0,10)); grid=tk.Frame(b,bg=WHITE); grid.pack(fill='x'); grid.grid_columnconfigure(0,weight=3); grid.grid_columnconfigure(1,weight=2); left=tk.Frame(grid,bg=WHITE); left.grid(row=0,column=0,sticky='nsew',padx=(0,14)); right=tk.Frame(grid,bg=WHITE); right.grid(row=0,column=1,sticky='nsew'); values={}
        for key,title in [('title','Judul buku *'),('author','Penulis *'),('category','Kategori *'),('price','Harga (rupiah) *'),('isbn','ISBN (opsional)'),('stock','Stok *')]:
            values[key]=tk.StringVar(value=str(p[key] or '') if p else ('0' if key=='stock' else '')); field(left,title,values[key])
            if key=='stock' and p and p[key]==0: values[key].set('0')
        label(left,'Deskripsi *',10,bold=True).pack(anchor='w',pady=(10,4)); desc=tk.Text(left,height=5,bg=BG,font=(FONT,10),relief='flat',wrap='word'); desc.pack(fill='x');
        if p:desc.insert('1.0',p['description'] or '')
        label(right,'Foto sampul asli',13,bold=True).pack(anchor='w'); label(right,'JPG / PNG / WEBP • maks. 15 MB',9,MUTED,wraplength=230).pack(anchor='w',pady=4); preview=tk.Frame(right,bg=WHITE,width=205,height=278,highlightthickness=1,highlightbackground=LINE); preview.pack(pady=8); preview.pack_propagate(False); photo=[None]
        if p:self.covers.show(preview,p,(190,260)).pack(expand=True)
        else:label(preview,'Belum ada foto',10,MUTED).pack(expand=True)
        def upload():
            path=filedialog.askopenfilename(parent=w,filetypes=[('Gambar','*.jpg *.jpeg *.png *.webp *.bmp')]);
            if not path:return
            try:data=CoverService.upload(path); im=self.covers.image(data,(190,260))
            except Exception as e:messagebox.showwarning('Foto',str(e),parent=w);return
            photo[0]=data
            for child in preview.winfo_children():child.destroy()
            lab=label(preview,image=im); lab.image=im; lab.pack(expand=True)
        button(right,'Upload foto',upload).pack(fill='x',pady=5); label(right,'Foto upload disimpan di database. Jika tidak ada foto, sistem mencoba mengambil sampul dari ISBN.',9,MUTED,wraplength=225,justify='left').pack(anchor='w',pady=6)
        def save():
            try:
                data=tuple(values[key].get().strip() for key in ('title','author','category'))+(int(values['price'].get()),desc.get('1.0','end-1c').strip(),values['isbn'].get().strip(),int(values['stock'].get()))
                self.db.save_product(self.user,data,photo[0],pid)
            except (ValueError,sqlite3.Error) as e:messagebox.showwarning('Periksa data',str(e),parent=w);return
            w.destroy(); self.admin('Kelola buku')
        button(footer,'Simpan buku',save).pack(side='right'); button(footer,'Batal',w.destroy,False).pack(side='right',padx=6); w.bind('<MouseWheel>',scroll.scroll)
    def admin_orders(self,b):
        f=tk.Frame(b,bg=BG); f.pack(fill='x'); state=tk.StringVar(value='Semua status'); ttk.Combobox(f,textvariable=state,values=('Semua status',)+STATES,state='readonly',width=24).pack(side='left'); t=self.order_table(b,self.db.orders());
        def refresh(*_):
            t.delete(*t.get_children())
            for r in self.db.orders():
                if state.get()=='Semua status' or state.get()==r['status']:t.insert('','end',iid=str(r['id']),values=(f'BK-{r["id"]:05d}',r['customer'],rupiah(r['total']),r['status'],r['created_at']))
        state.trace_add('write',refresh); row=tk.Frame(b,bg=BG); row.pack(fill='x',pady=6); button(row,'Detail pesanan',lambda:self.open_order(t),False).pack(side='left'); new=tk.StringVar(value=STATES[1]); ttk.Combobox(row,textvariable=new,values=STATES[1:],state='readonly',width=20).pack(side='left',padx=6)
        def update():
            oid=self.selected(t)
            if oid is None:return
            if not messagebox.askyesno('Status','Ubah status pesanan menjadi '+new.get()+'?'):return
            try:self.db.update_status(self.user,oid,new.get())
            except ValueError as e:messagebox.showwarning('Status',str(e));return
            refresh()
        button(row,'Ubah status',update).pack(side='left'); button(row,'Ekspor CSV',self.export_orders,False).pack(side='right'); t.bind('<Double-1>',lambda _:self.open_order(t))
    def export_orders(self):
        if not self.is_admin():return
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='laporan_bukukita.csv')
        if not path:return
        try:
            rows=self.db.orders(); keys=['id','customer','recipient','phone','address','delivery','payment','shipping','total','status','created_at']
            with open(path,'w',encoding='utf-8-sig',newline='') as f:
                writer=csv.writer(f); writer.writerow(keys); writer.writerows([r[k] for k in keys] for r in rows)
            messagebox.showinfo('Ekspor','CSV berhasil disimpan.')
        except OSError as e:messagebox.showwarning('Ekspor',str(e))
    def admin_reviews(self,b):
        rows=self.db.reviews(); t=self.table(b,[('book','Buku',180),('name','Pembeli',120),('rating','Bintang',80),('comment','Ulasan',250),('date','Tanggal',150)],[(r['id'],(r['title'],r['user_name'],'★'*r['rating'],r['comment'],r['created_at'])) for r in rows],12)
        def detail():
            rid=self.selected(t)
            if rid is not None:
                r=next(r for r in rows if r['id']==rid); messagebox.showinfo('Ulasan lengkap',f"{r['title']}\n{r['user_name']} • {r['rating']}/5\n\n{r['comment']}\n\n{r['created_at']}")
        button(b,'Baca ulasan lengkap',detail).pack(anchor='e'); t.bind('<Double-1>',lambda _:detail())
    def admin_customers(self,b):
        rows=self.db.customers(); self.table(b,[('id','ID',65),('name','Nama',180),('email','Email',220),('orders','Pesanan',95),('cart','Isi keranjang',100)],[(r['id'],(r['id'],r['name'],r['email'],len(self.db.orders(r['id'])),sum(c['qty'] for c in self.db.cart(r['id'])))) for r in rows],12)
    def admin_carts(self,b):
        rows=[]; i=0
        for u in self.db.customers():
            for r in self.db.cart(u['id']):i+=1; rows.append((i,(u['name'],r['title'],r['qty'],rupiah(r['qty']*r['price']),'Aktif' if r['active'] else 'Arsip')))
        self.table(b,[('buyer','Pembeli',140),('book','Buku',220),('qty','Jumlah',75),('sub','Subtotal',115),('state','Status',90)],rows,12); label(b,'Keranjang bukan transaksi dan belum mengurangi stok.',10,MUTED).pack(anchor='w')
    def admin_activity(self,b):
        rows=self.db.activities(); self.table(b,[('date','Waktu',145),('name','Pengguna',130),('role','Peran',85),('action','Aktivitas',120),('detail','Detail',250)],[(r['id'],(r['created_at'],r['name'],r['role'],r['action'],r['detail'])) for r in rows],15)

if __name__=='__main__':
    root=tk.Tk()
    app=BookStore(root)
    root.mainloop()
