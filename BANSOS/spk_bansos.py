"""SPK Penerima Bantuan Sosial - TOPSIS
Aplikasi desktop Tkinter + SQLite. Login demo: Aura Aulia Efika / Aura12345
"""
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import math

# ----------------------------- Konfigurasi -----------------------------
USERNAME = "Aura Aulia Efika"
PASSWORD = "Aura12345"
DB_NAME = "bansos.db"
BG = "#f7f3f8"
WHITE = "#ffffff"
PINK = "#d9578d"
DARK = "#55334b"
MUTED = "#8d7b89"
PALE = "#fce8f1"
PURPLE = "#8e6aa8"
GREEN = "#269b78"
RED = "#c6536f"


class Database:
    def __init__(self):
        self.conn = sqlite3.connect(DB_NAME)
        self.conn.execute("""CREATE TABLE IF NOT EXISTS penerima (
            id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT, umur INTEGER,
            pekerjaan TEXT, pendapatan INTEGER, status TEXT, rumah TEXT,
            pendidikan TEXT, disabilitas TEXT, aset TEXT, tanggungan INTEGER)""")
        self.conn.commit()

    def tampil(self):
        return self.conn.execute("SELECT * FROM penerima ORDER BY id DESC").fetchall()

    def tambah(self, data):
        self.conn.execute("""INSERT INTO penerima
            (nama,umur,pekerjaan,pendapatan,status,rumah,pendidikan,disabilitas,aset,tanggungan)
            VALUES (?,?,?,?,?,?,?,?,?,?)""", data)
        self.conn.commit()

    def edit(self, data, ident):
        self.conn.execute("""UPDATE penerima SET nama=?,umur=?,pekerjaan=?,pendapatan=?,
            status=?,rumah=?,pendidikan=?,disabilitas=?,aset=?,tanggungan=? WHERE id=?""", data + (ident,))
        self.conn.commit()

    def hapus(self, ident):
        self.conn.execute("DELETE FROM penerima WHERE id=?", (ident,))
        self.conn.commit()

    def tutup(self):
        self.conn.close()


class PenerimaBansos:
    """Konversi data kategori menjadi skor sesuai aturan pada program awal."""
    @staticmethod
    def nilai(data):
        nama, umur, pekerjaan, pendapatan, status, rumah, pendidikan, disabilitas, aset, tanggungan = data
        umur, pendapatan, tanggungan = int(umur), int(pendapatan), int(tanggungan)
        c1 = 5 if umur >= 60 else 4 if umur <= 5 else 3 if umur <= 17 else 2
        c2 = {"Tidak bekerja": 5, "Buruh harian": 4, "Pekerja informal": 3,
              "Karyawan tetap": 2, "PNS": 1}[pekerjaan]
        c3 = 5 if pendapatan <= 500000 else 4 if pendapatan <= 1000000 else 3 if pendapatan <= 2000000 else 2 if pendapatan <= 3000000 else 1
        c4 = {"Belum kawin": 2, "Kawin": 3, "Cerai hidup": 5, "Cerai mati": 5}[status]
        c5 = {"Tidak layak": 5, "Kurang layak": 4, "Sederhana": 3, "Layak": 2, "Sangat layak": 1}[rumah]
        c6 = {"Tidak sekolah": 5, "SD": 4, "SMP": 3, "SMA/SMK": 2, "Perguruan tinggi": 1}[pendidikan]
        c7 = 5 if disabilitas == "Ya" else 1
        c8 = {"Tidak memiliki aset": 5, "Aset sangat terbatas": 4, "Sepeda motor": 3,
              "Kendaraan dan aset lain": 2, "Mobil atau tanah lebih": 1}[aset]
        c9 = 1 if tanggungan == 0 else 2 if tanggungan == 1 else 3 if tanggungan <= 3 else 4 if tanggungan <= 5 else 5
        return [c1, c2, c3, c4, c5, c6, c7, c8, c9]


