import json,tempfile,unittest
from pathlib import Path
import sys
sys.path.insert(0,'scripts')
from validate_gemini import check
class ValidatorTest(unittest.TestCase):
 def write(self,q):
  f=tempfile.NamedTemporaryFile('w',suffix='.json',delete=False,encoding='utf8');json.dump({'items':[q]},f,ensure_ascii=False);f.close();return f.name
 def test_multi3(self):
  p=self.write({'id':'m','type':'multi3','choices':['а','б','в','г','ґ','д','е'],'answer':[0,2,4],'hint':'Обери три літери.'});self.assertEqual(check(p),[])
 def test_mixed_alphabet_rejected(self):
  p=self.write({'id':'m','type':'single','choices':['abc','б','в','г'],'answer':0,'hint':''});self.assertTrue(check(p))
 def test_hint_leak_rejected(self):
  p=self.write({'id':'m','type':'single','choices':['один','два','три','чотири'],'answer':0,'hint':'Правильний варіант один'});self.assertTrue(check(p))
if __name__=='__main__':unittest.main()
