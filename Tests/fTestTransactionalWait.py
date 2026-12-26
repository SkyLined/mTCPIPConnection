import socket;

from mTCPIPConnection import cTransactionalBufferedTCPIPConnection;

def fTestTransactionalWait():
  with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as oListener:
    oListener.bind(("127.0.0.1", 0));
    oListener.listen(1);
    with socket.create_connection(oListener.getsockname(), timeout = 5) as oClient:
      oServerSocket, _ = oListener.accept();
      oConnection = cTransactionalBufferedTCPIPConnection(oServerSocket);
      try:
        assert not oConnection.fbWaitUntilBytesAreAvailableForReadingAndStartTransaction(
          n0WaitTimeoutInSeconds = 0.05,
        );
        assert not oConnection.bInTransaction;
        oClient.sendall(b"test");
        assert oConnection.fbWaitUntilBytesAreAvailableForReadingAndStartTransaction(
          n0WaitTimeoutInSeconds = 2,
          n0TransactionTimeoutInSeconds = 2,
        );
        assert oConnection.bInTransaction;
        assert oConnection.fsbReadBytes(4) == b"test";
        oConnection.fEndTransaction();
      finally:
        if oConnection.bInTransaction:
          oConnection.fEndTransaction();
        oConnection.fStop();

if __name__ == "__main__":
  fTestTransactionalWait();
