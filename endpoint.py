"""Simple pause detector for mono 16 kHz signed 16-bit PCM."""
from array import array

class PauseDetector:
    def __init__(self):
        self.speech_frames = 0
        self.quiet_frames = 0
        self.finished = False

    def push(self, pcm):
        if self.finished or not pcm:
            return False
        # Sample every fourth frame. Ignore isolated clicks and low background noise.
        samples = array('h', pcm)
        level = sum(map(abs, samples[::4])) / ((len(samples) + 3) // 4)
        if level >= 240:
            self.speech_frames += len(samples)
            self.quiet_frames = 0
        else:
            self.quiet_frames += len(samples)
            if self.speech_frames >= 3200 and self.quiet_frames >= 20800:
                self.finished = True
                return True
            if self.quiet_frames > 8000 and self.speech_frames < 3200:
                self.speech_frames = 0
        return False
