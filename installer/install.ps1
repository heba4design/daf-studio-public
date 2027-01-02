# Daf Studio installer (Windows 10/11). INSTALL.bat starts it.
# A small window shows the steps; the work runs on a second thread so the window stays responsive.
# Everything goes into one folder (default %USERPROFILE%\DafStudio). Its data\ folder (songs, models)
# is kept when a newer version is installed over it, and every finished step is skipped, so running
# it again continues where it stopped.
param(
    [switch]$Auto,              # tests: start at once and close at the end
    [string]$InstallDir = "",
    [string]$ShortcutDir = "",  # tests: where the shortcuts go (default: desktop + start menu)
    [string]$Snapshot = ""      # tests: folder for pictures of the window
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

if (-not $InstallDir) { $InstallDir = Join-Path $env:USERPROFILE "DafStudio" }
$Data = Join-Path $InstallDir "data"
$P = @{
    Src         = (Split-Path -Parent $PSScriptRoot)
    InstallDir  = $InstallDir
    Data        = $Data
    Bin         = (Join-Path $Data "bin")
    Logs        = (Join-Path $Data "logs")
    Downloads   = (Join-Path $Data "downloads")
    LogFile     = (Join-Path $Data "logs\install.log")
    Venv        = (Join-Path $Data "venv")
    Py          = (Join-Path $Data "venv\Scripts\python.exe")
    Uv          = (Join-Path $Data "bin\uv.exe")
    UvUrls      = @("https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip")
    FfUrls      = @("https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.zip",
                    "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip")
    Torch       = @("torch==2.14.1", "torchaudio==2.11.0")
    NeedGB      = 10
    ShortcutDir = $ShortcutDir
    OwnCache    = (-not $env:UV_CACHE_DIR)
}
# the installer's own tools and Python, never what else happens to be on this PC
if (-not $env:UV_CACHE_DIR) { $env:UV_CACHE_DIR = Join-Path $Data "cache\uv" }
if (-not $env:UV_PYTHON_INSTALL_DIR) { $env:UV_PYTHON_INSTALL_DIR = Join-Path $Data "python" }
$env:UV_PYTHON_PREFERENCE = "only-managed"
$env:UV_NO_CONFIG = "1"
$env:DAF_DATA_DIR = $Data
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

$Titles = @(
    "نسخ ملفات البرنامج",
    "تنزيل أداة التثبيت",
    "تنزيل برنامج الصوت والفيديو (ffmpeg)",
    "تثبيت بايثون",
    "تثبيت PyTorch، وهذي أطول خطوة",
    "تثبيت باقي المكتبات",
    "تنزيل نماذج الذكاء الاصطناعي (تقريباً 1.6 جيجا)",
    "إنشاء أيقونة «استوديو الدف»",
    "تنظيف الملفات المؤقتة"
)

# shown before the install starts: the install button works only after the box under it is ticked
$NoticeText = @"
تنبيه مهم قبل التثبيت

١. البرنامج دف وتصفيق فقط: يشيل الموسيقى من الأغنية، ويحط بدالها ضربات دف وتصفيق أيادي حقيقية، بدون أي آلة ثانية، وبدون جلاجل، وبدون أي صوت مصنّع بالكمبيوتر.

٢. البرنامج يشتغل بالذكاء الاصطناعي، فممكن يصير فيه أخطاء أو تبقى بقايا موسيقى خفيفة. وكل شخص مرجعه أذنه: إذا سمع أي أثر لموسيقى، فالأولى يترك المقطع أو يقصّه.

٣. نيّة ناشر البرنامج الإفادة: إن الناس يستبدلون الأغاني اللي فيها موسيقى في الأعراس والاحتفالات بدف حلال.

٤. حكم الدف والتصفيق: جاء في الحديث «فصلُ ما بين الحرام والحلال الدف والصوت» في إعلان النكاح (رواه الترمذي وحسّنه)، وضُرب الدف في بيت النبي صلى الله عليه وسلم يوم العيد (رواه البخاري ومسلم). ودف النساء في العرس مستحب عند جمهور الفقهاء، واختلفوا فيه للرجال وفي غير العرس:
- الشيخ ابن عثيمين: ينهى الرجال عن الدف، وقال في التصفيق في الحفلات إن تركه أولى وأحسن، لكنه ليس بحرام.
- اللجنة الدائمة للإفتاء: الدف إنما يجوز للنساء في حفل الزواج، أما الرجال فلا يجوز لهم.
وما وجدنا عند أحد من العلماء المذكورين إباحة الدف في كل وقت. التفاصيل والمصادر في صفحة «عن الموقع» داخل البرنامج، والفتوى يُرجع فيها لأهل العلم.

٥. إضافة الدف ما تخلي سماع الأغنية حلال. فيه أغاني كلماتها تخالف الدين: حلف بغير الله، أو كلمات شركية، أو معتقدات خاطئة مثل التنجيم والأبراج وقراءة الفنجان. فالانتباه للكلمات لازم، والأغنية اللي كلماتها مخالفة تُترك ولو صار معها دف.

٦. الاستخدام شخصي فقط، ونشر أي أغنية صادرة من البرنامج ممنوع تماماً: لا رفع على المنصات، ولا مشاركة عامة، ولا بيع.

٧. ناشر البرنامج بريء الذمة من كل شخص يستخدمه بطريقة محرّمة، والمسؤولية على من يستخدمه. والغرض الأكبر منه الإفادة.
"@

# ============================================================================ the work (second thread)
$Worker = {
    param($sync, $P)
    $ErrorActionPreference = "Stop"

    function Log([string]$m) {
        $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m
        Add-Content -LiteralPath $P.LogFile -Value $line -Encoding UTF8
    }

    function Tail([string]$path) {
        # last line of a file another program is still writing
        try {
            if (-not (Test-Path -LiteralPath $path)) { return "" }
            $fs = [System.IO.File]::Open($path, "Open", "Read", "ReadWrite")
            try {
                $n = [Math]::Min(4096, $fs.Length)
                if ($n -le 0) { return "" }
                [void]$fs.Seek(-$n, "End")
                $buf = New-Object byte[] $n
                [void]$fs.Read($buf, 0, $n)
            } finally { $fs.Close() }
            $lines = @([System.Text.Encoding]::UTF8.GetString($buf) -split "[`r`n]+" | Where-Object { $_.Trim() })
            if ($lines.Count) { return $lines[-1].Trim() }
        } catch { }
        return ""
    }

    function Q([string]$a) {
        if ($a -match '[\s"]') { return '"' + ($a -replace '"', '\"') + '"' }
        return $a
    }

    function Run([string]$exe, [string[]]$argv, [string]$what, [int]$tries = 1, [string]$watch = "") {
        $code = -1
        for ($t = 1; $t -le $tries; $t++) {
            if ($sync.Cancel) { throw "cancelled" }
            $out = Join-Path $P.Logs "step-out.txt"
            $err = Join-Path $P.Logs "step-err.txt"
            Remove-Item -LiteralPath $out, $err -ErrorAction SilentlyContinue
            $line = ($argv | ForEach-Object { Q $_ }) -join " "
            Log "RUN $exe $line"
            # (not $p: PowerShell names ignore case, so $p would hide the settings in $P)
            $proc = Start-Process -FilePath $exe -ArgumentList $line -WorkingDirectory $P.InstallDir -WindowStyle Hidden `
                -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
            $null = $proc.Handle  # keeps the exit code readable
            $sync.Proc = $proc
            while (-not $proc.HasExited) {
                Start-Sleep -Milliseconds 400
                if ($sync.Cancel) { try { $proc.Kill() } catch { }; throw "cancelled" }
                if ($watch) {
                    if (Test-Path -LiteralPath $watch) { $sync.Detail = "{0:N0} MB" -f ((Get-Item -LiteralPath $watch).Length / 1MB) }
                } else {
                    $l = Tail $err
                    if (-not $l) { $l = Tail $out }
                    if ($l) { $sync.Detail = $l }
                }
            }
            $proc.WaitForExit()
            $code = $proc.ExitCode
            $sync.Proc = $null
            foreach ($f in $out, $err) {
                if (Test-Path -LiteralPath $f) { Get-Content -LiteralPath $f -Encoding UTF8 | Add-Content -LiteralPath $P.LogFile -Encoding UTF8 }
            }
            Log "exit $code"
            if ($code -eq 0) { return }
            if ($t -lt $tries) { $sync.Detail = "retry $($t + 1) / $tries ..."; Start-Sleep -Seconds 5 }
        }
        throw "$what|$code"
    }

    function PyOut([string]$code) {
        $old = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try { return [string](& $P.Py -c $code 2>$null | Select-Object -Last 1) }
        catch { return "" }
        finally { $ErrorActionPreference = $old }
    }

    function Download([string[]]$urls, [string]$dst, [string]$what) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
        $curl = Join-Path $env:SystemRoot "System32\curl.exe"
        foreach ($u in $urls) {
            Remove-Item -LiteralPath $dst -ErrorAction SilentlyContinue
            try {
                if (Test-Path -LiteralPath $curl) {
                    Run $curl @("-L", "--fail", "-sS", "--retry", "3", "--retry-delay", "5", "--connect-timeout", "30", "-o", $dst, $u) $what 2 $dst
                } else {
                    $cmd = "`$ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri '$u' -OutFile '$dst'"
                    Run "powershell.exe" @("-NoProfile", "-Command", $cmd) $what 2 $dst
                }
                if ((Test-Path -LiteralPath $dst) -and ((Get-Item -LiteralPath $dst).Length -gt 1MB)) { return }
            } catch {
                if ($sync.Cancel) { throw }
                Log "download failed: $u"
            }
        }
        throw "download|$what"
    }

    function Expand([string]$zip, [string]$dest) {
        if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
        New-Item -ItemType Directory -Force -Path $dest | Out-Null
        $tar = Join-Path $env:SystemRoot "System32\tar.exe"
        if (Test-Path -LiteralPath $tar) { Run $tar @("-xf", $zip, "-C", $dest) "unzip" 1 }
        else { Expand-Archive -LiteralPath $zip -DestinationPath $dest -Force }
    }

    $LinkCode = @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;

