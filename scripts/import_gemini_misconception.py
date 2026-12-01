#!/usr/bin/env python3
from import_gemini_package import *
if __name__ == '__main__':
 import sys
 # Wrapper keeps one audited conversion path for type misconception.
 if len(sys.argv)!=3: raise SystemExit('usage: input.json output.json')
 main_args=sys.argv[1:]
 import subprocess
 raise SystemExit(subprocess.call([sys.executable,'scripts/import_gemini_package.py',*main_args]))
