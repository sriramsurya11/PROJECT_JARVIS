"""Local regression tests. No real network, audio device, or app launches."""
from array import array
import os
from pathlib import Path
import queue
import sys
import unittest
from unittest.mock import Mock, patch
from assistant_core import local_intent
from commands import launch, run_actions, SITES
from endpoint import PauseDetector

with patch.dict(sys.modules, {'requests': Mock(), 'sounddevice': Mock()}):
    import assistant
    from floating import FloatingAssistant

YOUTUBE = ('edge', SITES['youtube'])
CALC = ('app', 'calculator')
YOUTUBE_REQUESTS = [
    'Can you open YouTube in next tab?',
    "yeah that's it open YouTube",
    "I want to open YouTube in a new tab in Edge, Microsoft Edge browser.",
    'Please open YouTube in a new Microsoft Edge tab.',
    'Hey Jarvis, open You Tube in Edge in a new tab.',
    'Can you open YouTube in the next tab in Microsoft Edge browser?',
]
CALC_REQUEST = 'Could you open Calculator? Can you open a calculator?'

class CommandTests(unittest.TestCase):
    def test_youtube_phrases(self):
        for text in YOUTUBE_REQUESTS:
            with self.subTest(text=text):
                self.assertEqual(local_intent(text), YOUTUBE)

    def test_repeat_calculator(self):
        self.assertEqual(local_intent(CALC_REQUEST), CALC)

    def test_both(self):
        for text in ['open YouTube and calculator', 'Open YouTube in a new Edge tab and launch the calculator for me.']:
            self.assertEqual(local_intent(text), ('batch', (YOUTUBE, CALC)))

    def test_hearing(self):
        self.assertEqual(local_intent('Hey Jarvis, can you listen me?'), ('hearing', None))

    def test_ambiguous(self):
        for text in ["Don't open YouTube", "You didn't open calculator", 'How do I open YouTube?',
                     'Open calculator and delete everything', 'open YouTube; shutdown',
                     'Do not open calculator. Can you open YouTube?', 'Can you open it?',
                     'open calculator in powershell', 'open youtube.com.evil.com']:
            self.assertIsNone(local_intent(text), text)

    def test_defensive_dispatch(self):
        for action in [('app','cmd'), ('edge','https://example.org'), ('url','file:///example')]:
            with self.assertRaises(ValueError):
                launch(action)

    @patch('commands.webbrowser.open_new_tab', return_value=False)
    def test_default_browser_error(self, browser):
        self.assertIn('Could not launch', run_actions([local_intent('open GitHub')]))
        browser.assert_called_once_with(SITES['github'])

    def test_only_silence(self):
        detector = PauseDetector()
        self.assertFalse(detector.push(bytes(64000)))

    def test_pause_trigger_once(self):
        detector = PauseDetector()
        self.assertFalse(detector.push(array('h', [1200]*4800).tobytes()))
        self.assertFalse(detector.push(bytes(32000)))
        self.assertTrue(detector.push(bytes(9600)))
        self.assertFalse(detector.push(bytes(48000)))

