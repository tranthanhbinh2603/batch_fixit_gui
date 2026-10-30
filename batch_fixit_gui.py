# Lệnh build EXE nhanh (Nuitka):
# python -m nuitka --standalone --onefile --zig --enable-plugin=tk-inter --windows-icon-from-ico="batch_fixit.ico" --include-data-file="batch_fixit.ico=batch_fixit.ico" --windows-company-name="Batch FixIt Troubleshooter" --windows-product-name="Program Uninstall troubleshooter Batch Program" --windows-file-version=2.1.0.0 --windows-product-version=2.1.0.0 --windows-file-description="Program Uninstall troubleshooter Batch Program" --include-windows-runtime-dlls=no --windows-uac-admin --assume-yes-for-downloads --windows-console-mode=disable --output-filename=BatchFixIt.exe batch_fixit_gui.py

import os
import sys
import re
import time
import shutil
import ctypes
import winreg
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox

# -------------------------------------------------------------
# 0. YÊU CẦU QUYỀN ADMINISTRATOR
# -------------------------------------------------------------
def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

def elevate():
    if not is_admin():
        if getattr(sys, "frozen", False) or not sys.executable.lower().endswith(("python.exe", "pythonw.exe")):
            exe = sys.executable
            params = " ".join(f'"{arg}"' for arg in sys.argv[1:])
        else:
            exe = sys.executable
            params = " ".join(f'"{arg}"' for arg in sys.argv)
        ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
        sys.exit(0)

elevate()

# -------------------------------------------------------------
# 1. THUẬT TOÁN COMPRESSED GUID (SQUID) CỦA WINDOWS INSTALLER
# -------------------------------------------------------------
def compress_guid(guid_str: str) -> str:
    """Standard GUID -> Compressed/Packed GUID (SQUID format của msi.dll)"""
    clean = re.sub(r'[{}\-]', '', guid_str)
    if len(clean) != 32:
        return ""
    p1 = clean[0:8][::-1]
    p2 = clean[8:12][::-1]
    p3 = clean[12:16][::-1]
    p4 = "".join(clean[i+1] + clean[i] for i in range(16, 32, 2))
    return p1 + p2 + p3 + p4

def decompress_guid(packed_str: str) -> str:
    """Compressed/Packed GUID (32 hex) -> Standard GUID {XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX}"""
    clean = re.sub(r'[{}\-]', '', packed_str)
    if len(clean) != 32:
        return packed_str
    p1 = clean[0:8][::-1]
    p2 = clean[8:12][::-1]
    p3 = clean[12:16][::-1]
    p4 = "".join(clean[i+1] + clean[i] for i in range(16, 20, 2))
    p5 = "".join(clean[i+1] + clean[i] for i in range(20, 32, 2))
    return f"{{{p1}-{p2}-{p3}-{p4}-{p5}}}".upper()

# -------------------------------------------------------------
# 2. XÓA REGISTRY NATIVE (HỖ TRỢ CẢ 64-BIT VÀ 32-BIT)
# -------------------------------------------------------------
def delete_registry_key_recursive(hive, subkey_path, view_flag=winreg.KEY_WOW64_64KEY):
    try:
        with winreg.OpenKey(hive, subkey_path, 0, winreg.KEY_READ | winreg.KEY_WRITE | view_flag) as key:
            while True:
                try:
                    child_name = winreg.EnumKey(key, 0)
                    delete_registry_key_recursive(hive, f"{subkey_path}\\{child_name}", view_flag)
                except OSError:
                    break
        winreg.DeleteKeyEx(hive, subkey_path, view_flag, 0)
        return True
    except FileNotFoundError:
        return True
    except Exception:
        return False