namespace DafStudio {
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    class ShellLink { }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
    interface IShellLinkW {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszFile, int cch, IntPtr pfd, int fFlags);
        void GetIDList(out IntPtr ppidl);
        void SetIDList(IntPtr pidl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszName, int cch);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string pszName);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszDir, int cch);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string pszDir);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszArgs, int cch);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string pszArgs);
        void GetHotkey(out short pwHotkey);
        void SetHotkey(short wHotkey);
        void GetShowCmd(out int piShowCmd);
        void SetShowCmd(int iShowCmd);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszIconPath, int cch, out int piIcon);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string pszIconPath, int iIcon);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string pszPathRel, int dwReserved);
        void Resolve(IntPtr hwnd, int fFlags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string pszFile);
    }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
    interface IPropertyStore {
        void GetCount(out uint cProps);
        void GetAt(uint iProp, out PropKey pkey);
        void GetValue(ref PropKey key, out PropVar pv);
        void SetValue(ref PropKey key, ref PropVar pv);
        void Commit();
    }

    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    struct PropKey { public Guid fmtid; public uint pid; }

    [StructLayout(LayoutKind.Sequential)]
    struct PropVar { public ushort vt; public ushort r1; public ushort r2; public ushort r3; public IntPtr p; public IntPtr p2; }

    public static class Shortcut {
        public static void Create(string lnk, string target, string args, string workDir, string icon, string description, int showCmd, string appId) {
            IShellLinkW link = (IShellLinkW)new ShellLink();
            link.SetPath(target);
            if (!string.IsNullOrEmpty(args)) { link.SetArguments(args); }
            link.SetWorkingDirectory(workDir);
            if (!string.IsNullOrEmpty(icon)) { link.SetIconLocation(icon, 0); }
            link.SetDescription(description);
            link.SetShowCmd(showCmd);
            if (!string.IsNullOrEmpty(appId)) {
                try {  // System.AppUserModel.ID: the taskbar groups the program's window with this icon
                    IPropertyStore store = (IPropertyStore)link;
                    PropKey key = new PropKey();
                    key.fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");
                    key.pid = 5;
                    PropVar v = new PropVar();
                    v.vt = 31;  // VT_LPWSTR
                    v.p = Marshal.StringToCoTaskMemUni(appId);
                    try { store.SetValue(ref key, ref v); store.Commit(); }
                    finally { Marshal.FreeCoTaskMem(v.p); }
                } catch { }
            }
            ((IPersistFile)link).Save(lnk, true);
        }

        public static string Target(string lnk) {
            IShellLinkW link = (IShellLinkW)new ShellLink();
            ((IPersistFile)link).Load(lnk, 0);
            StringBuilder sb = new StringBuilder(1024);
            link.GetPath(sb, sb.Capacity, IntPtr.Zero, 0);
            return sb.ToString();
        }
    }
}
'@

    function PickIndex {
        # the PyTorch build that fits the graphics card (cu130: RTX 50xx, cu126: older NVIDIA, cpu: no NVIDIA)
        if ($env:DAF_TORCH_INDEX) { return $env:DAF_TORCH_INDEX }
        $smi = Join-Path $env:SystemRoot "System32\nvidia-smi.exe"
        if (-not (Test-Path -LiteralPath $smi)) {
            $c = Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue
            $smi = if ($c) { $c.Source } else { "" }
        }
        $name = ""; $cap = 0.0; $drv = 0.0
        if ($smi) {
            $old = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            try {
                $line = [string](& $smi --query-gpu=name,compute_cap,driver_version --format=csv,noheader 2>$null | Select-Object -First 1)
                $parts = @($line -split ",\s*")
                if ($parts.Count -ge 3) {
                    $name = $parts[0]
                    [void][double]::TryParse($parts[1], [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$cap)
                    [void][double]::TryParse(($parts[2] -split "\.")[0], [ref]$drv)
                }
                if (-not $name) { $name = [string](& $smi --query-gpu=name --format=csv,noheader 2>$null | Select-Object -First 1) }
            } catch { } finally { $ErrorActionPreference = $old }
        }
        if (-not $name) {
            $vc = Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "NVIDIA" } | Select-Object -First 1
            if ($vc) { $name = [string]$vc.Name }
        }
        Log "graphics card: '$name' compute $cap driver $drv"
        if (-not $name -or $name -notmatch "NVIDIA|GeForce|RTX|GTX|Quadro|Tesla") { $sync.Note = "cpu"; return "cpu" }
        if ($cap -gt 0 -and $cap -lt 5) { $sync.Note = "cpu"; return "cpu" }
        $idx = "cu126"
        if ($cap -ge 10 -or ($cap -eq 0 -and $name -match "RTX\s*50")) { $idx = "cu130" }
        $need = 560
        if ($idx -eq "cu130") { $need = 580 }
        if ($drv -gt 0 -and $drv -lt $need) { $sync.Note = "driver" }
        return $idx
    }

    $steps = @(
        {   # 0: the unzipped folder -> the program folder (the code is replaced, data\ is kept)
            if (-not (Test-Path -LiteralPath (Join-Path $P.Src "app\server.py"))) { throw "files|" }
            $root = [System.IO.Path]::GetPathRoot($P.InstallDir)
            $free = (New-Object System.IO.DriveInfo($root)).AvailableFreeSpace / 1GB
            Log ("free space on {0}: {1:N1} GB" -f $root, $free)
            if ($free -lt $P.NeedGB -and -not (Test-Path -LiteralPath $P.Py)) { throw ("space|{0:N1}" -f $free) }
            $same = (Resolve-Path -LiteralPath $P.Src).Path.TrimEnd("\") -eq (Resolve-Path -LiteralPath $P.InstallDir).Path.TrimEnd("\")
            if (-not $same) {
                foreach ($d in "app", "web", "library", "installer") {
                    $dst = Join-Path $P.InstallDir $d
                    if (Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Recurse -Force }
                    Copy-Item -LiteralPath (Join-Path $P.Src $d) -Destination $dst -Recurse -Force
                }
                foreach ($f in "INSTALL.bat", "START.bat", "README.md", "requirements.txt") {
                    $s = Join-Path $P.Src $f
                    if (Test-Path -LiteralPath $s) { Copy-Item -LiteralPath $s -Destination (Join-Path $P.InstallDir $f) -Force }
                }
            }
            # files that came in a downloaded zip would ask "are you sure?" every time they start
            Get-ChildItem -LiteralPath $P.InstallDir -Recurse -File -ErrorAction SilentlyContinue |
                Where-Object { -not $_.FullName.StartsWith($P.Data) } | Unblock-File -ErrorAction SilentlyContinue
        },
        {   # 1: uv, which installs Python and the libraries
            if (Test-Path -LiteralPath $P.Uv) { return }
            New-Item -ItemType Directory -Force -Path $P.Bin | Out-Null
            if ($env:DAF_TEST_UV_EXE) { Copy-Item -LiteralPath $env:DAF_TEST_UV_EXE -Destination $P.Uv; return }
            $zip = Join-Path $P.Downloads "uv.zip"
            Download $P.UvUrls $zip "uv"
            $x = Join-Path $P.Downloads "uv"
            Expand $zip $x
            $exe = Get-ChildItem -LiteralPath $x -Recurse -Filter "uv.exe" | Select-Object -First 1
            if (-not $exe) { throw "download|uv" }
            Copy-Item -LiteralPath $exe.FullName -Destination $P.Uv
        },
        {   # 2: ffmpeg (reads every audio / video file)
            $ff = Join-Path $P.Data "ffmpeg\bin"
            if ((Test-Path -LiteralPath (Join-Path $ff "ffmpeg.exe")) -and (Test-Path -LiteralPath (Join-Path $ff "ffprobe.exe"))) { return }
            New-Item -ItemType Directory -Force -Path $ff | Out-Null
            $from = $env:DAF_TEST_FFMPEG_BIN
            if (-not $from) {
                $zip = Join-Path $P.Downloads "ffmpeg.zip"
                Download $P.FfUrls $zip "ffmpeg"
                $x = Join-Path $P.Downloads "ffmpeg"
                Expand $zip $x
                $exe = Get-ChildItem -LiteralPath $x -Recurse -Filter "ffmpeg.exe" | Select-Object -First 1
                if (-not $exe) { throw "download|ffmpeg" }
                $from = $exe.DirectoryName
            }
            Get-ChildItem -LiteralPath $from -File | Where-Object { $_.Name -ne "ffplay.exe" -and ($_.Extension -eq ".exe" -or $_.Extension -eq ".dll") } |
                ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $ff -Force }
        },
        {   # 3: Python 3.12 in its own folder
            if (Test-Path -LiteralPath $P.Py) {
                if ((PyOut "import sys; print('%d.%d' % sys.version_info[:2])") -eq "3.12") { return }
                Remove-Item -LiteralPath $P.Venv -Recurse -Force
            }
            Run $P.Uv @("python", "install", "3.12") "python" 3
            Run $P.Uv @("venv", "--python", "3.12", $P.Venv) "python" 2
        },
        {   # 4: PyTorch, the build for this graphics card (the biggest download)
            $idx = PickIndex
            $sync.Index = $idx
            $want = "2.14.1+$idx 2.11.0+$idx"
            if ((PyOut "import torch, torchaudio; print(torch.__version__, torchaudio.__version__)") -eq $want) { return }
            Run $P.Uv (@("pip", "install", "--python", $P.Py) + $P.Torch + @("--index-url", "https://download.pytorch.org/whl/$idx")) "torch" 3
        },
        {   # 5: everything else (audio, AI, web)
            $cons = Join-Path $P.Data "constraints.txt"
            Set-Content -LiteralPath $cons -Value $P.Torch -Encoding ASCII
            Run $P.Uv @("pip", "install", "--python", $P.Py, "-r", (Join-Path $P.InstallDir "requirements.txt"), "-c", $cons) "libs" 3
        },
        {   # 6: the AI models, so the first song starts at once
            Run $P.Py @("-m", "app.prefetch") "models" 3
        },
        {   # 7: the icon on the desktop and in the start menu
            # (through IShellLinkW: WScript.Shell cannot save an Arabic file name when Windows is set to English)
            $dirs = @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs"))
            if ($P.ShortcutDir) { $dirs = @($P.ShortcutDir) }
            $target, $targs, $show = (Join-Path $P.InstallDir "START.bat"), "", 7
            $pyw = Join-Path $P.Venv "Scripts\pythonw.exe"
            if (Test-Path -LiteralPath $pyw) { $target, $targs, $show = $pyw, "-m app.desktop", 1 }
            $icon = Join-Path $P.InstallDir "installer\daf.ico"
            if (-not (Test-Path -LiteralPath $icon)) { $icon = "" }
            if (-not ("DafStudio.Shortcut" -as [type])) { Add-Type -TypeDefinition $LinkCode }
            $made = 0
            foreach ($d in $dirs) {
                if (-not $d) { continue }
                try {
                    New-Item -ItemType Directory -Force -Path $d | Out-Null
                    $lnk = Join-Path $d "استوديو الدف.lnk"
                    [DafStudio.Shortcut]::Create($lnk, $target, $targs, $P.InstallDir, $icon, "استوديو الدف", $show, "DafStudio.App")
                    if (Test-Path -LiteralPath $lnk) { $made++; Log "shortcut: $lnk" }
                } catch { Log ("shortcut failed in {0}: {1}" -f $d, $_.Exception.Message) }
            }
            if (-not $made) { $sync.NoIcon = $true }
        },
        {   # 8: the downloaded packages are not needed any more (frees several GB)
            try { if ($P.OwnCache -and (Test-Path -LiteralPath $P.Uv)) { Run $P.Uv @("cache", "clean") "cleanup" 1 } } catch { Log "cache clean skipped" }
            Remove-Item -LiteralPath $P.Downloads -Recurse -Force -ErrorAction SilentlyContinue
        }
    )

    try {
        New-Item -ItemType Directory -Force -Path $P.Logs | Out-Null
        Log ("=== Daf Studio install from {0} to {1} (from step {2})" -f $P.Src, $P.InstallDir, $sync.StartAt)
        for ($i = [int]$sync.StartAt; $i -lt $steps.Count; $i++) {
            $sync.Step = $i
            $sync.StepStart = [DateTime]::Now
            $sync.Detail = ""
            Log "== step $i"
            & $steps[$i]
        }
        $sync.Step = $steps.Count
        $sync.Result = "ok"
        Log "=== done"
    } catch {
        $sync.ErrorMsg = [string]$_.Exception.Message
        if ($sync.Cancel) { $sync.Result = "cancelled" } else { $sync.Result = "error" }
        try { Log ("ERROR: " + $sync.ErrorMsg); Log ([string]$_.ScriptStackTrace) } catch { }
    } finally {
        $sync.Finished = $true
    }
}

