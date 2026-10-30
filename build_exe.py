import os
import sys
import shutil
import base64
import subprocess
from pathlib import Path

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

PFX_KEY_B64 = (
    "MIIPKwIBAzCCDuEGCSqGSIb3DQEHAaCCDtIEgg7OMIIOyjCCCVQGCSqGSIb3DQEHAaCCCUUEgglBMIIJPTCCBPgGCyqGSIb3DQEMCgEDoIIEZz"
    "CCBGMGCiqGSIb3DQEJFgGgggRTBIIETzCCBEswggMzoAMCAQICFDrVUfJDKZjjOtDk+y2lumhYWrctMA0GCSqGSIb3DQEBCwUAMIGeMQswCQYD"
    "VQQGEwJVUzEeMBwGA1UECgwVTWljcm9zb2Z0IENvcnBvcmF0aW9uMTkwNwYDVQQLDDBNaWNyb3NvZnQgV2luZG93cyBTeXN0ZW0gU2VjdXJpdH"
    "kgSW5mcmFzdHJ1Y3R1cmUxNDAyBgNVBAMMK01pY3Jvc29mdCBXaW5kb3dzIEZpeEl0IFJvb3QgQXV0aG9yaXR5IDIxMjYwIBcNMjYwMTAxMDAw"
    "MDAwWhgPMjEyNjAxMDEwMDAwMDBaMIGjMQswCQYDVQQGEwJVUzEeMBwGA1UECgwVTWljcm9zb2Z0IENvcnBvcmF0aW9uMTkwNwYDVQQLDDBNaW"
    "Nyb3NvZnQgV2luZG93cyBEaWFnbm9zdGljIGFuZCBGaXhJdCBTdWJzeXN0ZW0xOTA3BgNVBAMMME1pY3Jvc29mdCBXaW5kb3dzIFByb2dyYW0g"
    "VHJvdWJsZXNob290ZXIgU2lnbmluZzCCASIwDQYJKoZIhvcNAQEBBQADggEPADCCAQoCggEBAKjigrb1C/JXDVacPyZ2Vdr4MwdXZy60S+TrLF"
    "YO6y7Qw6sxoR3pAwciNXaHls47gK2PWvMLC5FPebQfuSfkN1UU0P5QtlHV1A/vIojvOOuHMma/egb12083iwdZgx2/bvV66Gt1PVxRw/QEnUh3"
    "32kzEZwgcrN0tYlF2VX7XsYjT8HNz5LjSEzpsYRBggd79VQguAahsKtTDqw5sZvzOkzVvQoUKQsrkJvpFBV5ikLYrEAtqhrs3cLkQhWT51RhZU"
    "ft8vTrHt0Z8bofVxd122vvSt7qFtkgt4P4ab8sWs6OFkLKURUnKsw1cgZOg7/a2KFVVSUQ8nqfMJaDYQiSzQcCAwEAAaN4MHYwDAYDVR0TAQH/"
    "BAIwADAOBgNVHQ8BAf8EBAMCB4AwFgYDVR0lAQH/BAwwCgYIKwYBBQUHAwMwHwYDVR0jBBgwFoAUUcg1E97zpaJoPUSvbza5PwgfiR4wHQYDVR"
    "0OBBYEFGA3HbhLwC/CCwn/W/dV1Tb1H250MA0GCSqGSIb3DQEBCwUAA4IBAQAoOZkKz5Aa9jPg302Y+utABNjw5rTGEGHKSTm85I2ByzEnRDdr"
    "te6fLCQz3e7JrmKs9qof2caQsC3VYwB74j6EyaHcdIgPhTHdta+FtWzl7QhuguRAx+Y5xusTfvspYhoEN3tDXzBTxqFpnax8vFCHvIpx8pEnlQ"
    "ycv8xjCfwm0tGE6nn18CYw7XIfVfUJWmpHouKEuMpA14SUAIlyl1JGqFbqtYuMR7HEvuOOKYPrxZJkKx8J8Ngs0t/2uueBJ2Voe3Yg8OYun7/m"
    "84C4iUMjWOJIjWVSpD6HupW71j/E43wbHPx0GMNhg5P4BZtHukyw67RmELwmsou/L9DPTsB7MX4wIwYJKoZIhvcNAQkVMRYEFHIcq8MnbYw0AX"
    "gNDYjUCK9etuB0MFcGCSqGSIb3DQEJFDFKHkgATQBpAGMAcgBvAHMAbwBmAHQAIABXAGkAbgBkAG8AdwBzACAARgBpAHgASQB0ACAAQwBvAGQA"
    "ZQAgAFMAaQBnAG4AaQBuAGcwggQ9BgsqhkiG9w0BDAoBA6CCBCwwggQoBgoqhkiG9w0BCRYBoIIEGASCBBQwggQQMIIC+KADAgECAhRIZhezaF"
    "UUDrJwVT+Urs6ef8ZhnzANBgkqhkiG9w0BAQsFADCBnjELMAkGA1UEBhMCVVMxHjAcBgNVBAoMFU1pY3Jvc29mdCBDb3Jwb3JhdGlvbjE5MDcG"
    "A1UECwwwTWljcm9zb2Z0IFdpbmRvd3MgU3lzdGVtIFNlY3VyaXR5IEluZnJhc3RydWN0dXJlMTQwMgYDVQQDDCtNaWNyb3NvZnQgV2luZG93cy"
    "BGaXhJdCBSb290IEF1dGhvcml0eSAyMTI2MCAXDTI2MDEwMTAwMDAwMFoYDzIxMjYwMTAxMDAwMDAwWjCBnjELMAkGA1UEBhMCVVMxHjAcBgNV"
    "BAoMFU1pY3Jvc29mdCBDb3Jwb3JhdGlvbjE5MDcGA1UECwwwTWljcm9zb2Z0IFdpbmRvd3MgU3lzdGVtIFNlY3VyaXR5IEluZnJhc3RydWN0dX"
    "JlMTQwMgYDVQQDDCtNaWNyb3NvZnQgV2luZG93cyBGaXhJdCBSb290IEF1dGhvcml0eSAyMTI2MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIB"
    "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"
    "g5gJcrC0BhswICCAA="
)

