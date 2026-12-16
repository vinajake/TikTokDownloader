import csv, json, os, re, subprocess, sys, threading, queue
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import yt_dlp

APP_VERSION = "0.3.0"


def check_app_update(root, manual=False):
    """Check the latest GitHub release; show a result for manual checks."""
    if not getattr(sys, "frozen", False):
        if manual:
            messagebox.showinfo("Updates", "Update checking is available in the Windows EXE.")
        return
    try:
        import requests
        api = "https://api.github.com/repos/vinajake/TikTokDownloader/releases/latest"
        response = requests.get(api, timeout=12, headers={"Accept": "application/vnd.github+json"})
        response.raise_for_status()
        release = response.json()
        latest = (release.get("tag_name") or "").lstrip("v")

        def version_tuple(value):
            nums = re.findall(r"\\d+", value)
            return tuple(int(x) for x in nums[:3]) if nums else (0,)

        if not latest:
            raise RuntimeError("GitHub did not return a release version.")
        if version_tuple(latest) <= version_tuple(APP_VERSION):
            if manual:
                messagebox.showinfo("You're up to date",
                    f"You are using TikTok Downloader {APP_VERSION}. The latest release is {latest}.")
            return

        asset = next((a for a in release.get("assets", []) if a.get("name") == "TikTokDownloader.exe"), None)
        if not asset:
            message = f"Version {latest} is published, but its Windows EXE is not attached yet."
            if manual:
                messagebox.showwarning("Update not ready", message)
            return
        if not messagebox.askyesno("Application update",
            f"TikTok Downloader {latest} is available. You have {APP_VERSION}. Download and install it now?"):
            return

        current_exe = Path(sys.executable).resolve()
        if not current_exe.is_file():
            messagebox.showerror("Update unavailable", "Could not locate the running application file.")
            return
        temp_dir = Path(os.environ.get("TEMP", str(Path.home())))
        new_exe = temp_dir / "TikTokDownloader_new.exe"
        with requests.get(asset["browser_download_url"], stream=True, timeout=90) as download:
            download.raise_for_status()
            with new_exe.open("wb") as out:
                for chunk in download.iter_content(1024 * 1024):
                    if chunk:
                        out.write(chunk)
        if new_exe.stat().st_size < 1_000_000:
            new_exe.unlink(missing_ok=True)
            messagebox.showerror("Update failed", "The downloaded application looks incomplete.")
            return

        bat = temp_dir / "tiktok_downloader_update.bat"
        script = (
            "@echo off\r\n"
            "timeout /t 2 /nobreak >nul\r\n"
            f'copy /Y "{new_exe}" "{current_exe}" >nul\r\n'
            'if errorlevel 1 (del "' + str(new_exe) + '" & exit /b 1)\r\n'
            f'start "" "{current_exe}"\r\n'
            f'del "{bat}"\r\n'
        )
        bat.write_text(script, encoding="utf-8")
        subprocess.Popen(["cmd.exe", "/c", str(bat)],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        root.destroy()
    except Exception as exc:
        if manual:
            messagebox.showerror("Update check failed", f"Could not check GitHub: {exc}")
        else:
            try:
                root.after(0, lambda err=str(exc): messagebox.showwarning(
                    "Update check", f"Could not check/install an application update: {err}"))
            except Exception:
                pass


def update_engine():
    try:
        import requests
        latest = requests.get("https://pypi.org/pypi/yt-dlp/json", timeout=8).json()["info"]["version"]
        current = yt_dlp.version.__version__
        if latest != current:
            if messagebox.askyesno("Downloader update", f"yt-dlp {latest} is available (current {current}). Update now?"):
                subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"])
                messagebox.showinfo("Updated", "Downloader engine updated. Please restart the app.")
                return
    except Exception:
        pass

def records(info):
    if not isinstance(info, dict): return []
    if info.get("entries") is not None:
        result=[]
        for entry in info["entries"] or []: result.extend(records(entry))
        return result
    return [info]

def clean(info):
    caption=info.get("description") or ""
    tags=re.findall(r"(?<!\\w)#([A-Za-z0-9_]+)", caption)
    tags += [str(t).lstrip("#") for t in (info.get("tags") or [])]
    tags=list(dict.fromkeys(t for t in tags if t))
    return {"title":info.get("title") or "", "caption":caption,
      "hashtags":" ".join("#"+t for t in tags), "uploader":info.get("uploader") or "",
      "upload_date":info.get("upload_date") or "", "views":info.get("view_count") or "",
      "likes":info.get("like_count") or "", "url":info.get("webpage_url") or "",
      "video_id":info.get("id") or ""}

class App:
 def __init__(self,root):
    self.root=root; root.title("TikTok Downloader"); root.geometry("820x650")
    self.q=queue.Queue(); self.busy=False
    self.mode=tk.StringVar(value="single")
    self.folder=tk.StringVar(value=str(Path.home()/"Downloads"/"TikTok"))
    self.download=tk.BooleanVar(value=True); self.csv=tk.BooleanVar(value=True); self.json=tk.BooleanVar(value=True)
    self.status=tk.StringVar(value="Ready")
    f=ttk.Frame(root,padding=16); f.pack(fill="both",expand=True)
    ttk.Label(f,text="TikTok Downloader",font=("Segoe UI",22,"bold")).pack(anchor="w")
    ttk.Label(f,text="Download accessible videos and export titles, captions and hashtags.").pack(anchor="w",pady=(0,12))
    modes=ttk.Frame(f); modes.pack(fill="x")
    for label,val in [("Single video","single"),("Playlist / collection","playlist"),("Full profile","profile"),("Batch URLs","batch")]:
      ttk.Radiobutton(modes,text=label,value=val,variable=self.mode).pack(side="left",padx=5)
    ttk.Button(modes,text="Check for Updates",command=self.manual_update).pack(side="right",padx=5)
    ttk.Label(f,text="Paste TikTok URL(s), one per line:").pack(anchor="w",pady=(12,2))
    self.urls=tk.Text(f,height=6); self.urls.pack(fill="x")
    row=ttk.Frame(f); row.pack(fill="x",pady=10)
    ttk.Entry(row,textvariable=self.folder).pack(side="left",fill="x",expand=True)
    ttk.Button(row,text="Browse",command=self.browse).pack(side="left",padx=5)
    opts=ttk.Frame(f); opts.pack(fill="x")
    ttk.Checkbutton(opts,text="Download videos",variable=self.download).pack(side="left")
    ttk.Checkbutton(opts,text="Export CSV",variable=self.csv).pack(side="left",padx=8)
    ttk.Checkbutton(opts,text="Export JSON",variable=self.json).pack(side="left")
    actions=ttk.Frame(f); actions.pack(fill="x",pady=10)
    self.start=ttk.Button(actions,text="Start download",command=self.run); self.start.pack(side="left")
    ttk.Button(actions,text="Open folder",command=self.open_folder).pack(side="left",padx=8)
    ttk.Label(f,textvariable=self.status).pack(anchor="w")
    self.log=tk.Text(f,height=14,state="disabled"); self.log.pack(fill="both",expand=True,pady=5)
    ttk.Label(f,text="Use only for content you own or have permission to save. Private access controls are not bypassed.",foreground="#8a4b08").pack(anchor="w")
    root.after(150,self.poll)
    threading.Thread(target=update_engine,daemon=True).start()
    threading.Thread(target=check_app_update,args=(root,),daemon=True).start()
 def manual_update(self):
    if not getattr(sys, "frozen", False):
      messagebox.showinfo("Updates", "Update checks are available in the installed Windows EXE.")
      return
    check_app_update(self.root, manual=True)
 def browse(self):
    p=filedialog.askdirectory()
    if p:self.folder.set(p)
 def open_folder(self):
    p=Path(self.folder.get()); p.mkdir(parents=True,exist_ok=True)
    os.startfile(str(p))
 def logmsg(self,s):
    self.log.configure(state="normal"); self.log.insert("end",s+"\\n"); self.log.see("end"); self.log.configure(state="disabled")
 def run(self):
    if self.busy:return
    urls=[x.strip() for x in self.urls.get("1.0","end").splitlines() if x.strip()]
    if not urls: messagebox.showwarning("URL needed","Paste at least one TikTok URL."); return
    if self.mode.get()=="single" and len(urls)>1: messagebox.showwarning("Single mode","Use one URL or select Batch URLs."); return
    out=Path(self.folder.get()); out.mkdir(parents=True,exist_ok=True)
    self.busy=True; self.start.configure(state="disabled"); self.status.set("Working…")
    threading.Thread(target=self.worker,args=(urls,out),daemon=True).start()
 def worker(self,urls,out):
    data=[]; errors=[]
    for n,url in enumerate(urls,1):
      self.q.put(("log",f"[{n}/{len(urls)}] {url}"))
      try:
        opts={"quiet":True,"ignoreerrors":True,"noplaylist":self.mode.get()=="single",
          "outtmpl":str(out/"%(uploader)s"/"%(title).150B [%(id)s].%(ext)s"),
          "windowsfilenames":True,"restrictfilenames":False,"merge_output_format":"mp4",
          "format":"bv*+ba/b","skip_download":not self.download.get()}
        with yt_dlp.YoutubeDL(opts) as ydl: info=ydl.extract_info(url,download=self.download.get())
        items=records(info); data.extend(clean(x) for x in items)
        self.q.put(("log",f"Found {len(items)} item(s)."))
      except Exception as e:
        errors.append((url,str(e))); self.q.put(("log","ERROR: "+str(e)))
    stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
    if data and self.csv.get():
      with (out/f"tiktok_metadata_{stamp}.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    if data and self.json.get(): (out/f"tiktok_metadata_{stamp}.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    if errors: (out/f"errors_{stamp}.txt").write_text("\\n\\n".join(u+"\\n"+e for u,e in errors),encoding="utf-8")
    self.q.put(("done",f"Finished: {len(data)} item(s), {len(errors)} error(s)."))
 def poll(self):
    try:
      while True:
        k,v=self.q.get_nowait()
        if k=="log":self.logmsg(v)
        else:
          self.status.set(v); self.logmsg(v); self.busy=False; self.start.configure(state="normal")
    except queue.Empty:pass
    self.root.after(150,self.poll)

if __name__=="__main__":
 root=tk.Tk()
 try:
  if "vista" in ttk.Style().theme_names():ttk.Style().theme_use("vista")
 except Exception:pass
 App(root); root.mainloop()
