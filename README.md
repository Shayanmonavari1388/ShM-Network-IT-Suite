<div align="center">

# Sh.M Network & IT Suite

<img src="resources/icons/app.png" alt="Sh.M Network and IT Suite icon" width="140">

**A modular desktop workstation for network and IT administration, diagnostics, and authorized security testing.**

[Download for Windows](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/releases/latest) · [All releases](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/releases) · [Website](https://shayanmonavari.ir)

| Latest release | Platform | Stack | License |
| --- | --- | --- | --- |
| v3.4.0 | Windows 10/11 · Linux x86_64 (AppImage/tar.gz) · macOS (unsigned zip) | Python 3.12/3.13 · PySide6 · SQLite | MIT |

</div>

<div dir="rtl" align="right">

**Sh.M Network & IT Suite** ایستگاه کاری دسکتاپ ماژولار برای مدیریت و عیب‌یابی شبکه و فناوری اطلاعات است؛ ساخته‌شده با Python و PySide6 توسط **شایان منوری (Shayan Monavari)** از **Sh.M**. ابزارهای شبکه، DNS و TLS، کشف مجاز دستگاه و سرویس، SSH، ثبت رویداد و گزارش‌گیری را در یک رابط تیره و چندزبانه کنار هم می‌گذارد و تاریخچه بررسی‌ها را در SQLite نگه می‌دارد.

</div>

## Contents

- [Features](#features) · [قابلیت‌ها](#قابلیت‌ها)
- [Download](#download) · [دانلود](#دانلود)
- [Install and run](#install-and-run) · [نصب و اجرا](#نصب-و-اجرا)
- [Configuration](#configuration) · [تنظیمات](#تنظیمات)
- [Tests](#tests) · [تست](#تست)
- [Troubleshooting](#troubleshooting) · [عیب‌یابی](#عیب‌یابی)
- [Security and responsible use](#security-and-responsible-use) · [امنیت و استفاده مسئولانه](#امنیت-و-استفاده-مسئولانه)
- [Limitations](#limitations) · [محدودیت‌ها](#محدودیت‌ها)
- [Documentation](#documentation) · [مستندات](#مستندات)

## Features

- Network, DNS, and TLS diagnostics in one desktop dashboard
- Authorized device and service discovery on networks you manage
- SSH tools, audit logging, and reporting
- Modular, plugin-ready architecture — tools live in `modules/` and `plugins/`
- SQLite storage with scan and check history
- Dark, multilingual PySide6 interface with Persian RTL support
- Windows packaging with PyInstaller and Inno Setup

<div dir="rtl" align="right">

## قابلیت‌ها

- داشبورد و ابزارهای شبکه، DNS و TLS در یک محیط دسکتاپ
- کشف دستگاه‌ها و سرویس‌های شبکه در محدوده‌ای که مدیریت می‌کنید و برای آزمونش مجازید
- ابزارهای SSH، ثبت رویداد و گزارش‌گیری
- معماری ماژولار و قابل توسعه با افزونه؛ ابزارها در `modules/` و `plugins/` هستند
- پایگاه داده SQLite و ذخیره تاریخچه بررسی‌ها
- رابط کاربری تیره و چندزبانه با PySide6 و پشتیبانی فارسی راست‌به‌چپ
- بسته‌بندی ویندوز با PyInstaller و Inno Setup

</div>

## Download

| Option | Link |
| --- | --- |
| Ready-to-use Windows build (recommended) | [Latest release v3.4.0](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/releases/latest) |
| All versions | [Releases](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/releases) |
| Source ZIP | [main.zip](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/archive/refs/heads/main.zip) |

<div dir="rtl" align="right">

## دانلود

| گزینه | لینک |
| --- | --- |
| نسخه آماده ویندوز (پیشنهادی) | [آخرین Release نسخه v3.4.0](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/releases/latest) |
| همه نسخه‌ها | [Releases](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/releases) |
| ZIP کد منبع | [main.zip](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/archive/refs/heads/main.zip) |

</div>

## Install and run

### Windows — ready build

1. Download the installer from [Releases](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/releases/latest).
2. Run the setup and launch **Sh.M Network & IT Suite** from the Start menu or desktop shortcut.

### Windows — from source

Requirements: Windows 10/11 and Python 3.12 or 3.13, with **Add python.exe to PATH** enabled during Python installation.

```powershell
git clone https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite.git
cd ShM-Network-IT-Suite
```

1. Double-click **`RUN_ME.bat`** — it creates the virtual environment, installs dependencies, and launches the app.
2. Use **`run.bat`** for later launches; **`run_simple.bat`** starts directly when dependencies are already installed.
3. On error, check `logs\install_run.log` and `logs\crash.log`.

Manual equivalent:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

### Linux — from source

```bash
git clone https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite.git
cd ShM-Network-IT-Suite
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

<div dir="rtl" align="right">

## نصب و اجرا

### ویندوز — نسخه آماده

۱. نصب‌کننده را از [Releases](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/releases/latest) دانلود کنید.
۲. ستاپ را اجرا کنید و برنامه را از منوی استارت یا میان‌بر دسکتاپ باز کنید.

### ویندوز — از کد منبع

پیش‌نیاز: Windows 10/11 و Python نسخه 3.12 یا 3.13؛ هنگام نصب Python گزینه **Add python.exe to PATH** را فعال کنید.

۱. روی **`RUN_ME.bat`** دوبار کلیک کنید؛ محیط مجازی می‌سازد، وابستگی‌ها را نصب می‌کند و برنامه را اجرا می‌کند.
۲. اجراهای بعدی با **`run.bat`** سریع‌ترند و **`run_simple.bat`** وقتی وابستگی‌ها نصب‌اند برنامه را مستقیم اجرا می‌کند.
۳. در صورت خطا، `logs\install_run.log` و `logs\crash.log` را بررسی کنید.

### لینوکس — از کد منبع

دستورهای بخش Linux بالا را اجرا کنید؛ رابط گرافیکی به محیط دسکتاپ نیاز دارد.

</div>

## Configuration

- `config.json` holds application settings; review it before first run and keep credentials out of version control.
- `requirements.txt` is the full dependency set; `requirements-minimal.txt` covers a reduced install.
- Build and architecture details: [`docs/BUILD.md`](docs/BUILD.md) and [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

<div dir="rtl" align="right">

## تنظیمات

- تنظیمات برنامه در `config.json` است؛ پیش از اجرای اول آن را بررسی کنید و هیچ رمز یا کلیدی را داخل گیت نگذارید.
- `requirements.txt` مجموعه کامل وابستگی‌ها و `requirements-minimal.txt` نصب سبک‌تر است.
- جزئیات ساخت و معماری در [`docs/BUILD.md`](docs/BUILD.md) و [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) آمده است.

</div>

## Tests

```powershell
python -m unittest discover -s tests -v
```

CI runs on every push; see the [Actions tab](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/actions).

<div dir="rtl" align="right">

## تست

دستور بالا تست‌ها را اجرا می‌کند و CI با هر push در تب [Actions](https://github.com/Shayanmonavari1388/ShM-Network-IT-Suite/actions) اجرا می‌شود.

</div>

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `python` not found on Windows | Reinstall Python with **Add python.exe to PATH**, then run `RUN_ME.bat` again |
| Dependency install fails | Check `logs\install_run.log`; update pip with `python -m pip install --upgrade pip` and retry |
| App crashes at startup | Read `logs\crash.log`; confirm Python is 3.12/3.13 and the virtual environment is active |
| Discovery finds nothing | Confirm you are on the target network and your firewall allows the app; some features need administrator rights |

<div dir="rtl" align="right">

## عیب‌یابی

| مشکل | راه‌حل |
| --- | --- |
| پیدا نشدن `python` در ویندوز | Python را با گزینه **Add python.exe to PATH** دوباره نصب و `RUN_ME.bat` را اجرا کنید |
| خطای نصب وابستگی‌ها | `logs\install_run.log` را ببینید، pip را به‌روز کنید و دوباره تلاش کنید |
| بسته‌شدن برنامه هنگام شروع | `logs\crash.log` را بخوانید و نسخه Python و فعال‌بودن محیط مجازی را بررسی کنید |
| خالی‌بودن نتیجه کشف شبکه | روی شبکه مقصد باشید، فایروال را بررسی کنید؛ بعضی قابلیت‌ها دسترسی مدیر می‌خواهند |

</div>

## Security and responsible use

Only scan or test networks and systems you own or have explicit permission to assess. Keep SSH credentials and scan results private; they are stored locally in SQLite. See [`SECURITY.md`](SECURITY.md) for reporting vulnerabilities.

<div dir="rtl" align="right">

## امنیت و استفاده مسئولانه

فقط شبکه‌ها و سامانه‌هایی را بررسی کنید که مالک آن‌ها هستید یا برای آزمونشان اجازه صریح دارید. اطلاعات ورود SSH و نتایج بررسی‌ها محلی در SQLite می‌مانند و باید خصوصی نگه داشته شوند. برای گزارش آسیب‌پذیری [`SECURITY.md`](SECURITY.md) را ببینید.

</div>

## Limitations

- The packaged build targets Windows; on Linux the app runs from source and needs a desktop session.
- Discovery and some diagnostics depend on local network permissions and firewall rules, so results vary by environment.
- This is an administration and diagnostics workstation, not a replacement for dedicated enterprise monitoring.

<div dir="rtl" align="right">

## محدودیت‌ها

- نسخه بسته‌بندی‌شده برای ویندوز است؛ در لینوکس برنامه از کد منبع و با محیط دسکتاپ اجرا می‌شود.
- کشف شبکه و بعضی عیب‌یابی‌ها به مجوزهای شبکه محلی و قواعد فایروال وابسته‌اند و نتیجه در هر محیط فرق می‌کند.
- این ابزار ایستگاه کاری مدیریت و عیب‌یابی است، نه جایگزین مانیتورینگ سازمانی تخصصی.

</div>

## Documentation

- [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [LICENSE](LICENSE)
- [Build guide](docs/BUILD.md) · [Architecture](docs/ARCHITECTURE.md)
- Author: **Shayan Monavari — Sh.M** · [shayanmonavari.ir](https://shayanmonavari.ir)

## License

MIT — see [`LICENSE`](LICENSE).
