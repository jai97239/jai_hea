from __future__ import annotations
import os, re, base64, io, threading, queue, tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import requests, keyring
from voice_companion import VoiceCompanion

SERVICE = "ATLAS_CLOUD"
DEFAULT_URL = ""

class AtlasRemote:
    def __init__(self, root):
        self.root=root
        root.title("ATLAS — Cloud Agent Console")
        root.geometry("1080x740")
        root.minsize(820,560)
        root.configure(bg="#101722")
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.events=queue.Queue()
        self.busy=False
        self.voice_companion=None
        self.conversation_id=keyring.get_password(SERVICE,"conversation_id")
        self.endpoint=keyring.get_password(SERVICE,"endpoint") or DEFAULT_URL
        self.build()
        root.after(150,self.poll)
        self.write("ATLAS","Cloud console ready. Configure your deployed Worker URL and access token in Settings.")
    def build(self):
        style=ttk.Style(); style.theme_use("clam")
        style.configure("TFrame",background="#101722")
        style.configure("TLabel",background="#101722",foreground="#e7edf5")
        style.configure("TButton",padding=8)
        header=ttk.Frame(self.root,padding=14); header.pack(fill="x")
        ttk.Label(header,text="ATLAS",font=("Segoe UI",24,"bold")).pack(side="left")
        ttk.Label(header,text="CLOUD AGENT • REMOTE CONSOLE • PHONE VOICE v0.3.0",font=("Segoe UI",9)).pack(side="left",padx=16)
        ttk.Button(header,text="Settings",command=self.settings).pack(side="right")
        body=ttk.Frame(self.root,padding=14); body.pack(fill="both",expand=True)
        side=ttk.Frame(body,width=205); side.pack(side="left",fill="y",padx=(0,12)); side.pack_propagate(False)
        ttk.Label(side,text="CLOUD STATUS").pack(anchor="w")
        ttk.Button(side,text="Test connection",command=self.health).pack(fill="x",pady=6)
        self.phone_button=ttk.Button(side,text="Connect phone microphone",command=self.phone_mic)
        self.phone_button.pack(fill="x",pady=4)
        ttk.Separator(side).pack(fill="x",pady=10)
        ttk.Label(side,text="PERSISTENT MEMORY").pack(anchor="w")
        ttk.Button(side,text="View cloud memories",command=self.memory).pack(fill="x",pady=6)
        ttk.Separator(side).pack(fill="x",pady=10)
        ttk.Label(side,text="CONTINUOUS RESEARCH").pack(anchor="w")
        self.focus_goal=tk.StringVar()
        ttk.Entry(side,textvariable=self.focus_goal).pack(fill="x",pady=6)
        ttk.Button(side,text="Start all-day research",command=self.start_focus).pack(fill="x")
        ttk.Button(side,text="Pause research",command=self.pause_focus).pack(fill="x",pady=5)
        ttk.Button(side,text="Nightly learning report",command=self.report).pack(fill="x")
        ttk.Label(side,text="BACKGROUND TASKS").pack(anchor="w",pady=(16,0))
        self.task_goal=tk.StringVar()
        ttk.Entry(side,textvariable=self.task_goal).pack(fill="x",pady=6)
        ttk.Button(side,text="Create background task",command=self.create_task).pack(fill="x")
        self.task_id=tk.StringVar()
        ttk.Entry(side,textvariable=self.task_id).pack(fill="x",pady=6)
        ttk.Button(side,text="Check task status",command=self.check_task).pack(fill="x")
        ttk.Label(side,text="Voice is transcribed on this PC. ATLAS reasoning and conversation memory live in the cloud.",wraplength=190).pack(side="bottom",anchor="w")
        self.out=scrolledtext.ScrolledText(body,bg="#0b111a",fg="#e7edf5",insertbackground="white",wrap="word",font=("Segoe UI",10),relief="flat",padx=14,pady=12)
        self.out.pack(side="left",fill="both",expand=True)
        foot=ttk.Frame(self.root,padding=14); foot.pack(fill="x")
        self.prompt=tk.StringVar()
        ent=ttk.Entry(foot,textvariable=self.prompt,font=("Segoe UI",11)); ent.pack(side="left",fill="x",expand=True,ipady=8)
        ent.bind("<Return>",lambda _:self.send())
        ttk.Button(foot,text="Give ATLAS a goal",command=self.send).pack(side="left",padx=8)
    def write(self,who,text):
        self.out.insert("end",f"\n{who}\n{text}\n"+"─"*68+"\n"); self.out.see("end")
    def credentials(self):
        token=keyring.get_password(SERVICE,"access_token")
        if not token: raise RuntimeError("Set your ATLAS access token in Settings.")
        return {"Authorization":"Bearer "+token,"Content-Type":"application/json"}
    def worker_url(self):
        endpoint=(self.endpoint or "").strip().rstrip("/")
        if (not endpoint or "YOUR-WORKER" in endpoint.upper()
                or not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::443)?",endpoint)
                or ".." in endpoint):
            raise RuntimeError("ATLAS Cloud is not connected yet. Add your deployed Cloud Worker URL in Settings. Phone pairing and local transcription can still run without it, but sending speech to the AI needs the cloud service.")
        return endpoint
    def request(self,path,method="GET",payload=None):
        url=self.worker_url()+"/"+path.lstrip("/")
        return requests.request(method,url,headers=self.credentials(),json=payload,timeout=600)
    def run(self,label,fn):
        if self.busy:return
        self.busy=True; self.write("ATLAS • STATUS",label)
        def worker():
            try:self.events.put(("ok",fn()))
            except Exception as e:self.events.put(("error",str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def send(self):
        msg=self.prompt.get().strip()
        if not msg:return
        self.prompt.set(""); self.write("YOU",msg)
        def work():
            r=self.request("/api/agent","POST",{"message":msg,"conversation_id":self.conversation_id})
            r.raise_for_status(); data=r.json()
            self.conversation_id=data.get("conversation_id",self.conversation_id)
            if self.conversation_id:
                keyring.set_password(SERVICE,"conversation_id",self.conversation_id)
            sources=data.get("sources") or []
            source_lines="\n".join(f"• {item.get('title','Source')}: {item.get('url','')}" for item in sources[:8])
            metadata=f"\n\nProvider: {data.get('provider','unknown')} • Model: {data.get('model','default')} • Agent rounds: {data.get('steps','?')}"
            if source_lines: metadata += "\n\nSources used:\n" + source_lines
            return f"{data.get('answer','No answer returned')}{metadata}"
        self.run("Cloud agent is planning, researching and working…",work)
    def phone_mic(self):
        if self.voice_companion:
            self.stop_phone_mic()
            return
        def work():
            companion=VoiceCompanion(self.send_voice_text,lambda message:self.events.put(("voice_status",message)))
            self.voice_companion=companion
            try:
                url,code=companion.start()
                return {"phone_link":url,"pairing_code":code}
            except Exception:
                self.voice_companion=None
                raise
        self.run("Starting the private phone microphone link…",work)
    def send_voice_text(self,message):
        r=self.request("/api/agent","POST",{"message":message,"conversation_id":self.conversation_id})
        r.raise_for_status(); data=r.json()
        self.conversation_id=data.get("conversation_id",self.conversation_id)
        if self.conversation_id:
            keyring.set_password(SERVICE,"conversation_id",self.conversation_id)
        return {"answer":data.get("answer","No answer returned"),"provider":data.get("provider","unknown"),"model":data.get("model","default")}
    def stop_phone_mic(self):
        companion=self.voice_companion
        self.voice_companion=None
        if hasattr(self,"phone_button"):
            self.phone_button.configure(text="Connect phone microphone")
        if companion:
            companion.stop()
        self.write("PHONE MIC","Private phone voice session stopped. The link and paired phone session are now invalid.")
    def show_phone_link(self,url,code):
        w=tk.Toplevel(self.root); w.title("ATLAS — Connect your phone"); w.geometry("620x560"); w.transient(self.root)
        ttk.Label(w,text="Your private phone microphone link",font=("Segoe UI",16,"bold")).pack(anchor="w",padx=18,pady=(18,8))
        ttk.Label(w,text="Scan this QR with your phone camera, or open the link in Chrome or Safari. Connect your PC and phone through your phone hotspot.",wraplength=560).pack(anchor="w",padx=18,pady=4)
        try:
            import qrcode
            qr=qrcode.make(url,box_size=5,border=2)
            buffer=io.BytesIO(); qr.save(buffer,format="PNG")
            self.phone_qr_image=tk.PhotoImage(data=base64.b64encode(buffer.getvalue()).decode("ascii"))
            ttk.Label(w,image=self.phone_qr_image).pack(pady=6)
        except Exception:
            ttk.Label(w,text="QR preview is unavailable here; use the copyable link below.").pack(pady=6)
        link=tk.StringVar(value=url)
        entry=ttk.Entry(w,textvariable=link,font=("Segoe UI",10)); entry.pack(fill="x",padx=18,pady=10)
        ttk.Label(w,text="ONE-TIME PAIRING CODE",font=("Segoe UI",9,"bold")).pack(anchor="w",padx=18,pady=(8,2))
        ttk.Label(w,text=code,font=("Consolas",22,"bold")).pack(anchor="w",padx=18,pady=4)
        ttk.Label(w,text="This code expires in 10 minutes and can pair only one phone. Stop Phone Mic to invalidate the link. Audio is transcribed locally; only the resulting text is sent to your configured cloud agent.",wraplength=520).pack(anchor="w",padx=18,pady=8)
        actions=ttk.Frame(w,padding=12); actions.pack(fill="x")
        def copy_link():
            self.root.clipboard_clear(); self.root.clipboard_append(url); self.root.update(); messagebox.showinfo("ATLAS","Phone link copied.")
        ttk.Button(actions,text="Copy phone link",command=copy_link).pack(side="left")
        ttk.Button(actions,text="Stop phone mic",command=lambda:(self.stop_phone_mic(),w.destroy())).pack(side="right")
    def close(self):
        if self.voice_companion:
            self.stop_phone_mic()
        self.root.destroy()
    def health(self):
        def work():
            endpoint=self.worker_url()
            r=requests.get(endpoint+"/health",timeout=15); r.raise_for_status()
            status=self.request("/api/status"); status.raise_for_status()
            data=status.json()
            providers=data.get("providers",{})
            provider_line=", ".join(f"{name}: {'ready' if ready else 'not configured'}" for name,ready in providers.items())
            models=data.get("models",{})
            model_line=", ".join(f"{name}: {model}" for name,model in models.items())
            focus=data.get("focus") or {}
            focus_line=("\nActive research: "+str(focus.get("goal",""))) if focus.get("active") else "\nContinuous research: paused / not started"
            return "Cloud service reachable.\n"+provider_line+"\n\nConfigured models:\n"+model_line+focus_line+"\n\nThis checks configuration, not live model health."
        self.run("Checking cloud service and provider configuration…",work)
    def memory(self):
        def work():
            r=self.request("/api/memory"); r.raise_for_status()
            return "\n\n".join(f"[{x.get('kind')}] {x.get('content')}\nSource: {x.get('source')}" for x in r.json()) or "No saved memories yet."
        self.run("Loading persistent cloud memory…",work)
    def create_task(self):
        goal=self.task_goal.get().strip()
        if not goal:return
        def work():
            r=self.request("/api/tasks","POST",{"goal":goal}); r.raise_for_status()
            return {"task_created":True,**r.json()}
        self.run("Creating durable cloud task…",work)
    def check_task(self):
        task_id=self.task_id.get().strip()
        if not task_id:return
        if not re.fullmatch(r"[a-fA-F0-9-]{36}",task_id):
            self.write("ATLAS • ERROR","Enter a valid task ID returned by ATLAS.")
            return
        def work():
            r=self.request("/api/tasks/"+task_id); r.raise_for_status()
            return "Task status: "+str(r.json())
        self.run("Checking background task…",work)
    def start_focus(self):
        goal=self.focus_goal.get().strip()
        if not goal:return
        def work():
            r=self.request("/api/focus","POST",{"goal":goal}); r.raise_for_status()
            return "Continuous research started in the cloud. It will run on scheduled cycles and prepare a nightly report. "+str(r.json())
        self.run("Starting continuous cloud research…",work)
    def pause_focus(self):
        def work():
            r=self.request("/api/focus/pause","POST",{}); r.raise_for_status()
            return "Continuous research paused. "+str(r.json())
        self.run("Pausing continuous research…",work)
    def report(self):
        def work():
            r=self.request("/api/reports"); r.raise_for_status()
            rows=r.json()
            return "\n\n".join(x.get("report_date","")+"\n"+x.get("summary","") for x in rows) or "No nightly reports have been generated yet."
        self.run("Loading nightly research reports…",work)
    def settings(self):
        w=tk.Toplevel(self.root); w.title("ATLAS Cloud Settings"); w.geometry("570x300"); w.transient(self.root)
        ttk.Label(w,text="Cloud Worker URL (required for AI replies)").pack(anchor="w",padx=16,pady=(18,4))
        endpoint=tk.StringVar(value=self.endpoint)
        ttk.Entry(w,textvariable=endpoint).pack(fill="x",padx=16)
        ttk.Label(w,text="Private access token (stored in Windows Credential Manager)").pack(anchor="w",padx=16,pady=(14,4))
        token=tk.StringVar()
        ttk.Entry(w,textvariable=token,show="•").pack(fill="x",padx=16)
        ttk.Label(w,text="Voice pairing and local transcription can run without cloud setup. To get AI replies, deploy the Worker and enter its URL plus the same private access token here. Never share the token in chat or commit it to GitHub.",wraplength=520).pack(anchor="w",padx=16,pady=8)
        def save():
            self.endpoint=endpoint.get().strip().rstrip("/")
            keyring.set_password(SERVICE,"endpoint",self.endpoint)
            if token.get().strip():keyring.set_password(SERVICE,"access_token",token.get().strip())
            w.destroy(); messagebox.showinfo("ATLAS","Cloud settings saved securely on this Windows account.")
        ttk.Button(w,text="Save settings",command=save).pack(pady=14)
    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=="voice_status":
                    self.write("PHONE MIC",value)
                    continue
                self.busy=False
                if kind=="ok" and isinstance(value,dict) and value.get("phone_link"):
                    self.phone_button.configure(text="Stop phone microphone")
                    self.write("PHONE MIC","Secure phone link is ready. Pair one phone using the code shown in the connection window.")
                    self.show_phone_link(value.get("phone_link",""),value.get("pairing_code",""))
                elif kind=="ok" and isinstance(value,dict) and value.get("task_created"):
                    self.task_id.set(value.get("task_id",""))
                    self.write("ATLAS","Durable task queued. Its ID is now in the task-status field.\n"+str(value))
                else:
                    self.write("ATLAS" if kind=="ok" else "ATLAS • ERROR",value)
        except queue.Empty:pass
        self.root.after(150,self.poll)

if __name__=="__main__":
    root=tk.Tk(); AtlasRemote(root); root.mainloop()
