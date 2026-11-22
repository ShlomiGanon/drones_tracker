"""Selection windows: tkinter first, then a PowerShell OpenFileDialog, then
console prompts. Every window is topmost and starts in data\\input\\ (any
folder may be chosen). One file per window.
"""
import os
import shutil
import subprocess
import sys

VIDEO_FILTER_TK = [("Video files", "*.mp4 *.avi *.mov *.mkv"), ("All files", "*.*")]
VIDEO_FILTER_PS = "Video files (*.mp4;*.avi;*.mov;*.mkv)|*.mp4;*.avi;*.mov;*.mkv|All files (*.*)|*.*"

TITLE_RGB = "Step 1 of 3: Select the RGB (normal colour) video - REQUIRED"
TITLE_IR = "Step 2 of 3: Select the IR (thermal) video - OPTIONAL, Cancel to skip"
TITLE_EVENT = ("Step 3 of 3: Select the EVENT video (rendered event frames, as in the MM-UAV dataset)"
               " - OPTIONAL, Cancel to skip")
TITLE_EVENT_FOLDER_Q = "Use a folder of event frame images instead? (Yes/No)"
TITLE_EVENT_FOLDER = "Select the folder of EVENT frame images"


def _tk_ok():
    try:
        import tkinter

        r = tkinter.Tk()
        r.withdraw()
        r.destroy()
        return True
    except Exception:
        return False


def _ps_exe():
    return shutil.which("powershell") or shutil.which("pwsh")


def detect_method():
    if _tk_ok():
        return "tkinter"
    if os.name == "nt" and _ps_exe():
        return "powershell"
    return "console"


# ------------------------------------------------------------------ tkinter
class _Tk:
    def __init__(self):
        import tkinter

        self.tk = tkinter
        self.root = tkinter.Tk()
        self.root.withdraw()
        self.root.attributes("-topmost", True)

    def _fresh(self):
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.update()

    def file(self, title, initialdir):
        from tkinter import filedialog

        self._fresh()
        p = filedialog.askopenfilename(parent=self.root, title=title, initialdir=str(initialdir),
                                       filetypes=VIDEO_FILTER_TK)
        return p or None

    def folder(self, title, initialdir):
        from tkinter import filedialog

        self._fresh()
        p = filedialog.askdirectory(parent=self.root, title=title, initialdir=str(initialdir), mustexist=True)
        return p or None

    def yesno(self, title, text):
        from tkinter import messagebox

        self._fresh()
        return bool(messagebox.askyesno(title, text, parent=self.root))

    def info(self, title, text, error=False):
        from tkinter import messagebox

        self._fresh()
        (messagebox.showerror if error else messagebox.showinfo)(title, text, parent=self.root)

    def close(self):
        try:
            self.root.destroy()
        except Exception:
            pass


# ------------------------------------------------------------------ PowerShell
_PS_HEAD = (
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
    "Add-Type -AssemblyName System.Windows.Forms;"
    "$o=New-Object System.Windows.Forms.Form;$o.TopMost=$true;$o.ShowInTaskbar=$false;"
    "$o.StartPosition='CenterScreen';$o.Size=New-Object System.Drawing.Size(1,1);$o.Show();$o.Activate();"
)


def _ps_quote(s):
    return "'" + str(s).replace("'", "''") + "'"


def _ps(script):
    r = subprocess.run([_ps_exe(), "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", _PS_HEAD + script],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip()


class _PS:
    def file(self, title, initialdir):
        out = _ps("$d=New-Object System.Windows.Forms.OpenFileDialog;"
                  f"$d.Title={_ps_quote(title)};$d.InitialDirectory={_ps_quote(initialdir)};"
                  f"$d.Filter={_ps_quote(VIDEO_FILTER_PS)};$d.Multiselect=$false;"
                  "if($d.ShowDialog($o) -eq 'OK'){$d.FileName};$o.Close()")
        return out or None

    def folder(self, title, initialdir):
        out = _ps("$d=New-Object System.Windows.Forms.FolderBrowserDialog;"
                  f"$d.Description={_ps_quote(title)};$d.SelectedPath={_ps_quote(initialdir)};"
                  "if($d.ShowDialog($o) -eq 'OK'){$d.SelectedPath};$o.Close()")
        return out or None

    def yesno(self, title, text):
        out = _ps(f"$r=[System.Windows.Forms.MessageBox]::Show($o,{_ps_quote(text)},{_ps_quote(title)},'YesNo','Question');"
                  "$r;$o.Close()")
        return out.endswith("Yes")

    def info(self, title, text, error=False):
        icon = "Error" if error else "Information"
        _ps(f"[void][System.Windows.Forms.MessageBox]::Show($o,{_ps_quote(text)},{_ps_quote(title)},'OK','{icon}');$o.Close()")

    def close(self):
        pass


# ------------------------------------------------------------------ console
class _Console:
    def _ask(self, prompt):
        try:
            return input(prompt).strip().strip('"')
        except EOFError:
            return ""

    def file(self, title, initialdir):
        print(f"\n{title}\n(files are looked up in {initialdir} when no folder is given; Enter = Cancel)")
        p = self._ask("path> ")
        if not p:
            return None
        if not os.path.dirname(p):
            p = os.path.join(str(initialdir), p)
        return p

    def folder(self, title, initialdir):
        return self.file(title, initialdir)

    def yesno(self, title, text):
        print(f"\n{title}\n{text}")
        return self._ask("Yes/No> ").lower().startswith("y")

    def info(self, title, text, error=False):
        print(f"\n{'ERROR: ' if error else ''}{title}\n{text}", file=sys.stderr if error else sys.stdout)

    def close(self):
        pass


def get_ui(method=None):
    method = method or detect_method()
    if method == "tkinter":
        try:
            return _Tk(), "tkinter"
        except Exception:
            method = "powershell" if (os.name == "nt" and _ps_exe()) else "console"
    if method == "powershell":
        return _PS(), "powershell"
    return _Console(), "console"


def pick_inputs(initialdir, ui):
    """The three selection windows. Returns dict(rgb, ir, event) or None (no RGB)."""
    rgb = ui.file(TITLE_RGB, initialdir)
    if not rgb:
        ui.info("RGB video required", "No RGB video was selected. The RGB video is required; nothing was done.",
                error=True)
        return None
    ir = ui.file(TITLE_IR, initialdir)
    event = ui.file(TITLE_EVENT, initialdir)
    if not event:
        if ui.yesno("Event frames", TITLE_EVENT_FOLDER_Q):
            event = ui.folder(TITLE_EVENT_FOLDER, initialdir)
    return {"rgb": rgb, "ir": ir or None, "event": event or None}


if __name__ == "__main__":
    print("dialog method:", detect_method())