class TOPSIS:
    def __init__(self):
        self.bobot = [0.10, 0.10, 0.20, 0.05, 0.15, 0.05, 0.15, 0.10, 0.10]

    def proses(self, data):
        if not data:
            return []
        matriks = [PenerimaBansos.nilai(row[1:]) for row in data]
        n, m = len(matriks), len(self.bobot)
        pembagi = [math.sqrt(sum(matriks[i][j] ** 2 for i in range(n))) for j in range(m)]
        normal = [[matriks[i][j] / pembagi[j] if pembagi[j] else 0 for j in range(m)] for i in range(n)]
        terbobot = [[normal[i][j] * self.bobot[j] for j in range(m)] for i in range(n)]
        ideal_pos = [max(row[j] for row in terbobot) for j in range(m)]
        ideal_neg = [min(row[j] for row in terbobot) for j in range(m)]
        hasil = []
        for i, row in enumerate(terbobot):
            dpos = math.sqrt(sum((row[j] - ideal_pos[j]) ** 2 for j in range(m)))
            dneg = math.sqrt(sum((row[j] - ideal_neg[j]) ** 2 for j in range(m)))
            total = dpos + dneg
            hasil.append({"id": data[i][0], "nama": data[i][1], "d_plus": dpos,
                          "d_minus": dneg, "ci": dneg / total if total else 0})
        return sorted(hasil, key=lambda x: x["ci"], reverse=True)


class Collapsible(tk.Frame):
    """Panel yang isi/konten-nya dapat diminimalkan dan dimaksimalkan."""
    def __init__(self, parent, title, **kwargs):
        super().__init__(parent, bg=WHITE, highlightbackground="#eadde6", highlightthickness=1, **kwargs)
        self.expanded = True
        bar = tk.Frame(self, bg=WHITE)
        bar.pack(fill="x", padx=14, pady=(9, 5))
        tk.Label(bar, text=title, bg=WHITE, fg=DARK, font=("Segoe UI", 11, "bold")).pack(side="left")
        self.toggle = tk.Button(bar, text="−", command=self.toggle_panel, bg=PALE, fg=PINK,
                                relief="flat", font=("Segoe UI", 12, "bold"), width=3, cursor="hand2")
        self.toggle.pack(side="right")
        self.body = tk.Frame(self, bg=WHITE)
        self.body.pack(fill="both", expand=True, padx=14, pady=(2, 14))

    def toggle_panel(self):
        if self.expanded:
            self.body.pack_forget(); self.toggle.config(text="+")
        else:
            self.body.pack(fill="both", expand=True, padx=14, pady=(2, 14)); self.toggle.config(text="−")
        self.expanded = not self.expanded