# ============================================================================ the window
$cBg = [System.Drawing.Color]::FromArgb(28, 23, 18)
$cText = [System.Drawing.Color]::FromArgb(244, 237, 227)
$cMuted = [System.Drawing.Color]::FromArgb(169, 153, 138)
$cGold = [System.Drawing.Color]::FromArgb(224, 169, 63)
$cOk = [System.Drawing.Color]::FromArgb(99, 197, 149)
$cBad = [System.Drawing.Color]::FromArgb(230, 107, 88)

function New-Label([string]$text, [int]$x, [int]$y, [int]$w, [int]$h, [float]$size = 10.5, [string]$style = "Regular") {
    $l = New-Object System.Windows.Forms.Label
    $l.Text = $text
    $l.Location = New-Object System.Drawing.Point($x, $y)
    $l.Size = New-Object System.Drawing.Size($w, $h)
    $l.Font = New-Object System.Drawing.Font("Segoe UI", $size, [System.Drawing.FontStyle]$style)
    $l.ForeColor = $cText
    $l.BackColor = [System.Drawing.Color]::Transparent
    $form.Controls.Add($l)
    return $l
}

function New-Button([string]$text, [int]$x, [int]$w, [bool]$primary) {
    $b = New-Object System.Windows.Forms.Button
    $b.Text = $text
    $b.Location = New-Object System.Drawing.Point($x, 516)
    $b.Size = New-Object System.Drawing.Size($w, 38)
    $b.FlatStyle = "Flat"
    $b.Font = New-Object System.Drawing.Font("Segoe UI", 10.5, [System.Drawing.FontStyle]::Bold)
    $b.Cursor = [System.Windows.Forms.Cursors]::Hand
    if ($primary) {
        $b.BackColor = $cGold; $b.ForeColor = [System.Drawing.Color]::FromArgb(16, 13, 10); $b.FlatAppearance.BorderSize = 0
    } else {
        $b.BackColor = [System.Drawing.Color]::FromArgb(36, 30, 23); $b.ForeColor = $cText
        $b.FlatAppearance.BorderColor = [System.Drawing.Color]::FromArgb(51, 41, 31)
    }
    $form.Controls.Add($b)
    return $b
}

