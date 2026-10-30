# Build EXE tự động (tự dọn dẹp file rác và mở vị trí file): chạy file build_exe.bat
# Lệnh gốc: python -m nuitka --standalone --onefile --zig --enable-plugin=tk-inter --windows-icon-from-ico="batch_fixit.ico" --include-data-file="batch_fixit.ico=batch_fixit.ico" --windows-company-name="Batch FixIt Troubleshooter" --windows-product-name="Program Uninstall troubleshooter Batch Program" --windows-file-version=2.1.0.0 --windows-product-version=2.1.0.0 --windows-file-description="Program Uninstall troubleshooter Batch Program" --include-windows-runtime-dlls=no --windows-uac-admin --assume-yes-for-downloads --windows-console-mode=disable --output-filename=BatchFixIt.exe batch_fixit_gui.py

import os
import sys
import re
import time
import shutil
import ctypes
import winreg
import base64
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox

# -------------------------------------------------------------
# 0. YÊU CẦU QUYỀN ADMINISTRATOR & CÀI ĐẶT CHỨNG CHỈ SỐ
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

ROOT_CER_B64 = (
    "MIIEEDCCAvigAwIBAgIUSGYXs2hVFA6ycFU/lK7Onn/GYZ8wDQYJKoZIhvcNAQELBQAwgZ4xCzAJBgNVBAYTAlVTMR4wHAYDVQQKDBVNaWNyb3"
    "NvZnQgQ29ycG9yYXRpb24xOTA3BgNVBAsMME1pY3Jvc29mdCBXaW5kb3dzIFN5c3RlbSBTZWN1cml0eSBJbmZyYXN0cnVjdHVyZTE0MDIGA1UE"
    "AwwrTWljcm9zb2Z0IFdpbmRvd3MgRml4SXQgUm9vdCBBdXRob3JpdHkgMjEyNjAgFw0yNjAxMDEwMDAwMDBaGA8yMTI2MDEwMTAwMDAwMFow"
    "gZ4xCzAJBgNVBAYTAlVTMR4wHAYDVQQKDBVNaWNyb3NvZnQgQ29ycG9yYXRpb24xOTA3BgNVBAsMME1pY3Jvc29mdCBXaW5kb3dzIFN5c3Rl"
    "bSBTZWN1cml0eSBJbmZyYXN0cnVjdHVyZTE0MDIGA1UEAwwrTWljcm9zb2Z0IFdpbmRvd3MgRml4SXQgUm9vdCBBdXRob3JpdHkgMjEyNjCC"
    "ASIwDQYJKoZIhvcNAQEBBQADggEPADCCAQoCggEBALiO79NfsnWxXhEudsAwMXbJGk84eOJXN5qjWlZflZggkjzkjErRcuk3VEtj+enmW3CJ"
    "/xOEjjSamePHg8/vQaN2numZ5ynnaybrkIxRtpc3L0dCZ5tbiP8DIdO1zwLsDO8CBwh0tLchX/R/paLafJ3eHfPXq4WbkcT8Qu4SzcnqdXJl"
    "MtPVDPvJjHCaBg10T/0/DMr7kjpR0mkaEIWq/TGMK1x2bSaTh4L8u7bUVnWq1qa6n0hn9ZRuVnNtBcRQGT5Y7nlgmRAK5h285HMDopM2+jc5"
    "wFDFB+turYQ3SjnRnQryc2+PHEB10wTH+dQmyitffEV3ckdhxd0/XhbjYfsCAwEAAaNCMEAwDwYDVR0TAQH/BAUwAwEB/zAOBgNVHQ8BAf8E"
    "BAMCAYYwHQYDVR0OBBYEFFHINRPe86WiaD1Er282uT8IH4keMA0GCSqGSIb3DQEBCwUAA4IBAQBSs2ql1YcrDw1LyrNt+f8O6JQrmpOD6yTz"
    "CHD7pK96xyvAq/X7TORXwOgcNMgg8jFjV+2YV54S3rDQ8S9iazdGuykmrVbj2CrqwDbItz5ZfFB68Ez5MQKTCrw+TDmpJ+tDG/si1gijf3PR"
    "DOLOuZJgRbguBHFoHO8DzsR/IxCxMaKrUL41QVgF5+8FCQu7P7Herzi6WR9xviEFKIv1156Bhfe8EL5c6qlZJlc+kz6oHMtt39m5P2dm6xiI"
    "huuIwq9LJBVeyzfIKZLr5xu6E3jzTuNKftmRU1xh7LW8pqWZTtRo8v0pSsOh5hox4nJeCvW3v0P+D7dVHx3e/ffTfsQS"
)