class UIFlow(unittest.TestCase):
    def setUp(self):
        # Keep the real submit, recording, speech, and event loop logic.
        app = self.app = FloatingAssistant.__new__(FloatingAssistant)
        app.busy = app.recording = app.voice_paused = False
        app.events = queue.Queue()
        app.history = []
        app.root = Mock()
        app.orb = None
        app.key = app.voice_key = app.voice_id = ''
        app.status = Mock()
        app.mic = Mock()
        app.session = Mock()
        app.generation = 0
        app.add = Mock()
        app.windows_speech = Mock()
        app.ask_first = Mock()
        app.ask_first.get.return_value = False
        app.speak_enabled = Mock()
        app.speak_enabled.get.return_value = True
        app.auto_send = Mock()
        app.auto_send.get.return_value = True
        def immediate(target, args=(), **kwargs):
            return Mock(start=lambda: target(*args))
        self.enterContext(patch.object(assistant.threading,'Thread', side_effect=immediate))
        self.chat = self.enterContext(patch.object(assistant,'chat', return_value='Hello'))
        self.edge = self.enterContext(patch('commands.os.startfile', create=True))
        self.app_start = self.enterContext(patch('commands.subprocess.Popen'))
        self.ask = self.enterContext(patch.object(assistant.messagebox,'askyesno', return_value=False))

    def test_typed_no_key(self):
        self.app.submit('open a calculator')
        self.app.poll()
        self.app_start.assert_called_once_with([str(Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'calc.exe')], shell=False)
        self.chat.assert_not_called()
        self.ask.assert_not_called()
        self.app.windows_speech.assert_not_called()
        self.assertFalse(self.app.busy)

    def test_voice_to_edge(self):
        self.app.key = 'test'
        for text in YOUTUBE_REQUESTS:
            self.edge.reset_mock()
            self.app.events.put(('transcript', text))
            self.app.poll()
            self.edge.assert_called_once_with('microsoft-edge:https://www.youtube.com/')
        self.chat.assert_not_called()
        self.ask.assert_not_called()

    def test_audio_pause_to_calculator(self):
        self.app.key = 'test'
        with patch.object(assistant.sd, 'RawInputStream') as stream, patch.object(assistant, 'transcribe', return_value=CALC_REQUEST) as transcribe:
            self.app.toggle_record()
            feed = stream.call_args.kwargs['callback']
            for amplitude, count in [(1400, 5), (0, 15)]:
                for _ in range(count):
                    feed(array('h', [amplitude]*1600).tobytes(),1600,None,None)
            self.app.poll()
            self.assertFalse(self.app.recording)
            self.assertFalse(self.app.busy)
            transcribe.assert_called_once()
            self.assertTrue(transcribe.call_args.args[-1].startswith(b'RIFF'))
            self.app_start.assert_called_once()
            self.ask.assert_not_called()
            self.chat.assert_not_called()

    def test_no_false_success(self):
        self.edge.side_effect = OSError('fail')
        self.app.submit('open youtube and calculator')
        self.app.poll()
        receipt = self.app.add.call_args.args[-1]
        self.assertIn('Could not launch YouTube', receipt)
        self.assertIn('request to open Calculator', receipt)
        self.assertFalse(self.app.busy)

    def test_unclear_request(self):
        self.app.key = 'test'
        self.app.submit("You didn't open YouTube or Calculator. Could you open it?")
        self.app.poll()
        self.chat.assert_not_called()
        self.edge.assert_not_called()
        self.app_start.assert_not_called()
        self.assertIn('didn’t launch', self.app.add.call_args.args[-1])

    def test_optional_confirmation(self):
        self.app.ask_first.get.return_value = True
        self.app.submit('open YouTube')
        self.app.poll()
        self.ask.assert_called_once()
        self.edge.assert_not_called()

    def test_search_still_asks(self):
        with patch('commands.webbrowser.open_new_tab') as browser:
            self.app.submit('search for Java')
            self.app.poll()
            self.ask.assert_called_once()
            browser.assert_not_called()

    def test_voice_402_once(self):
        self.app.voice_key = 'test'
        with patch.object(assistant.requests,'post',return_value=Mock(status_code=402)) as post:
            for _ in range(2):
                self.app.reply('Hello')
                self.app.poll()
            post.assert_called_once()
            self.assertTrue(self.app.voice_paused)
            self.assertEqual(self.app.windows_speech.call_count, 2)
            self.assertFalse(self.app.busy)

    def test_chat_stays_available(self):
        self.app.key = 'test'
        self.app.submit('What is Spring Boot?')
        self.app.poll()
        self.chat.assert_called_once()
        self.app.windows_speech.assert_called_once_with('Hello')
        self.assertFalse(self.app.busy)

if __name__ == '__main__':
    unittest.main()