$form = New-Object System.Windows.Forms.Form
$form.Text = "تثبيت استوديو الدف"
$form.ClientSize = New-Object System.Drawing.Size(640, 572)
$form.StartPosition = "CenterScreen"
$form.FormBorderStyle = "FixedSingle"
$form.MaximizeBox = $false
$form.RightToLeft = [System.Windows.Forms.RightToLeft]::Yes
$form.RightToLeftLayout = $true
$form.BackColor = $cBg
$form.ForeColor = $cText
$form.Font = New-Object System.Drawing.Font("Segoe UI", 10.5)
$icoPath = Join-Path $PSScriptRoot "daf.ico"
if (Test-Path -LiteralPath $icoPath) { $form.Icon = New-Object System.Drawing.Icon($icoPath) }

$lTitle = New-Label "تثبيت استوديو الدف" 24 16 592 40 18 "Bold"
$lTitle.ForeColor = $cGold
$lIntro = New-Label ("يثبّت البرنامج على هذا الكمبيوتر مرة وحدة، وبعدها يشتغل بدون إنترنت (إلا التحميل من الروابط). " +
    "يحتاج تنزيل تقريباً 5 جيجا ومساحة 10 جيجا، وممكن ياخذ من ربع ساعة لساعة حسب سرعة النت.") 24 60 592 52 10