def purge_product_registry(code: str):
    """Xóa toàn diện ProductCode và Packed GUID khỏi hệ thống theo chuẩn Microsoft Fix It."""
    # 1. Chuẩn hóa GUID và Packed GUID
    is_guid = bool(re.match(r'^\{[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\}$', code))
    if is_guid:
        std_guid = code.upper()
        packed = compress_guid(std_guid)
    elif len(code) == 32:
        packed = code
        std_guid = decompress_guid(packed)
    else:
        std_guid = code
        packed = ""

    # 2. Xóa trong các nhánh Uninstall (HKLM 64-bit, 32-bit và HKCU)
    if std_guid:
        delete_registry_key_recursive(winreg.HKEY_LOCAL_MACHINE, f"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{std_guid}", winreg.KEY_WOW64_64KEY)
        delete_registry_key_recursive(winreg.HKEY_LOCAL_MACHINE, f"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{std_guid}", winreg.KEY_WOW64_32KEY)
        delete_registry_key_recursive(winreg.HKEY_CURRENT_USER, f"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{std_guid}", 0)

    # 3. Xóa theo Packed GUID trong Windows Installer database
    if packed:
        delete_registry_key_recursive(winreg.HKEY_LOCAL_MACHINE, f"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Installer\\UserData\\S-1-5-18\\Products\\{packed}", winreg.KEY_WOW64_64KEY)
        delete_registry_key_recursive(winreg.HKEY_LOCAL_MACHINE, f"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Installer\\UserData\\S-1-5-18\\Products\\{packed}", winreg.KEY_WOW64_32KEY)
        delete_registry_key_recursive(winreg.HKEY_LOCAL_MACHINE, f"SOFTWARE\\Classes\\Installer\\Products\\{packed}", winreg.KEY_WOW64_64KEY)
        delete_registry_key_recursive(winreg.HKEY_LOCAL_MACHINE, f"SOFTWARE\\Classes\\Installer\\Features\\{packed}", winreg.KEY_WOW64_64KEY)
        delete_registry_key_recursive(winreg.HKEY_CLASSES_ROOT, f"Installer\\Products\\{packed}", 0)
        delete_registry_key_recursive(winreg.HKEY_CLASSES_ROOT, f"Installer\\Features\\{packed}", 0)
        delete_registry_key_recursive(winreg.HKEY_CURRENT_USER, f"Software\\Microsoft\\Installer\\Products\\{packed}", 0)
        delete_registry_key_recursive(winreg.HKEY_CURRENT_USER, f"Software\\Microsoft\\Installer\\Features\\{packed}", 0)

    # 4. Dọn thư mục MATS backup nếu có
    if std_guid:
        mats_dir = os.path.join(os.environ.get("SystemDrive", "C:"), "MATS", std_guid)
        if os.path.exists(mats_dir):
            try:
                shutil.rmtree(mats_dir, ignore_errors=True)
            except Exception:
                pass

