"""Local assistant logic; no unrestricted shell or AI-generated commands."""
import datetime as dt
import os
import re
import urllib.parse
from commands import launch_intent, normalize, strip_polite

NAME = 'JARVIS'
MODEL = os.getenv('GROQ_MODEL', 'openai/gpt-oss-20b')
SYSTEM = ('You are JARVIS, a personal assistant. Address the user warmly as Chellam when natural. '
          'Respond in English, Tamil or Thanglish matching his message, in simple words. '
          'Help with Java, Spring Boot, MERN, interview prep and software engineering. '
          'The desktop app accepts microphone input using speech transcription and speaks replies. You receive text, not raw microphone audio. You only answer questions. Local commands have already been checked. Never promise, confirm, or claim to perform a desktop action. If asked for one, explain that no command was run. Keep speech-friendly answers to a few sentences unless asked for detail. You cannot access live websites, '
          'email, calendar or files directly. Local commands are handled separately.')


def local_intent(message):
    text = message.strip()
    lower = strip_polite(normalize(text))
    if lower in {'hear me', 'now hear me', 'hear my voice', 'am i audible',
                 'are you listening', 'listen me', 'listen to me'}:
        return 'hearing', None
    action = launch_intent(text)
    if action:
        return action
    if lower in {'time', 'what time is it', 'what is the time', 'current time'}:
        return 'answer', dt.datetime.now().strftime('It is %I:%M %p.')
    if lower in {'date', 'what is the date', 'today\'s date', 'what day is it'}:
        return 'answer', dt.datetime.now().strftime('Today is %A, %d %B %Y.')
    clean = re.sub(r'^(?:(?:hi|hey|hello)[,\s]+)?jarvis[,\s:!]+', '', text, flags=re.I).strip()
    clean = re.sub(r'^(?:(?:can|could|would|will) (?:you|u)\s+|please\s+)+', '', clean, flags=re.I)
    if clean.lower().startswith('search for '):
        query = clean[11:].strip()
        if query: return 'url', 'https://www.google.com/search?q=' + urllib.parse.quote_plus(query)
    if lower in {'find jobs', 'find fresher jobs', 'search jobs'}:
        return 'url', 'https://www.google.com/search?q=fresher+software+developer+jobs+Chennai+Tamil+Nadu'
    return None


def request_json(session, url, key, **kwargs):
    response = session.post(url, headers={'Authorization': 'Bearer ' + key}, timeout=60, **kwargs)
    if not response.ok:
        raise RuntimeError(f'Groq request failed (HTTP {response.status_code}). Check key, model, or usage limits.')
    return response.json()


def chat(session, key, history, message):
    messages = [{'role': 'system', 'content': SYSTEM}] + history[-12:] + [{'role': 'user', 'content': message}]
    result = request_json(session, 'https://api.groq.com/openai/v1/chat/completions', key,
                          json={'model': MODEL, 'messages': messages, 'max_completion_tokens': 1000})
    answer = result['choices'][0]['message']['content']
    if not answer: raise RuntimeError('The model returned no answer. Try a shorter question.')
    return answer.strip()


def transcribe(session, key, wav_bytes):
    data = request_json(session, 'https://api.groq.com/openai/v1/audio/transcriptions', key,
                        files={'file': ('recording.wav', wav_bytes, 'audio/wav')},
                        data={'model': 'whisper-large-v3-turbo', 'response_format': 'json'})
    return data['text'].strip()