$lIntro.ForeColor = $cMuted
$lWhere = New-Label "مكان البرنامج:" 24 116 110 22 9.5
$lWhere.ForeColor = $cMuted
$lPath = New-Label $InstallDir 134 116 482 22 9.5
$lPath.RightToLeft = [System.Windows.Forms.RightToLeft]::No
$lPath.TextAlign = "MiddleRight"
$lPath.AutoEllipsis = $true
$lPath.ForeColor = $cMuted

$StepLabels = @()
for ($k = 0; $k -lt $Titles.Count; $k++) {
    $StepLabels += New-Label ("○   " + $Titles[$k]) 36 (152 + $k * 30) 580 28 10.5
    $StepLabels[$k].ForeColor = $cMuted
}

$tNotice = New-Object System.Windows.Forms.TextBox
$tNotice.Multiline = $true
$tNotice.ReadOnly = $true
$tNotice.ScrollBars = "Vertical"
$tNotice.RightToLeft = [System.Windows.Forms.RightToLeft]::Yes
$tNotice.Location = New-Object System.Drawing.Point(24, 148)
$tNotice.Size = New-Object System.Drawing.Size(592, 300)
$tNotice.BackColor = [System.Drawing.Color]::FromArgb(36, 30, 23)
$tNotice.ForeColor = $cText
$tNotice.BorderStyle = "FixedSingle"
$tNotice.Font = New-Object System.Drawing.Font("Segoe UI", 10)
$tNotice.Text = ($NoticeText.Trim() -replace "`r?`n", "`r`n")
$tNotice.TabStop = $false
$form.Controls.Add($tNotice)