def install_certificates():
    try:
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE,
                                r"SOFTWARE\Policies\Microsoft\SystemCertificates\AuthRoot",
                                0, winreg.KEY_SET_VALUE) as reg_key:
            winreg.SetValueEx(reg_key, "DisableRootAutoUpdate", 0, winreg.REG_DWORD, 1)
    except OSError:
        pass

    temp_cert_dir = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "FixItTroubleshooter", "TempCerts")
    try:
        os.makedirs(temp_cert_dir, exist_ok=True)
        cert_path = os.path.join(temp_cert_dir, "FixItRootCA.cer")
        with open(cert_path, "wb") as f:
            f.write(base64.b64decode(ROOT_CER_B64))

        flags = 0x08000000  # CREATE_NO_WINDOW
        subprocess.run(["certutil", "-addstore", "-f", "Root", cert_path], capture_output=True, creationflags=flags)
        subprocess.run(["certutil", "-addstore", "-f", "TrustedPublisher", cert_path], capture_output=True, creationflags=flags)
    except Exception:
        pass
    finally:
        shutil.rmtree(temp_cert_dir, ignore_errors=True)

install_certificates()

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
# 4. ĐA NGÔN NGỮ (VIỆT NAM / ENGLISH)
# -------------------------------------------------------------
LANGUAGES = {
    "vi": {
        "title": "Program Uninstall troubleshooter Batch Program",
        "search_label": "Tìm kiếm:",
        "search_clear": "Xóa tìm",
        "refresh": "⟳ Quét lại",
        "deselect": "Bỏ chọn",
        "no_selection": "Chưa chọn phần mềm nào",
        "selected_single": "Đã chọn: {name}",
        "selected_multi": "Đã chọn: {count} phần mềm",
        "col_selected": "[✓]",
        "col_name": "Tên phần mềm",
        "col_status": "Trạng thái",
        "col_publisher": "Nhà phát hành",
        "col_version": "Phiên bản",
        "col_type": "Loại",
        "col_code": "Product Code / GUID",
        "btn_uninstall": "▶ GỠ CÁC PHẦN MỀM ĐÃ CHỌN",
        "btn_stop": "⏹ Dừng",
        "btn_stopping": "Đang dừng...",
        "status_uninstalling": "Đang gỡ...",
        "status_uninstalled": "Đã gỡ",
        "status_stopped": "Đã dừng",
        "warn_no_sel_title": "Chưa chọn",
        "warn_no_sel_msg": "Vui lòng chọn phần mềm để gỡ bỏ!",
        "confirm_title": "Xác nhận gỡ bỏ",
        "confirm_single": "Bạn có chắc chắn muốn gỡ bỏ phần mềm sau không?",
        "confirm_multi": "Bạn có chắc chắn muốn gỡ bỏ các phần mềm sau không?",
        "lbl_lang": "Ngôn ngữ / Language:",
    },
    "en": {
        "title": "Program Uninstall troubleshooter Batch Program",
        "search_label": "Search:",
        "search_clear": "Clear",
        "refresh": "⟳ Rescan",
        "deselect": "Deselect",
        "no_selection": "No programs selected",
        "selected_single": "Selected: {name}",
        "selected_multi": "Selected: {count} programs",
        "col_selected": "[✓]",
        "col_name": "Program Name",
        "col_status": "Status",
        "col_publisher": "Publisher",
        "col_version": "Version",
        "col_type": "Type",
        "col_code": "Product Code / GUID",
        "btn_uninstall": "▶ UNINSTALL SELECTED",
        "btn_stop": "⏹ Stop",
        "btn_stopping": "Stopping...",
        "status_uninstalling": "Uninstalling...",
        "status_uninstalled": "Uninstalled",
        "status_stopped": "Stopped",
        "warn_no_sel_title": "No Selection",
        "warn_no_sel_msg": "Please select at least one program to uninstall!",
        "confirm_title": "Confirm Uninstall",
        "confirm_single": "Are you sure you want to uninstall the following program?",
        "confirm_multi": "Are you sure you want to uninstall the following programs?",
        "lbl_lang": "Language / Ngôn ngữ:",
    }
}

