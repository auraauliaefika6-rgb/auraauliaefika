
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import math


# ==========================================
# CLASS DATABASE
# ==========================================

class Database:

    def __init__(self):
        self.conn = sqlite3.connect("bansos.db")
        self.cursor = self.conn.cursor()

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS penerima (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama TEXT,
                umur INTEGER,
                pekerjaan TEXT,
                pendapatan INTEGER,
                status TEXT,
                rumah TEXT,
                pendidikan TEXT,
                disabilitas TEXT,
                aset TEXT,
                tanggungan INTEGER
            )
        """)

        self.conn.commit()

    def tambah(self, data):
        self.cursor.execute("""
            INSERT INTO penerima
            (nama, umur, pekerjaan, pendapatan, status,
            rumah, pendidikan, disabilitas, aset, tanggungan)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, data)

        self.conn.commit()

    def tampil(self):
        self.cursor.execute("SELECT * FROM penerima")
        return self.cursor.fetchall()

    def hapus(self, id):
        self.cursor.execute(
            "DELETE FROM penerima WHERE id=?", (id,)
        )
        self.conn.commit()

    def edit(self, data, id):
        self.cursor.execute("""
            UPDATE penerima SET
            nama=?, umur=?, pekerjaan=?, pendapatan=?,
            status=?, rumah=?, pendidikan=?,
            disabilitas=?, aset=?, tanggungan=?
            WHERE id=?
        """, data + (id,))

        self.conn.commit()


# ==========================================
# CLASS PENERIMA BANSOS
# ==========================================

class PenerimaBansos:

    def __init__(self, data):
        self.data = data

    def nilai(self):

        nama, umur, pekerjaan, pendapatan, status, rumah, pendidikan, disabilitas, aset, tanggungan = self.data

        umur = int(umur)
        pendapatan = int(pendapatan)
        tanggungan = int(tanggungan)

        # Umur
        if umur >= 60:
            c1 = 5
        elif umur <= 5:
            c1 = 4
        elif umur <= 17:
            c1 = 3
        else:
            c1 = 2

        # Pekerjaan
        c2 = {
            "Tidak bekerja": 5,
            "Buruh harian": 4,
            "Pekerja informal": 3,
            "Karyawan tetap": 2,
            "PNS": 1
        }[pekerjaan]

        # Pendapatan
        if pendapatan <= 500000:
            c3 = 5
        elif pendapatan <= 1000000:
            c3 = 4
        elif pendapatan <= 2000000:
            c3 = 3
        elif pendapatan <= 3000000:
            c3 = 2
        else:
            c3 = 1

        # Status perkawinan
        c4 = {
            "Belum kawin": 2,
            "Kawin": 3,
            "Cerai hidup": 5,
            "Cerai mati": 5
        }[status]

        # Kondisi rumah
        c5 = {
            "Tidak layak": 5,
            "Kurang layak": 4,
            "Sederhana": 3,
            "Layak": 2,
            "Sangat layak": 1
        }[rumah]

        # Pendidikan
        c6 = {
            "Tidak sekolah": 5,
            "SD": 4,
            "SMP": 3,
            "SMA/SMK": 2,
            "Perguruan tinggi": 1
        }[pendidikan]

        # Disabilitas
        c7 = 5 if disabilitas == "Ya" else 1

        # Aset
        c8 = {
            "Tidak memiliki aset": 5,
            "Aset sangat terbatas": 4,
            "Sepeda motor": 3,
            "Kendaraan dan aset lain": 2,
            "Mobil atau tanah lebih": 1
        }[aset]

        # Jumlah tanggungan
        if tanggungan == 0:
            c9 = 1
        elif tanggungan == 1:
            c9 = 2
        elif tanggungan <= 3:
            c9 = 3
        elif tanggungan <= 5:
            c9 = 4
        else:
            c9 = 5

        return [c1, c2, c3, c4, c5, c6, c7, c8, c9]


# ==========================================
# CLASS METODE TOPSIS
# ==========================================