$cAgree = New-Object System.Windows.Forms.CheckBox
$cAgree.Text = "قرأت التنبيه، وألتزم إن الاستخدام شخصي وما أنشر أي أغنية صادرة من البرنامج"
$cAgree.Location = New-Object System.Drawing.Point(24, 458)
$cAgree.Size = New-Object System.Drawing.Size(592, 48)
$cAgree.ForeColor = $cText
$cAgree.BackColor = [System.Drawing.Color]::Transparent
$cAgree.Font = New-Object System.Drawing.Font("Segoe UI", 10.5, [System.Drawing.FontStyle]::Bold)
$cAgree.Cursor = [System.Windows.Forms.Cursors]::Hand
$form.Controls.Add($cAgree)
foreach ($l in $StepLabels) { $l.Visible = $false }

$bar = New-Object System.Windows.Forms.ProgressBar
$bar.Location = New-Object System.Drawing.Point(24, 430)
$bar.Size = New-Object System.Drawing.Size(592, 12)
$bar.Maximum = $Titles.Count * 10
$bar.RightToLeftLayout = $true
$form.Controls.Add($bar)

$lStatus = New-Label "" 24 450 592 40 10.5 "Bold"
$lDetail = New-Label "" 24 490 592 20 8.5
$lDetail.RightToLeft = [System.Windows.Forms.RightToLeft]::No
$lDetail.TextAlign = "MiddleRight"
$lDetail.ForeColor = $cMuted
$lDetail.Font = New-Object System.Drawing.Font("Consolas", 8.5)

