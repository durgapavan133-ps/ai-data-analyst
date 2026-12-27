import unittest
from fastapi.testclient import TestClient
from app import app
CSV='region,sales\nEast,10\nWest,12\nEast,15\n'

class Tests(unittest.TestCase):
    def setUp(self):self.c=TestClient(app)
    def ask(self,q):return self.c.post('/analyze',json={'csv':CSV,'question':q})
    def test_group(self):
        self.assertEqual(self.ask('total sales by region').json()['result'],[{'region':'East','value':25},{'region':'West','value':12}])
    def test_count(self):self.assertEqual(self.ask('how many rows').json()['result'],3)
    def test_invalid(self):
        self.assertEqual(self.ask('sum region').status_code,422)
        self.assertEqual(self.ask('delete files').status_code,422)
    def test_profile(self): self.assertEqual(self.c.post('/profile',json={'csv':CSV,'question':'profile'}).json()['rows'],3)