class TOPSIS:

    def __init__(self):
        self.bobot = [
            0.10, 0.10, 0.20,
            0.05, 0.15, 0.05,
            0.15, 0.10, 0.10
        ]

    def proses(self, data):

        if not data:
            return []

        # Matriks keputusan
        matriks = [
            PenerimaBansos(row[1:]).nilai()
            for row in data
        ]

        jumlah_alternatif = len(matriks)
        jumlah_kriteria = len(self.bobot)

        # Normalisasi
        normalisasi = []

        for j in range(jumlah_kriteria):

            pembagi = math.sqrt(
                sum(matriks[i][j] ** 2
                    for i in range(jumlah_alternatif))
            )

            kolom = [
                matriks[i][j] / pembagi
                for i in range(jumlah_alternatif)
            ]

            normalisasi.append(kolom)

        # Matriks terbobot
        terbobot = []

        for i in range(jumlah_alternatif):

            baris = []

            for j in range(jumlah_kriteria):
                nilai = normalisasi[j][i] * self.bobot[j]
                baris.append(nilai)

            terbobot.append(baris)

        # Solusi ideal positif dan negatif
        ideal_positif = [
            max(row[j] for row in terbobot)
            for j in range(jumlah_kriteria)
        ]

        ideal_negatif = [
            min(row[j] for row in terbobot)
            for j in range(jumlah_kriteria)
        ]

        hasil = []

        # Menghitung jarak dan preferensi
        for i in range(jumlah_alternatif):

            d_positif = math.sqrt(sum(
                (terbobot[i][j] - ideal_positif[j]) ** 2
                for j in range(jumlah_kriteria)
            ))

            d_negatif = math.sqrt(sum(
                (terbobot[i][j] - ideal_negatif[j]) ** 2
                for j in range(jumlah_kriteria)
            ))

            total = d_positif + d_negatif

            ci = d_negatif / total if total else 0

            hasil.append({
                "nama": data[i][1],
                "d_plus": d_positif,
                "d_minus": d_negatif,
                "ci": ci
            })

        hasil.sort(
            key=lambda x: x["ci"],
            reverse=True
        )

        return hasil


# ==========================================
# CLASS APLIKASI DESKTOP
# ==========================================

