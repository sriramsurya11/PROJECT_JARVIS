"""Floating Windows assistant, with an optional standard chat panel."""
import math
import threading
import tkinter as tk
from tkinter import simpledialog
from assistant import Assistant, BG, FG, ACCENT, MUTED

CLEAR = '#fe01f2'
SIZE = 164

class FloatingAssistant(Assistant):
    def __init__(self, root):
        self.orb = None
        self.bubble = None
        self.latest = ''
        self.bubble_timer = None
        self.phase = 0
        self.dragged = False
        super().__init__(root)
        root.withdraw()
        root.protocol('WM_DELETE_WINDOW', root.withdraw)
        self.orb = tk.Toplevel(root)
        self.orb.title('JARVIS floating assistant')
        self.orb.overrideredirect(True)
        self.orb.configure(bg=CLEAR)
        self.orb.attributes('-topmost', True)
        try: self.orb.attributes('-transparentcolor', CLEAR)
        except tk.TclError: self.orb.configure(bg=BG)
        self.orb.geometry(f'{SIZE}x{SIZE}+{max(0,(root.winfo_screenwidth()-SIZE)//2)}+18')
        self.canvas = tk.Canvas(self.orb, width=SIZE,height=SIZE,bg=CLEAR,highlightthickness=0, cursor='hand2')
        self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<ButtonPress-1>',self.press)
        self.canvas.bind('<B1-Motion>',self.drag)
        self.canvas.bind('<ButtonRelease-1>',self.release)
        self.canvas.bind('<Button-3>', self.context)
        self.orb.bind('<Escape>',lambda _: self.hide_bubble())
        self.menu = tk.Menu(self.orb,tearoff=0)
        self.menu.add_command(label='Talk / stop recording',command=self.talk)
        self.menu.add_command(label='Open chat and type',command=self.show_chat)
        self.menu.add_command(label='API & voice settings',command=self.settings)
        self.menu.add_command(label='Test voice',command=self.test_voice)
        self.menu.add_checkbutton(label='Speak replies',variable=self.speak_enabled)
        self.menu.add_checkbutton(label='Send after a pause',variable=self.auto_send)
        self.menu.add_checkbutton(label='Ask before opening',variable=self.ask_first)
        self.menu.add_separator()
        self.menu.add_command(label='Exit JARVIS',command=self.close)
        self.animate()
        if not self.key: self.show_bubble('JARVIS V3 · Click for voice setup. Right-click to type. App commands run immediately.', 10000)
        else: self.show_bubble('JARVIS V3 · Click once to speak. Pause to send.', 6000)
    def press(self,event):
        self.drag_origin=(event.x_root,event.y_root,self.orb.winfo_x(),self.orb.winfo_y()); self.dragged=False
    def drag(self,event):
        x,y,ox,oy=self.drag_origin
        if abs(event.x_root-x)+abs(event.y_root-y)>8: self.dragged=True
        if self.dragged:
            nx=max(0,min(self.root.winfo_screenwidth()-SIZE,ox+event.x_root-x))
            ny=max(0,min(self.root.winfo_screenheight()-SIZE,oy+event.y_root-y))
            self.orb.geometry(f'+{nx}+{ny}')
            self.hide_bubble()
    def release(self,event):
        if not self.dragged: self.talk()
    def context(self,event):
        try: self.menu.tk_popup(event.x_root,event.y_root)
        finally: self.menu.grab_release()
    def show_chat(self):
        self.root.deiconify(); self.root.lift(); self.entry.focus_set(); self.hide_bubble()
    def talk(self):
        if self.busy:
            self.show_bubble('Please wait while I finish the current request.',3500); return
        if not self.key:
            self.settings()
            if not self.key: return
        self.hide_bubble()
        self.toggle_record()
    def hide_bubble(self):
        if self.bubble_timer:
            try: self.root.after_cancel(self.bubble_timer)
            except tk.TclError: pass
            self.bubble_timer=None
        if self.bubble:
            self.bubble.destroy(); self.bubble=None
    def show_bubble(self,text,ms=9000):
        if not self.orb: return
        self.hide_bubble()
        if self.root.state() != 'withdrawn': return
        self.bubble=tk.Toplevel(self.root)
        self.bubble.overrideredirect(True); self.bubble.attributes('-topmost',True)
        self.bubble.configure(bg='#30566b')
        inner=tk.Frame(self.bubble,bg=BG,padx=16,pady=12); inner.pack(padx=1,pady=1)
        tk.Label(inner,text='JARVIS',font=('Segoe UI',9,'bold'),bg=BG,fg=ACCENT).pack(anchor='w')
        tk.Label(inner,text=text[:450]+('…' if len(text)>450 else ''),font=('Segoe UI',11),bg=BG,fg=FG,wraplength=350,justify='left').pack(anchor='w',pady=(6,0))
        tk.Label(inner,text='Click here for full chat',font=('Segoe UI',9),bg=BG,fg=MUTED).pack(anchor='w',pady=(8,0))
        for w in [self.bubble,inner,*inner.winfo_children()]: w.bind('<Button-1>',lambda _:self.show_chat())
        self.bubble.update_idletasks()
        width=self.bubble.winfo_reqwidth(); height=self.bubble.winfo_reqheight()
        x=max(4,min(self.root.winfo_screenwidth()-width-4,self.orb.winfo_x()+SIZE//2-width//2))
        y=self.orb.winfo_y()+SIZE+5
        if y+height>self.root.winfo_screenheight(): y=max(0,self.orb.winfo_y()-height-5)
        self.bubble.geometry(f'+{x}+{y}')
        self.bubble_timer=self.root.after(ms,self.hide_bubble)
    def add(self,who,text):
        super().add(who,text)
        if who in ('JARVIS','ERROR'):
            self.latest=text
            if self.orb: self.show_bubble(text,12000 if who=='ERROR' else 9000)
    def animate(self):
        if not self.orb: return
        self.phase=(self.phase+0.16)%math.tau
        status=self.status.get().lower()
        if self.recording: color='#32e6c2'; label='LISTENING'; hint='Pause to send' if self.auto_send.get() else 'Click to send'
        elif 'speaking' in status: color='#a6a4ff'; label='SPEAKING'; hint='Voice reply'
        elif self.busy: color='#69a9ff'; label='THINKING'; hint='Please wait'
        else: color='#76d7e6'; label='JARVIS'; hint='Click to talk'
        c=self.canvas; c.delete('all'); center=82
        c.create_oval(6,6,158,158,fill='#081522',outline='#1b4152',width=2)
        c.create_oval(13,13,151,151,outline='#1c3c54',width=1)
        c.create_oval(19,19,145,145,outline=color,width=2)
        c.create_oval(25,25,139,139,outline='#243c57',width=1)
        c.create_arc(13,13,151,151,start=math.degrees(self.phase),extent=68,style='arc',outline=color,width=3)
        c.create_arc(13,13,151,151,start=math.degrees(self.phase)+180,extent=68,style='arc',outline=color,width=3)
        for i in range(11):
            factor=math.sin(i*0.75+self.phase*2)
            h=8+((abs(factor)*23+8) if self.recording or self.busy else (abs(math.sin(i*0.9))*12))
            x=52+i*6
            c.create_line(x,70-h/2,x,70+h/2,fill=color,width=4,capstyle='round')
        c.create_text(center,103,text=label,font=('Segoe UI',11,'bold'),fill=FG)
        c.create_text(center,118,text=hint,font=('Segoe UI',8),fill='#a6b9ca')
        self.root.after(60,self.animate)
    def settings(self):
        if self.busy or self.recording: return
        self.hide_bubble()
        p=self.orb or self.root
        k=simpledialog.askstring('Groq API key','Paste Groq API key (session only). Cancel keeps existing.',show='*',parent=p)
        if k is not None:self.key=k.strip()
        v=simpledialog.askstring('Voice settings','Paste ElevenLabs API key, or leave empty and press OK for Windows speech.',show='*',parent=p)
        if v is not None:
            self.voice_key=v.strip()
            self.voice_paused=False
        if self.voice_key:
            vid=simpledialog.askstring('ElevenLabs voice','Voice ID (copy an available voice ID from your account).',initialvalue=self.voice_id,parent=p)
            if vid:self.voice_id=vid.strip()
        self.status.set('Ready · microphone is off')
        self.show_bubble('Settings saved for this session. Right-click > Test voice to check playback.',6000)
    def test_voice(self):
        if self.busy or self.recording:return
        self.voice_paused=False
        self.add('JARVIS','Testing voice: Vanakkam, Chellam. I am ready.')
        self.busy=True; self.status.set('Speaking…')
        threading.Thread(target=self.speech,args=('Vanakkam, Chellam. I am ready.',self.voice_key,self.voice_id),daemon=True).start()
if __name__=='__main__':
    root=tk.Tk()
    FloatingAssistant(root)
    root.mainloop()
