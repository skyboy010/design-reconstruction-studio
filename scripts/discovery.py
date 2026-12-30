"""Windows fixed disk and registration discovery, adapted from design-studio-setup 1.2.0 (MIT)."""
import os, winreg, ctypes, re
from pathlib import Path
EXE = {
    'blender': 'blender.exe',
    'max': '3dsmax.exe',
    'sketchup': 'SketchUp.exe',
    'ae': 'AfterFX.exe',
    'autocad': 'accoreconsole.exe',
    'autocad_template': 'acadiso.dwt',
}
def matches(path, h):
    return path.is_absolute() and path.is_file() and (
        path.name.lower() == EXE[h].lower() if h != 'autocad_template' else path.suffix.lower() == '.dwt'
    )


def fixed_program_dirs():
    """Collect Program Files / Program Files (x86) on fixed local drives only."""
    dirs = []
    seen = set()

    def push(p):
        if p and p.is_dir():
            key = str(p.resolve()).lower()
            if key not in seen:
                seen.add(key)
                dirs.append(p)

    for env_key in ('ProgramFiles', 'ProgramFiles(x86)'):
        val = os.environ.get(env_key)
        if val:
            push(Path(val))
    local_prog = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs'
    if os.environ.get('LOCALAPPDATA'):
        push(local_prog)

    try:
        get_drive_type = ctypes.windll.kernel32.GetDriveTypeW
        for code in range(ord('C'), ord('Z') + 1):
            root_str = f'{chr(code)}:\\'
            if get_drive_type(root_str) == 3:  # DRIVE_FIXED
                drive = Path(root_str)
                push(drive / 'Program Files')
                push(drive / 'Program Files (x86)')
    except Exception:
        pass
    return dirs


def detect(overrides):
    cand = {h: [] for h in EXE}

    def add(k, path):
        if path and matches(Path(path), k):
            item = str(Path(path).resolve())
            if item not in cand[k]:
                cand[k].append(item)

    def reg(hive, key, value):
        try:
            with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                return winreg.QueryValueEx(k, value)[0]
        except OSError:
            return ''

    def enum_subkeys(hive, key):
        names = []
        try:
            with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    names.append(winreg.EnumKey(k, i))
        except OSError:
            pass
        return names

    lm = winreg.HKEY_LOCAL_MACHINE
    for hive in (lm, winreg.HKEY_CURRENT_USER):
        for k, exe in EXE.items():
            if k == 'autocad_template':
                continue
            val = reg(hive, r'SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths' + '\\' + exe, '')
            if val:
                add(k, val.strip('"'))
        uninstall = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'
        try:
            with winreg.OpenKey(hive, uninstall) as u:
                for i in range(winreg.QueryInfoKey(u)[0]):
                    path = uninstall + '\\' + winreg.EnumKey(u, i)
                    name = str(reg(hive, path, 'DisplayName'))
                    if not re.match(r'^(Blender|Autodesk (3ds Max|AutoCAD)|SketchUp|Adobe After Effects)', name, re.I):
                        continue
                    loc = reg(hive, path, 'InstallLocation')
                    if not loc:
                        continue
                    folder = Path(loc.strip('"'))
                    for k, exe in EXE.items():
                        if k == 'autocad_template':
                            continue
                        add(k, folder / exe)
                    add('ae', folder / 'Support Files' / 'AfterFX.exe')
        except OSError:
            pass

    # All-version registry discovery for 3ds Max, After Effects, and AutoCAD
    for sub in sorted(enum_subkeys(lm, r'SOFTWARE\Autodesk\3dsMax'), reverse=True):
        v = reg(lm, rf'SOFTWARE\Autodesk\3dsMax\{sub}', 'InstallDir')
        if v:
            add('max', Path(str(v).strip('"')) / EXE['max'])
    for sub in sorted(enum_subkeys(lm, r'SOFTWARE\Adobe\After Effects'), reverse=True):
        v = reg(lm, rf'SOFTWARE\Adobe\After Effects\{sub}', 'InstallPath')
        if v:
            add('ae', Path(str(v).strip('"')) / EXE['ae'])
    for ver in sorted(enum_subkeys(lm, r'SOFTWARE\Autodesk\AutoCAD'), reverse=True):
        ver_key = rf'SOFTWARE\Autodesk\AutoCAD\{ver}'
        for prod in sorted(enum_subkeys(lm, ver_key), reverse=True):
            v = reg(lm, rf'{ver_key}\{prod}', 'AcadLocation')
            if v:
                add('autocad', Path(str(v).strip('"')) / EXE['autocad'])

    # Multi-drive fixed-disk directory discovery
    dirs = fixed_program_dirs()
    masks = {
        'blender': 'Blender Foundation/Blender */blender.exe',
        'max': 'Autodesk/3ds Max */3dsmax.exe',
        'sketchup': 'SketchUp/SketchUp */SketchUp.exe',
        'ae': 'Adobe/Adobe After Effects */Support Files/AfterFX.exe',
        'autocad': 'Autodesk/AutoCAD */accoreconsole.exe',
    }
    for d in dirs:
        for k, m in masks.items():
            for f in sorted(d.glob(m), reverse=True):
                add(k, f)

    # AutoCAD metric template: prefer %LOCALAPPDATA%, fallback to Program Files UserDataCache
    local_appdata = os.environ.get('LOCALAPPDATA', '')
    if local_appdata:
        for f in sorted((Path(local_appdata) / 'Autodesk').glob('AutoCAD */R*/*/Template/acadiso.dwt'), reverse=True):
            add('autocad_template', f)
    for d in dirs:
        for f in sorted(d.glob('Autodesk/AutoCAD */UserDataCache/Template/acadiso.dwt'), reverse=True):
            add('autocad_template', f)

    prefer = {
        'max': '3ds max 2024',
        'sketchup': 'sketchup 2024',
        'autocad': 'autocad 2022',
        'ae': 'after effects 2024',
        'autocad_template': 'autocad 2022',
    }
    chosen = {}
    for k, items in cand.items():
        good = [x for x in items if prefer.get(k, '').lower() in x.lower()]
        if k == 'autocad_template' and local_appdata:
            local_good = [x for x in good if x.lower().startswith(str(Path(local_appdata).resolve()).lower())]
            if len(local_good) == 1:
                chosen[k] = local_good[0]
                continue
        chosen[k] = good[0] if len(good) == 1 else items[0] if len(items) == 1 else ''
    for item in overrides:
        k, sep, v = item.partition('=')
        if k not in EXE or not sep or (v and not matches(Path(v), k)):
            raise ValueError('Invalid --set key or absolute path: ' + k)
        chosen[k] = str(Path(v).resolve()) if v else ''
    return chosen, cand