class AplikasiBansos:

    def __init__(self, root):

        self.root = root
        self.root.title("SPK Penerima Bantuan Sosial - TOPSIS")
        self.root.geometry("1200x750")
        self.root.configure(bg="#fff0f6")

        self.db = Database()
        self.topsis = TOPSIS()
        self.selected_id = None

        self.buat_tampilan()
        self.tampilkan_data()

    # ======================================
    # TAMPILAN UTAMA
    # ======================================

    def buat_tampilan(self):

        header = tk.Frame(
            self.root,
            bg="#d9578d",
            height=85
        )
        header.pack(fill="x")

        tk.Label(
            header,
            text="SISTEM PENDUKUNG KEPUTUSAN",
            font=("Arial", 19, "bold"),
            bg="#d9578d",
            fg="white"
        ).pack(pady=(15, 3))

        tk.Label(
            header,
            text="PENERIMA BANTUAN SOSIAL | METODE TOPSIS",
            font=("Arial", 10),
            bg="#d9578d",
            fg="white"
        ).pack()

        # Form input
        self.form = tk.LabelFrame(
            self.root,
            text="DATA CALON PENERIMA BANTUAN",
            font=("Arial", 11, "bold"),
            bg="white",
            fg="#b43d70",
            padx=15,
            pady=10
        )

        self.form.pack(
            fill="x",
            padx=15,
            pady=10
        )

        self.entries = {}

        fields = [
            ("Nama", "entry"),
            ("Umur", "entry"),
            ("Pekerjaan", [
                "Tidak bekerja", "Buruh harian",
                "Pekerja informal", "Karyawan tetap", "PNS"
            ]),
            ("Pendapatan", "entry"),
            ("Status", [
                "Belum kawin", "Kawin",
                "Cerai hidup", "Cerai mati"
            ]),
            ("Rumah", [
                "Tidak layak", "Kurang layak",
                "Sederhana", "Layak", "Sangat layak"
            ]),
            ("Pendidikan", [
                "Tidak sekolah", "SD", "SMP",
                "SMA/SMK", "Perguruan tinggi"
            ]),
            ("Disabilitas", ["Ya", "Tidak"]),
            ("Aset", [
                "Tidak memiliki aset",
                "Aset sangat terbatas",
                "Sepeda motor",
                "Kendaraan dan aset lain",
                "Mobil atau tanah lebih"
            ]),
            ("Tanggungan", "entry")
        ]

        for i, (nama, tipe) in enumerate(fields):

            baris = i // 5
            kolom = (i % 5) * 2

            tk.Label(
                self.form,
                text=nama,
                bg="white"
            ).grid(
                row=baris * 2,
                column=kolom,
                sticky="w",
                padx=5
            )

            if tipe == "entry":

                widget = tk.Entry(
                    self.form,
                    width=19
                )

            else:

                widget = ttk.Combobox(
                    self.form,
                    values=tipe,
                    width=17,
                    state="readonly"
                )
                widget.current(0)

            widget.grid(
                row=baris * 2 + 1,
                column=kolom,
                padx=5,
                pady=(3, 8)
            )

            self.entries[nama] = widget

        # Tombol
        tombol = tk.Frame(
            self.root,
            bg="#fff0f6"
        )
        tombol.pack(pady=5)

        self.buat_tombol(tombol, "TAMBAH DATA",
                         self.tambah, "#d9578d")

        self.buat_tombol(tombol, "EDIT DATA",
                         self.edit, "#a94e78")

        self.buat_tombol(tombol, "HAPUS DATA",
                         self.hapus, "#c74463")

        self.buat_tombol(tombol, "RESET",
                         self.reset, "#777777")

        self.buat_tombol(tombol, "PROSES TOPSIS",
                         self.hitung, "#913e6c")

        # Tabel data
        self.tabel = self.buat_tabel(
            self.root,
            "DATA CALON PENERIMA"
        )

        # Tabel hasil
        self.tabel_hasil = self.buat_tabel(
            self.root,
            "HASIL PERANGKINGAN TOPSIS"
        )

    # ======================================
    # MEMBUAT TOMBOL
    # ======================================

    def buat_tombol(self, parent, teks, fungsi, warna):

        tk.Button(
            parent,
            text=teks,
            command=fungsi,
            bg=warna,
            fg="white",
            font=("Arial", 9, "bold"),
            width=14,
            pady=7,
            cursor="hand2"
        ).pack(side="left", padx=4)

    # ======================================
    # MEMBUAT TABEL
    # ======================================

    def buat_tabel(self, parent, judul):

        frame = tk.LabelFrame(
            parent,
            text=judul,
            bg="white",
            fg="#b43d70",
            font=("Arial", 10, "bold"),
            padx=8,
            pady=5
        )

        frame.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=7
        )

        return frame

    def tampilkan_data(self):

        for widget in self.tabel.winfo_children():
            widget.destroy()

        columns = (
            "ID", "Nama", "Umur", "Pekerjaan",
            "Pendapatan", "Status", "Rumah",
            "Pendidikan", "Disabilitas",
            "Aset", "Tanggungan"
        )

        tree = ttk.Treeview(
            self.tabel,
            columns=columns,
            show="headings",
            height=5
        )

        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=100, anchor="center")

        tree.column("ID", width=40)

        scrollbar = ttk.Scrollbar(
            self.tabel,
            orient="vertical",
            command=tree.yview
        )

        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree = tree

        for row in self.db.tampil():
            tree.insert("", "end", values=row)

        tree.bind("<<TreeviewSelect>>", self.pilih_data)

    # ======================================
    # AMBIL DATA FORM
    # ======================================

    def ambil_form(self):

        data = []

        for nama in [
            "Nama", "Umur", "Pekerjaan", "Pendapatan",
            "Status", "Rumah", "Pendidikan",
            "Disabilitas", "Aset", "Tanggungan"
        ]:

            nilai = self.entries[nama].get().strip()

            if not nilai:
                raise ValueError("Semua data harus diisi!")

            data.append(nilai)

        data[1] = int(data[1])
        data[3] = int(data[3])
        data[9] = int(data[9])

        if not 0 <= data[1] <= 120 or data[3] < 0 or data[9] < 0:
            raise ValueError("Umur, pendapatan, atau tanggungan tidak valid.")

        return tuple(data)

    # ======================================
    # TAMBAH DATA
    # ======================================

    def tambah(self):

        try:
            data = self.ambil_form()
            self.db.tambah(data)

            self.tampilkan_data()
            self.reset()

            messagebox.showinfo(
                "Berhasil",
                "Data penerima berhasil ditambahkan!"
            )

        except ValueError as e:
            messagebox.showerror("Peringatan", str(e))

    # ======================================
    # PILIH DATA
    # ======================================

    def pilih_data(self, event):

        pilihan = self.tree.selection()

        if not pilihan:
            return

        values = self.tree.item(
            pilihan[0], "values"
        )

        self.selected_id = int(values[0])

        nama_field = [
            "Nama", "Umur", "Pekerjaan", "Pendapatan",
            "Status", "Rumah", "Pendidikan",
            "Disabilitas", "Aset", "Tanggungan"
        ]

        for i, nama in enumerate(nama_field):

            widget = self.entries[nama]
            widget.delete(0, tk.END)
            widget.insert(0, values[i + 1])

    # ======================================
    # EDIT DATA
    # ======================================

    def edit(self):

        if self.selected_id is None:
            messagebox.showwarning(
                "Peringatan",
                "Pilih data yang ingin diedit!"
            )
            return

        try:
            data = self.ambil_form()
            self.db.edit(data, self.selected_id)

            self.tampilkan_data()
            self.reset()

            messagebox.showinfo(
                "Berhasil",
                "Data berhasil diperbarui!"
            )

        except ValueError as e:
            messagebox.showerror("Peringatan", str(e))

    # ======================================
    # HAPUS DATA
    # ======================================

    def hapus(self):

        if self.selected_id is None:
            messagebox.showwarning(
                "Peringatan",
                "Pilih data terlebih dahulu!"
            )
            return

        konfirmasi = messagebox.askyesno(
            "Konfirmasi",
            "Yakin ingin menghapus data ini?"
        )

        if konfirmasi:
            self.db.hapus(self.selected_id)
            self.tampilkan_data()
            self.reset()

    # ======================================
    # RESET FORM
    # ======================================

    def reset(self):

        for widget in self.entries.values():

            if isinstance(widget, ttk.Combobox):
                widget.current(0)
            else:
                widget.delete(0, tk.END)

        self.selected_id = None
        self.tree.selection_remove(
            self.tree.selection()
        )

    # ======================================
    # PERHITUNGAN TOPSIS
    # ======================================

    def hitung(self):

        data = self.db.tampil()

        if not data:
            messagebox.showwarning(
                "Peringatan",
                "Masukkan data penerima terlebih dahulu!"
            )
            return

        hasil = self.topsis.proses(data)

        for widget in self.tabel_hasil.winfo_children():
            widget.destroy()

        columns = (
            "Ranking",
            "Nama",
            "D+",
            "D-",
            "Nilai Preferensi"
        )

        tree = ttk.Treeview(
            self.tabel_hasil,
            columns=columns,
            show="headings",
            height=5
        )

        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=150, anchor="center")

        tree.pack(fill="both", expand=True)

        for i, row in enumerate(hasil, start=1):

            tree.insert(
                "",
                "end",
                values=(
                    i,
                    row["nama"],
                    f'{row["d_plus"]:.5f}',
                    f'{row["d_minus"]:.5f}',
                    f'{row["ci"]:.5f}'
                )
            )

        messagebox.showinfo(
            "TOPSIS Selesai",
            "Perhitungan TOPSIS berhasil dilakukan!"
        )


# ==========================================
# PROGRAM UTAMA
# ==========================================

if __name__ == "__main__":

    root = tk.Tk()

    aplikasi = AplikasiBansos(root)

    root.mainloop()
