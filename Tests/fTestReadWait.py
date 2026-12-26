import select, socket, time;
from contextlib import contextmanager;
from unittest.mock import patch;

from mTCPIPConnection import cBufferedTCPIPConnection, cTCPIPConnection, cTCPIPConnectionDisconnectedException;

@contextmanager
def ftoLocalConnection(cConnection):
  with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as oListener:
    oListener.bind(("127.0.0.1", 0));
    oListener.listen(1);
    with socket.create_connection(oListener.getsockname(), timeout = 5) as oClient:
      oServerSocket, _ = oListener.accept();
      oConnection = cConnection(oServerSocket);
      try:
        yield (oClient, oConnection);
      finally:
        oConnection.fStop();

def fTestAlreadyBufferedReadWait():
  with ftoLocalConnection(cBufferedTCPIPConnection) as (oClient, oConnection):
    oClient.sendall(b"buffered");
    assert cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket([oConnection], n0WaitTimeoutInSeconds = 2) == [oConnection];
    assert oConnection.fbBytesAreAvailableForReading();
    assert cBufferedTCPIPConnection.faoWaitUntilBytesAreAvailableForReadingOrShutdown(
      [oConnection], n0WaitTimeoutInSeconds = 2,
    ) == [oConnection];
    assert oConnection.fsbReadAvailableBytes() == b"buffered";

def fTestShutdownReadWait():
  with ftoLocalConnection(cTCPIPConnection) as (_, oShutdownConnection):
    with ftoLocalConnection(cTCPIPConnection) as (oClient, oReadyConnection):
      oShutdownConnection.fShutdownForReading();
      assert cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket(
        [oShutdownConnection], n0WaitTimeoutInSeconds = 2,
      ) == [oShutdownConnection];
      oClient.sendall(b"ready");
      assert cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket(
        [oReadyConnection], n0WaitTimeoutInSeconds = 2,
      ) == [oReadyConnection];
      assert cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket(
        [oShutdownConnection, oReadyConnection], n0WaitTimeoutInSeconds = 2,
      ) == [oShutdownConnection, oReadyConnection];

def fTestZeroTimeoutReadWait():
  with ftoLocalConnection(cBufferedTCPIPConnection) as (_, oConnection):
    nStartTime = time.monotonic();
    assert cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket([oConnection], n0WaitTimeoutInSeconds = 0) == [];
    assert cBufferedTCPIPConnection.faoWaitUntilBytesAreAvailableForReadingOrShutdown(
      [oConnection], n0WaitTimeoutInSeconds = 0,
    ) == [];
    assert time.monotonic() - nStartTime < 1;

def fTestReadWait():
  fTestAlreadyBufferedReadWait();
  fTestShutdownReadWait();
  fTestZeroTimeoutReadWait();

if __name__ == "__main__":
  fTestReadWait();
