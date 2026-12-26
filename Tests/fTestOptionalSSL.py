import os, subprocess, sys;

def fTestOptionalSSL():
  sTestsFolderPath = os.path.dirname(os.path.abspath(__file__));
  sParentFolderPath = os.path.dirname(os.path.dirname(sTestsFolderPath));
  sCode = """
import importlib.abc, sys;
sys.path[:0] = %r;
class cBlockSSL(importlib.abc.MetaPathFinder):
  def find_spec(oSelf, sName, o0Path = None, o0Target = None):
    if sName == "mSSL":
      raise ModuleNotFoundError("No module named 'mSSL'", name = "mSSL");
sys.meta_path.insert(0, cBlockSSL());
from mTCPIPConnection import cTCPIPConnection, cTCPIPConnectionAcceptor;
assert not cTCPIPConnection.bSSLIsSupported;
assert not cTCPIPConnectionAcceptor.bSSLIsSupported;
oAcceptor = cTCPIPConnectionAcceptor(lambda *axArguments: None, sbzHost = b"127.0.0.1", uzPortNumber = 0);
try:
  assert 1 <= oAcceptor.uPortNumber <= 65535;
finally:
  oAcceptor.fStop();
  assert oAcceptor.fbWait(5);
""" % [sTestsFolderPath, sParentFolderPath];
  subprocess.run([sys.executable, "-B", "-c", sCode], check = True, timeout = 30);

if __name__ == "__main__":
  fTestOptionalSSL();
