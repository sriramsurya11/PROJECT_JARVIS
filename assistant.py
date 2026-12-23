import io
import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import simpledialog, messagebox
import wave
from urllib.parse import quote, unquote_plus
import requests
import sounddevice as sd
from assistant_core import chat, local_intent, transcribe
from commands import action_question, describe, run_actions, SITES
from endpoint import PauseDetector

BG='#0b1420'; PANEL='#132334'; FG='#e1edf5'; ACCENT='#62d6de'; MUTED='#91a3b3'

class Assistant:
    def __init__(self, root):
        self.root=root; self.history=[]; self.events=queue.Queue(); self.recording=False; self.busy=False
        self.stream=None; self.chunks=[]; self.generation=0; self.session=requests.Session()
        self.key=os.getenv('GROQ_API_KEY',''); self.voice_key=os.getenv('ELEVENLABS_API_KEY',''); self.voice_id=os.getenv('ELEVENLABS_VOICE_ID','6WwXjDDEMyNmFG95zycZ')
        self.speak_enabled=tk.BooleanVar(value=True)
        self.auto_send=tk.BooleanVar(value=True)
        self.ask_first=tk.BooleanVar(value=False)
        self.voice_paused=False
        root.title('JARVIS V3 • Personal assistant'); root.geometry('760x640'); root.minsize(490,480); root.configure(bg=BG)
        top=tk.Frame(root,bg=BG); top.pack(fill='x',padx=24,pady=(20,12))
        tk.Label(top,text='JARVIS',font=('Segoe UI',25,'bold'),fg=ACCENT,bg=BG).pack(side='left')
        self.btn(top,'API settings',self.settings).pack(side='right')
        self.status=tk.StringVar(value='Ready · microphone is off')
        tk.Label(root,textvariable=self.status,bg=BG,fg=MUTED,font=('Segoe UI',10)).pack(anchor='w',padx=26)
        self.log=tk.Text(root,bg=PANEL,fg=FG,insertbackground=FG,relief='flat',wrap='word',font=('Segoe UI',12),padx=16,pady=12,state='disabled')
        self.log.pack(fill='both',expand=True,padx=24,pady=12)
        self.log.tag_config('user',foreground='#9fc9ff'); self.log.tag_config('assistant',foreground=ACCENT); self.log.tag_config('error',foreground='#ffacaa')
        sample=tk.Frame(root,bg=BG); sample.pack(fill='x',padx=24)
        for label,command in [('Open calculator','open calculator'),('YouTube in Edge','open YouTube'),('Find jobs','find jobs'),('Interview practice','Help me practice a Java interview')]:
            self.btn(sample,label,lambda c=command:self.submit(c)).pack(side='left',padx=(0,5))
        form=tk.Frame(root,bg=BG); form.pack(fill='x',padx=24,pady=10)
        self.entry=tk.Entry(form,font=('Segoe UI',13),bg=PANEL,fg=FG,insertbackground=FG,relief='flat'); self.entry.pack(side='left',fill='x',expand=True,ipady=10)
        self.entry.bind('<Return>',lambda _:self.send()); self.btn(form,'Send',self.send,True).pack(side='right',padx=(8,0))
        bottom=tk.Frame(root,bg=BG); bottom.pack(fill='x',padx=24,pady=(0,20))
        self.mic=self.btn(bottom,'Start recording',self.toggle_record,True); self.mic.pack(side='left')
        tk.Checkbutton(bottom,text='Speak replies',variable=self.speak_enabled,bg=BG,fg=FG,selectcolor=PANEL,activebackground=BG,activeforeground=FG).pack(side='left',padx=10)
        tk.Checkbutton(bottom,text='Ask before opening',variable=self.ask_first,bg=BG,fg=FG,selectcolor=PANEL,activebackground=BG,activeforeground=FG).pack(side='left')
        self.btn(bottom,'Clear chat',self.clear).pack(side='right')
        self.add('JARVIS','Vanakkam, Chellam! Try “open YouTube” or “open a calculator”. These run immediately. Add a Groq key for voice input and chat.')
        root.after(80,self.poll); root.protocol('WM_DELETE_WINDOW',self.close)
    def btn(self,parent,text,command,primary=False):
        return tk.Button(parent,text=text,command=command,font=('Segoe UI',10,'bold'),bg=ACCENT if primary else PANEL,fg=BG if primary else FG,activebackground='#80e4e9',relief='flat',padx=11,pady=8,cursor='hand2')
    def add(self,who,text):
        self.log.configure(state='normal'); self.log.insert('end',who+'\n','user' if who=='YOU' else 'error' if who=='ERROR' else 'assistant'); self.log.insert('end',text+'\n\n'); self.log.configure(state='disabled'); self.log.see('end')
    def settings(self):
        if self.busy or self.recording: return
        k=simpledialog.askstring('Groq API key','Paste your Groq API key. It stays in this session only. Cancel to keep current value.',show='*',parent=self.root)
        if k is not None: self.key=k.strip()
        v=simpledialog.askstring('ElevenLabs (optional)','Paste your ElevenLabs key for realistic speech, or leave empty to use Windows speech.',show='*',parent=self.root)
        if v is not None:
            self.voice_key=v.strip()
            self.voice_paused=False
        if self.voice_key:
            vid=simpledialog.askstring('Voice ID','Enter an ElevenLabs voice ID (optional). Cancel to keep default.',initialvalue=self.voice_id,parent=self.root)
            if vid: self.voice_id=vid.strip()
        self.status.set('Ready · '+('Groq connected (key entered, not yet tested)' if self.key else 'No Groq key'))
    def clear(self):
        if self.busy or self.recording: return
        self.history.clear(); self.log.configure(state='normal'); self.log.delete('1.0','end'); self.log.configure(state='disabled'); self.add('JARVIS','Conversation cleared.')
    def send(self):
        text=self.entry.get().strip()
        if text and not self.busy and not self.recording:
            self.entry.delete(0,'end'); self.submit(text)
    def submit(self, text, voice=False):
        if self.busy or self.recording or not text.strip():
            return
        self.add('YOU', text)
        intent = local_intent(text)
        if intent:
            kind, value = intent
            if kind == 'hearing':
                self.reply('Yes, Chellam. I received your voice as text.' if voice else
                           'I received typed text. Use the microphone to test your voice.')
                return
            if kind == 'answer':
                self.reply(value)
                return
            actions = value if kind == 'batch' else (intent,)
            search = kind == 'url' and value not in SITES.values()
            self.busy = True
            if search or self.ask_first.get():
                target = ('Google search for “' + unquote_plus(value.split('?q=', 1)[1]) + '”'
                          if search else ' and '.join(map(describe, actions)))
                ok = messagebox.askyesno('Confirm action', f'Open {target}?',
                                         parent=getattr(self, 'orb', None) or self.root)
                if not ok:
                    self.reply('Cancelled.')
                    return
            self.status.set('Contacting Windows…')
            def perform():
                try:
                    self.events.put(('action', run_actions(actions)))
                except Exception:
                    self.events.put(('error', 'Windows launch failed. Check the requested app.'))
            threading.Thread(target=perform, daemon=True).start()
            return
        if action_question(text):
            self.reply('I didn’t launch anything. Try “open YouTube” or “open calculator”, or name both together.')
            return
        if not self.key:
            self.add('ERROR','Add a Groq key in API settings first.')
            return
        self.busy=True
        self.status.set('Thinking…')
        key=self.key
        history=self.history[:]
        prompt=('Transcribed microphone input: ' if voice else 'Typed input: ') + text
        def work():
            try: self.events.put(('chat',(text,chat(self.session,key,history,prompt))))
            except Exception as e: self.events.put(('error',self.safe_error(e)))
        threading.Thread(target=work,daemon=True).start()
    def safe_error(self,e):
        return str(e) if isinstance(e,RuntimeError) else 'Request or audio operation failed. Check internet, API settings and microphone permissions.'
    def reply(self,text):
        self.add('JARVIS',text); self.busy=False; self.status.set('Ready · microphone is off')
        if self.speak_enabled.get():
            self.busy=True; self.status.set('Speaking…'); key='' if self.voice_paused else self.voice_key; vid=self.voice_id
            threading.Thread(target=self.speech,args=(text,key,vid),daemon=True).start()
    def speech(self,text,key,vid):
        err=None
        if key:
            try:
                r=requests.post('https://api.elevenlabs.io/v1/text-to-speech/'+quote(vid,safe=''),headers={'xi-api-key':key},params={'output_format':'mp3_44100_128'},json={'text':text[:1200],'model_id':'eleven_multilingual_v2'},timeout=35)
                if r.status_code == 402:
                    self.events.put(('pause_voice', None))
                    raise RuntimeError('ElevenLabs HTTP 402. Check your credits. Windows voice is selected for this session.')
                if not r.ok:
                    hints={401:'Check key and Text to Speech permission.',403:'Check voice access and key permissions.',404:'Choose a voice ID available in your account.',422:'Check the voice ID and model.',429:'Check remaining credits or rate limit.'}
                    raise RuntimeError(f'ElevenLabs HTTP {r.status_code}. '+hints.get(r.status_code,'Check your ElevenLabs account.'))
                import pygame
                pygame.mixer.init()
                try:
                    pygame.mixer.music.load(io.BytesIO(r.content),'mp3');pygame.mixer.music.play()
                    while pygame.mixer.music.get_busy():pygame.time.wait(80)
                finally:pygame.mixer.quit()
                self.events.put(('spoken',None));return
            except RuntimeError as e:err=str(e)
            except Exception:err='ElevenLabs connection or audio playback failed.'
        try:self.windows_speech(text[:1200])
        except Exception:err=(err+' ' if err else '')+'Windows speech also failed. Check default audio output and installed voices.'
        else:
            if err and 'HTTP 402' not in err:err+=' Used Windows voice instead.'
        self.events.put(('spoken',err))
    def windows_speech(self,text):
        # User text is passed through stdin, never interpolated into a command.
        cmd="[Console]::InputEncoding=[System.Text.Encoding]::UTF8; Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Speak([Console]::In.ReadToEnd()); $s.Dispose()"
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',cmd],input=text[:3500].encode('utf-8'),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    def toggle_record(self):
        if self.recording: self.stop_record(); return
        if self.busy: return
        if not self.key: self.add('ERROR','Add your Groq API key before recording.'); return
        self.chunks=[]; self.generation+=1; gen=self.generation
        detector = PauseDetector() if self.auto_send.get() else None
        def callback(indata, frames, time, status):
            pcm = bytes(indata)
            self.chunks.append(pcm)
            if detector and detector.push(pcm):
                self.events.put(('pause_detected', gen))
        try:
            self.stream=sd.RawInputStream(samplerate=16000,channels=1,dtype='int16',callback=callback); self.stream.start()
        except Exception:
            if self.stream:
                try: self.stream.close()
                except Exception: pass
            self.stream=None; self.add('ERROR','Cannot access microphone. Check Windows microphone permissions and default input device.'); return
        self.recording=True; self.status.set('Recording · pause to send or click Stop' if detector else 'Recording · click Stop to send'); self.mic.configure(text='Stop recording')
        self.root.after(30000,lambda:self.stop_record() if self.recording and gen==self.generation else None)
    def stop_record(self):
        if not self.recording: return
        self.recording=False; self.mic.configure(text='Start recording')
        try: self.stream.stop(); self.stream.close()
        except Exception: self.status.set('Ready'); self.add('ERROR','Unable to finish recording.'); return
        finally: self.stream=None
        pcm=b''.join(self.chunks); self.chunks=[]
        if len(pcm)<3200: self.status.set('Ready'); self.add('ERROR','Recording too short. Try speaking for a second.'); return
        buf=io.BytesIO()
        with wave.open(buf,'wb') as out: out.setnchannels(1); out.setsampwidth(2); out.setframerate(16000); out.writeframes(pcm)
        key=self.key; data=buf.getvalue(); self.busy=True; self.status.set('Transcribing…')
        def work():
            try: self.events.put(('transcript',transcribe(self.session,key,data)))
            except Exception as e: self.events.put(('error',self.safe_error(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='chat':
                    text,answer=data; self.history.extend([{'role':'user','content':text},{'role':'assistant','content':answer}]); self.history=self.history[-12:]; self.reply(answer)
                elif kind=='action':
                    # A short visual receipt keeps the mic available for the next command.
                    self.busy=False
                    self.status.set('Ready · microphone is off')
                    self.add('JARVIS', data)
                elif kind=='pause_detected':
                    if self.recording and data == self.generation:
                        self.stop_record()
                elif kind=='transcript':
                    self.busy=False
                    self.status.set('Ready')
                    if data.strip():
                        self.submit(data, voice=True)
                    else:
                        self.add('ERROR','Nothing was heard. Try again.')
                elif kind=='pause_voice':
                    self.voice_paused=True
                elif kind=='spoken':
                    self.busy=False
                    self.status.set('Ready · microphone is off')
                    if data:
                        self.add('VOICE' if 'HTTP 402' in data and 'also failed' not in data else 'ERROR', data)
                elif kind=='error': self.busy=False; self.status.set('Ready'); self.add('ERROR',data)
        except queue.Empty: pass
        self.root.after(80,self.poll)
    def close(self):
        if self.stream:
            try: self.stream.abort(); self.stream.close()
            except Exception: pass
        self.root.destroy()

if __name__=='__main__':
    root=tk.Tk(); Assistant(root); root.mainloop()