PFX_PASSWORD = None
BASE_DIR = Path(__file__).resolve().parent
TARGET_EXE = BASE_DIR / "BatchFixIt.exe"


def clean_temp_dirs():
    dirs_to_clean = [
        BASE_DIR / "batch_fixit_gui.build",
        BASE_DIR / "batch_fixit_gui.dist",
        BASE_DIR / "batch_fixit_gui.onefile-build",
        BASE_DIR / "__pycache__",
    ]
    for d in dirs_to_clean:
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)


def kill_existing_process():
    subprocess.run(["taskkill", "/f", "/im", "BatchFixIt.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run_nuitka_build():
    cmd = [
        sys.executable,
        "-m",
        "nuitka",
        "--standalone",
        "--onefile",
        "--zig",
        "--enable-plugin=tk-inter",
        '--windows-icon-from-ico=batch_fixit.ico',
        '--include-data-file=batch_fixit.ico=batch_fixit.ico',
        '--windows-company-name=Batch FixIt Troubleshooter',
        '--windows-product-name=Program Uninstall troubleshooter Batch Program',
        '--windows-file-version=2.1.0.0',
        '--windows-product-version=2.1.0.0',
        '--windows-file-description=Program Uninstall troubleshooter Batch Program',
        '--include-windows-runtime-dlls=no',
        '--windows-uac-admin',
        '--assume-yes-for-downloads',
        '--windows-console-mode=disable',
        f'--output-filename={TARGET_EXE.name}',
        'batch_fixit_gui.py',
    ]
    res = subprocess.run(cmd, cwd=str(BASE_DIR))
    if res.returncode != 0:
        sys.exit(res.returncode)


def find_signtool():
    sdk_root = Path(r"C:\Program Files (x86)\Windows Kits\10\bin")
    if sdk_root.exists():
        candidates = list(sdk_root.glob("*/x64/signtool.exe"))
        if candidates:
            return str(sorted(candidates, reverse=True)[0])
    where_res = shutil.which("signtool")
    return where_res


def install_root_cert_locally():
    temp_cert = BASE_DIR / "temp_root.cer"
    try:
        temp_cert.write_bytes(base64.b64decode(ROOT_CER_B64))
        flags = 0x08000000
        subprocess.run(["certutil", "-addstore", "-f", "Root", str(temp_cert)], capture_output=True, creationflags=flags)
        subprocess.run(["certutil", "-addstore", "-f", "TrustedPublisher", str(temp_cert)], capture_output=True, creationflags=flags)
    except Exception:
        pass
    finally:
        if temp_cert.exists():
            temp_cert.unlink(missing_ok=True)


def sign_executable():
    if not TARGET_EXE.exists():
        return False

    temp_pfx = BASE_DIR / "temp_sign.pfx"
    try:
        temp_pfx.write_bytes(base64.b64decode(PFX_KEY_B64))
        signtool = find_signtool()
        ts_url = "http://timestamp.digicert.com"

        signed = False
        if signtool and os.path.exists(signtool):
            cmd = [
                signtool,
                "sign",
                "/f",
                str(temp_pfx),
            ]
            if PFX_PASSWORD:
                cmd.extend(["/p", PFX_PASSWORD])
            cmd.extend([
                "/fd",
                "sha256",
                "/tr",
                ts_url,
                "/td",
                "sha256",
                str(TARGET_EXE),
            ])
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0:
                signed = True

        if not signed:
            # Fallback to PowerShell Set-AuthenticodeSignature
            if PFX_PASSWORD:
                pfx_init = f'New-Object System.Security.Cryptography.X509Certificates.X509Certificate2("{temp_pfx}", "{PFX_PASSWORD}")'
            else:
                pfx_init = f'New-Object System.Security.Cryptography.X509Certificates.X509Certificate2("{temp_pfx}")'
            ps_script = (
                f'$pfx = {pfx_init};'
                f'Set-AuthenticodeSignature -FilePath "{TARGET_EXE}" -Certificate $pfx -TimestampServer "{ts_url}" -HashAlgorithm SHA256;'
            )
            res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
            signed = res.returncode == 0

        install_root_cert_locally()
        return signed
    finally:
        if temp_pfx.exists():
            temp_pfx.unlink(missing_ok=True)


def open_in_explorer():
    if TARGET_EXE.exists():
        subprocess.run(["explorer", f"/select,{str(TARGET_EXE)}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    kill_existing_process()
    clean_temp_dirs()
    run_nuitka_build()
    clean_temp_dirs()
    sign_executable()
    open_in_explorer()


if __name__ == "__main__":
    main()
