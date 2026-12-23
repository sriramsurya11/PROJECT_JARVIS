# PROJECT_JARVIS

JARVIS Floating V3 is a Windows desktop assistant. A small, draggable orb accepts voice or typed requests. It can open the listed apps and sites, answer questions, and speak replies.

## First install with Windows Command Prompt

Install Git for Windows and Python 3.12 with the Python launcher. Exit the old orb first. Run this once in CMD to create a new folder under your user profile.

```bat
cd /d "%USERPROFILE%" && git clone https://github.com/sriramsurya11/PROJECT_JARVIS.git && cd PROJECT_JARVIS && Start-Floating-Jarvis.bat
```

If PROJECT_JARVIS is already a clone of this project, use the update instructions instead. Leave any separate ZIP installation untouched.

## Update later

Right-click the orb and select **Exit JARVIS**. Double-click **Update-Jarvis.cmd** in the cloned folder, or run this in CMD.

```bat
"%USERPROFILE%\PROJECT_JARVIS\Update-Jarvis.cmd"
```

The updater uses a fast-forward pull from origin/main, then starts the app. It stops on tracked edits, a different branch, or a failed pull. If you cloned before the updater existed, run `git pull --ff-only origin main` inside the clone first. For ordinary launches without an update, use **Start-Floating-Jarvis.bat**.

## Test on Windows

1. Right-click the old orb and select **Exit JARVIS**. Closing the chat alone leaves the orb running.
2. If the new orb is not running yet, double-click **Start-Floating-Jarvis.bat** in the clone. The launcher uses Python 3.12 and installs the required packages on first use. Look for **JARVIS V3** in the welcome bubble or chat title.
3. Right-click the orb and choose **Open chat and type**. Try **Open YouTube and Calculator**. No key is needed for this test. Look for YouTube in Microsoft Edge and a Calculator window. The bubble reports what Windows accepted or rejected. It cannot see whether a window appeared or a page finished loading.
4. For voice input, select **API & voice settings** and enter your Groq key. Leave ElevenLabs empty and press OK for Windows speech. Click the orb once, say your command and pause for about 1.3 seconds. You can also click again to send immediately.

## What runs automatically

- Try “Can you open YouTube in next tab?”, “Open a calculator”, “Launch Notepad”, or “Open GitHub in Edge”.
- Supported apps are Calculator, Notepad, File Explorer and Paint. Supported sites are YouTube, GitHub, Gmail, LinkedIn and Google. YouTube goes to Edge. Other sites use your default browser unless you name Edge. Edge chooses the profile and whether to reuse a window or create one.
- Name one or two targets. Jarvis combines repeated requests for the same target in one utterance. A vague “open it” may need the name again.
- Launches give a visual response so you can issue the next command without waiting for speech. Chat can still speak. Turn on **Ask before opening** to require confirmation for listed targets. Web searches and the jobs shortcut always ask first.
- Only fixed destinations and confirmed Google searches can be launched. There is no general terminal access. Model replies cannot launch apps.

## Voice and troubleshooting

- The mic is off until you click. Use **Send after a pause** in the right-click menu to turn auto-send off if you take longer pauses. In noisy rooms or with a quiet mic, click again to send. Recording stops after 30 seconds at most.
- If the typed test works but voice fails, check the **YOU** text in chat. An incorrect transcript points to the mic or transcription step. Check Windows input permissions and the default microphone.
- Groq handles voice transcription and general chat. Typed local commands stay local. If ElevenLabs is configured, reply text for speech goes to ElevenLabs. An HTTP 402 pauses ElevenLabs for this session and switches to Windows speech. Check your credits and use **Test voice** to retry. Keys entered in settings are session-only. Environment variables GROQ_API_KEY, ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID are also supported.
- If the orb does not appear, run **Debug-Floating-Jarvis.bat** after initial setup. For a launch error, check that the requested application is installed. You can test the same Windows handlers with Win+R and either **calc.exe** or **microsoft-edge:https://www.youtube.com/**.

## Development and Codex

Open the cloned project folder in Codex on this computer. The app starts in `floating.py`. The shared UI, microphone, transcription dispatch and speech fallback live in `assistant.py`. See `endpoint.py` for pause detection, `assistant_core.py` for routing and Groq calls, and `commands.py` for allowed Windows actions. Keep API keys out of Git.

## Verification

Run `py -3.12 -m unittest -v` from this folder for the offline checks. These simulate the Windows, microphone and API interfaces. Actual Edge behavior, audio hardware and accounts need a Windows test.
