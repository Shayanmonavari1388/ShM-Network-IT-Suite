# Sh.M Network & IT Suite


ابزار دسکتاپ ماژولار برای مدیریت و عیب‌یابی شبکه و فناوری اطلاعات؛ ساخته‌شده با Python و PySide6 توسط **شایان منوری (Shayan Monavari)** از **Sh.M Labs**.

A modular desktop workstation for network and IT administration, diagnostics, and authorized security testing. Built with Python and PySide6 by **Shayan Monavari** at **Sh.M Labs**.

- Website: https://shayanmonavari.ir
- Latest release: https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/releases/latest
- Download source ZIP: https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/archive/refs/heads/main.zip

## قابلیت‌ها / Features

- داشبورد و ابزارهای شبکه، DNS و TLS
- کشف دستگاه‌ها و سرویس‌های شبکه در محدوده مجاز
- ابزارهای SSH، ثبت رویداد و گزارش‌گیری
- معماری ماژولار و قابل توسعه با افزونه
- پایگاه داده SQLite و ذخیره تاریخچه بررسی‌ها
- رابط کاربری تیره و چندزبانه با PySide6
- بسته‌بندی ویندوز با PyInstaller و Inno Setup

- Network, DNS, and TLS diagnostics
- Authorized device and service discovery
- SSH tools, audit logging, and reporting
- Modular, plugin-ready architecture
- SQLite storage and scan history
- Dark, multilingual PySide6 interface
- Windows packaging with PyInstaller and Inno Setup

## دانلود / Download

نسخه آماده ویندوز را از بخش Releases بگیرید:

Download the ready-to-use Windows build from Releases:

**https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/releases/latest**

برای اجرای کد منبع، ZIP بالا را دانلود کنید یا:

```powershell
git clone https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite.git
cd ShM-Network-IT-Suite
```

## اجرا در ویندوز / Run on Windows

پیش‌نیاز: Windows 10/11 و Python نسخه 3.12 یا 3.13. هنگام نصب Python گزینه **Add python.exe to PATH** را فعال کنید.

1. روی **`RUN_ME.bat`** دوبار کلیک کنید. این فایل محیط مجازی می‌سازد، وابستگی‌ها را نصب می‌کند و برنامه را اجرا می‌کند.
2. اجراهای بعدی با **`run.bat`** سریع‌ترند.
3. اگر وابستگی‌ها از قبل نصب‌اند، **`run_simple.bat`** برنامه را مستقیم اجرا می‌کند.
4. در صورت خطا، فایل‌های `logs\install_run.log` و `logs\crash.log` را بررسی کنید.

Requirements: Windows 10/11 and Python 3.12 or 3.13, with **Add python.exe to PATH** enabled. Double-click **`RUN_ME.bat`** for first setup and launch, then use **`run.bat`** afterwards.

## اجرای دستی / Manual run

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

## ساخت نسخه ویندوز / Build

راهنمای کامل در [`docs/BUILD.md`](docs/BUILD.md) و معماری پروژه در [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) آمده است.

## استفاده مسئولانه / Responsible use

فقط شبکه‌ها و سامانه‌هایی را بررسی کنید که مالک آن‌ها هستید یا برای آزمونشان اجازه صریح دارید.

Only scan or test networks and systems you own or have explicit permission to assess.

## مجوز / License

MIT — see [`LICENSE`](LICENSE).
