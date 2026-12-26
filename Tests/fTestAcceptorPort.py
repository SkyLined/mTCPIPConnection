import queue, socket;

from mTCPIPConnection import cTCPIPConnectionAcceptor;

def fTestAcceptorPort():
  for sbHost in (b"127.0.0.1", b"localhost"):
    oConnections = queue.Queue();
    def fHandleConnection(oAcceptor, oConnection):
      try:
        oConnections.put(oConnection);
      finally:
        oConnection.fStop();

    oAcceptor = cTCPIPConnectionAcceptor(fHandleConnection, sbzHost = sbHost, uzPortNumber = 0);
    try:
      uPortNumber = oAcceptor.uPortNumber;
      assert 1 <= uPortNumber <= 65535, (sbHost, uPortNumber);
      asbIPAddresses = oAcceptor.asbIPAddresses;
      assert asbIPAddresses, sbHost;
      for sbIPAddress in asbIPAddresses:
        with socket.create_connection((sbIPAddress.decode("ascii"), uPortNumber), timeout = 5):
          assert oConnections.get(timeout = 5);
    finally:
      oAcceptor.fStop();
      assert oAcceptor.fbWait(5), "Acceptor did not stop";