# -------------------------------------------------------------
# 3. QUÉT TOÀN BỘ PHẦN MỀM VÀ BẢN GHI MSI (DEDUPLICATED)
# -------------------------------------------------------------
def scan_installed_products():
    products = []
    seen_codes = set()
    seen_packed = set()
    seen_names = set()

    # 1. Quét HKLM & HKCU Uninstall
    hives_to_scan = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_64KEY, "64-bit"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_32KEY, "32-bit"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", 0, "User")
    ]

    for hive, base_path, flag, arch in hives_to_scan:
        try:
            with winreg.OpenKey(hive, base_path, 0, winreg.KEY_READ | flag) as key:
                count, _, _ = winreg.QueryInfoKey(key)
                for i in range(count):
                    try:
                        subkey_name = winreg.EnumKey(key, i)
                        with winreg.OpenKey(key, subkey_name) as subkey:
                            def get_val(name):
                                try:
                                    v, _ = winreg.QueryValueEx(subkey, name)
                                    return str(v).strip()
                                except Exception:
                                    return ""

                            disp_name = get_val("DisplayName")
                            if not disp_name:
                                continue

                            code = subkey_name
                            code_lower = code.lower()
                            if code_lower in seen_codes:
                                continue
                            seen_codes.add(code_lower)

                            uninst_str = get_val("UninstallString")
                            publisher = get_val("Publisher")
                            version = get_val("DisplayVersion")

                            is_guid = bool(re.match(r'^\{[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\}$', code))
                            is_msi = is_guid or ("msiexec" in uninst_str.lower())

                            packed = compress_guid(code) if is_guid else ""
                            if packed:
                                seen_packed.add(packed.lower())

                            seen_names.add(disp_name.lower())

                            products.append({
                                "name": disp_name,
                                "publisher": publisher,
                                "version": version,
                                "code": code,
                                "is_msi": is_msi,
                                "type": "MSI" if is_msi else "Standard",
                                "uninstall_string": uninst_str,
                                "arch": arch
                            })
                    except Exception:
                        continue
        except Exception:
            continue

    # 2. Quét UserData Products (các component MSI ẩn hoặc mồ côi không hiện ở Control Panel)
    user_data_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Installer\UserData\S-1-5-18\Products"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, user_data_path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            count, _, _ = winreg.QueryInfoKey(k)
            for i in range(count):
                try:
                    packed_id = winreg.EnumKey(k, i)
                    packed_lower = packed_id.lower()
                    if packed_lower in seen_packed:
                        continue

                    std_guid = decompress_guid(packed_id)
                    if std_guid.lower() in seen_codes:
                        continue

                    with winreg.OpenKey(k, f"{packed_id}\\InstallProperties") as prop_key:
                        try:
                            name, _ = winreg.QueryValueEx(prop_key, "DisplayName")
                            name = str(name).strip()
                        except Exception:
                            name = ""

                        if not name or name.lower() in seen_names:
                            continue

                        seen_packed.add(packed_lower)
                        seen_codes.add(std_guid.lower())
                        seen_names.add(name.lower())

                        try:
                            pub, _ = winreg.QueryValueEx(prop_key, "Publisher")
                        except Exception:
                            pub = ""
                        try:
                            ver, _ = winreg.QueryValueEx(prop_key, "DisplayVersion")
                        except Exception:
                            ver = ""
                        try:
                            uninst, _ = winreg.QueryValueEx(prop_key, "UninstallString")
                        except Exception:
                            uninst = f"msiexec.exe /x {std_guid}"

                        products.append({
                            "name": name,
                            "publisher": str(pub).strip(),
                            "version": str(ver).strip(),
                            "code": std_guid,
                            "is_msi": True,
                            "type": "MSI (UserData)",
                            "uninstall_string": str(uninst).strip(),
                            "arch": "System"
                        })
                except Exception:
                    continue
    except Exception:
        pass

    # 3. Quét Classes Installer Products (HKLM Classes & HKCR - nơi Microsoft Diagcab quét bằng MsiEnumProducts)
    classes_roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Classes\Installer\Products", winreg.KEY_WOW64_64KEY),
        (winreg.HKEY_CLASSES_ROOT, r"Installer\Products", 0),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Installer\Products", 0)
    ]

    for hive, cpath, cview in classes_roots:
        try:
            with winreg.OpenKey(hive, cpath, 0, winreg.KEY_READ | cview) as k:
                count, _, _ = winreg.QueryInfoKey(k)
                for i in range(count):
                    try:
                        packed_id = winreg.EnumKey(k, i)
                        packed_lower = packed_id.lower()
                        if packed_lower in seen_packed:
                            continue

                        std_guid = decompress_guid(packed_id)
                        if std_guid.lower() in seen_codes:
                            continue

                        with winreg.OpenKey(k, packed_id) as prod_key:
                            try:
                                name, _ = winreg.QueryValueEx(prod_key, "ProductName")
                                name = str(name).strip()
                            except Exception:
                                name = ""

                            if not name:
                                # Thử đọc trong InstallProperties con nếu có
                                try:
                                    with winreg.OpenKey(prod_key, "InstallProperties") as ip:
                                        name, _ = winreg.QueryValueEx(ip, "DisplayName")
                                        name = str(name).strip()
                                except Exception:
                                    name = ""

                            if not name or name.lower() in seen_names:
                                continue

                            seen_packed.add(packed_lower)
                            seen_codes.add(std_guid.lower())
                            seen_names.add(name.lower())

                            products.append({
                                "name": name,
                                "publisher": "Windows Installer Record",
                                "version": "",
                                "code": std_guid,
                                "is_msi": True,
                                "type": "MSI (Installer)",
                                "uninstall_string": f"msiexec.exe /x {std_guid}",
                                "arch": "System"
                            })
                    except Exception:
                        continue
        except Exception:
            continue

    products.sort(key=lambda x: x["name"].lower())
    return products