$bStart = New-Button "ابدأ التثبيت" 24 170 $true
$bOpen = New-Button "افتح استوديو الدف" 24 190 $true
$bRetry = New-Button "حاول مرة ثانية" 24 170 $true
$bLog = New-Button "افتح السجل" 206 130 $false
$bClose = New-Button "إغلاق" 486 130 $false
$bOpen.Visible = $false; $bRetry.Visible = $false; $bLog.Visible = $false
$bar.Visible = $false; $lStatus.Visible = $false; $lDetail.Visible = $false
# the install button looks off (not gold) until the notice is agreed to
function Paint-Start {
    $bStart.Enabled = $cAgree.Checked
    if ($cAgree.Checked) { $bStart.BackColor = $cGold; $bStart.ForeColor = [System.Drawing.Color]::FromArgb(16, 13, 10) }
    else { $bStart.BackColor = [System.Drawing.Color]::FromArgb(60, 50, 38); $bStart.ForeColor = $cMuted }
}
Paint-Start
$cAgree.Add_CheckedChanged({ Paint-Start })

$sync = [hashtable]::Synchronized(@{ Step = -1; StartAt = 0; Finished = $false; Result = ""; ErrorMsg = ""; Detail = "";
                                     Cancel = $false; Proc = $null; Note = ""; Index = ""; NoIcon = $false; StepStart = [DateTime]::Now })
$script:running = $false
$script:snapped = $false
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 300

function Snap([string]$name) {
    if (-not $Snapshot) { return }
    try {
        New-Item -ItemType Directory -Force -Path $Snapshot | Out-Null
        $form.Refresh()
        [System.Windows.Forms.Application]::DoEvents()
        $r = $form.Bounds
        $bmp = New-Object System.Drawing.Bitmap($r.Width, $r.Height)
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.CopyFromScreen($r.Location, [System.Drawing.Point]::Empty, $r.Size)
        $bmp.Save((Join-Path $Snapshot "$name.png"), [System.Drawing.Imaging.ImageFormat]::Png)
        $g.Dispose(); $bmp.Dispose()
    } catch { }
}

function Show-Steps {
    $i = [int]$sync.Step
    for ($k = 0; $k -lt $Titles.Count; $k++) {
        $l = $StepLabels[$k]
        if ($k -lt $i -or $sync.Result -eq "ok") { $l.Text = "✓   " + $Titles[$k]; $l.ForeColor = $cOk }
        elseif ($k -eq $i -and $sync.Finished) { $l.Text = "✗   " + $Titles[$k]; $l.ForeColor = $cBad }
        elseif ($k -eq $i) { $l.Text = "●   " + $Titles[$k]; $l.ForeColor = $cGold }
        else { $l.Text = "○   " + $Titles[$k]; $l.ForeColor = $cMuted }
    }
    $bar.Value = [Math]::Max(0, [Math]::Min($bar.Maximum, $i * 10))
}

function Error-Text([string]$msg) {
    $key, $info = $msg -split "\|", 2
    $tail = " التفاصيل في السجل."
    switch ($key) {
        "files"    { return "ملفات البرنامج ناقصة. الأفضل فك ضغط الملف المنزّل من جديد، وتشغيل INSTALL من المجلد الجديد." }
        "space"    { return "المساحة الفاضية في القرص $info جيجا بس، والبرنامج يحتاج تقريباً 10 جيجا. يلزم تفريغ مساحة ثم الضغط على «حاول مرة ثانية»." }
        "download" { return "تعذّر تنزيل $info. الأفضل التأكد من الإنترنت ثم الضغط على «حاول مرة ثانية»." }
        "python"   { return "تعذّر تثبيت بايثون. غالباً السبب من الإنترنت، و«حاول مرة ثانية» تكمّل من نفس المكان." + $tail }
        "torch"    { return "تعذّر تثبيت PyTorch. غالباً السبب من الإنترنت، و«حاول مرة ثانية» تكمّل من نفس المكان." + $tail }
        "libs"     { return "تعذّر تثبيت المكتبات. غالباً السبب من الإنترنت، و«حاول مرة ثانية» تكمّل من نفس المكان." + $tail }
        "models"   { return "تعذّر تنزيل نماذج الذكاء الاصطناعي. «حاول مرة ثانية» تكمّل من نفس المكان." + $tail }
        default    { return "صار خطأ: $msg." + $tail }
    }
}

function Start-Install([int]$from) {
    $sync.StartAt = $from; $sync.Step = $from; $sync.Finished = $false; $sync.Result = ""; $sync.ErrorMsg = ""
    $sync.Detail = ""; $sync.Cancel = $false; $sync.StepStart = [DateTime]::Now
    $script:rs = [runspacefactory]::CreateRunspace()
    $script:rs.ApartmentState = "STA"
    $script:rs.Open()
    $script:ps = [powershell]::Create()
    $script:ps.Runspace = $script:rs
    [void]$script:ps.AddScript($Worker.ToString()).AddArgument($sync).AddArgument($P)
    $script:handle = $script:ps.BeginInvoke()
    $script:running = $true
    $bStart.Visible = $false; $bRetry.Visible = $false; $bLog.Visible = $false
    $tNotice.Visible = $false; $cAgree.Visible = $false
    foreach ($l in $StepLabels) { $l.Visible = $true }
    $bar.Visible = $true; $lStatus.Visible = $true; $lDetail.Visible = $true
    $lStatus.ForeColor = $cText
    Show-Steps
    $timer.Start()
}

