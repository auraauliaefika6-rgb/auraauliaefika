import csv
import os
import sys
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox


# ==========================================================
# LOGIKA PROGRAM (OOP)
# ==========================================================
class PaymentCalculator:
    """Mengolah nominal pembayaran tanpa bergantung pada tampilan GUI."""

    @staticmethod
    def parse_amount(value):
        """Menerima input seperti 20000, 20.000,00, atau Rp 20.000."""
        value = str(value).strip().replace("Rp", "").replace("rp", "").replace(" ", "")
        if not value:
            return 0.0

        # Format Indonesia: 20.000,00
        if "," in value:
            value = value.replace(".", "").replace(",", ".")
        # Format angka dengan pemisah ribuan: 20.000
        elif value.count(".") > 1:
            value = value.replace(".", "")
        elif "." in value:
            bagian = value.split(".")
            if len(bagian[-1]) == 3 and all(p.isdigit() for p in bagian):
                value = value.replace(".", "")

        try:
            amount = float(value)
            if amount < 0:
                raise ValueError
            return amount
        except ValueError:
            raise ValueError("Masukkan nominal angka yang benar dan tidak negatif.")

    @staticmethod
    def rupiah(amount):
        """Format angka menjadi format mata uang Indonesia."""
        amount = round(float(amount), 2)
        formatted = f"{amount:,.2f}"
        formatted = formatted.replace(",", "X").replace(".", ",").replace("X", ".")
        return formatted