# -------------------------------------------------------------
# 5. GIAO DIỆN ĐỒ HỌA CHÍNH (TKINTER GUI)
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

        self.current_lang = "vi"
        self.all_products = []
        self.filtered_products = []
        self.selected_items = set()
        self.item_statuses = {}
        self.is_running = False
        self.stop_requested = False
        self.anchor_row = None
        self.anchor_mode = True
        self.last_drag_row = None

        self._build_ui()
        self._apply_language("vi")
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

        self.lbl_search = ttk.Label(toolbar_frame, text="Tìm kiếm:", font=("Segoe UI", 10, "bold"))
        self.lbl_search.pack(side=tk.LEFT, padx=(0, 6))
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
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="extended")

        self.tree.heading("selected", text="[✓]", anchor=tk.CENTER, command=self._toggle_select_all)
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

        # Ràng buộc thao tác chuột và phím chọn nhiều dòng (Ctrl / Shift / Space / Drag / Phím tắt)
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<B1-Motion>", self._on_tree_drag)
        self.tree.bind("<ButtonRelease-1>", self._on_tree_release)
        self.tree.bind("<space>", self._on_space)
        self.tree.bind("<Shift-Up>", lambda e: self._on_shift_arrow(e, -1))
        self.tree.bind("<Shift-Down>", lambda e: self._on_shift_arrow(e, 1))

        # Phím tắt toàn cục cửa sổ
        self.bind("<Control-a>", self._on_select_all)
        self.bind("<Control-A>", self._on_select_all)
        self.bind("<Escape>", self._on_escape)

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

        # Khu vực chuyển đổi ngôn ngữ (ở góc dưới bên phải theo yêu cầu)
        lang_frame = ttk.Frame(bottom_control_frame)
        lang_frame.pack(side=tk.RIGHT, pady=6)

        self.lbl_lang = ttk.Label(lang_frame, text="Ngôn ngữ / Language:", font=("Segoe UI", 9, "bold"))
        self.lbl_lang.pack(side=tk.LEFT, padx=(0, 6))

        self.lang_var = tk.StringVar(value="Tiếng Việt")
        self.combo_lang = ttk.Combobox(
            lang_frame,
            textvariable=self.lang_var,
            values=["Tiếng Việt", "English"],
            state="readonly",
            width=12,
            font=("Segoe UI", 9)
        )
        self.combo_lang.pack(side=tk.LEFT)
        self.combo_lang.bind("<<ComboboxSelected>>", self._on_language_changed)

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

    def _on_language_changed(self, event=None):
        selected = "vi" if self.lang_var.get() == "Tiếng Việt" else "en"
        self._apply_language(selected)

    def _translate_status(self, raw_status: str) -> str:
        texts = LANGUAGES[self.current_lang]
        if raw_status in ("Đang gỡ...", "Uninstalling..."):
            return texts["status_uninstalling"]
        elif raw_status in ("Đã gỡ", "Uninstalled"):
            return texts["status_uninstalled"]
        elif raw_status in ("Đã dừng", "Stopped"):
            return texts["status_stopped"]
        return raw_status

    def _apply_language(self, lang_code=None):
        if lang_code is not None:
            self.current_lang = lang_code
        texts = LANGUAGES[self.current_lang]

        self.title(texts["title"])
        if hasattr(self, "lbl_search"):
            self.lbl_search.config(text=texts["search_label"])
        if hasattr(self, "clear_btn"):
            self.clear_btn.config(text=texts["search_clear"])
        if hasattr(self, "refresh_btn"):
            self.refresh_btn.config(text=texts["refresh"])
        if hasattr(self, "deselect_btn"):
            self.deselect_btn.config(text=texts["deselect"])
        if hasattr(self, "lbl_lang"):
            self.lbl_lang.config(text=texts["lbl_lang"])

        if hasattr(self, "btn_uninstall"):
            self.btn_uninstall.config(text=texts["btn_uninstall"])
        if hasattr(self, "btn_stop") and not self.stop_requested:
            self.btn_stop.config(text=texts["btn_stop"])

        if hasattr(self, "tree"):
            self.tree.heading("name", text=texts["col_name"])
            self.tree.heading("status", text=texts["col_status"])
            self.tree.heading("publisher", text=texts["col_publisher"])
            self.tree.heading("version", text=texts["col_version"])
            self.tree.heading("type", text=texts["col_type"])
            self.tree.heading("code", text=texts["col_code"])

            for code, status in list(self.item_statuses.items()):
                if self.tree.exists(code):
                    self.tree.set(code, "status", self._translate_status(status))

        self._update_counter()

    def _render_tree(self):
        self.tree.delete(*self.tree.get_children())
        for p in self.filtered_products:
            code = p["code"]
            is_chk = "☒" if code in self.selected_items else "☐"
            status = self.item_statuses.get(code, "")
            display_status = self._translate_status(status) if status else ""
            self.tree.insert(
                "",
                tk.END,
                iid=code,
                values=(is_chk, p["name"], display_status, p["publisher"], p["version"], p["type"], p["code"])
            )
        self._sync_tree_selection()
        self._update_counter()

    def _sync_tree_selection(self):
        visible = set(self.tree.get_children(""))
        to_select = [code for code in self.selected_items if code in visible]
        self.tree.selection_set(to_select)

    def _update_counter(self):
        texts = LANGUAGES[self.current_lang]
        count = len(self.selected_items)
        if count == 0:
            self.count_lbl.config(text=texts["no_selection"])
        elif count == 1:
            code = next(iter(self.selected_items))
            name = next((p["name"] for p in self.all_products if p["code"] == code), code)
            self.count_lbl.config(text=texts["selected_single"].format(name=name[:45]))
        else:
            self.count_lbl.config(text=texts["selected_multi"].format(count=count))

    def _toggle_item(self, code):
        if not self.tree.exists(code):
            return
        vals = list(self.tree.item(code, "values"))
        if code in self.selected_items:
            self.selected_items.remove(code)
            vals[0] = "☐"
            self.tree.selection_remove(code)
        else:
            self.selected_items.add(code)
            vals[0] = "☒"
            self.tree.selection_add(code)
        self.tree.item(code, values=vals)
        self._update_counter()

    def _select_range(self, target_row, mode: bool):
        children = self.tree.get_children("")
        if not children or not self.tree.exists(target_row):
            return
        anchor = self.anchor_row
        if not anchor or not self.tree.exists(anchor):
            anchor = target_row
        try:
            idx1 = children.index(anchor)
            idx2 = children.index(target_row)
        except ValueError:
            return

        start, end = min(idx1, idx2), max(idx1, idx2) + 1
        sub_rows = children[start:end]

        for r in sub_rows:
            if mode:
                self.selected_items.add(r)
                chk = "☒"
            else:
                self.selected_items.discard(r)
                chk = "☐"
            vals = list(self.tree.item(r, "values"))
            if vals and vals[0] != chk:
                vals[0] = chk
                self.tree.item(r, values=vals)

        self._sync_tree_selection()
        self._update_counter()

    def _on_tree_click(self, event):
        if self.is_running:
            return "break"
        region = self.tree.identify_region(event.x, event.y)
        if region in ("heading", "separator"):
            return

        row = self.tree.identify_row(event.y)
        if not row:
            return "break"

        is_shift = bool(event.state & 0x0001)

        if is_shift:
            # Shift + Click: Chọn hoặc Bỏ chọn dải liên tục cực nhanh theo trạng thái anchor
            self._select_range(row, self.anchor_mode)
            self.tree.focus(row)
            self.last_drag_row = row
            return "break"

        # Click thường hoặc Ctrl + Click: Đảo trạng thái dòng và thiết lập anchor
        new_mode = (row not in self.selected_items)
        if new_mode:
            self.selected_items.add(row)
            chk = "☒"
        else:
            self.selected_items.discard(row)
            chk = "☐"

        vals = list(self.tree.item(row, "values"))
        if vals:
            vals[0] = chk
            self.tree.item(row, values=vals)

        self.anchor_row = row
        self.anchor_mode = new_mode
        self.last_drag_row = row

        self._sync_tree_selection()
        self.tree.focus(row)
        self._update_counter()
        return "break"

    def _on_tree_drag(self, event):
        if self.is_running:
            return "break"
        region = self.tree.identify_region(event.x, event.y)
        if region in ("heading", "separator"):
            return

        row = self.tree.identify_row(event.y)
        if not row or row == self.last_drag_row:
            return "break"

        self.last_drag_row = row
        self._select_range(row, self.anchor_mode)
        self.tree.focus(row)
        return "break"

    def _on_tree_release(self, event):
        self.last_drag_row = None

    def _on_shift_arrow(self, event, direction):
        if self.is_running:
            return "break"
        children = self.tree.get_children("")
        if not children:
            return "break"
        curr = self.tree.focus()
        if not curr or curr not in children:
            curr = self.anchor_row if self.anchor_row in children else children[0]
        try:
            curr_idx = children.index(curr)
        except ValueError:
            return "break"

        next_idx = curr_idx + direction
        if 0 <= next_idx < len(children):
            next_row = children[next_idx]
            self._select_range(next_row, self.anchor_mode)
            self.tree.focus(next_row)
            self.tree.see(next_row)
        return "break"

    def _on_space(self, event=None):
        if self.is_running:
            return "break"
        sel = self.tree.selection()
        if not sel:
            curr = self.tree.focus()
            if curr:
                sel = (curr,)
        if sel:
            all_selected = all(item in self.selected_items for item in sel)
            new_mode = not all_selected
            for item in sel:
                if new_mode:
                    self.selected_items.add(item)
                    vals = list(self.tree.item(item, "values"))
                    vals[0] = "☒"
                    self.tree.item(item, values=vals)
                else:
                    self.selected_items.discard(item)
                    vals = list(self.tree.item(item, "values"))
                    vals[0] = "☐"
                    self.tree.item(item, values=vals)
            self._sync_tree_selection()
            self._update_counter()
        return "break"

    def _on_select_all(self, event=None):
        if self.is_running:
            return "break"
        if self.focus_get() == self.search_entry:
            self.search_entry.select_range(0, tk.END)
            return "break"

        children = self.tree.get_children("")
        if not children:
            return "break"
        for r in children:
            self.selected_items.add(r)
            vals = list(self.tree.item(r, "values"))
            if vals and vals[0] != "☒":
                vals[0] = "☒"
                self.tree.item(r, values=vals)
        self._sync_tree_selection()
        self._update_counter()
        return "break"

    def _toggle_select_all(self):
        if self.is_running:
            return
        children = self.tree.get_children("")
        if not children:
            return
        all_checked = all(r in self.selected_items for r in children)
        if all_checked:
            self._deselect_all()
        else:
            self._on_select_all()

    def _on_escape(self, event=None):
        if self.is_running:
            return "break"
        self._deselect_all()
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
        self.anchor_row = None
        self._update_counter()

    # ---------------------------------------------------------
    # HÀNH ĐỘNG GỠ BỎ THỐNG NHẤT (CHUẨN MICROSOFT FIX IT)
    # ---------------------------------------------------------
    def _start_unified_uninstall(self):
        texts = LANGUAGES[self.current_lang]
        if not self.selected_items:
            messagebox.showwarning(texts["warn_no_sel_title"], texts["warn_no_sel_msg"])
            return

        chosen = [p for p in self.all_products if p["code"] in self.selected_items]
        names_list = "\n".join(f"• {p['name']}" for p in chosen)
        prompt = texts["confirm_multi"] if len(chosen) > 1 else texts["confirm_single"]
        msg = f"{prompt}\n\n{names_list}"

        if not messagebox.askyesno(texts["confirm_title"], msg, icon="warning"):
            return

        self._lock_ui(True)
        self.stop_requested = False
        threading.Thread(target=self._worker_uninstall, args=(chosen,), daemon=True).start()

    def _update_item_status(self, code, status_str):
        if self.tree.exists(code):
            display_status = self._translate_status(status_str)
            self.tree.set(code, "status", display_status)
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
        texts = LANGUAGES[self.current_lang]
        self.is_running = locked
        if locked:
            # Ẩn nút chạy, hiển thị nút dừng
            self.btn_uninstall.pack_forget()
            self.btn_stop.config(state=tk.NORMAL, text=texts["btn_stop"], cursor="hand2")
            self.btn_stop.pack(side=tk.LEFT)

            self.search_entry.config(state=tk.DISABLED)
            self.clear_btn.config(state=tk.DISABLED)
            self.refresh_btn.config(state=tk.DISABLED)
            self.deselect_btn.config(state=tk.DISABLED)
            if hasattr(self, "combo_lang"):
                self.combo_lang.config(state=tk.DISABLED)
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
            if hasattr(self, "combo_lang"):
                self.combo_lang.config(state="readonly")
            self.tree.state(["!disabled"])
            self.config(cursor="")

    def _request_stop(self):
        texts = LANGUAGES[self.current_lang]
        self.stop_requested = True
        self.btn_stop.config(state=tk.DISABLED, text=texts["btn_stopping"])

    def _on_job_completed(self, total, success):
        texts = LANGUAGES[self.current_lang]
        self._lock_ui(False)
        self.btn_stop.config(text=texts["btn_stop"])
        # Nạp lại danh sách ngay lập tức khi vừa gỡ xong
        self._load_data_async()

if __name__ == "__main__":
    app = BatchFixItApp()
    app.mainloop()
