import unittest
from unittest.mock import Mock
from assistant_core import local_intent, chat, transcribe

class AssistantTests(unittest.TestCase):
    def test_allowed_app(self):
        self.assertEqual(local_intent('Hey Jarvis, open calculator'), ('app','calculator'))
    def test_polite_commands(self):
        for text in ['Hi Jarvis can you open calculator', 'Hey Jarvis, please open the calculator!', 'Could you launch calculator for me?', 'Jarvis can u open calculator']:
            self.assertEqual(local_intent(text), ('app','calculator'),text)
    def test_hearing(self):
        self.assertEqual(local_intent('Am I audible?'),('hearing',None))
        self.assertEqual(local_intent('Can u hear me?'),('hearing',None))
    def test_polite_injection_remains_blocked(self):
        self.assertIsNone(local_intent('Hey Jarvis can you open calculator & shutdown'))
        self.assertIsNone(local_intent('Can you launch powershell'))
    def test_unrestricted_command_not_executed(self):
        for x in ['open powershell', 'open calculator & del C:\\*', 'run shutdown', 'open https://example.com']:
            self.assertIsNone(local_intent(x))
    def test_search_is_encoded(self):
        self.assertEqual(local_intent('search for Java & Spring'), ('url','https://www.google.com/search?q=Java+%26+Spring'))
    def test_local_time(self):
        self.assertEqual(local_intent('what time is it?')[0], 'answer')
    def test_jobs(self):
        self.assertIn('Chennai',local_intent('find jobs')[1])
    def test_chat_request(self):
        s=Mock(); s.post.return_value.ok=True; s.post.return_value.json.return_value={'choices':[{'message':{'content':'Hello!'}}]}
        self.assertEqual(chat(s,'fake',[],'Hi'),'Hello!')
        self.assertEqual(s.post.call_args.kwargs['json']['messages'][-1]['content'],'Hi')
    def test_transcribe(self):
        s=Mock(); s.post.return_value.ok=True; s.post.return_value.json.return_value={'text':'Vanakkam'}
        self.assertEqual(transcribe(s,'fake',b'wav'),'Vanakkam')
    def test_api_error_no_body_leak(self):
        s=Mock(); s.post.return_value.ok=False; s.post.return_value.status_code=401
        with self.assertRaisesRegex(RuntimeError,'HTTP 401'): chat(s,'fake',[],'Hi')

if __name__=='__main__': unittest.main()