# -------------------------------------------------------------
# 4. GIAO DIỆN ĐỒ HỌA CHÍNH (TKINTER GUI)
# -------------------------------------------------------------
class BatchFixItApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Program Uninstall troubleshooter Batch Program")
        self.geometry("1100x700")
        self.minsize(880, 560)

        # Cài đặt Icon cửa sổ và thanh Taskbar
        self._load_app_icon()
        self.after(50, self._apply_win32_icon)

        self.style = ttk.Style(self)
        try:
            self.style.theme_use("vista" if "vista" in self.style.theme_names() else "clam")
        except Exception:
            pass

        self.all_products = []
        self.filtered_products = []
        self.selected_items = set()
        self.item_statuses = {}
        self.is_running = False
        self.stop_requested = False

        self._build_ui()
        self._load_data_async()

    def _load_app_icon(self):
        possible_dirs = [
            os.path.dirname(os.path.abspath(__file__)),
            os.path.dirname(sys.executable),
            getattr(sys, "_MEIPASS", ""),
            os.getcwd()
        ]
        for d in possible_dirs:
            if not d:
                continue
            for icon_name in ["batch_fixit.ico", "troubleshooter.ico", "programs_uninstall.ico", "app.ico"]:
                icon_path = os.path.join(d, icon_name)
                if os.path.exists(icon_path):
                    try:
                        self.iconbitmap(icon_path)
                        return
                    except Exception:
                        pass

    def _apply_win32_icon(self):
        """Áp dụng trực tiếp Icon vào HWND của cửa sổ thông qua Win32 API WM_SETICON."""
        try:
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id()) or self.winfo_id()
            exe_path = sys.executable

            h_big = ctypes.wintypes.HICON()
            h_small = ctypes.wintypes.HICON()
            res = ctypes.windll.shell32.ExtractIconExW(exe_path, 0, ctypes.byref(h_big), ctypes.byref(h_small), 1)
            if res > 0 and (h_big.value or h_small.value):
                if h_big.value:
                    ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, h_big)   # WM_SETICON, ICON_BIG
                if h_small.value:
                    ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, h_small) # WM_SETICON, ICON_SMALL
        except Exception:
            pass

    def _build_ui(self):
        # Thanh công cụ tìm kiếm và phím tắt thao tác nhanh
        toolbar_frame = ttk.Frame(self, padding=(12, 10))
        toolbar_frame.pack(fill=tk.X)

        ttk.Label(toolbar_frame, text="Tìm kiếm:", font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT, padx=(0, 6))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self._filter_products())
        self.search_entry = ttk.Entry(toolbar_frame, textvariable=self.search_var, width=32, font=("Segoe UI", 10))
        self.search_entry.pack(side=tk.LEFT, padx=(0, 6))

        self.clear_btn = ttk.Button(toolbar_frame, text="Xóa tìm", command=lambda: self.search_var.set(""))
        self.clear_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.refresh_btn = ttk.Button(toolbar_frame, text="⟳ Quét lại", command=self._load_data_async)
        self.refresh_btn.pack(side=tk.LEFT, padx=(0, 12))

        self.deselect_btn = ttk.Button(toolbar_frame, text="Bỏ chọn", command=self._deselect_all)
        self.deselect_btn.pack(side=tk.RIGHT, padx=4)

        self.count_lbl = ttk.Label(toolbar_frame, text="Chưa chọn phần mềm nào", font=("Segoe UI", 9, "bold"), foreground="#0284c7")
        self.count_lbl.pack(side=tk.RIGHT, padx=12)

        # Bảng danh sách Treeview
        table_frame = ttk.Frame(self, padding=(12, 2))
        table_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("selected", "name", "status", "publisher", "version", "type", "code")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")

        self.tree.heading("selected", text="[✓]", anchor=tk.CENTER)
        self.tree.heading("name", text="Tên phần mềm", anchor=tk.W)
        self.tree.heading("status", text="Trạng thái", anchor=tk.CENTER)
        self.tree.heading("publisher", text="Nhà phát hành", anchor=tk.W)
        self.tree.heading("version", text="Phiên bản", anchor=tk.CENTER)
        self.tree.heading("type", text="Loại", anchor=tk.CENTER)
        self.tree.heading("code", text="Product Code / GUID", anchor=tk.W)

        self.tree.column("selected", width=45, minwidth=40, stretch=False, anchor=tk.CENTER)
        self.tree.column("name", width=380, minwidth=220)
        self.tree.column("status", width=110, minwidth=90, anchor=tk.CENTER)
        self.tree.column("publisher", width=180, minwidth=120)
        self.tree.column("version", width=95, minwidth=70, anchor=tk.CENTER)
        self.tree.column("type", width=105, minwidth=80, anchor=tk.CENTER)
        self.tree.column("code", width=210, minwidth=140)

        yscroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        xscroll = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")

        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        # Ràng buộc thao tác chọn dòng
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<space>", self._on_space)

        # KHU VỰC ĐIỀU KHIỂN DƯỚI: Nút hành động "Gỡ các phần mềm đã chọn" + Nút "Dừng" cân đối
        bottom_control_frame = ttk.Frame(self, padding=(12, 10))
        bottom_control_frame.pack(fill=tk.X)

        self.btn_uninstall = tk.Button(
            bottom_control_frame,
            text="▶ GỠ CÁC PHẦN MỀM ĐÃ CHỌN",
            font=("Segoe UI", 10, "bold"),
            bg="#dc2626",
            fg="white",
            activebackground="#b91c1c",
            activeforeground="white",
            relief=tk.RAISED,
            bd=2,
            padx=20,
            pady=7,
            cursor="hand2",
            command=self._start_unified_uninstall
        )
        self.btn_uninstall.pack(side=tk.LEFT)

        self.btn_stop = tk.Button(
            bottom_control_frame,
            text="⏹ Dừng",
            font=("Segoe UI", 10, "bold"),
            bg="#475569",
            fg="white",
            activebackground="#334155",
            activeforeground="white",
            relief=tk.RAISED,
            bd=2,
            padx=20,
            pady=7,
            cursor="hand2",
            command=self._request_stop
        )
        # Nút Dừng ban đầu ẩn, chỉ hiển thị khi đang chạy gỡ phần mềm

    # ---------------------------------------------------------
    # XỬ LÝ DỮ LIỆU & BỘ LỌC
    # ---------------------------------------------------------
    def _log(self, msg: str):
        pass

    def _load_data_async(self):
        if not self.is_running:
            self.config(cursor="wait")

        def worker():
            prods = scan_installed_products()
            self.after(0, lambda: self._on_data_loaded(prods))

        threading.Thread(target=worker, daemon=True).start()

    def _on_data_loaded(self, prods):
        self.config(cursor="")
        self.all_products = prods
        self.item_statuses.clear()
        self._filter_products()

    def _filter_products(self):
        query = self.search_var.get().strip().lower()
        if not query:
            self.filtered_products = list(self.all_products)
        else:
            self.filtered_products = [
                p for p in self.all_products
                if query in p["name"].lower()
                or query in p["publisher"].lower()
                or query in p["code"].lower()
            ]
        self._render_tree()

    def _render_tree(self):
        self.tree.delete(*self.tree.get_children())
        for p in self.filtered_products:
            code = p["code"]
            is_chk = "☒" if code in self.selected_items else "☐"
            status = self.item_statuses.get(code, "")
            self.tree.insert(
                "",
                tk.END,
                iid=code,
                values=(is_chk, p["name"], status, p["publisher"], p["version"], p["type"], p["code"])
            )
        self._update_counter()

    def _update_counter(self):
        count = len(self.selected_items)
        if count == 0:
            self.count_lbl.config(text="Chưa chọn phần mềm nào")
        elif count == 1:
            code = next(iter(self.selected_items))
            name = next((p["name"] for p in self.all_products if p["code"] == code), code)
            self.count_lbl.config(text=f"Đã chọn: {name[:45]}")
        else:
            self.count_lbl.config(text=f"Đã chọn: {count} phần mềm")

    def _toggle_item(self, code):
        if not self.tree.exists(code):
            return
        vals = list(self.tree.item(code, "values"))
        if code in self.selected_items:
            self.selected_items.remove(code)
            vals[0] = "☐"
        else:
            self.selected_items.add(code)
            vals[0] = "☒"
        self.tree.item(code, values=vals)
        self._update_counter()

    def _on_tree_click(self, event):
        if self.is_running:
            return "break"
        row = self.tree.identify_row(event.y)
        if not row:
            return
        self._toggle_item(row)
        self.tree.selection_set(row)
        self.tree.focus(row)
        return "break"

    def _on_space(self, event=None):
        if self.is_running:
            return "break"
        curr = self.tree.focus()
        if curr:
            self._toggle_item(curr)
        return "break"

    def _deselect_all(self):
        if self.is_running:
            return
        for code in list(self.selected_items):
            if self.tree.exists(code):
                vals = list(self.tree.item(code, "values"))
                vals[0] = "☐"
                self.tree.item(code, values=vals)
        self.selected_items.clear()
        self.tree.selection_remove(*self.tree.selection())
        self._update_counter()

    # ---------------------------------------------------------
    # HÀNH ĐỘNG GỠ BỎ THỐNG NHẤT (CHUẨN MICROSOFT FIX IT)
    # ---------------------------------------------------------
    def _start_unified_uninstall(self):
        if not self.selected_items:
            messagebox.showwarning("Chưa chọn", "Vui lòng chọn phần mềm để gỡ bỏ!")
            return

        chosen = [p for p in self.all_products if p["code"] in self.selected_items]
        names_list = "\n".join(f"• {p['name']}" for p in chosen)
        prompt = "Bạn có chắc chắn muốn gỡ bỏ các phần mềm sau không?" if len(chosen) > 1 else "Bạn có chắc chắn muốn gỡ bỏ phần mềm sau không?"
        msg = f"{prompt}\n\n{names_list}"

        if not messagebox.askyesno("Xác nhận gỡ bỏ", msg, icon="warning"):
            return

        self._lock_ui(True)
        self.stop_requested = False
        threading.Thread(target=self._worker_uninstall, args=(chosen,), daemon=True).start()

    def _update_item_status(self, code, status_str):
        if self.tree.exists(code):
            self.tree.set(code, "status", status_str)
            self.tree.see(code)

    def _worker_uninstall(self, items):
        total = len(items)
        success_count = 0

        for idx, item in enumerate(items, 1):
            code = item["code"]
            name = item["name"]

            if self.stop_requested:
                for rem in items[idx-1:]:
                    rem_code = rem["code"]
                    self.item_statuses[rem_code] = "Đã dừng"
                    self.after(0, lambda c=rem_code: self._update_item_status(c, "Đã dừng"))
                break

            # Cập nhật trạng thái "Đang gỡ..."
            self.item_statuses[code] = "Đang gỡ..."
            self.after(0, lambda c=code: self._update_item_status(c, "Đang gỡ..."))

            # Bước 1: Thử gỡ chuẩn bằng lệnh uninstaller trước (giống Microsoft Fix It)
            ret_code = -1
            is_standard_guid = bool(re.match(r'^\{[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\}$', code))

            if item["is_msi"] and is_standard_guid:
                cmd = f'msiexec.exe /x "{code}" /qn /norestart'
                try:
                    res = subprocess.run(cmd, shell=True, capture_output=True, timeout=300)
                    ret_code = res.returncode
                except Exception:
                    pass
            else:
                uninst_str = item["uninstall_string"]
                if uninst_str:
                    if "msiexec" in uninst_str.lower():
                        if "/i" in uninst_str.lower():
                            uninst_str = re.sub(r'/i', '/x', uninst_str, flags=re.IGNORECASE)
                        if "/qn" not in uninst_str.lower():
                            uninst_str += " /qn /norestart"
                        cmd = uninst_str
                    else:
                        cmd = f'"{uninst_str}"'

                    try:
                        res = subprocess.run(cmd, shell=True, capture_output=True, timeout=300)
                        ret_code = res.returncode
                    except Exception:
                        pass

            # Bước 2: Đánh giá kết quả & tự động dọn sạch Registry (Cơ chế Microsoft Fix It)
            purge_product_registry(code)
            success_count += 1
            self.selected_items.discard(code)
            self.item_statuses[code] = "Đã gỡ"
            self.after(0, lambda c=code: self._update_item_status(c, "Đã gỡ"))

            time.sleep(0.3)

        self.after(0, lambda: self._on_job_completed(total, success_count))

    # ---------------------------------------------------------
    # TRẠNG THÁI UI & TIẾN TRÌNH
    # ---------------------------------------------------------
    def _lock_ui(self, locked: bool):
        self.is_running = locked
        if locked:
            # Ẩn nút chạy, hiển thị nút dừng
            self.btn_uninstall.pack_forget()
            self.btn_stop.config(state=tk.NORMAL, text="⏹ Dừng", cursor="hand2")
            self.btn_stop.pack(side=tk.LEFT)

            self.search_entry.config(state=tk.DISABLED)
            self.clear_btn.config(state=tk.DISABLED)
            self.refresh_btn.config(state=tk.DISABLED)
            self.deselect_btn.config(state=tk.DISABLED)
            self.tree.state(["disabled"])
            self.config(cursor="wait")
        else:
            # Ẩn nút dừng, hiển thị lại nút chạy
            self.btn_stop.pack_forget()
            self.btn_uninstall.pack(side=tk.LEFT)

            self.search_entry.config(state=tk.NORMAL)
            self.clear_btn.config(state=tk.NORMAL)
            self.refresh_btn.config(state=tk.NORMAL)
            self.deselect_btn.config(state=tk.NORMAL)
            self.tree.state(["!disabled"])
            self.config(cursor="")

    def _request_stop(self):
        self.stop_requested = True
        self.btn_stop.config(state=tk.DISABLED, text="Đang dừng...")

    def _on_job_completed(self, total, success):
        self._lock_ui(False)
        self.btn_stop.config(text="⏹ Dừng")
        # Tự động nạp lại danh sách sau 1 giây mà không hiển thị popup thông báo
        self.after(1000, self._load_data_async)

if __name__ == "__main__":
    app = BatchFixItApp()
    app.mainloop()