function Finish {
    $timer.Stop()
    $script:running = $false
    try { $script:ps.EndInvoke($script:handle) } catch { }
    try { $script:ps.Dispose(); $script:rs.Dispose() } catch { }
    Show-Steps
    $lDetail.Text = ""
    if ($sync.Result -eq "ok") {
        $msg = "خلص التثبيت. أيقونة «استوديو الدف» صارت على سطح المكتب وفي قائمة ابدأ."
        if ($sync.NoIcon) { $msg = "خلص التثبيت. تعذّر إنشاء الأيقونة، والبرنامج يفتح من ملف START اللي في مجلده." }
        if ($sync.Note -eq "cpu") { $msg += " ما فيه كرت شاشة NVIDIA، فالبرنامج بيشتغل على المعالج وبيكون أبطأ." }
        if ($sync.Note -eq "driver") { $msg += " تعريف كرت الشاشة قديم، وتحديثه من موقع NVIDIA يخلي البرنامج أسرع." }
        $lStatus.Text = $msg
        $lStatus.ForeColor = $cOk
        $bOpen.Visible = $true
        Snap "3-done"
    } elseif ($sync.Result -eq "error") {
        $lStatus.Text = Error-Text $sync.ErrorMsg
        $lStatus.ForeColor = $cBad
        $bRetry.Visible = $true
        $bLog.Visible = $true
        Snap "3-error"
    }
    if ($Auto) {
        try { Set-Content -LiteralPath (Join-Path $P.Logs "install-result.txt") -Value ("{0}`r`n{1}" -f $sync.Result, $sync.ErrorMsg) -Encoding UTF8 } catch { }
        $closer = New-Object System.Windows.Forms.Timer
        $closer.Interval = 1500
        $closer.Add_Tick({ $this.Stop(); $form.Close() })
        $closer.Start()
    }
}

$timer.Add_Tick({
    if ($sync.Finished) { Finish; return }
    Show-Steps
    $i = [int]$sync.Step
    if ($i -ge 0 -and $i -lt $Titles.Count) {
        $span = [DateTime]::Now - [DateTime]$sync.StepStart
        $lStatus.Text = "{0}   ·   {1:00}:{2:00}" -f $Titles[$i], [Math]::Floor($span.TotalMinutes), $span.Seconds
    }
    $d = [string]$sync.Detail
    if ($d.Length -gt 95) { $d = $d.Substring(0, 92) + "..." }
    $lDetail.Text = $d
    if ($Snapshot -and -not $script:snapped -and $i -ge 4) { $script:snapped = $true; Snap "2-progress" }
})

$bStart.Add_Click({ Start-Install 0 })
$bRetry.Add_Click({ Start-Install ([Math]::Max(0, [int]$sync.Step)) })
$bLog.Add_Click({ if (Test-Path -LiteralPath $P.LogFile) { Start-Process notepad.exe -ArgumentList ('"' + $P.LogFile + '"') } })
$bOpen.Add_Click({
    $pyw = Join-Path $P.Venv "Scripts\pythonw.exe"
    if (Test-Path -LiteralPath $pyw) { Start-Process -FilePath $pyw -ArgumentList "-m", "app.desktop" -WorkingDirectory $InstallDir }
    else { Start-Process -FilePath (Join-Path $InstallDir "START.bat") -WorkingDirectory $InstallDir -WindowStyle Minimized }
    $form.Close()
})
$bClose.Add_Click({ $form.Close() })

$form.Add_FormClosing({
    param($s, $e)
    if (-not $script:running) { return }
    $opts = [System.Windows.Forms.MessageBoxOptions]::RtlReading -bor [System.Windows.Forms.MessageBoxOptions]::RightAlign
    $r = [System.Windows.Forms.MessageBox]::Show("التثبيت ما خلص. توقيفه الحين؟ تشغيل INSTALL مرة ثانية يكمّل من نفس المكان.", "استوديو الدف",
        [System.Windows.Forms.MessageBoxButtons]::YesNo, [System.Windows.Forms.MessageBoxIcon]::Question,
        [System.Windows.Forms.MessageBoxDefaultButton]::Button2, $opts)
    if ($r -ne [System.Windows.Forms.DialogResult]::Yes) { $e.Cancel = $true; return }
    $sync.Cancel = $true
    $proc = $sync.Proc
    if ($proc) { try { $proc.Kill() } catch { } }
})

$form.Add_Shown({
    $form.Activate()
    $tNotice.Select(0, 0)
    $form.ActiveControl = $cAgree
    if ($Auto) {
        $form.TopMost = $true
        if ($Snapshot) { Start-Sleep -Milliseconds 700; [System.Windows.Forms.Application]::DoEvents() }  # after the fade-in
        Snap "1-start"
        Start-Install 0
    }
})

[void]$form.ShowDialog()
if ($script:running) {
    $sync.Cancel = $true
    try { $script:ps.Stop() } catch { }
}