# ==========================================================
# TAMPILAN DAN INTERAKSI
# ==========================================================
class PaymentApp:
    BG = "#FFF7ED"
    CARD = "#FFFFFF"
    NAVY = "#9A3412"
    BLUE = "#EA580C"
    TEXT = "#3F2A1D"
    MUTED = "#8A6B58"
    BORDER = "#FED7AA"
    GREEN = "#FFF1E6"

    def __init__(self, root):
        self.root = root
        self.root.title("PEMBAYARAN COS | Sistem Pembayaran")
        self.root.geometry("1100x780")
        self.root.minsize(760, 620)
        self.root.configure(bg=self.BG)
        self.root.resizable(True, True)
        # Start in a normal window; users can minimize/maximize from the title bar.
        # All main sections use pack/grid weights so the layout expands on maximize.

        self.calculator = PaymentCalculator()
        self.total_var = tk.StringVar(value="17.248")
        self.amount_vars = {
            "Tunai": tk.StringVar(value="20.000"),
            "Deposit": tk.StringVar(value="0"),
            "Kredit": tk.StringVar(value="0"),
            "Kartu Debit": tk.StringVar(value="0"),
            "Kartu Kredit": tk.StringVar(value="0"),
        }
        self.bank_vars = {
            "Kartu Debit": tk.StringVar(value="Pilih bank"),
            "Kartu Kredit": tk.StringVar(value="Pilih bank"),
        }
        self.card_vars = {
            "Kartu Debit": tk.StringVar(),
            "Kartu Kredit": tk.StringVar(),
        }
        self.total_bayar_var = tk.StringVar(value="20.000,00")
        self.kembali_var = tk.StringVar(value="2.752,00")
        self.status_var = tk.StringVar(value="Siap menerima pembayaran.")
        self._build_style()
        self._build_ui()
        self._bind_events()
        self.calculate()

    def _build_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "TCombobox",
            fieldbackground="#FFFFFF",
            background="#FFFFFF",
            foreground=self.TEXT,
            padding=8,
            bordercolor=self.BORDER,
            arrowcolor=self.NAVY,
        )
        style.map("TCombobox", fieldbackground=[("readonly", "#FFFFFF")])
        style.configure(
            "Primary.TButton",
            background=self.BLUE,
            foreground="#FFFFFF",
            padding=(18, 11),
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
        )
        style.map("Primary.TButton", background=[("active", "#C2410C")])
        style.configure(
            "Secondary.TButton",
            background="#FFEDD5",
            foreground=self.NAVY,
            padding=(18, 11),
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
        )
        style.map("Secondary.TButton", background=[("active", "#FED7AA")])

    def _build_ui(self):
        # Header
        header = tk.Frame(self.root, bg=self.NAVY, height=94)
        header.pack(fill="x")
        header.pack_propagate(False)

        title_area = tk.Frame(header, bg=self.NAVY)
        title_area.pack(side="left", padx=34, pady=17)
        tk.Label(
            title_area, text="PEMBAYARAN COS", bg=self.NAVY, fg="#FFFFFF",
            font=("Segoe UI", 19, "bold")
        ).pack(anchor="w")
        tk.Label(
            title_area, text="Sistem pembayaran  •  Form transaksi COS",
            bg=self.NAVY, fg="#C8D5E8", font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(3, 0))

        tk.Label(
            header, text="POS", bg="#29466F", fg="#FFFFFF",
            font=("Segoe UI", 11, "bold"), padx=16, pady=8
        ).pack(side="right", padx=34, pady=27)

        # Main content
        main = tk.Frame(self.root, bg=self.BG)
        main.pack(fill="both", expand=True, padx=30, pady=24)

        # Total card
        total_card = tk.Frame(
            main, bg=self.CARD, highlightbackground=self.BORDER,
            highlightthickness=1
        )
        total_card.pack(fill="x", pady=(0, 18))

        tk.Label(
            total_card, text="TOTAL TAGIHAN", bg=self.CARD, fg=self.MUTED,
            font=("Segoe UI", 9, "bold")
        ).pack(anchor="w", padx=24, pady=(17, 3))

        total_row = tk.Frame(total_card, bg=self.CARD)
        total_row.pack(fill="x", padx=24, pady=(0, 18))
        tk.Label(
            total_row, text="Rp", bg=self.CARD, fg=self.NAVY,
            font=("Segoe UI", 17, "bold")
        ).pack(side="left", padx=(0, 12))
        self.total_entry = tk.Entry(
            total_row, textvariable=self.total_var, justify="right",
            font=("Segoe UI", 27, "bold"), fg=self.NAVY, bg="#FFFBF7",
            relief="flat", highlightthickness=1,
            highlightbackground=self.BORDER, highlightcolor=self.BLUE
        )
        self.total_entry.pack(side="left", fill="x", expand=True, ipady=9)

        # Payment methods section
        section = tk.Frame(
            main, bg=self.CARD, highlightbackground=self.BORDER,
            highlightthickness=1
        )
        section.pack(fill="both", expand=True)

        tk.Label(
            section, text="RINCIAN PEMBAYARAN", bg=self.CARD, fg=self.NAVY,
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w", padx=24, pady=(19, 3))
        tk.Label(
            section, text="Isi nominal sesuai metode pembayaran yang digunakan.",
            bg=self.CARD, fg=self.MUTED, font=("Segoe UI", 9)
        ).pack(anchor="w", padx=24, pady=(0, 13))

        # Table header
        table = tk.Frame(section, bg=self.CARD)
        table.pack(fill="x", padx=24)
        table.grid_columnconfigure(1, weight=1)
        table.grid_columnconfigure(2, weight=2)

        headers = [("METODE", 0), ("NOMINAL (RP)", 1), ("BANK / KETERANGAN", 2)]
        for label, col in headers:
            tk.Label(
                table, text=label, bg="#F1F5FA", fg=self.MUTED,
                font=("Segoe UI", 8, "bold"), anchor="w", padx=11, pady=9
            ).grid(row=0, column=col, sticky="ew", padx=(0, 5))

        methods = [
            ("Tunai", "Tunai"),
            ("Deposit", "Deposit"),
            ("Kredit", "Kredit"),
            ("Kartu Debit", "Kartu Debit"),
            ("Kartu Kredit", "Kartu Kredit"),
        ]
        banks = ["Pilih bank", "BCA", "BRI", "BNI", "Mandiri", "BSI", "CIMB Niaga", "Lainnya"]

        for row, (label, key) in enumerate(methods, start=1):
            bg = "#FFFFFF" if row % 2 else "#FBFCFE"
            tk.Label(
                table, text=label, bg=bg, fg=self.TEXT,
                font=("Segoe UI", 10, "bold"), anchor="w", padx=11
            ).grid(row=row, column=0, sticky="nsew", pady=3)

            entry = tk.Entry(
                table, textvariable=self.amount_vars[key], justify="right",
                font=("Segoe UI", 10), fg=self.TEXT, bg="#FFFFFF",
                relief="flat", highlightthickness=1,
                highlightbackground=self.BORDER, highlightcolor=self.BLUE
            )
            entry.grid(row=row, column=1, sticky="ew", padx=(0, 8), pady=4, ipady=8)
            entry.bind("<FocusOut>", lambda event, v=self.amount_vars[key]: self._format_input(v))

            if key in ("Kartu Debit", "Kartu Kredit"):
                detail = tk.Frame(table, bg=bg)
                detail.grid(row=row, column=2, sticky="ew", pady=4)
                detail.grid_columnconfigure(0, weight=1)
                detail.grid_columnconfigure(1, weight=2)
                combo = ttk.Combobox(
                    detail, textvariable=self.bank_vars[key], values=banks,
                    state="readonly", font=("Segoe UI", 9)
                )
                combo.grid(row=0, column=0, sticky="ew", padx=(0, 6))
                card_entry = tk.Entry(
                    detail, textvariable=self.card_vars[key],
                    font=("Segoe UI", 9), fg=self.TEXT, bg="#FFFFFF",
                    relief="flat", highlightthickness=1,
                    highlightbackground=self.BORDER, highlightcolor=self.BLUE
                )
                card_entry.grid(row=0, column=1, sticky="ew", ipady=7)
                card_entry.insert(0, "")
                card_entry.configure(insertbackground=self.TEXT)
                card_entry.bind("<FocusIn>", lambda e: None)
            else:
                tk.Label(
                    table, text="—", bg=bg, fg="#A0AEC0",
                    font=("Segoe UI", 10), anchor="w", padx=11
                ).grid(row=row, column=2, sticky="nsew", pady=3)

        # Summary area
        summary = tk.Frame(section, bg="#FFF7ED")
        summary.pack(fill="x", padx=24, pady=(19, 15))
        summary.grid_columnconfigure(1, weight=1)

        tk.Label(
            summary, text="TOTAL BAYAR", bg="#FFF7ED", fg=self.MUTED,
            font=("Segoe UI", 9, "bold")
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(13, 4))
        tk.Label(
            summary, text="Rp", bg="#FFF7ED", fg=self.NAVY,
            font=("Segoe UI", 11, "bold")
        ).grid(row=0, column=1, sticky="e", padx=(0, 7), pady=(13, 4))
        tk.Label(
            summary, textvariable=self.total_bayar_var, bg="#FFF7ED",
            fg="#C2410C", font=("Segoe UI", 16, "bold"), anchor="e"
        ).grid(row=0, column=2, sticky="e", padx=16, pady=(10, 4))

        tk.Frame(summary, bg=self.BORDER, height=1).grid(
            row=1, column=0, columnspan=3, sticky="ew", padx=16
        )
        tk.Label(
            summary, text="KEMBALI", bg="#FFF7ED", fg=self.MUTED,
            font=("Segoe UI", 9, "bold")
        ).grid(row=2, column=0, sticky="w", padx=16, pady=(5, 13))
        tk.Label(
            summary, text="Rp", bg="#FFF7ED", fg="#C2410C",
            font=("Segoe UI", 11, "bold")
        ).grid(row=2, column=1, sticky="e", padx=(0, 7), pady=(5, 13))
        self.change_label = tk.Label(
            summary, textvariable=self.kembali_var, bg="#FFF7ED",
            fg="#C2410C", font=("Segoe UI", 18, "bold"), anchor="e"
        )
        self.change_label.grid(row=2, column=2, sticky="e", padx=16, pady=(3, 11))

        # Footer buttons and status
        footer = tk.Frame(main, bg=self.BG)
        footer.pack(fill="x", pady=(17, 0))

        tk.Label(
            footer, textvariable=self.status_var, bg=self.BG, fg=self.MUTED,
            font=("Segoe UI", 9)
        ).pack(side="left", pady=10)

        button_area = tk.Frame(footer, bg=self.BG)
        button_area.pack(side="right")
        ttk.Button(
            button_area, text="↶  Batal", style="Secondary.TButton",
            command=self.reset
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            button_area, text="▣  Simpan", style="Secondary.TButton",
            command=lambda: self.save_transaction(print_receipt=False)
        ).pack(side="right", padx=8)
        ttk.Button(
            button_area, text="▤  Simpan + Cetak", style="Primary.TButton",
            command=lambda: self.save_transaction(print_receipt=True)
        ).pack(side="right")

        tk.Label(
            main, text="Tips: tekan Enter untuk menghitung ulang pembayaran.",
            bg=self.BG, fg="#8995A5", font=("Segoe UI", 8)
        ).pack(anchor="w", pady=(9, 0))

    def _bind_events(self):
        self.total_var.trace_add("write", self.calculate)
        for variable in self.amount_vars.values():
            variable.trace_add("write", self.calculate)
        self.root.bind("<Return>", lambda event: self.calculate())

    def _format_input(self, variable):
        try:
            amount = self.calculator.parse_amount(variable.get())
            variable.set(self.calculator.rupiah(amount))
        except ValueError:
            messagebox.showerror("Input tidak valid", "Nominal harus berupa angka positif.")
            variable.set("0")

    def _get_values(self):
        total = self.calculator.parse_amount(self.total_var.get())
        payments = {
            name: self.calculator.parse_amount(var.get())
            for name, var in self.amount_vars.items()
        }
        paid = sum(payments.values())
        return total, payments, paid, paid - total

    def calculate(self, *_):
        try:
            total, payments, paid, change = self._get_values()
            self.total_bayar_var.set(self.calculator.rupiah(paid))
            self.kembali_var.set(self.calculator.rupiah(max(change, 0)))
            if change < 0:
                self.change_label.configure(fg="#C2410C")
                self.kembali_var.set("Kurang " + self.calculator.rupiah(abs(change)))
                self.status_var.set("Pembayaran belum mencukupi.")
            else:
                self.change_label.configure(fg="#C2410C")
                self.status_var.set("Pembayaran mencukupi.")
        except ValueError:
            self.total_bayar_var.set("0,00")
            self.kembali_var.set("Periksa nominal")
            self.change_label.configure(fg="#C2410C")
            self.status_var.set("Ada nominal yang belum valid.")

    def save_transaction(self, print_receipt=False):
        try:
            total, payments, paid, change = self._get_values()
        except ValueError as error:
            messagebox.showerror("Data tidak valid", str(error))
            return

        if total <= 0:
            messagebox.showwarning("Periksa total", "Total tagihan harus lebih dari 0.")
            return
        if paid < total:
            messagebox.showwarning(
                "Pembayaran kurang",
                f"Pembayaran masih kurang Rp {self.calculator.rupiah(total - paid)}."
            )
            return

        now = datetime.now()
        file_path = Path("transaksi_pembayaran.csv")
        new_file = not file_path.exists()
        try:
            with file_path.open("a", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                if new_file:
                    writer.writerow([
                        "Tanggal", "Total Tagihan", "Tunai", "Deposit",
                        "Kredit", "Kartu Debit", "Kartu Kredit",
                        "Total Bayar", "Kembalian"
                    ])
                writer.writerow([
                    now.strftime("%Y-%m-%d %H:%M:%S"),
                    total, payments["Tunai"], payments["Deposit"],
                    payments["Kredit"], payments["Kartu Debit"],
                    payments["Kartu Kredit"], paid, change
                ])
        except OSError as error:
            messagebox.showerror("Gagal menyimpan", f"File tidak dapat disimpan:\n{error}")
            return

        if print_receipt:
            receipt = self._create_receipt(now, total, payments, paid, change)
            receipt_path = Path("struk_pembayaran.txt")
            try:
                receipt_path.write_text(receipt, encoding="utf-8")
                if sys.platform == "win32":
                    os.startfile(str(receipt_path), "print")
                    info = "Transaksi tersimpan. Perintah cetak telah dikirim."
                else:
                    os.startfile(str(receipt_path)) if hasattr(os, "startfile") else None
                    info = f"Transaksi tersimpan. Struk dibuat: {receipt_path.resolve()}"
            except OSError:
                info = f"Transaksi tersimpan. Struk tersedia di: {receipt_path.resolve()}"
            messagebox.showinfo("Berhasil", info)
        else:
            messagebox.showinfo(
                "Berhasil", f"Transaksi berhasil disimpan ke:\n{file_path.resolve()}"
            )
        self.status_var.set("Transaksi berhasil disimpan.")

    def _create_receipt(self, now, total, payments, paid, change):
        lines = [
            "             STRUK PEMBAYARAN",
            "=" * 38,
            f"Tanggal : {now.strftime('%d-%m-%Y %H:%M:%S')}",
            "-" * 38,
            f"Total tagihan : Rp {self.calculator.rupiah(total)}",
        ]
        for name, amount in payments.items():
            lines.append(f"{name:<16}: Rp {self.calculator.rupiah(amount)}")
        lines += [
            "-" * 38,
            f"Total bayar   : Rp {self.calculator.rupiah(paid)}",
            f"Kembalian     : Rp {self.calculator.rupiah(change)}",
            "=" * 38,
            "       Terima kasih atas kunjungan Anda!",
        ]
        return "\n".join(lines)

    def reset(self):
        if not messagebox.askyesno("Batalkan pembayaran", "Kosongkan semua data pembayaran?"):
            return
        self.total_var.set("0")
        for variable in self.amount_vars.values():
            variable.set("0")
        for variable in self.bank_vars.values():
            variable.set("Pilih bank")
        for variable in self.card_vars.values():
            variable.set("")
        self.status_var.set("Form pembayaran dikosongkan.")


if __name__ == "__main__":
    root = tk.Tk()
    app = PaymentApp(root)
    root.mainloop()