class AplikasiBansos:
    def __init__(self, root):
        self.root = root
        self.root.title("SPK Bansos • TOPSIS")
        self.root.geometry("1320x820")
        self.root.minsize(1000, 680)
        self.root.configure(bg=BG)
        self.db, self.topsis = Database(), TOPSIS()
        self.selected_id = None
        self.hasil = []
        self.current_page = "Dashboard"
        self.style_ttk()
        self.show_login()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def style_ttk(self):
        style = ttk.Style()
        try: style.theme_use("clam")
        except tk.TclError: pass
        style.configure("Treeview", background=WHITE, foreground=DARK, rowheight=30,
                        fieldbackground=WHITE, font=("Segoe UI", 9), borderwidth=0)
        style.configure("Treeview.Heading", background="#f5eaf1", foreground=DARK,
                        font=("Segoe UI", 9, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", "#f6d7e6")], foreground=[("selected", DARK)])
        style.configure("TCombobox", padding=6)

    def show_login(self):
        self.login_frame = tk.Frame(self.root, bg=BG)
        self.login_frame.pack(fill="both", expand=True)
        card = tk.Frame(self.login_frame, bg=WHITE, padx=42, pady=38, highlightbackground="#eadde6", highlightthickness=1)
        card.place(relx=.5, rely=.5, anchor="center", width=440, height=540)
        tk.Label(card, text="✿", font=("Segoe UI", 38), fg=PINK, bg=WHITE).pack(pady=(0, 4))
        tk.Label(card, text="Selamat Datang", font=("Segoe UI", 23, "bold"), fg=DARK, bg=WHITE).pack()
        tk.Label(card, text="SISTEM PENDUKUNG KEPUTUSAN BANSOS", font=("Segoe UI", 8, "bold"), fg=MUTED, bg=WHITE).pack(pady=(5, 28))
        tk.Label(card, text="Username", bg=WHITE, fg=DARK, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.user_entry = tk.Entry(card, font=("Segoe UI", 11), relief="solid", bd=1)
        self.user_entry.pack(fill="x", ipady=10, pady=(7, 18)); self.user_entry.insert(0, USERNAME)
        tk.Label(card, text="Password", bg=WHITE, fg=DARK, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        pwrow = tk.Frame(card, bg=WHITE); pwrow.pack(fill="x", pady=(7, 8))
        self.pass_entry = tk.Entry(pwrow, font=("Segoe UI", 11), relief="solid", bd=1, show="•")
        self.pass_entry.pack(side="left", fill="x", expand=True, ipady=10)
        self.show_pw = tk.BooleanVar(value=False)
        tk.Checkbutton(card, text="Tampilkan password", variable=self.show_pw, command=self.toggle_password,
                       bg=WHITE, fg=MUTED, activebackground=WHITE, font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 20))
        self.pass_entry.bind("<Return>", lambda e: self.login())
        tk.Button(card, text="MASUK KE DASHBOARD", command=self.login, bg=PINK, fg=WHITE,
                  activebackground="#c94b80", activeforeground=WHITE, relief="flat",
                  font=("Segoe UI", 10, "bold"), cursor="hand2", pady=12).pack(fill="x")
        tk.Label(card, text="Akses aplikasi pengelolaan penerima bantuan sosial", bg=WHITE,
                 fg=MUTED, font=("Segoe UI", 8)).pack(side="bottom", pady=(22, 0))
        self.user_entry.focus_set()

    def toggle_password(self):
        self.pass_entry.config(show="" if self.show_pw.get() else "•")

    def login(self):
        if self.user_entry.get().strip() == USERNAME and self.pass_entry.get() == PASSWORD:
            self.login_frame.destroy(); self.build_app()
        else:
            messagebox.showerror("Login gagal", "Username atau password tidak sesuai.")
            self.pass_entry.delete(0, tk.END); self.pass_entry.focus_set()

    def build_app(self):
        shell = tk.Frame(self.root, bg=BG); shell.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(shell, bg="#4e3047", width=225); self.sidebar.pack(side="left", fill="y"); self.sidebar.pack_propagate(False)
        brand = tk.Frame(self.sidebar, bg="#4e3047"); brand.pack(fill="x", padx=20, pady=(25, 30))
        tk.Label(brand, text="✿  AURA BANSOS", bg="#4e3047", fg=WHITE, font=("Segoe UI", 15, "bold")).pack(anchor="w")
        tk.Label(brand, text="DECISION SUPPORT SYSTEM", bg="#4e3047", fg="#d9b8cc", font=("Segoe UI", 7, "bold")).pack(anchor="w", pady=(5, 0))
        tk.Label(self.sidebar, text="MENU UTAMA", bg="#4e3047", fg="#c9aebe", font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=20, pady=(0, 8))
        self.nav_buttons = {}
        for name, icon in [("Dashboard", "⌂"), ("Data Penerima", "▤"), ("Hasil TOPSIS", "▥")]:
            b = tk.Button(self.sidebar, text=f"  {icon}   {name}", anchor="w", command=lambda n=name: self.show_page(n),
                          bg="#4e3047", fg="#f4eaf0", activebackground="#754b68", activeforeground=WHITE,
                          relief="flat", bd=0, padx=18, pady=13, font=("Segoe UI", 10), cursor="hand2")
            b.pack(fill="x", padx=10, pady=2); self.nav_buttons[name] = b
        bottom = tk.Frame(self.sidebar, bg="#4e3047"); bottom.pack(side="bottom", fill="x", padx=18, pady=20)
        tk.Label(bottom, text="LOGIN SEBAGAI", bg="#4e3047", fg="#c9aebe", font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(bottom, text=USERNAME, bg="#4e3047", fg=WHITE, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(4, 12))
        tk.Button(bottom, text="↪  Keluar", command=self.logout, bg="#70465f", fg=WHITE, relief="flat",
                  font=("Segoe UI", 9, "bold"), pady=9, cursor="hand2").pack(fill="x")
        self.main = tk.Frame(shell, bg=BG); self.main.pack(side="left", fill="both", expand=True)
        self.topbar = tk.Frame(self.main, bg=WHITE, height=68); self.topbar.pack(fill="x"); self.topbar.pack_propagate(False)
        tk.Label(self.topbar, text="Sistem Pendukung Keputusan", bg=WHITE, fg=DARK,
                 font=("Segoe UI", 15, "bold")).pack(side="left", padx=25)
        tk.Label(self.topbar, text="METODE TOPSIS  •  ADMIN", bg=WHITE, fg=PINK,
                 font=("Segoe UI", 8, "bold")).pack(side="right", padx=25)
        self.content = tk.Frame(self.main, bg=BG); self.content.pack(fill="both", expand=True, padx=22, pady=20)
        self.show_page("Dashboard")

    def logout(self):
        if messagebox.askyesno("Konfirmasi", "Apakah kamu yakin ingin keluar?"):
            for child in self.root.winfo_children(): child.destroy()
            self.show_login()

    def show_page(self, name):
        self.current_page = name
        for n, b in self.nav_buttons.items(): b.config(bg="#754b68" if n == name else "#4e3047")
        for w in self.content.winfo_children(): w.destroy()
        if name == "Dashboard": self.page_dashboard()
        elif name == "Data Penerima": self.page_data()
        else: self.page_ranking()

    def heading(self, title, subtitle):
        tk.Label(self.content, text=title, bg=BG, fg=DARK, font=("Segoe UI", 21, "bold")).pack(anchor="w")
        tk.Label(self.content, text=subtitle, bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", pady=(3, 17))

    def card(self, parent, title, value, note, accent=PINK):
        box = tk.Frame(parent, bg=WHITE, padx=18, pady=15, highlightbackground="#eadde6", highlightthickness=1)
        tk.Label(box, text=title.upper(), bg=WHITE, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(box, text=value, bg=WHITE, fg=accent, font=("Segoe UI", 23, "bold")).pack(anchor="w", pady=(7, 0))
        tk.Label(box, text=note, bg=WHITE, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(2, 0))
        return box

    def page_dashboard(self):
        self.heading("Dashboard", "Ringkasan data calon penerima bantuan sosial")
        data = self.db.tampil(); hasil = self.topsis.proses(data)
        stats = tk.Frame(self.content, bg=BG); stats.pack(fill="x", pady=(0, 15))
        vals = [("Total Penerima", str(len(data)), "Data tersimpan", PINK),
                ("Sudah Dirangking", str(len(hasil)), "Hasil perhitungan TOPSIS", PURPLE),
                ("Prioritas Utama", hasil[0]["nama"] if hasil else "—", "Nilai preferensi tertinggi", GREEN)]
        for i, (t, v, n, c) in enumerate(vals):
            card = self.card(stats, t, v, n, c); card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            stats.grid_columnconfigure(i, weight=1)
        lower = tk.Frame(self.content, bg=BG); lower.pack(fill="both", expand=True)
        chart_panel = Collapsible(lower, "Grafik Nilai Preferensi TOPSIS"); chart_panel.pack(side="left", fill="both", expand=True, padx=(0, 10))
        self.draw_chart(chart_panel.body, hasil[:8])
        info = Collapsible(lower, "Informasi Sistem", width=260); info.pack(side="left", fill="y")
        tk.Label(info.body, text="Alur penggunaan", bg=WHITE, fg=DARK, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(2, 8))
        for line in ["01  Masukkan data calon penerima", "02  Simpan atau perbarui data", "03  Jalankan perhitungan TOPSIS", "04  Tinjau hasil perangkingan"]:
            tk.Label(info.body, text=line, bg=WHITE, fg=MUTED, font=("Segoe UI", 9), wraplength=220, justify="left").pack(anchor="w", pady=7)
        tk.Label(info.body, text="Catatan", bg=WHITE, fg=PINK, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(15, 4))
        tk.Label(info.body, text="Hasil TOPSIS merupakan pendukung keputusan. Penetapan penerima tetap perlu verifikasi sesuai kebijakan yang berlaku.",
                 bg=WHITE, fg=MUTED, font=("Segoe UI", 8), wraplength=220, justify="left").pack(anchor="w")

    def draw_chart(self, parent, hasil):
        if not hasil:
            tk.Label(parent, text="Belum ada hasil. Tambahkan data lalu klik Proses TOPSIS.", bg=WHITE, fg=MUTED,
                     font=("Segoe UI", 10)).pack(expand=True, pady=45); return
        canvas = tk.Canvas(parent, bg=WHITE, height=310, highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        def render(event=None):
            canvas.delete("all"); w = max(canvas.winfo_width(), 400); h = max(canvas.winfo_height(), 280)
            left, right, top, bottom = 42, 20, 20, 48
            chart_h = h - top - bottom; chart_w = w - left - right
            canvas.create_line(left, top, left, h-bottom, fill="#d9cbd4")
            canvas.create_line(left, h-bottom, w-right, h-bottom, fill="#d9cbd4")
            for tick in range(5):
                y = top + chart_h * tick / 4
                canvas.create_line(left, y, w-right, y, fill="#f0e8ed", dash=(2, 3))
                canvas.create_text(left-9, y, text=f"{1-tick/4:.2f}", fill=MUTED, anchor="e", font=("Segoe UI", 8))
            gap = chart_w / len(hasil); bw = min(48, gap * .55)
            for i, row in enumerate(hasil):
                x = left + gap * (i + .5); bh = chart_h * row["ci"]
                canvas.create_rectangle(x-bw/2, h-bottom-bh, x+bw/2, h-bottom, fill=PINK if i == 0 else "#b98aa7", outline="")
                canvas.create_text(x, h-bottom-bh-10, text=f"{row['ci']:.3f}", fill=DARK, font=("Segoe UI", 8, "bold"))
                label = row["nama"] if len(row["nama"]) <= 11 else row["nama"][:10] + "…"
                canvas.create_text(x, h-bottom+15, text=label, fill=MUTED, font=("Segoe UI", 8), angle=0)
        canvas.bind("<Configure>", render); render()

    def page_data(self):
        self.heading("Data Penerima", "Kelola identitas dan kondisi calon penerima bantuan")
        form_panel = Collapsible(self.content, "Formulir Calon Penerima"); form_panel.pack(fill="x", pady=(0, 12))
        self.entries = {}
        fields = [("Nama", None), ("Umur", None), ("Pekerjaan", ["Tidak bekerja", "Buruh harian", "Pekerja informal", "Karyawan tetap", "PNS"]),
                  ("Pendapatan", None), ("Status", ["Belum kawin", "Kawin", "Cerai hidup", "Cerai mati"]),
                  ("Rumah", ["Tidak layak", "Kurang layak", "Sederhana", "Layak", "Sangat layak"]),
                  ("Pendidikan", ["Tidak sekolah", "SD", "SMP", "SMA/SMK", "Perguruan tinggi"]),
                  ("Disabilitas", ["Ya", "Tidak"]), ("Aset", ["Tidak memiliki aset", "Aset sangat terbatas", "Sepeda motor", "Kendaraan dan aset lain", "Mobil atau tanah lebih"]), ("Tanggungan", None)]
        for i, (name, options) in enumerate(fields):
            cell = tk.Frame(form_panel.body, bg=WHITE); cell.grid(row=i//5, column=i%5, sticky="ew", padx=6, pady=5)
            tk.Label(cell, text=name, bg=WHITE, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 4))
            if options:
                widget = ttk.Combobox(cell, values=options, state="readonly", font=("Segoe UI", 9)); widget.current(0)
            else: widget = tk.Entry(cell, font=("Segoe UI", 9), relief="solid", bd=1)
            widget.pack(fill="x", ipady=5); self.entries[name] = widget
            form_panel.body.grid_columnconfigure(i%5, weight=1)
        actions = tk.Frame(form_panel.body, bg=WHITE); actions.grid(row=2, column=0, columnspan=5, sticky="w", pady=(8, 0))
        self.action_button(actions, "＋ Tambah", self.tambah)
        self.action_button(actions, "✎ Simpan Edit", self.edit, "#8e6aa8")
        self.action_button(actions, "Hapus", self.hapus, RED)
        self.action_button(actions, "Reset", self.reset, "#817783")
        self.action_button(actions, "▶ Proses TOPSIS", self.hitung, GREEN)
        table_panel = Collapsible(self.content, "Daftar Data Calon Penerima"); table_panel.pack(fill="both", expand=True)
        cols = ("ID", "Nama", "Umur", "Pekerjaan", "Pendapatan", "Status", "Rumah", "Pendidikan", "Disabilitas", "Aset", "Tanggungan")
        wrap = tk.Frame(table_panel.body, bg=WHITE); wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", height=9)
        for col in cols:
            self.tree.heading(col, text=col); self.tree.column(col, width=105, minwidth=75, anchor="center")
        self.tree.column("ID", width=45); self.tree.column("Nama", width=150)
        sy = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview); sx = ttk.Scrollbar(wrap, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.tree.grid(row=0, column=0, sticky="nsew"); sy.grid(row=0, column=1, sticky="ns"); sx.grid(row=1, column=0, sticky="ew")
        wrap.grid_rowconfigure(0, weight=1); wrap.grid_columnconfigure(0, weight=1)
        self.tree.bind("<<TreeviewSelect>>", self.pilih_data)
        self.tampilkan_data()

    def action_button(self, parent, text, command, color=PINK):
        tk.Button(parent, text=text, command=command, bg=color, fg=WHITE, activebackground=color,
                  activeforeground=WHITE, relief="flat", padx=14, pady=8, font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side="left", padx=(0, 7))

    def ambil_form(self):
        names = ["Nama", "Umur", "Pekerjaan", "Pendapatan", "Status", "Rumah", "Pendidikan", "Disabilitas", "Aset", "Tanggungan"]
        data = [self.entries[n].get().strip() for n in names]
        if any(not x for x in data): raise ValueError("Semua kolom wajib diisi.")
        try: data[1], data[3], data[9] = int(data[1]), int(data[3]), int(data[9])
        except ValueError: raise ValueError("Umur, pendapatan, dan tanggungan harus berupa angka bulat.")
        if not 0 <= data[1] <= 120 or data[3] < 0 or data[9] < 0:
            raise ValueError("Umur harus 0–120, pendapatan dan tanggungan tidak boleh negatif.")
        return tuple(data)

    def tambah(self):
        try:
            self.db.tambah(self.ambil_form()); self.tampilkan_data(); self.reset()
            messagebox.showinfo("Berhasil", "Data penerima berhasil ditambahkan.")
        except ValueError as e: messagebox.showerror("Validasi", str(e))

    def pilih_data(self, event=None):
        selected = self.tree.selection()
        if not selected: return
        values = self.tree.item(selected[0], "values"); self.selected_id = int(values[0])
        for i, name in enumerate(["Nama", "Umur", "Pekerjaan", "Pendapatan", "Status", "Rumah", "Pendidikan", "Disabilitas", "Aset", "Tanggungan"]):
            widget = self.entries[name]
            if isinstance(widget, ttk.Combobox): widget.set(values[i+1])
            else: widget.delete(0, tk.END); widget.insert(0, values[i+1])

    def edit(self):
        if self.selected_id is None: messagebox.showwarning("Pilih data", "Pilih baris data yang ingin diedit terlebih dahulu."); return
        try:
            self.db.edit(self.ambil_form(), self.selected_id); self.tampilkan_data(); self.reset()
            messagebox.showinfo("Berhasil", "Data berhasil diperbarui.")
        except ValueError as e: messagebox.showerror("Validasi", str(e))

    def hapus(self):
        if self.selected_id is None: messagebox.showwarning("Pilih data", "Pilih data yang ingin dihapus."); return
        if messagebox.askyesno("Konfirmasi", "Hapus data penerima yang dipilih?"):
            self.db.hapus(self.selected_id); self.tampilkan_data(); self.reset()

    def reset(self):
        for widget in self.entries.values():
            if isinstance(widget, ttk.Combobox): widget.current(0)
            else: widget.delete(0, tk.END)
        self.selected_id = None
        if self.tree.selection(): self.tree.selection_remove(self.tree.selection())

    def tampilkan_data(self):
        if not hasattr(self, "tree") or not self.tree.winfo_exists(): return
        for item in self.tree.get_children(): self.tree.delete(item)
        for row in self.db.tampil(): self.tree.insert("", "end", values=row)

    def hitung(self):
        data = self.db.tampil()
        if not data: messagebox.showwarning("Data kosong", "Masukkan data penerima terlebih dahulu."); return
        self.hasil = self.topsis.proses(data)
        messagebox.showinfo("TOPSIS selesai", "Perhitungan dan perangkingan TOPSIS berhasil dilakukan.")
        self.show_page("Hasil TOPSIS")

    def page_ranking(self):
        self.heading("Hasil Perangkingan TOPSIS", "Urutan alternatif berdasarkan nilai preferensi tertinggi")
        if not self.hasil: self.hasil = self.topsis.proses(self.db.tampil())
        if not self.hasil:
            empty = Collapsible(self.content, "Belum Ada Hasil Perhitungan"); empty.pack(fill="x")
            tk.Label(empty.body, text="Tambahkan data penerima, lalu jalankan Proses TOPSIS pada menu Data Penerima.",
                     bg=WHITE, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w", pady=12); return
        top = tk.Frame(self.content, bg=BG); top.pack(fill="x", pady=(0, 14))
        for i, item in enumerate(self.hasil[:3]):
            title = ["Peringkat 1", "Peringkat 2", "Peringkat 3"][i]
            box = self.card(top, title, item["nama"], f"Nilai preferensi: {item['ci']:.5f}", [PINK, PURPLE, GREEN][i])
            box.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0)); top.grid_columnconfigure(i, weight=1)
        panel = Collapsible(self.content, "Tabel Hasil TOPSIS"); panel.pack(fill="both", expand=True, pady=(0, 12))
        cols = ("Ranking", "Nama Penerima", "D+", "D−", "Nilai Preferensi", "Keterangan")
        tree = ttk.Treeview(panel.body, columns=cols, show="headings", height=9)
        for col in cols: tree.heading(col, text=col); tree.column(col, width=150, anchor="center")
        tree.column("Nama Penerima", width=220)
        for i, row in enumerate(self.hasil, 1):
            ket = "Prioritas tertinggi" if i == 1 else "Alternatif"
            tree.insert("", "end", values=(i, row["nama"], f"{row['d_plus']:.5f}", f"{row['d_minus']:.5f}", f"{row['ci']:.5f}", ket))
        tree.pack(fill="both", expand=True)
        chart = Collapsible(self.content, "Grafik Perbandingan Nilai Preferensi"); chart.pack(fill="both", expand=True)
        self.draw_chart(chart.body, self.hasil[:10])
        tk.Button(self.content, text="↻ Hitung Ulang TOPSIS", command=self.hitung, bg=PINK, fg=WHITE,
                  relief="flat", padx=15, pady=9, font=("Segoe UI", 9, "bold")).pack(anchor="e", pady=(12, 0))

    def on_close(self):
        try: self.db.tutup()
        finally: self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = AplikasiBansos(root)
    root.mainloop()
