"""Uninstall Kosay Voice Studio. Run by the signed pythonw.exe from Windows "Apps" (no unsigned uninstaller .exe).

pythonw.exe uninstall.py [--silent] [--remove-data]
Removes the shortcuts, the Apps entry and the program folder. Personal voices, history and settings
(%LOCALAPPDATA%\\Kosay Voice Studio) are kept unless the user agrees to remove them (or --remove-data).
"""
import ctypes
import os
import shutil
import subprocess
import sys
import winreg
from pathlib import Path

NAME = "Kosay Voice Studio"
APP = Path(__file__).resolve().parent
DATA = Path(os.environ.get("LOCALAPPDATA", str(APP))) / NAME
KEYS = [r"Software\Microsoft\Windows\CurrentVersion\Uninstall\KosayVoiceStudio",
        r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{6B2C7F4E-3E0A-4C3B-9C55-4B1F0A7D2C11}_is1"]
MB_YESNO, MB_YESNOCANCEL, MB_ICONQUESTION, MB_ICONINFO = 0x4, 0x3, 0x20, 0x40
IDYES, IDNO = 6, 7


def ask(text, flags):
    return ctypes.windll.user32.MessageBoxW(None, text, NAME, flags | 0x00010000)  # MB_SETFOREGROUND


def shortcuts():
    found = []
    for env, sub in (("USERPROFILE", r"Desktop"), ("APPDATA", r"Microsoft\Windows\Start Menu\Programs")):
        base = os.environ.get(env)
        if base:
            found.append(Path(base) / sub / f"{NAME}.lnk")
    try:  # the real Desktop folder (it may be redirected, e.g. to OneDrive)
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0:
            found.append(Path(buf.value) / f"{NAME}.lnk")
    except OSError:
        pass
    return found


def main():
    silent = "--silent" in sys.argv
    remove_data = "--remove-data" in sys.argv
    if not silent:
        if ask("هل تريد إزالة Kosay Voice Studio من هذا الجهاز؟\n\nRemove Kosay Voice Studio from this computer?",
               MB_YESNO | MB_ICONQUESTION) != IDYES:
            return
        if DATA.is_dir():
            answer = ask("هل تحذف أيضًا أصواتك الشخصية والتاريخ والإعدادات؟\nاضغط «لا» للاحتفاظ بها.\n\n"
                         "Also delete your personal voices, history and settings? Press No to keep them.",
                         MB_YESNOCANCEL | MB_ICONQUESTION)
            if answer not in (IDYES, IDNO):
                return
            remove_data = answer == IDYES

    for link in shortcuts():
        try:
            link.unlink()
        except FileNotFoundError:
            pass
    for key in KEYS:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
        except FileNotFoundError:
            pass
    if remove_data:
        shutil.rmtree(DATA, ignore_errors=True)

    # Remove everything except the running Python now; cmd.exe removes the rest once this process has exited.
    for item in APP.iterdir():
        if item.name != "python":
            shutil.rmtree(item, ignore_errors=True) if item.is_dir() else item.unlink(missing_ok=True)
    # A plain string: a list would be re-quoted with \" which cmd.exe does not understand.
    command = (f'cmd.exe /d /c "for /l %i in (1,1,15) do (if exist "{APP}" (ping -n 2 127.0.0.1 >nul '
               f'& rmdir /s /q "{APP}"))"')
    subprocess.Popen(command, cwd=str(APP.parent), close_fds=True,
                     creationflags=0x08000000 | 0x00000200)  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    if not silent:
        ask("أُزيل Kosay Voice Studio." + ("" if remove_data else "\nأصواتك وإعداداتك محفوظة.") +
            "\n\nKosay Voice Studio was removed.", MB_ICONINFO)


if __name__ == "__main__":
    main()
